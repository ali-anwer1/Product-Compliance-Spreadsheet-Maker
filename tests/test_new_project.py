"""GUI stage 5 (19 Nov): new projects, and the Review screen's changes the same day.

  - fix text: ':' '=' '->' '→' all read (library_cmd.parse_fix); the fix form's logic (gui.model)
  - project.py: stage_client_pdf, typed_copy, finish_project / project.json, library_choices
  - gui.model: typed table rows, hints, PDF status, the "changed" (yellow) tests
  - the New project screen in the stand-in Tk (cloud workspace only): typed requirements → copy → current
    project → Products; an already-redacted PDF → client (mock) → copy; Review: Tick all / Untick all, the
    yellow tag
"""
import json
import shutil
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from helpers import Checks, make_category  # noqa: E402

import api  # noqa: E402
from gui import model  # noqa: E402
from library_cmd import parse_fix, split_fix_line  # noqa: E402
from ui import UserError  # noqa: E402
from workbook import load_workbook, save_copy  # noqa: E402


class QuietUI:
    def message(self, text, end="\n"): pass
    def confirm(self, q): return True
    def progress(self, *a): pass
    def file(self, *a): pass


def mark_redacted(src: Path, dst: Path):
    """A copy of a PDF carrying `run.py redact`'s marker (so the window skips redaction)."""
    from pypdf import PdfReader, PdfWriter
    from redact import MARK
    w = PdfWriter()
    for page in PdfReader(src).pages:
        w.add_page(page)
    w.add_metadata({"/Keywords": MARK})
    with open(dst, "wb") as f:
        w.write(f)


def raises(fn, *a, **k) -> str:
    try:
        fn(*a, **k)
    except UserError as e:
        return str(e)
    return ""


