"""GUI stage 2 (17 Nov): the window's logic without a display.

  - gui.model: step list, status tags, table rows, search, sorting
  - gui.runner: commands in a worker thread – messages, progress, files, y/N, UserError + Retry, errors, Stop
  - smoke test: the window and every screen build, with a stand-in for tkinter when there is none (cloud
    workspace); with a real Tk (Windows venv) the real one is used. This catches mistakes in the GUI code,
    not in Tk itself – the real window is checked on the laptop.

  python tests\\test_gui_logic.py
"""
import datetime as dt
import sys
import tempfile
import time
import types
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from helpers import Checks, make_category  # noqa: E402

import api  # noqa: E402
from gui import model  # noqa: E402
from gui.runner import Runner  # noqa: E402
from ui import UserError  # noqa: E402


# ---------------------------------------------------------------- a fake view + scheduler for the runner
class View:
    def __init__(self, yes=True, retry=False):
        self.lines, self.steps, self.files, self.states, self.asked = [], [], [], [], []
        self.user_errors, self.errors, self.yes, self.retry = [], [], yes, retry

    def log(self, text, end="\n"):
        self.lines.append(text)

    def progress(self, done, total, label=""):
        self.steps.append((done, total, label))

    def file(self, kind, path):
        self.files.append((kind, Path(path)))

    def busy(self, on, label):
        self.states.append((on, label))

    def ask_yes_no(self, q):
        self.asked.append(q)
        return self.yes

    def user_error(self, msg, can_retry):
        self.user_errors.append(msg)
        r, self.retry = self.retry, False  # retry once
        return r

    def error(self, summary, details):
        self.errors.append((summary, details))


class QuietUI:
    def message(self, text, end="\n"): pass
    def confirm(self, q): return False
    def progress(self, *a): pass
    def file(self, *a): pass


class Clock:
    """root.after stand-in: run() calls the scheduled callbacks until nothing is pending."""
    def __init__(self):
        self.pending = []

    def after(self, ms, fn, *a):
        self.pending.append(fn)
        return len(self.pending)

    def run(self, timeout=30.0):
        end = time.time() + timeout
        while self.pending and time.time() < end:
            fn = self.pending.pop(0)
            fn()
            time.sleep(0.01)


