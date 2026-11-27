"""How the commands talk to the person: messages, y/N questions, progress, output files and errors.

The commands never print or ask directly; they call the functions below, which hand everything to the
current UI object. The command line uses ConsoleUI (prints, reads y/N from the keyboard). A GUI passes
its own object with the same four methods (and optionally cancelled(), for a Stop button), e.g. to show messages in a text box, ask in a dialog box,
move a progress bar and offer "Open" buttons for the files a run wrote:

    import api
    result = api.run("specs", ui=MyWindowUI(), dry_run=True)

A problem the person can fix (missing file, workbook open in Excel, Library not reviewed …) is raised
as UserError with a message written for them; the CLI prints it and exits with code 1.
"""
import contextlib
import contextvars
from pathlib import Path


class UserError(Exception):
    """A stop the person can act on. str(e) is the message to show, as is."""


class ConsoleUI:
    """The command-line UI: plain prints and y/N from standard input (no answer = No)."""

    def message(self, text: str, end: str = "\n"):
        print(text, end=end, flush=True)

    def confirm(self, question: str) -> bool:
        try:
            ans = input(question.rstrip() + " ")
        except EOFError:  # input closed (tests, scheduled runs) = No
            print()
            return False
        return ans.strip().lower() in ("y", "yes")

    def progress(self, done: int, total: int, label: str = ""):
        pass  # the commands already print one line per PDF

    def file(self, kind: str, path: Path):
        pass  # the commands already print the paths

    def cancelled(self) -> bool:
        return False  # Ctrl+C stops the command line


_current: contextvars.ContextVar = contextvars.ContextVar("compliance_ui", default=ConsoleUI())


def current():
    return _current.get()


@contextlib.contextmanager
def use(ui):
    """Run a block with this UI (each thread / run sets its own)."""
    token = _current.set(ui)
    try:
        yield ui
    finally:
        _current.reset(token)


def say(*parts, sep: str = " ", end: str = "\n", **_ignored):
    """print() replacement – same arguments (flush etc. are accepted and ignored)."""
    current().message(sep.join(str(p) for p in parts), end=end)


def confirm(question: str) -> bool:
    """y/N question; True only for an explicit yes."""
    return bool(current().confirm(question))


def progress(done: int, total: int, label: str = ""):
    current().progress(done, total, label)


def output_file(kind: str, path: Path) -> Path:
    """Tell the UI about a file the run wrote (kind: workbook, review, rows, summary, ranking, …)."""
    current().file(kind, Path(path))
    return path


def cancelled() -> bool:
    """True once the person asked to stop (a UI whose cancelled() returns True – the GUI's Stop button).
    The commands check it before each PDF: the PDF in progress finishes, what is done is saved, the rest
    is skipped. A model call can't be interrupted mid-request."""
    f = getattr(current(), "cancelled", None)
    return bool(f()) if callable(f) else False
