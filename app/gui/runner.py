"""Runs one command (or a slow read) at a time in a worker thread, so the window stays responsive.

The worker never touches Tk: everything it has to show – messages, progress, files, y/N questions,
errors – goes into a queue that the Tk main loop drains every 100 ms (Runner.poll). A y/N question
blocks the worker until the main thread has asked the person. This module doesn't import tkinter;
the window passes in `schedule` (root.after) and a `view` object with the methods below, so the
runner can be tested without a display.

view methods:  log(text, end)  progress(done, total, label)  file(kind, path)  busy(on, label)
               ask_yes_no(question) -> bool  user_error(message, can_retry) -> bool (retry?)
               error(summary, details)
"""
import queue
import threading
import traceback

import ui as ui_mod
from ui import UserError

POLL_MS = 100
MAX_PER_POLL = 300  # messages handled per tick, so a chatty command can't freeze the window


class TkUI:
    """The ui object the commands talk to (message / confirm / progress / file / cancelled)."""

    def __init__(self, runner: "Runner"):
        self.runner = runner

    def message(self, text, end="\n"):
        self.runner.post("log", str(text), end)

    def confirm(self, question):
        done, answer = threading.Event(), {}
        self.runner.post("ask", question, done, answer)
        done.wait()
        return bool(answer.get("yes"))

    def progress(self, done, total, label=""):
        self.runner.post("progress", done, total, label)

    def file(self, kind, path):
        self.runner.post("file", kind, path)

    def cancelled(self):
        return self.runner.stop_requested()


class Runner:
    def __init__(self, schedule, view):
        self.schedule, self.view = schedule, view
        self.q: queue.Queue = queue.Queue()
        self.busy = False
        self.label = ""
        self._stop = threading.Event()
        self._polling = False

    # ---- called from the main thread
    def start(self, label: str, fn, on_done=None, can_retry: bool = True, quiet: bool = False) -> bool:
        """Run fn(ui) in the worker. on_done(value) runs in the main thread afterwards. False if a run is going.
        quiet = a background read: no busy indicator, no log line."""
        if self.busy:
            return False
        self.busy, self.label = True, label
        self._stop.clear()
        if not quiet:
            self.view.busy(True, label)
        threading.Thread(target=self._work, args=(label, fn, on_done, can_retry, quiet), daemon=True).start()
        self._ensure_polling()
        return True

    def stop(self):
        """Stop button: the commands check this before each PDF."""
        if self.busy:
            self._stop.set()

    def stop_requested(self) -> bool:
        return self._stop.is_set()

    def _ensure_polling(self):
        if not self._polling:
            self._polling = True
            self.schedule(POLL_MS, self.poll)

    def poll(self):
        """Drain the queue (main thread). Reschedules itself while anything is running or queued."""
        self._polling = False
        for _ in range(MAX_PER_POLL):
            try:
                item = self.q.get_nowait()
            except queue.Empty:
                break
            self._dispatch(*item)
        if self.busy or not self.q.empty():
            self._ensure_polling()

    def _dispatch(self, kind, *a):
        v = self.view
        if kind == "log":
            v.log(a[0], a[1])
        elif kind == "progress":
            v.progress(*a)
        elif kind == "file":
            v.file(*a)
        elif kind == "ask":
            question, done, answer = a
            try:
                answer["yes"] = bool(v.ask_yes_no(question))
            finally:
                done.set()
        elif kind == "done":
            label, value, on_done, quiet = a
            self._finish(quiet)
            if on_done:
                try:
                    on_done(value)
                except Exception:
                    v.error(f"{label}: showing the result failed.", traceback.format_exc())
        elif kind == "user_error":
            label, fn, on_done, can_retry, quiet, message = a
            self._finish(quiet)
            if v.user_error(message, can_retry) and can_retry:
                self.start(label, fn, on_done, can_retry, quiet)
        elif kind == "error":
            label, details, quiet = a
            self._finish(quiet)
            v.error(f"{label} stopped with an unexpected error.", details)

    def _finish(self, quiet):
        self.busy = False
        if not quiet:
            self.view.busy(False, self.label)

    # ---- worker thread
    def post(self, *item):
        self.q.put(item)

    def _work(self, label, fn, on_done, can_retry, quiet):
        tkui = TkUI(self)
        try:
            with ui_mod.use(tkui):
                value = fn(tkui)
        except UserError as e:
            self.post("user_error", label, fn, on_done, can_retry, quiet, str(e))
        except Exception:
            self.post("error", label, traceback.format_exc(), quiet)
        else:
            self.post("done", label, value, on_done, quiet)