# ---------------------------------------------------------------- stand-in tkinter (only if there is no real one)
def fake_tkinter():
    class W:
        def __init__(self, *a, **k):
            self._cfg = dict(k)

        def __getattr__(self, name):
            if name.startswith("__"):
                raise AttributeError(name)
            return lambda *a, **k: W()

        def __getitem__(self, k):
            return self._cfg.get(k, "#ffffff")

        def __setitem__(self, k, v):
            self._cfg[k] = v

        def configure(self, *a, **k):
            self._cfg.update(k)
        config = configure

        def cget(self, k):
            return self._cfg.get(k, "")

        def winfo_children(self):
            return []

        def winfo_fpixels(self, s):
            return 120.0  # 125 % scaling

        def winfo_screenwidth(self):
            return 1920

        def winfo_screenheight(self):
            return 1080

        def selection(self):
            return self.__dict__.get("_sel", ())

        def selection_set(self, *items):
            flat = []
            for i in items:
                flat += list(i) if isinstance(i, (list, tuple)) else [i]
            self._sel = tuple(flat)

        def get_children(self, *a):
            return ()

        def yview(self, *a):
            return (0.0, 1.0)

        def index(self, *a):
            return "1.0"

        def exists(self, *a):
            return True

        def theme_names(self):
            return ("vista",)

        def metrics(self, *a):
            return 16

        def actual(self, k):
            return {"family": "Segoe UI", "size": 9}[k]

        def copy(self):
            return W()

        def after(self, ms, fn, *a):
            CLOCK.after(ms, fn)

    class StringVar:
        def __init__(self, value="", **k):
            self.v, self.traces = value, []

        def get(self):
            return self.v

        def set(self, v):
            self.v = v
            for cb in self.traces:
                cb()

        def trace_add(self, mode, cb):
            self.traces.append(cb)

    class BooleanVar(StringVar):
        def __init__(self, value=False, **k):
            super().__init__(value=value)

    tk = types.ModuleType("tkinter")
    for n in ("Tk", "Frame", "Label", "Text", "Menu", "Toplevel", "Canvas"):
        setattr(tk, n, type(n, (W,), {}))
    tk.StringVar, tk.BooleanVar, tk.TclError = StringVar, BooleanVar, Exception
    ttk = types.ModuleType("tkinter.ttk")
    for n in ("Style", "Button", "Combobox", "Entry", "Progressbar", "Menubutton", "Scrollbar", "Treeview", "Frame",
              "Label", "Checkbutton", "Notebook", "Radiobutton", "PanedWindow"):
        setattr(ttk, n, type(n, (W,), {}))
    font = types.ModuleType("tkinter.font")
    font.nametofont = lambda name: W()
    font.Font = W
    mb = types.ModuleType("tkinter.messagebox")
    for n in ("showinfo", "showwarning", "showerror", "askyesno", "askretrycancel"):
        setattr(mb, n, lambda *a, _n=n, **k: MESSAGES.append((_n, a)) or True)
    fd = types.ModuleType("tkinter.filedialog")
    fd.askopenfilenames = lambda *a, **k: tuple(PICKED)
    tk.ttk, tk.font, tk.messagebox, tk.filedialog = ttk, font, mb, fd
    sys.modules.update({"tkinter": tk, "tkinter.ttk": ttk, "tkinter.font": font, "tkinter.messagebox": mb,
                        "tkinter.filedialog": fd})


CLOCK = Clock()
MESSAGES = []
PICKED = []  # what the stand-in file dialog returns


