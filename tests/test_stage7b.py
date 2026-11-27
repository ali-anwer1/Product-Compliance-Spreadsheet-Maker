"""23 Nov: GUI stage 7b – readability.

  Edit forms (spec rows, CHECK rows, typed requirements): fields, read-only Up to, results; the form widget
  (only changed fields, a filtered field must be a list entry); SaveBar; tick labels and heading tips; panes;
  "No change needed"; Discard changes on a Review tab – in the stand-in Tk.

  python tests\\test_stage7b.py
"""
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from helpers import Checks, make_category  # noqa: E402

import api  # noqa: E402
from gui import model  # noqa: E402


class QuietUI:
    def message(self, text, end="\n"): pass
    def confirm(self, q): return True
    def progress(self, *a): pass
    def file(self, *a): pass


SPEC = {"model": "TEST Alpha 100", "id": "TS-A01", "attribute": "Screen size", "check": "MIN", "unit": "inch",
        "value": 10.1, "reasons": ["quote not found"], "quote": "10.1 inch", "source": "p.1"}
CHOICES = [{"id": "TS-A01", "name": "Screen size", "unit": "inch", "check": "MIN", "look_for": "",
            "label": "Screen size (inch)  [TS-A01]"},
           {"id": "TS-P01", "name": "Input voltage", "unit": "V", "check": "COVERS", "look_for": "",
            "label": "Input voltage (V)  [TS-P01]"}]
CROW = {"row": 9, "id": "TS-A01", "attribute": "Screen size", "check": "MIN", "unit": "inch", "value": 75.0,
        "value2": None, "priority": "Mandatory", "wording": "at least 75 inch", "confidence": "Medium",
        "flags": ["confidence Medium"], "note": ""}


def part_model(ok):
    title, note, fields = model.spec_form(SPEC, None)
    ok("spec form: decision drop-down with plain labels, new value with the rule", [f["key"] for f in fields]
       == ["decision", "new_value"] and model.DECISION_LABELS["Fix"] in fields[0]["choices"]
       and "at least" in fields[1]["hint"] and "quote not found" in note, (title, fields))
    dec = {}
    model.spec_form_result(SPEC, {"new_value": "10"}, dec)
    ok("spec form: a typed value = Fix", dec[model.spec_key(SPEC)] == {"decision": "Fix", "value": "10"}, dec)
    model.spec_form_result(SPEC, {"decision": model.DECISION_LABELS["OK"], "new_value": ""}, dec)
    ok("spec form: OK with the value cleared", dec[model.spec_key(SPEC)] == {"decision": "OK"}, dec)
    model.spec_form_result(SPEC, {"decision": model.DECISION_LABELS[""]}, dec)
    ok("spec form: not decided removes it", model.spec_key(SPEC) not in dec)

    _, note, fields = model.check_form(CROW, None, CHOICES, {})
    f = {x["key"]: x for x in fields}
    ok("check form: Requirement, Up to (read-only for at least), Priority, Map to another attribute",
       list(f) == ["value", "value2", "priority", "new_id"] and f["value2"]["readonly"] and f["new_id"]["filter"]
       and f["new_id"]["value"] == model.KEEP_ATTRIBUTE and "Not used for “at least”" in f["value2"]["hint"], fields)
    _, _, fields = model.check_form({**CROW, "value2": 80}, None, CHOICES, {})
    ok("check form: a stray Up to stays editable so it can be cleared",
       not fields[1]["readonly"] and "clear it" in fields[1]["hint"])
    _, _, fields = model.check_form(CROW, {"new_id": "TS-P01"}, CHOICES, {})
    ok("table row says where a re-mapped row goes", model.check_table_row(CROW, {"new_id": "TS-P01"}, CHOICES)["attr"]
       == "TS-A01 → TS-P01  Input voltage")
    ok("check form: re-mapped to a range → Up to editable, unit V", not fields[1]["readonly"]
       and fields[0]["label"] == "Requirement (V)" and fields[3]["value"] == CHOICES[1]["label"], fields)
    ed = {}
    model.check_form_result(CROW, {"value": "80", "new_id": CHOICES[1]["label"]}, ed, CHOICES)
    ok("check form result: value + re-map, ticked Done", ed["TS-A01"] == {"value": "80", "new_id": "TS-P01", "done": True}, ed)
    ed = {}
    model.check_form_result(CROW, {}, ed, CHOICES)
    ok("check form result: OK without changes = Done as it is", ed == {"TS-A01": {"done": True}}, ed)
    model.check_form_result(CROW, {"new_id": model.KEEP_ATTRIBUTE}, ed, CHOICES)
    ok("check form result: keep this attribute = no re-map", "new_id" not in ed["TS-A01"])
    ok("plain name for Keep as is", model.NO_CHANGE == "No change needed" and model.NO_CHANGE in model.LIB_TIPS["kept"])