def main() -> int:
    ok = Checks()

    # ---------------------------------------------------------------- fix text
    for line, want in (("Keywords: touch driver; free", ("Keywords", "touch driver; free")),
                       ("Keywords = a", ("Keywords", "a")), ("Keywords -> a; b", ("Keywords", "a; b")),
                       ("Keywords → a", ("Keywords", "a")), ("Unit=>cm", ("Unit", "cm")),
                       ("Keywords: 16:9", ("Keywords", "16:9")), ("no separator", None)):
        ok(f"split_fix_line {line!r}", split_fix_line(line) == want, split_fix_line(line))
    edits, problems = parse_fix("Keywords: a; b\nCheck = max\nPriority -> optional\nnonsense")
    ok("parse_fix reads : = ->, reports a line without one", edits == [("keywords", "a; b"), ("check", "MAX"),
       ("priority", "Optional")] and len(problems) == 1 and "Field: new value" in problems[0], (edits, problems))

    row = {"id": "SM-B10", "attribute": "Free touch driver", "unit": "", "check": "YESNO", "priority": "Optional",
           "look_for": "Driver-free touch", "keywords": "driver; free driver", "exclude": "", "mapping": "",
           "flags": ["no datasheet contains any keyword"], "fix": "", "apply": False}
    values, changed, probs = model.fix_fields(row, "Keywords → touch driver\nUnit: cm")
    ok("form starts from the row with the suggestion applied", values["keywords"] == "touch driver"
       and values["unit"] == "cm" and changed == {"keywords", "unit"} and not probs, (values, changed))
    values["unit"] = ""
    values["exclude"] = "box"
    ok("form → fix text: only what differs, ':' lines", model.fix_text(row, values)
       == "Keywords: touch driver\nExclude: box", model.fix_text(row, values))
    values["keywords"] = ""
    ok("an emptied field → (none)", "Keywords: (none)" in model.fix_text(row, values))
    ok("no change → empty fix", model.fix_text(row, model.fix_current(row)) == "")
    ok("the fix text is readable by library --apply", not parse_fix(model.fix_text(row, values))[1])

    # ---------------------------------------------------------------- gui.model bits
    choices = [{"id": "TS-A01", "name": "Screen size", "unit": "inch", "check": "MIN", "label": "Screen size (inch)  [TS-A01]"}]
    rows = [{"attr": "Screen size (inch)  [TS-A01]", "value": "75", "value2": "", "priority": ""},
            {"attr": "", "value": "", "value2": "", "priority": ""}]
    ok("typed rows: label → ID, empty rows dropped", model.typed_rows_for_api(rows, choices)
       == [{"id": "TS-A01", "value": "75", "value2": "", "priority": ""}])
    ok("hint says what to type", "smallest value" in model.attribute_hint(choices[0])
       and "inch" in model.attribute_hint(choices[0]))
    ok("PDF status", "redacted on this laptop" in model.pdf_status({"name": "X", "redacted": False}, "openai")
       and "straight to mapping" in model.pdf_status({"name": "X", "redacted": True}))
    ok("changed: decided spec row", model.spec_changed({"decision": "OK"}) and not model.spec_changed({"decision": ""}))
    ok("changed: CHECK row ticked or edited", model.check_changed({}, {"done": True})
       and model.check_changed({}, {"value": "3"}) and not model.check_changed({}, {}))
    lrow = dict(row, apply=False, fix="Unit: cm")
    ok("changed: Library tick or fix", model.library_changed(lrow, {"apply": True})
       and model.library_changed(lrow, {"fix": "Unit: mm"}) and not model.library_changed(lrow, {"apply": False}))

    # ---------------------------------------------------------------- project.py
    with tempfile.TemporaryDirectory() as td:
        p = make_category(Path(td), reviewed=True)
        cfg = api.config(p["config"])
        api.run("specs", ui=QuietUI(), cfg=cfg)  # products in the master before any copy is made
        cd = Path(td) / "inputs" / "client_docs" / "test"
        spec = cd / "TEST Client Spec.pdf"
        elsewhere = Path(td) / "Downloads"
        elsewhere.mkdir()
        orig = elsewhere / "Tender 42.pdf"
        shutil.copy2(spec, orig)
        s = api.stage_client_pdf(cfg, orig)
        ok("unredacted PDF → incoming\\, original kept", s["path"] == cd / "incoming" / "Tender 42.pdf"
           and s["path"].exists() and orig.exists() and not s["redacted"] and s["copied"], s)
        ok("the same PDF again → reused", api.stage_client_pdf(cfg, orig)["copied"] is False)
        other = elsewhere / "x" / "Tender 42.pdf"
        other.parent.mkdir()
        other.write_bytes(orig.read_bytes() + b"\n% different")
        ok("a different PDF with the same name → refused", "already in" in raises(api.stage_client_pdf, cfg, other))
        marked = elsewhere / "Tender 43.pdf"
        mark_redacted(spec, marked)
        s = api.stage_client_pdf(cfg, marked)
        ok("redacted PDF → client_docs\\ (ready for client)", s["redacted"] and s["path"] == cd / "Tender 43.pdf", s)
        ok("not a PDF → refused", "isn't a PDF" in raises(api.stage_client_pdf, cfg, p["config"]))

        ch = api.library_choices(cfg)
        ok("library choices in Library order", [c["id"] for c in ch][:2] == ["TS-A01", "TS-A02"]
           and ch[0]["label"] == "Screen size (inch)  [TS-A01]", ch[:1])
        err = raises(api.typed_copy, cfg, "T1", [{"id": "TS-A01", "value": "big"}, {"id": "TS-A02", "value": "1"},
                                                 {"id": "TS-A02", "value": "2"}, {"id": "", "value": "3"}])
        ok("typed: every problem listed, nothing saved", "isn't a number" in err and "typed twice" in err
           and "choose an attribute" in err and not (Path(td) / "outputs" / "clients" / "test" / "T1").exists(), err)
        ok("typed: no rows → refused", "at least one" in raises(api.typed_copy, cfg, "T1", []))
        ok("typed: no name → refused", "name" in raises(api.typed_copy, cfg, " ", [{"id": "TS-A01", "value": "1"}]))
        copy = api.typed_copy(cfg, "Tender 7", [{"id": "TS-A01", "value": "≥ 75\"", "priority": "mandatory"},
                                                {"id": "TS-B01", "value": "yes"}, {"id": "TS-A02", "value": "40 kg"}])
        ci = load_workbook(copy)["Client Input"]
        got = [[ci.cell(r, c).value for c in (1, 2, 4, 5, 7)] for r in (9, 10, 11)]
        ok("typed copy: values converted, wording, priority (Library default when empty), note",
           got[0][:3] == ["TS-A01", 75, "Mandatory"] and got[0][3] == "Screen size: at least 75 inch"
           and got[1][1:4] == ["Yes", "Important", "Wi-Fi: required"] and got[2][3] == "Weight: at most 40 kg"
           and str(got[0][4]).startswith("Typed by hand") and ci.cell(12, 1).value is None, got)
        ok("typed copy: the project's own folder", copy.parent.name == "Tender 7" and copy.name.startswith("Tender 7_"))
        ok("typed: same name again → refused", "already exists" in raises(api.typed_copy, cfg, "Tender 7",
                                                                           [{"id": "TS-A01", "value": "1"}]))
        d = api.finish_project(copy, "Tender 7", "A. Tester", "test", "Tender 7", "typed")
        ci = load_workbook(copy)["Client Input"]
        pj = json.loads((copy.parent / "project.json").read_text(encoding="utf-8"))
        ok("finish: B3 / B6 written, project.json beside the copy", ci["B3"].value == "Tender 7" and ci["B6"].value == "A. Tester"
           and pj["source"] == "typed" and pj["prepared_by"] == "A. Tester" and pj["created"] == d["created"], pj)
        proj = next(x for x in api.list_projects(cfg) if x["document"] == "Tender 7")
        ok("Projects list shows it, ready to rank", proj["stage"] == "Ready to rank" and proj["requirements"] == 3
           and proj["project"] == "Tender 7", proj["stage"])
        res = api.run("rank", ui=QuietUI(), cfg=cfg, names="Tender 7")
        ok("a typed project ranks like a mapped one", res.value["ranked"], res.value)

    # ---------------------------------------------------------------- the screens (stand-in Tk)
    try:
        import tkinter  # noqa: F401
        print("note real Tk available – the New project screen is checked on the laptop (needs a display)")
        return ok.done()
    except ImportError:
        pass
    import importlib
    import test_gui_logic as tg
    tg.fake_tkinter()
    for m in [k for k in sys.modules if k == "gui.widgets" or k.startswith("gui.screens") or k in ("gui.main", "gui.dialogs")]:
        sys.modules.pop(m, None)
    gm = importlib.import_module("gui.main")
    with tempfile.TemporaryDirectory() as td:
        p = make_category(Path(td), reviewed=True)
        cfg = api.config(p["config"])
        api.run("specs", ui=QuietUI(), cfg=cfg)
        gm.STATE_FILE, gm.ERROR_LOG = Path(td) / "state.json", Path(td) / "gui_errors.log"
        app = gm.App(cfg)
        tg.CLOCK.run(30)
        app.show("project")
        tg.CLOCK.run(30)
        np = app.screens["project"]
        ok("New project: Library attributes loaded for the table", len(np.choices) == 6
           and np.table.editors["attr"][0] == "Screen size (inch)  [TS-A01]", np.choices[:1])
        np.source.set("typed")
        np.add_row()
        row = np.table.rows[-1]
        np._edited(row, "attr", "Screen size (inch)  [TS-A01]")
        np._edited(row, "value", "65")
        np.add_row()
        np._edited(np.table.rows[-1], "attr", "Wi-Fi  [TS-B01]")
        np._edited(np.table.rows[-1], "value", "yes")
        ok("typed table: hint follows the attribute", "Wi-Fi" in np.hint.cget("text"))
        np.name.set("Typed tender")
        np.prepared.set("A. Tester")
        np.create()
        tg.CLOCK.run(60)
        ok("Map and continue (typed): current project + Products screen", app.project
           and app.project["document"] == "Typed tender" and app.current == "products", (app.project, app.current))
        ok("Prepared by remembered", json.loads(gm.STATE_FILE.read_text(encoding="utf-8")).get("prepared_by") == "A. Tester")
        ok("the form is cleared for the next project", np.typed == [] and np.name.get() == "")

        # an already-redacted PDF: no redaction, mapped by `client` (mock reply named after the PDF)
        cd = Path(td) / "inputs" / "client_docs" / "test"
        src = Path(td) / "TEST Client Spec.pdf"
        mark_redacted(cd / "TEST Client Spec.pdf", src)
        (cd / "TEST Client Spec.pdf").unlink()
        app.show("project")
        tg.CLOCK.run(30)
        np.source.set("pdf")
        tg.PICKED[:] = [str(src)] if hasattr(tg, "PICKED") else []
        np.app.run_task("stage", lambda ui: __import__("project").stage_client_pdf(cfg, src), np._staged)
        tg.CLOCK.run(30)
        ok("PDF chosen: name filled from the file, goes straight to mapping", np.name.get() == "TEST Client Spec"
           and np.staged and np.staged["redacted"], np.staged)
        np.create()
        tg.CLOCK.run(90)
        copy = Path(app.project["copy"]) if app.project else None
        ok("Map and continue (PDF): client copy made and opened", copy and copy.parent.name == "TEST Client Spec"
           and app.current == "products", (app.project or {}).get("document"))
        if copy:
            ci = load_workbook(copy)["Client Input"]
            pj = json.loads((copy.parent / "project.json").read_text(encoding="utf-8"))
            ok("PDF project: B3 / B6, project.json source pdf", ci["B3"].value == "TEST Client Spec"
               and ci["B6"].value == "A. Tester" and pj["source"] == "pdf", (ci["B3"].value, pj))

        # Review: Tick all / Untick all and the yellow tag
        wb = load_workbook(copy)
        wb["Client Input"].cell(9, 7).value = "CHECK: test flag"
        save_copy(wb, copy)
        wb = load_workbook(p["master"])
        wb["Library"].cell(4, 11).value = "CHECK: keyword too broad"
        wb["Library"].cell(4, 13).value = "Keywords: screen size"
        wb["Library"].cell(5, 11).value = "CHECK: no keyword in any datasheet"
        save_copy(wb, p["master"])
        app.show("review")
        tg.CLOCK.run(30)
        rv = app.screens["review"]
        rv.tick_checks(True)
        ok("Client tab: Tick all ticks every row, yellow", rv.check_table.rows and all(r["_tick"] for r in rv.check_table.rows)
           and rv.check_table.row_tag(rv.check_table.rows[0]) == model.CHANGED)
        rv.tick_checks(False)
        ok("Client tab: Untick all", not any(r["_tick"] for r in rv.check_table.rows)
           and rv.unsaved()["Client requirements"] == 0)
        rv.tick_library(True)
        ticked = {r["id"]: r["_tick"] for r in rv.lib_table.rows}
        ok("Library tab: Tick all ticks only rows with a fix", ticked == {"TS-A01": True, "TS-A02": False}, ticked)
        ok("Library tab: ticked row yellow, the other not",
           rv.lib_table.row_tag(rv.lib_table.rows[0]) == model.CHANGED and rv.lib_table.row_tag(rv.lib_table.rows[1]) is None)
        rv.tick_library(False)
        ok("Library tab: Untick all → nothing changed", rv.unsaved()["Library"] == 0)
        rv.mark_specs("OK", selected=False)
        ok("Specs tab: decided rows yellow", rv.spec_table.rows and all(
            rv.spec_table.row_tag(r) == model.CHANGED for r in rv.spec_table.rows))
        rv.mark_specs("", selected=False)
        ok("Specs tab: Clear all shown", rv.unsaved()["Product specs"] == 0)
    return ok.done()


if __name__ == "__main__":
    sys.exit(main())