def main() -> int:
    ok = Checks()

    # ---- model
    keys = [k for k, _, _ in model.STEPS]
    ok("steps: Projects first, Library / Advanced at the bottom", keys[0] == "start"
       and set(model.LOWER_STEPS) <= set(keys) and all(model.COMING.get(k) for k in keys if k != "start"))
    t, body = model.placeholder_text("advanced")
    ok("placeholder names its build stage", t == "Advanced" and "stage 7" in body, (t, body[:60]))
    st = {"category": "smartboard", "label": "Smartboard", "workbook": Path("m.xlsx"), "exists": True,
          "library_reviewed": True, "attributes": 95, "products": 15, "rows_to_review": 0, "error": ""}
    ok("status tags (reviewed, products, 0 to review)", model.status_tags(st) == [
        ("Library reviewed (95)", "good"), ("15 products", "good"), ("0 rows to review", "good")],
       model.status_tags(st))
    ok("status tags: not reviewed / rows to review / 1 product", model.status_tags(
        dict(st, library_reviewed=False, rows_to_review=3, products=1)) == [
        ("Library NOT reviewed (95)", "fail"), ("1 product", "good"), ("3 rows to review", "warn")])
    ok("status tags: an unreadable master", model.status_tags(dict(st, error="can't read m.xlsx"))[0][1] == "fail")
    ok("category row", model.category_row(st)["library"] == "reviewed · 95" and model.category_row(st)["id"] == "smartboard")
    ok("time format", model.fmt_time(dt.datetime(2026, 11, 7, 9, 5)) == "7 Nov 2026, 09:05", model.fmt_time(dt.datetime(2026, 11, 7, 9, 5)))
    rows = [model.project_row({"category": "smartboard", "document": "Attachment 1 - Smartboard", "project": "Tender A",
                               "modified": dt.datetime(2026, 11, 13, 12, 53), "stage": "2 requirement(s) to check"},
                              {"smartboard": "Smartboard"}),
            model.project_row({"category": "tablet", "document": "Rugged tablets RFQ", "project": "",
                               "modified": dt.datetime(2026, 11, 2, 8, 0), "stage": "Ranked – client report written"}),
            model.project_row({"category": "smartboard", "document": "School panels", "project": "",
                               "modified": None, "stage": "Ready to rank"})]
    ok("project row: stage colour", [r["stage_kind"] for r in rows] == ["warn", "good", "plain"])
    ok("search: every word, any field, any case", [r["document"] for r in model.filter_rows(rows, "smartboard TENDER")]
       == ["Attachment 1 - Smartboard"] and len(model.filter_rows(rows, "")) == 3
       and model.filter_rows(rows, "ranked")[0]["document"] == "Rugged tablets RFQ")
    s = model.sort_rows(rows, "last_change", False, {"last_change": "modified"})
    ok("sort by date (not text), empty last", [r["document"] for r in s] == ["Rugged tablets RFQ",
                                                                           "Attachment 1 - Smartboard", "School panels"])
    s = model.sort_rows(rows, "last_change", True, {"last_change": "modified"})
    ok("sort descending, empty still last", [r["document"] for r in s][-1] == "School panels"
       and s[0]["document"] == "Attachment 1 - Smartboard")
    nums = [{"id": i, "n": v} for i, v in enumerate([10, 9, None, 100])]
    ok("sort numbers as numbers", [r["n"] for r in model.sort_rows(nums, "n")] == [9, 10, 100, None])
    ok("profile label", model.profile_label("openai", {"provider": "openai", "model": "gpt-6-luna"})
       == "openai – gpt-6-luna (cloud)" and model.profile_label("local", {"provider": "ollama", "model": "qwen"})
       == "local – qwen (local)")

    # ---- stage 3 model: top bar, state, products
    name = "Attachment 1 - Smartboard Technical Specification"
    short = model.middle_ellipsis(name)
    ok("project name shortened in the middle", len(short) <= 36 and short.startswith("Attachment 1") and
       short.endswith("Specification") and "…" in short and model.middle_ellipsis("Short") == "Short", short)
    with tempfile.TemporaryDirectory() as td:
        sp = Path(td) / "gui" / "state.json"
        ok("state: defaults when missing", model.load_state(sp) == {"category": "", "profile": "", "model": "", "unticked": {}, "prepared_by": "", "show_mock": False, "task_models": {}})
        model.save_state(sp, {"category": "smartboard", "profile": "openai", "unticked": {"smartboard": ["A"]}})
        ok("state: saved and read back", model.load_state(sp)["unticked"] == {"smartboard": ["A"]})
        sp.write_text("{not json", encoding="utf-8")
        ok("state: unreadable file = defaults", model.load_state(sp)["category"] == "")
    data = {"products": [
        {"model": "BenQ RM7505", "brand": "BenQ", "configuration": "", "date_checked": dt.date(2026, 11, 13),
         "not_reviewed": 0, "values": {"A01": 75, "C01": "100 to 240", "D01": "Android 13"}},
        {"model": "MAXHUB E7530", "brand": "MAXHUB", "configuration": "", "date_checked": dt.date(2026, 11, 13),
         "not_reviewed": 3, "values": {"A01": 65, "C01": "Not stated", "D01": "Android 11"}},
        {"model": "ViewSonic IN7504V-C", "brand": "ViewSonic", "configuration": "", "date_checked": dt.date(2026, 11, 12),
         "not_reviewed": 0, "values": {"A01": 75.0, "C01": 230, "D01": "Windows / Android 14"}}]}
    prow = model.product_rows(data, ["maxhub e7530"])
    ok("product rows: un-ticked remembered (any case), new ones ticked", [r["_tick"] for r in prow] == [True, False, True])
    names = lambda rows: [r["model"] for r in rows]
    ok("filter: model search (every word)", names(model.filter_products(prow, "7505")[0]) == ["BenQ RM7505"]
       and names(model.filter_products(prow, "viewsonic 7504")[0]) == ["ViewSonic IN7504V-C"])
    ok("filter: brands", names(model.filter_products(prow, brands={"MAXHUB"})[0]) == ["MAXHUB E7530"])
    ok("filter: screen size at least 75", names(model.filter_products(prow, attr="A01", op="at least", wanted="75")[0])
       == ["BenQ RM7505", "ViewSonic IN7504V-C"])
    ok("filter: at most 70", names(model.filter_products(prow, attr="A01", op="at most", wanted="70")[0]) == ["MAXHUB E7530"])
    ok("filter: range value (100 to 240) at least 230 – Not stated never passes",
       names(model.filter_products(prow, attr="C01", op="at least", wanted="230")[0]) == ["BenQ RM7505", "ViewSonic IN7504V-C"])
    ok("filter: contains (any case)", names(model.filter_products(prow, attr="D01", op="contains", wanted="android 1")[0])
       == ["BenQ RM7505", "MAXHUB E7530", "ViewSonic IN7504V-C"])
    shown, note = model.filter_products(prow, attr="A01", op="at least", wanted="big")
    ok("filter: text for at least → note, filter off", len(shown) == 3 and "number" in note)
    ok("filter: only fully reviewed", names(model.filter_products(prow, reviewed_only=True)[0]) == ["BenQ RM7505",
                                                                                               "ViewSonic IN7504V-C"])
    ok("selection text", model.selection_text(prow, prow[:1]) == "2 of 3 selected – Rank compares only these · 1 shown")
    q = model.import_question(2, "openai – gpt (cloud)", False, {"calls": 15, "cost": 0.0058, "seconds": 31})
    ok("import question names the count, the model and the cost so far", "2 new datasheet" in q and "US$0.006" in q
       and "31 s" in q, q)
    ok("failure text: none → empty", model.failure_text([]) == "")
    t = model.failure_text([("LG 75TR3DK-B", "OpenAI refused the API key " + "x" * 400)], "refused")
    ok("failure text: names the file, shortens the reason, says the run stopped", "1 datasheet(s) failed" in t
       and "• LG 75TR3DK-B – OpenAI refused" in t and "…" in t and "stopped there" in t and len(t) < 700, t)
    t = model.failure_text([(f"M{i}", "bad reply") for i in range(9)])
    ok("failure text: long list cut, not halted", "and 3 more" in t and "other files were processed" in t, t)

    # ---- runner
    clock, v = Clock(), View()
    r = Runner(clock.after, v)

    def chatty(ui):
        ui.message("hello")
        ui.progress(1, 2, "A")
        ui.file("review", "x.csv")
        return ui.confirm("Go on? [y/N]")

    got = {}
    ok("runner starts", r.start("Test run", chatty, lambda val: got.setdefault("v", val)))
    ok("only one run at a time", r.start("Second", chatty) is False)
    clock.run()
    ok("runner: messages, progress, files, y/N in the main thread, result", v.lines == ["hello"]
       and v.steps == [(1, 2, "A")] and v.files == [("review", Path("x.csv"))] and v.asked == ["Go on? [y/N]"]
       and got.get("v") is True and not r.busy, (v.lines, v.steps, v.asked, got))
    ok("runner: busy on / off", v.states == [(True, "Test run"), (False, "Test run")], v.states)

    calls = []

    def flaky(ui):
        calls.append(1)
        if len(calls) == 1:
            raise UserError("Workbook is open in Excel.")
        return "ok"

    v2 = View(retry=True)
    r2 = Runner(clock.after, v2)
    r2.start("Flaky", flaky, lambda val: got.setdefault("flaky", val))
    clock.run()
    ok("UserError → dialog with Retry → runs again", v2.user_errors == ["Workbook is open in Excel."]
       and len(calls) == 2 and got.get("flaky") == "ok", (v2.user_errors, calls))

    def boom(ui):
        raise ValueError("bad thing")

    v3 = View()
    r3 = Runner(clock.after, v3)
    r3.start("Boom", boom)
    clock.run()
    ok("unexpected error → error dialog with the traceback", v3.errors and "ValueError: bad thing" in v3.errors[0][1]
       and not r3.busy, v3.errors)

    def done_fails(val):
        raise KeyError("x")

    v4 = View()
    r4 = Runner(clock.after, v4)
    r4.start("Shown", lambda ui: 1, done_fails)
    clock.run()
    ok("an error while showing the result is caught", v4.errors and "showing the result" in v4.errors[0][0])

    # quiet read: no busy state
    v5 = View()
    r5 = Runner(clock.after, v5)
    r5.start("Read", lambda ui: 5, lambda val: got.setdefault("q", val), quiet=True)
    clock.run()
    ok("quiet read: result, no busy indicator", got.get("q") == 5 and v5.states == [])

    with tempfile.TemporaryDirectory() as td:
        p = make_category(Path(td), reviewed=True)
        cfg = api.config(p["config"])

        # a real command through the runner: specs with Stop after the first PDF
        v6 = View(yes=False)
        r6 = Runner(clock.after, v6)
        holder = {}

        def run_specs(ui):
            orig = ui.progress

            def progress(done, total, label=""):
                orig(done, total, label)
                if label:
                    r6.stop()  # Stop pressed while the first PDF is read
            ui.progress = progress
            return api.run("specs", ui=ui, cfg=cfg)

        r6.start("Import datasheets", run_specs, lambda res: holder.setdefault("res", res))
        clock.run(60)
        res = holder.get("res")
        ok("specs through the runner: Stop after the first PDF", res and res.value["stopped"]
           and res.value["imported"] == ["TEST Alpha 100"] and any("STOPPED" in t for t in v6.lines),
           (res and res.value, v6.lines[-4:]))
        ok("specs through the runner: files reported", any(k == "review" for k, _ in v6.files), v6.files)

        # category_status
        cs = api.category_status(cfg)
        ok("category_status", cs["library_reviewed"] and cs["products"] == 1 and cs["attributes"] == 6
           and cs["label"] == "TEST category" and cs["rows_to_review"] >= 0 and not cs["error"], cs)
        bad = dict(cfg, categories={"test": dict(cfg["categories"]["test"], workbook="nope.xlsx")})
        ok("category_status: missing master is reported, not raised", "not found" in api.category_status(bad)["error"])

        # ---- datasheets (stage 3)
        cat = api.datasheet_files(cfg)
        ok("datasheet_files: Alpha imported, Beta new (Stop left it)", [f["model"] for f in cat["new"]] == ["TEST Beta 200"]
           and len(cat["files"]) == 2 and not cat["error"], cat)
        src = Path(td) / "elsewhere"
        src.mkdir()
        for n in ("TEST Gamma 300.pdf", "TEST Alpha 100.pdf", "notes.txt", "TEST Beta 200.pdf"):
            (src / n).write_bytes(b"%PDF-1.4 test")
        r = api.add_datasheets(cfg, [src / "TEST Gamma 300.pdf", src / "TEST Alpha 100.pdf", src / "notes.txt",
                                     src / "TEST Beta 200.pdf", src / "missing.pdf"])
        why = dict(r["skipped"])
        ok("add_datasheets: copies a new one, keeps the original", [x.name for x in r["added"]] == ["TEST Gamma 300.pdf"]
           and (src / "TEST Gamma 300.pdf").exists() and (r["folder"] / "TEST Gamma 300.pdf").exists(), r)
        ok("add_datasheets: refuses imported product, same name in folder, non-PDF, missing",
           "already a product" in why.get("TEST Alpha 100.pdf", "") and "already in the folder" in why.get("TEST Beta 200.pdf", "")
           and why.get("notes.txt") == "not a PDF" and why.get("missing.pdf") == "file not found", why)
        ok("datasheet_path finds a product's PDF", api.datasheet_path(cfg, "test alpha 100").name == "TEST Alpha 100.pdf")
        (r["folder"] / "TEST Gamma 300.pdf").unlink()
        import csv as _csv
        from common import folder as _folder
        up = _folder(cfg, "logs") / "usage.csv"
        rows_before = up.read_text(encoding="utf-8-sig") if up.exists() else ""
        with open(up, "a", encoding="utf-8-sig", newline="") as fh:
            w = _csv.writer(fh)
            if not rows_before:
                w.writerow(["time", "task", "profile", "model", "file", "input_tokens", "cached_tokens", "output_tokens",
                            "web_calls", "seconds", "cost_usd"])
            w.writerow(["t", "specs", "openai", "x", "a.pdf", 1, 0, 1, 0, 30, 0.004])
            w.writerow(["t", "specs", "openai", "x", "b.pdf", 1, 0, 1, 0, 20, 0.006])
            w.writerow(["t", "client", "openai", "x", "c.pdf", 1, 0, 1, 0, 99, 0.9])
        cfg2 = dict(cfg, profiles=dict(cfg["profiles"], openai={"provider": "openai", "model": "x"}))
        ac = api.average_cost(cfg2, "openai")
        ok("average_cost: specs calls of that profile and model only", ac["calls"] == 2 and abs(ac["cost"] - 0.005) < 1e-9
           and ac["seconds"] == 25, ac)

        # ---- smoke test: the window and every screen build
        try:
            import tkinter  # noqa: F401
            real = True
        except ImportError:
            fake_tkinter()
            real = False
        if real:
            print("note real Tk available – the window smoke test is left to the laptop run (needs a display)")
        else:
            import importlib
            for m in ("gui.widgets", "gui.screens.start", "gui.screens.placeholder", "gui.main"):
                sys.modules.pop(m, None)
            gm = importlib.import_module("gui.main")
            from gui import widgets
            api.run("client", ui=QuietUI(), cfg=cfg)
            gm.STATE_FILE = Path(td) / "state.json"  # never the real outputs folder
            gm.ERROR_LOG = Path(td) / "gui_errors.log"
            app = gm.App(cfg)
            ok("window builds; scaling read from the display", abs(widgets.SCALE - 1.25) < 1e-9 and app.current == "start",
               widgets.SCALE)
            CLOCK.run(30)
            start = app.screens["start"]
            ok("Start screen: project listed after the background read", [r["document"] for r in start.projects]
               == ["TEST Client Spec"], start.projects)
            ok("Start screen: categories read", start.cat_table.rows and start.cat_table.rows[0]["id"] == "test",
               start.cat_table.rows)
            start.search.set("nothing like this")
            ok("Start screen: search filters", start.proj_table.rows == [])
            start.search.set("client spec")
            ok("Start screen: search finds", len(start.proj_table.rows) == 1)
            app.set_project(start.proj_table.rows[0])
            ok("Open sets the current project", app.project and app.project["document"] == "TEST Client Spec")
            for key, _, _ in model.STEPS:
                app.show(key)
            ok("every step builds (placeholder for stage 7; Library = the Review screen; step 1 with a project open "
               "= its requirements)", set(app.screens) == ({k for k, _, _ in model.STEPS} - {"library", "project"})
               | {"requirements"}, set(app.screens))
            ok("profile from the drop-down", app.profile == "mock", app.profile)

            # Products screen (stage 3)
            app.show("products")
            CLOCK.run(30)
            ps = app.screens["products"]
            ok("Products: the product listed, Beta waiting to import", [r["model"] for r in ps.rows] == ["TEST Alpha 100"]
               and "(1)" in ps.import_btn.cget("text"), (ps.rows, ps.import_btn.cget("text")))
            ok("Products: brands and Library attributes offered", list(ps.brand_vars) == ["TEST"]
               and len(ps.attr_by_label) == 6)
            ps.search.set("nothing")
            ok("Products: search filters the table", ps.table.rows == [])
            ps.clear_filters()
            ok("Products: clear filters", len(ps.table.rows) == 1)
            ps.attr.set(next(iter(ps.attr_by_label)))
            ps.wanted.set("10")
            ok("Products: attribute filter adds its value column", ps.table.rows and ps.table.rows[0]["attr_value"] == "10.1",
               ps.table.rows)
            ps.clear_filters()
            ps.tick_shown(False)
            ok("Products: Select none is remembered", app.unticked() == ["TEST Alpha 100"]
               and gm.model.load_state(gm.STATE_FILE)["unticked"] == {"test": ["TEST Alpha 100"]})
            ok("selected_models leaves out the un-ticked", app.selected_models(["TEST Alpha 100", "TEST Beta 200"])
               == ["TEST Beta 200"])
            ps.tick_shown(True)
            ok("Products: Select all", app.unticked() == [])
            PICKED[:] = []
            n_msgs = len(MESSAGES)
            ps.import_new()  # stand-in askyesno answers yes
            CLOCK.run(60)
            ok("Products: Import runs specs for the new datasheet", [r["model"] for r in ps.rows]
               == ["TEST Alpha 100", "TEST Beta 200"] and "(0)" in ps.import_btn.cget("text"),
               ([r["model"] for r in ps.rows], ps.import_btn.cget("text"), MESSAGES[n_msgs:]))
            ok("Products: a clean import shows no warning", not any(n == "showwarning" for n, _ in MESSAGES[n_msgs:]),
               MESSAGES[n_msgs:])
            ps._imported(types.SimpleNamespace(value={"imported": [], "pending": 0, "stopped": False,
                                                      "failed": [("LG 75TR3DK-B", "OpenAI refused the API key")],
                                                      "halted": "OpenAI refused the API key"}))
            ok("Products: a refused key → box naming the file and the reason, offering Set API key…",
               MESSAGES[-1][0] == "askyesno" and "LG 75TR3DK-B" in MESSAGES[-1][1][1]
               and "refused the API key" in MESSAGES[-1][1][1] and "Set a new API key now?" in MESSAGES[-1][1][1],
               MESSAGES[-1:])
            ps._imported(types.SimpleNamespace(value={"imported": [], "pending": 0, "stopped": False,
                                                      "failed": [("TEST X", "bad reply")], "halted": None}))
            ok("Products: another failure → warning box only", MESSAGES[-1][0] == "showwarning"
               and "TEST X" in MESSAGES[-1][1][1], MESSAGES[-1:])
            app.cat_var.set(gm.model.NEW_CATEGORY)
            app._category_chosen()
            ok("New category… in the drop-down: opens the New category screen, keeps the category (stage 7)",
               app.category == "test" and app.shown == "new_category", app.shown)
            long = dict(start.proj_table.rows[0] if start.proj_table.rows else start.projects[0],
                        document="Attachment 1 - Smartboard Technical Specification (revised, final)")
            app.set_project(long)
            ok("long project name shortened, full name in the tooltip", "…" in app.project_label.cget("text")
               and long["document"] in app.project_tip.text)
            got.clear()
            app.run_command("rank", "Rank", lambda res: got.setdefault("rank", res), top=2)
            CLOCK.run(60)
            ok("a command from the window runs and reports back", got.get("rank")
               and got["rank"].value["ranked"][0]["model"] == "TEST Alpha 100", got)
            gm.ERROR_LOG = Path(td) / "gui_errors.log"  # not the real outputs folder
            app._callback_error(ValueError, ValueError("x"), None)
            ok("Tk callback errors → error dialog + log file", any(n == "showerror" for n, _ in MESSAGES)
               and gm.ERROR_LOG.exists())
    return ok.done()


if __name__ == "__main__":
    sys.exit(main())