def part_widgets(ok):
    import importlib
    import test_gui_logic as tg
    tg.fake_tkinter()
    for m in [k for k in sys.modules if k.startswith("gui.") and k != "gui.model"]:
        sys.modules.pop(m, None)
    w = importlib.import_module("gui.widgets")
    bar = w.SaveBar(None, "Save", lambda: None, lambda: None)
    bar.set(0)
    ok("save bar: nothing changed → Save and Discard off", bar.save_btn.cget("state") == "disabled"
       and bar.discard_btn.cget("state") == "disabled" and bar.label.cget("text") == "No changes")
    bar.set(3)
    ok("save bar: 3 changes → yellow, both on", bar.save_btn.cget("state") == "normal"
       and bar.discard_btn.cget("state") == "normal" and bar.label.cget("bg") == w.CHANGED_BG
       and "3 change(s) not saved" in bar.label.cget("text"))
    bar.set(0, "2 of 5 ticked", can_save=True)
    ok("save bar: can_save overrides (ticks without changes)", bar.save_btn.cget("state") == "normal")
    got = []
    d = w.EditRowDialog(None, "T", "note", [
        {"key": "a", "label": "A", "value": "1"},
        {"key": "b", "label": "B", "value": "", "choices": ["x one", "y two"], "filter": True},
        {"key": "c", "label": "C", "value": "ro", "readonly": True}], got.append)
    d.vars["b"].set("nothing like it")
    d._ok()
    ok("form: a filtered field must be a list entry – stays open, says so", got == [] and "pick one entry"
       in d.msg.cget("text"), d.msg.cget("text"))
    d.vars["b"].set("two")
    d._ok()
    ok("form: only the changed fields, the filtered one resolved, read-only skipped", got == [{"b": "y two"}], got)
    t = w.Table(None, [("x", "X", 50, "w")], on_toggle=lambda r: None, tick_label="Done",
                header_tips={"x": "about x"})
    ok("table: the tick column says what it does + heading tips", t.columns[0][1] == "Done"
       and t.header_tips["x"] == "about x" and "Tick = Done" in t.header_tips[w.TICK])
    return tg


def part_screen(ok, tg):
    import importlib
    with tempfile.TemporaryDirectory() as td:
        p = make_category(Path(td), reviewed=True)
        cfg = api.config(p["config"])
        api.run("specs", ui=QuietUI(), cfg=cfg)
        for m in [k for k in sys.modules if k.startswith("gui.") and k != "gui.model"]:
            sys.modules.pop(m, None)
        gm = importlib.import_module("gui.main")
        gm.STATE_FILE, gm.ERROR_LOG = Path(td) / "state.json", Path(td) / "gui_errors.log"
        app = gm.App(cfg)
        tg.CLOCK.run(30)
        app.show("review")
        tg.CLOCK.run(60)
        rv = app.screens["review"]
        ok("Review: tick columns named Done / Apply, 'No change needed' column",
           rv.check_table.columns[0][1] == "Done" and rv.lib_table.columns[0][1] == "Apply"
           and rv.lib_table.columns[-1][1] == model.NO_CHANGE)
        ok("Review: fewer columns (no quote, no client's wording / Other ID)",
           "quote" not in [c[0] for c in rv.spec_table.columns]
           and not {"wording", "new_id"} & {c[0] for c in rv.check_table.columns})
        rows = rv.spec_table.rows
        ok("Review: pending spec rows shown", len(rows) > 0, len(rows))
        if rows:
            forms = []
            gm_widgets = sys.modules["gui.screens.review"]
            gm_widgets.EditRowDialog = lambda parent, title, note, fields, on_ok: forms.append((title, fields, on_ok))
            rv.edit_spec(rows[0])
            ok("Review: Edit… opens the spec form", forms and forms[-1][1][0]["key"] == "decision")
            forms[-1][2]({"decision": model.DECISION_LABELS["Not stated"]})
            ok("Review: the form's decision shows in the row and the save bar", rows[0]["decision"] == "Not stated"
               and rv.spec_bar.save_btn.cget("state") == "normal" and "not saved" in rv.spec_bar.label.cget("text"),
               (rows[0].get("decision"), rv.spec_bar.label.cget("text")))
            rv_mod = sys.modules["gui.screens.review"]
            rv_mod.messagebox.askyesno = lambda *a, **k: True
            rv._discard_tab("specs")
            ok("Review: Discard changes clears the tab", rv.spec_dec == {}
               and rv.spec_bar.save_btn.cget("state") == "disabled")
        prod = app.screens.get("products") or (app.show("products") or app.screens["products"])
        ok("Products: tick column = Compare", prod.table.columns[0][1] == "Compare")
        ok("no unexpected window errors", not gm.ERROR_LOG.exists(), gm.ERROR_LOG.read_text(encoding="utf-8")
           if gm.ERROR_LOG.exists() else "")


def main() -> int:
    ok = Checks()
    part_model(ok)
    try:
        import tkinter  # noqa: F401
        print("note real Tk available – widgets and screens are checked on the laptop")
    except ImportError:
        tg = part_widgets(ok)
        part_screen(ok, tg)
    return ok.done()


if __name__ == "__main__":
    sys.exit(main())
