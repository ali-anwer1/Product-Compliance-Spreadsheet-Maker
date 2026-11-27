"""19 Nov: the fixes from the user's test of stage 5, and GUI stage 6 (Rank).

  - project.py: update_typed_copy, export_requirements, refresh_copy / master_changed, set_rank_order, ticks per project
  - readers.py: requirements, copy_models, rank_results (CSV and the Ranking sheet)
  - library Keep: apply_library_marks keep, `library` keeps N = Keep while the flag is the same, the Yes / Keep
    dropdown, still-flagged rows after --apply
  - gui.model: drop-down filter, Rule, hint examples, Library keep, Rank screen texts
  - the screens in the stand-in Tk (cloud workspace only): step 1 requirements view + edit + export, the Library
    tab's Keep, the Rank screen (rank, Why, order, refresh), ticks per project
"""
import datetime as dt
import json
import os
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from helpers import Checks, make_category  # noqa: E402

import api  # noqa: E402
from gui import model  # noqa: E402
from ui import UserError  # noqa: E402
from workbook import load_workbook, save_copy  # noqa: E402


class QuietUI:
    def message(self, text, end="\n"): pass
    def confirm(self, q): return True
    def progress(self, *a): pass
    def file(self, *a): pass


def raises(fn, *a, **k) -> str:
    try:
        fn(*a, **k)
    except UserError as e:
        return str(e)
    return ""


def age(path: Path, seconds: int):
    """Make a file look older (mtime) – instead of waiting."""
    t = time.time() - seconds
    os.utime(path, (t, t))


def main() -> int:
    ok = Checks()

    # ---------------------------------------------------------------- gui.model (no workbook)
    labels = ["Screen size (inch)  [SM-A01]", "Screen brightness (cd/m²)  [SM-A02]", "Wi-Fi  [SM-B01]"]
    ok("filter: every typed word, any case", model.filter_choices(labels, "SCREEN size") == labels[:1]
       and model.filter_choices(labels, "") == labels and model.filter_choices(labels, "a0") == labels[:2])
    ok("pick: exact label, or the only one left", model.pick_choice(labels, "wi-fi  [sm-b01]") == labels[2]
       and model.pick_choice(labels, "bright") == labels[1])
    ok("pick: several left / none / empty → None", model.pick_choice(labels, "screen") is None
       and model.pick_choice(labels, "zzz") is None and model.pick_choice(labels, "") is None)
    ok("rule words", [model.rule_for(c) for c in ("MIN", "MAX", "RANGE", "COVERS", "YESNO", "CONTAINS", "MANUAL")]
       == ["at least", "at most", "between", "must cover", "Yes / No", "contains", "free text"])
    data = {"attributes": [{"id": "A", "unit": "inch", "check": "MIN"}, {"id": "V", "unit": "V", "check": "COVERS"},
                           {"id": "W", "unit": "", "check": "YESNO"}, {"id": "E", "unit": "", "check": "MIN"}],
            "products": [{"values": {"A": 65, "V": "100 to 240", "W": "Yes", "E": "Not stated"}},
                         {"values": {"A": 86.0, "V": 110, "W": "No"}}, {"values": {"A": "Not stated", "W": "Yes"}}]}
    ex = model.value_examples(data)
    ok("examples: numbers lowest–highest, ranges, text distinct, not-stated left out",
       ex.get("A") == ("65–86 inch", 2) and ex.get("V") == ("100–240 V", 2) and ex.get("W") == ("Yes, No", 3)
       and "E" not in ex, ex)
    choice = {"id": "A", "name": "Screen size", "unit": "inch", "check": "MIN", "look_for": "Diagonal."}
    h = model.attribute_hint(choice, ex)
    ok("hint (a): rule, unit, products' values", "rule: at least" in h and "unit: inch" in h
       and "your 2 products: 65–86 inch" in h, h)
    h = model.attribute_hint(choice, {})
    ok("hint (b): the Library's What to look for", "What to look for" in h and "Diagonal." in h, h)
    h = model.attribute_hint(dict(choice, look_for=""), {})
    ok("hint (c): a generic example for the rule", "at least 75 inch" in h, h)
    ok("hint with nothing chosen mentions typing to narrow", "type a few letters" in model.attribute_hint(None))
    ok("hint: capital letter after the unit (screen check 19 Nov)", "unit: inch. Type the smallest" in
       model.attribute_hint(choice, ex), model.attribute_hint(choice, ex))
    from workbook import safe_name
    from client_cmd import _safe
    ok("names: Windows drops a trailing dot / space from folders – so do we", safe_name("Smartboard for XYZ Corp.") ==
       "Smartboard for XYZ Corp" == _safe("Smartboard for XYZ Corp. ") and safe_name("...") == "client")

    lrow = {"id": "X-01", "attribute": "A", "fix": "", "apply": False, "keep": False, "flags": ["no datasheet …"]}
    kept = dict(lrow, id="X-02", keep=True)
    ok("Library: kept rows hidden unless shown", [r["id"] for r in model.library_shown([lrow, kept], {}, False)]
       == ["X-01"] and len(model.library_shown([lrow, kept], {}, True)) == 2)
    edits = {}
    model.set_library_keep(edits, lrow, True)
    ok("Keep → a mark with keep, not apply", model.library_marks([lrow], edits) == [{"id": "X-01", "apply": False,
                                                                                    "keep": True}], edits)
    ok("marked Keep (not saved) is hidden too", model.library_shown([lrow], edits, False) == [])
    model.set_library_keep(edits, lrow, False)
    ok("undo Keep → nothing to save", edits == {} and model.library_marks([lrow], edits) == [])
    edits = {}
    model.set_library_keep(edits, kept, False)
    ok("undo a saved Keep → a mark keep False", model.library_marks([kept], edits) == [{"id": "X-02", "apply": False,
                                                                                       "keep": False}])
    t = model.still_flagged_text({"still_flagged": [{"id": "SM-B10", "attribute": "Touch", "flags": ["no keyword"]}]})
    ok("still flagged after apply: names the row and Keep as is", "SM-B10 Touch: still no keyword" in t
       and "No change needed" in t, t)
    ok("nothing still flagged → no message", model.still_flagged_text({"still_flagged": []}) == "")

    ok("status kinds", [model.status_kind(s) for s in ("FULLY COMPLIANT", "COMPLIANT – 2 TO CONFIRM",
                                                       "BEST AVAILABLE – MISSES 1 MANDATORY", "PARTIAL – MISSES 3 MANDATORY",
                                                       "UNREVIEWED SPECS (2)", "LIBRARY NOT REVIEWED")]
       == ["good", "good", "warn", "fail", "warn", "fail"])
    ok("score text / bar", model.score_text(0.8754) == "87.5 %" and model.score_bar(0.8754) == "█" * 9 + "░"
       and model.score_bar(None) == "")
    d = {"rank": 2, "model": "M1", "brand": "B", "score": 0.5, "status": "PARTIAL – MISSES 1 MANDATORY", "slot": "P2",
         "mand_fail_items": ["SM-A01 Screen size"], "fail_items": ["SM-A01 Screen size (M)", "SM-B02 USB ports"],
         "ns_items": ["SM-C01 Weight (M)", "SM-C02 Depth"], "mand_fails": 1, "not_stated": 2, "review": 1}
    w = model.why_text(d)
    ok("Why: Mandatory missed, other fails, not stated, review", "Mandatory requirements missed (1)" in w
       and "• Screen size" in w and "Other requirements failed (1)" in w and "• USB ports" in w
       and "• Weight (Mandatory)" in w and "Override" in w, w)
    ok("not-stated list for the vendor", model.not_stated_list(d, "Tender 7") ==
       "M1 – values not stated in the datasheet (for Tender 7):\n- Weight (Mandatory)\n- Depth")
    ok("rank row: ★ and sort fields", model.rank_row(d)["star"] == "★" and model.rank_row(d)["score_n"] == 0.5
       and model.rank_row(dict(d, slot="", score=None))["score_n"] == -1)
    notes = model.rank_notes({"ranked": [], "complete": False}, True, True, 3, 5, ["X"])
    ok("rank notes: master changed, missing, stale, ticked, not ranked", len(notes) == 5 and "3 of 5" in notes[3], notes)
    ok("requirements stale only when changed after ranking", model.requirements_stale(
        {"requirements_changed": "2026-11-19T10:00:00"}, dt.datetime(2026, 11, 19, 9)) and not model.requirements_stale(
        {"requirements_changed": "2026-11-19T10:00:00"}, dt.datetime(2026, 11, 19, 11)) and not model.requirements_stale({}, None))

    with tempfile.TemporaryDirectory() as td:
        p = make_category(Path(td), reviewed=True)
        cfg = api.config(p["config"])
        api.run("specs", ui=QuietUI(), cfg=cfg)

        # ------------------------------------------------------------ typed project: view, edit, export
        copy = api.typed_copy(cfg, "Tender 7", [{"id": "TS-A01", "value": "75", "priority": "Mandatory"},
                                                {"id": "TS-B01", "value": "yes"}, {"id": "TS-A02", "value": "40"}])
        api.finish_project(copy, "Tender 7", "A. Tester", "test", "Tender 7", "typed")
        req = api.requirements(copy)
        r0 = req["rows"][0]
        ok("requirements: rows with rule, values, source typed", req["source"] == "typed" and len(req["rows"]) == 3
           and r0["rule"] == "at least" and r0["value"] == 75 and r0["typed_value"] == "75" and r0["unit"] == "inch"
           and req["project"] == "Tender 7" and req["prepared_by"] == "A. Tester", (req["source"], r0))
        ch = api.library_choices(cfg)
        rows = model.typed_rows_from_requirements(req["rows"], ch)
        ok("requirements → typed table rows (label, rule, value as typed)", rows[0]["attr"] == "Screen size (inch)  [TS-A01]"
           and rows[0]["rule"] == "at least" and rows[0]["value"] == "75" and rows[1]["value"] == "Yes", rows[:2])
        api.run("rank", ui=QuietUI(), cfg=cfg, names="Tender 7")
        ci = load_workbook(copy)["Client Input"]
        note_wifi = ci.cell(10, 7).value
        api_rows = model.typed_rows_for_api(rows, ch)
        api_rows[0]["value"] = "65"                      # changed
        api_rows = [r for r in api_rows if r["id"] != "TS-A02"]  # removed
        api_rows.append({"id": "TS-E01", "value": "5000", "value2": "", "priority": ""})  # added
        err = raises(api.update_typed_copy, cfg, copy, api_rows + [{"id": "TS-A02", "value": "heavy"}])
        ok("edit: a bad row → nothing saved", "isn't a number" in err and load_workbook(copy)["Client Input"].cell(9, 2).value
           == 75, err)
        lock = copy.parent / ("~$" + copy.name)
        lock.write_text("x")
        ok("edit: refused while open in Excel", "open in Excel" in raises(api.update_typed_copy, cfg, copy, api_rows))
        lock.unlink()
        res = api.update_typed_copy(cfg, copy, api_rows)
        ci = load_workbook(copy)["Client Input"]
        got = [(ci.cell(r, 1).value, ci.cell(r, 2).value) for r in range(9, 13)]
        pj = json.loads((copy.parent / "project.json").read_text(encoding="utf-8"))
        ok("edit: saved in the same copy (changed, removed, added)", res["saved"] and res["changed"] == ["TS-A01"]
           and res["removed"] == ["TS-A02"] and res["added"] == ["TS-E01"]
           and got == [("TS-A01", 65), ("TS-B01", "Yes"), ("TS-E01", 5000), (None, None)], (res, got))
        ok("edit: unchanged row keeps its note; changed row new wording", ci.cell(10, 7).value == note_wifi
           and ci.cell(9, 5).value == "Screen size: at least 65 inch", ci.cell(9, 5).value)
        ok("edit: B3 / B6 kept, project.json requirements_changed", ci["B3"].value == "Tender 7" and ci["B6"].value == "A. Tester"
           and pj.get("requirements_changed") and pj["source"] == "typed", pj)
        ok("edit: nothing changed → not saved", api.update_typed_copy(cfg, copy, api_rows)["saved"] is False)
        rr = api.rank_results(cfg, copy)
        ok("after the edit the old ranking is stale", model.requirements_stale(pj, rr["ranked_at"]), (pj, rr["ranked_at"]))

        out = api.export_requirements(copy, Path(td) / "export" / "Tender 7 requirements")
        ws = load_workbook(out)["Requirements"]
        cells = {ws.cell(r, 1).value: ws.cell(r, 3).value for r in range(3, 8)}
        heads = [ws.cell(9, c).value for c in range(1, 10)]
        first = [ws.cell(10, c).value for c in range(1, 10)]
        ok("export: .xlsx with project, prepared by, category", out.suffix == ".xlsx" and cells["Project"] == "Tender 7"
           and cells["Prepared by"] == "A. Tester" and cells["Category"] == "TEST category"
           and cells["Requirements from"] == "typed by hand" and "A5:B5" in [str(m) for m in ws.merged_cells.ranges],
           cells)
        ok("export: one row per requirement, values only", heads[:6] == ["No.", "ID", "Attribute", "Rule", "Requirement",
                                                                         "Up to"] and first[:6] == [1, "TS-A01", "Screen size", "at least", 65, None]
           and ws.cell(12, 2).value == "TS-E01" and ws.cell(13, 2).value is None, first)
        ok("export: no formulas", not any(isinstance(c.value, str) and c.value.startswith("=") for row in ws.iter_rows()
                                          for c in row))

        # a PDF project: read-only here
        res = api.run("client", ui=QuietUI(), cfg=cfg)
        pdf_copy = res.value["copies"][-1]
        api.finish_project(pdf_copy, "From PDF", "A. Tester", "test", "TEST Client Spec", "pdf")
        ok("edit: a PDF project is refused", "Review → Client requirements" in raises(api.update_typed_copy, cfg, pdf_copy,
                                                                                      api_rows))
        ok("requirements of a PDF project: source pdf, document", api.requirements(pdf_copy)["source"] == "pdf"
           and api.requirements(pdf_copy)["document"] == "TEST Client Spec")

        # ------------------------------------------------------------ rank results, order, refresh, ticks
        res = api.run("rank", ui=QuietUI(), cfg=cfg, workbook=str(pdf_copy), top=2)
        rr = api.rank_results(cfg, pdf_copy)
        want = [(d["model"], d["rank"], round(d["score"] or 0, 4), d["status"], d["mand_fails"], d["not_stated"],
                 d["ns_items"], d.get("slot", "")) for d in res.value["ranked"]]
        got = [(d["model"], d["rank"], round(d["score"] or 0, 4), d["status"], d["mand_fails"], d["not_stated"],
                d["ns_items"], d["slot"]) for d in rr["ranked"]]
        ok("rank_results = what rank returned (from the CSV)", rr["complete"] and got == want and rr["csv"]
           and rr["chosen"] == [d["model"] for d in res.value["ranked"][:2]] and rr["report"], (got, want))
        rr["csv"].rename(rr["csv"].with_suffix(".moved"))
        rr2 = api.rank_results(cfg, pdf_copy)
        ok("CSV gone → the Ranking sheet's top N", not rr2["complete"] and [d["model"] for d in rr2["ranked"]]
           == [d["model"] for d in res.value["ranked"][:2]], rr2["ranked"][:1])

        ok("set order: invalid refused", "Rank order must be" in raises(api.set_rank_order, pdf_copy, "Random"))
        ok("set order: Score first written", api.set_rank_order(pdf_copy, "Score first") is True
           and load_workbook(pdf_copy)["Settings"]["B33"].value == "Score first")
        ok("set order: the same again → not saved", api.set_rank_order(pdf_copy, "Score first") is False)

        # Compliance override + a CHECK fix + Settings score in the old copy: all must survive a refresh
        wb = load_workbook(pdf_copy)
        wb["Compliance"]["L15"] = "MEETS"
        wb["Settings"]["B9"] = 0.5
        wb["Client Input"].cell(9, 7).value = "Checked by hand 2026-11-19 | model note"
        save_copy(wb, pdf_copy)
        from project import copy_made
        age(p["master"], 0)
        made = copy_made(pdf_copy)
        os.utime(p["master"], (made.timestamp() - 60, made.timestamp() - 60))
        ok("master not changed since the copy → no refresh offered", not api.master_changed(cfg, pdf_copy))
        os.utime(p["master"], (made.timestamp() + 60, made.timestamp() + 60))
        ok("master saved after the copy was made → refresh offered", api.master_changed(cfg, pdf_copy))
        new = api.refresh_copy(cfg, pdf_copy)
        nw = load_workbook(new)
        kept = (nw["Client Input"]["B3"].value, nw["Client Input"].cell(9, 7).value, nw["Settings"]["B33"].value,
                nw["Settings"]["B9"].value, nw["Compliance"]["J3"].value, nw["Compliance"]["L15"].value)
        ok("refresh: a new copy in the same folder, the newest", new.parent == pdf_copy.parent and new != pdf_copy
           and pdf_copy.exists() and api.newest_copy(cfg, "TEST Client Spec") == new, new.name)
        ok("refresh: B3, CHECK fix, Rank order, scores, picks and overrides kept",
           kept == ("From PDF", "Checked by hand 2026-11-19 | model note", "Score first", 0.5,
                    rr["chosen"][0], "MEETS"), kept)
        os.utime(p["master"], (time.time() - 5, time.time() - 5))
        ok("after a refresh the master isn't newer", not api.master_changed(cfg, new))
        ok("copy_models", sorted(api.copy_models(new)) == ["TEST Alpha 100", "TEST Beta 200"])
        res = api.run("rank", ui=QuietUI(), cfg=cfg, workbook=str(new), top=2, models=["TEST Beta 200"])
        ok("the refreshed copy ranks (Score first, one product)", res.value["order"] == "Score first"
           and [d["model"] for d in res.value["ranked"]] == ["TEST Beta 200"])

        from project import set_unticked, unticked
        ok("ticks per project: none yet → None", unticked(new.parent) is None)
        set_unticked(new.parent, ["TEST Beta 200", "TEST Alpha 100", "TEST Beta 200"])
        ok("ticks per project: saved in project.json, other fields kept", unticked(new.parent) ==
           ["TEST Alpha 100", "TEST Beta 200"] and json.loads((new.parent / "project.json").read_text(encoding="utf-8"))
           ["name"] == "From PDF")
        old_copy = Path(td) / "old.xlsx"
        wb = load_workbook(new)
        wb["Settings"]["A33"] = None
        save_copy(wb, old_copy)
        ok("set order: a copy without the Rank order cell → Refresh", "Refresh the copy" in raises(
            api.set_rank_order, old_copy, "Mandatory first"))

        # ------------------------------------------------------------ Library Keep
        wb = load_workbook(p["master"])
        lib = wb["Library"]
        lib.cell(4, 8).value = "nosuchwordanywhere"  # TS-A01: no datasheet has the keyword → flagged
        save_copy(wb, p["master"])
        api.run("library", ui=QuietUI(), cfg=cfg)
        flags = {r["id"]: r for r in api.library_flags(cfg)["rows"]}
        ok("library: the row is flagged", "TS-A01" in flags and flags["TS-A01"]["flags"], list(flags))
        ok("tick and Keep together → refused", "choose one" in raises(api.apply_library_marks, cfg,
                                                                       [{"id": "TS-A01", "apply": True, "keep": True,
                                                                         "fix": "Keywords: screen"}]))
        r = api.apply_library_marks(cfg, [{"id": "TS-A01", "apply": False, "keep": True}])
        ws = load_workbook(p["master"])["Library"]
        dv = [d.formula1 for d in ws.data_validations.dataValidation if str(d.sqref) == "N4:N153"]
        ok("Keep saved: N = Keep", r["kept"] == 1 and ws.cell(4, 14).value == "Keep", r)
        res = api.run("library", ui=QuietUI(), cfg=cfg)
        ws = load_workbook(p["master"])["Library"]
        dv = [d.formula1 for d in ws.data_validations.dataValidation if str(d.sqref) == "N4:N153"]
        ok("library keeps N = Keep while the flag is the same", ws.cell(4, 14).value == "Keep"
           and res.value["kept"] == ["TS-A01"] and api.library_flags(cfg)["rows"][0]["keep"], res.value["kept"])
        ok("N dropdown offers Yes and Keep", dv == ['"Yes,Keep"'], dv)
        wb = load_workbook(p["master"])
        wb["Library"].cell(4, 5).value = "MAX"  # a different check → different flags
        wb["Library"].cell(4, 8).value = "nosuchwordanywhere; z"  # + "too short" → different flags
        save_copy(wb, p["master"])
        res = api.run("library", ui=QuietUI(), cfg=cfg)
        ws = load_workbook(p["master"])["Library"]
        ok("a changed flag drops Keep", ws.cell(4, 14).value is None and "TS-A01" in res.value["keep_dropped"],
           (ws.cell(4, 14).value, res.value["keep_dropped"]))
        wb = load_workbook(p["master"])
        wb["Library"].cell(4, 5).value = "MIN"
        wb["Library"].cell(4, 8).value = "screen; display"
        save_copy(wb, p["master"])
        api.apply_library_marks(cfg, [{"id": "TS-A01", "apply": True, "fix": "Keywords: nosuchwordanywhere"}])
        res = api.run("library", ui=QuietUI(), cfg=cfg, apply=True)
        ok("apply: a row still flagged afterwards is named", res.value["applied"] == 1
           and [x["id"] for x in res.value["still_flagged"]] == ["TS-A01"], res.value["still_flagged"])

        # ------------------------------------------------------------ the screens (stand-in Tk)
        try:
            import tkinter  # noqa: F401
            print("note real Tk available – the screens are checked on the laptop (needs a display)")
            return ok.done()
        except ImportError:
            pass
        screens(ok, td, p, cfg, copy)
    return ok.done()


def screens(ok, td, p, cfg, typed_copy_path):
    import importlib
    import test_gui_logic as tg
    tg.fake_tkinter()
    for m in [k for k in sys.modules if k.startswith("gui.") and k != "gui.model"]:
        sys.modules.pop(m, None)
    sys.modules["tkinter.filedialog"].asksaveasfilename = lambda **k: str(Path(td) / "saved" / "req.xlsx")
    gm = importlib.import_module("gui.main")
    gm.STATE_FILE, gm.ERROR_LOG = Path(td) / "state.json", Path(td) / "gui_errors.log"
    app = gm.App(cfg)
    tg.CLOCK.run(30)
    proj = next(x for x in api.list_projects(cfg) if x["document"] == "Tender 7")
    app.set_project(model.project_row(proj))
    app.show("project")
    tg.CLOCK.run(30)
    rq = app.screens.get("requirements")
    ok("step 1 with a project open = its requirements", app.shown == "requirements" and rq and rq.req
       and len(rq.table.rows) == 3, app.shown)
    rq.start_edit()
    ok("Edit requirements: the typed table filled", rq.editing and len(rq.tt.typed) == 3
       and rq.tt.typed[0]["attr"] == "Screen size (inch)  [TS-A01]" and not rq.has_unsaved())
    rq.tt._edited(rq.tt.table.rows[0], "value", "70")
    ok("an edit counts as unsaved", rq.has_unsaved())
    rq.save()
    tg.CLOCK.run(60)
    ok("Save changes: the copy has the new value, view again", load_workbook(typed_copy_path)["Client Input"].cell(9, 2).value
       == 70 and not rq.editing, load_workbook(typed_copy_path)["Client Input"].cell(9, 2).value)
    rq.export()
    tg.CLOCK.run(30)
    ok("Export requirements… writes the chosen file", (Path(td) / "saved" / "req.xlsx").exists())
    app.new_project()
    ok("New project… shows the New project screen with a project open", app.shown == "project")
    app.show("products")
    app.show("project")
    ok("back on step 1 → the requirements again", app.shown == "requirements")

    # Rank
    app.show("rank")
    tg.CLOCK.run(30)
    rk = app.screens["rank"]
    ok("Rank screen: the project's last ranking shown", rk.results is not None and rk.table.rows, rk.results and
       len(rk.results["ranked"]))
    rk.order_var.set("Score first")
    rk._order_changed()
    ok("order changed → flagged until ranked", "changed" in rk.order_flag.cget("text"))
    app.set_unticked(["TEST Alpha 100"])
    ok("ticks saved in the project's project.json", json.loads((typed_copy_path.parent / "project.json").read_text(
        encoding="utf-8")).get("unticked") == ["TEST Alpha 100"])
    rk.top_var.set("2")
    rk.refresh_var.set(True)
    before = app.project["copy"]
    rk.rank()
    tg.CLOCK.run(120)
    now = app.project["copy"]
    ok("Rank: copy refreshed first → the new copy is the current project", Path(now) != Path(before)
       and Path(now).parent == Path(before).parent, (before, now))
    rr = api.rank_results(cfg, Path(now))
    ok("Rank: only the ticked product, Score first written", [d["model"] for d in rr["ranked"]] == ["TEST Beta 200"]
       and rr["order"] == "Score first", rr["ranked"][:1])
    tg.CLOCK.run(30)
    ok("Rank screen shows the new ranking", [r["model"] for r in rk.table.rows] == ["TEST Beta 200"]
       and rk.order_flag.cget("text") == "", [r["model"] for r in rk.table.rows])
    rk._selected(rk.table.rows[0])
    ok("Why? panel for the selected product", rk.selected and rk.selected["model"] == "TEST Beta 200")
    rk.copy_not_stated()
    ok("Copy not-stated list doesn't fail", True)

    # Library tab: Keep as is
    app.show("library")
    tg.CLOCK.run(30)
    rv = app.screens["review"]
    flagged = [r for r in rv.lib_table.rows]
    if flagged:
        rv.lib_table.tree.selection_set(str(flagged[0]["id"]))
        rv.keep_library()
        ok("Keep as is: the row is hidden and the change waits to be saved", all(r["id"] != flagged[0]["id"]
                                                                                  for r in rv.lib_table.rows)
           and rv.unsaved()["Library"] == 1)
        rv.show_kept.set(True)
        rv.show_library()
        ok("Show kept rows: it is back, marked kept", any(r["id"] == flagged[0]["id"] and r["kept"] for r in
                                                          rv.lib_table.rows))
        rv.save_library()
        tg.CLOCK.run(60)
        ws = load_workbook(p["master"])["Library"]
        rid = flagged[0]["id"]
        row = next(r for r in range(4, 20) if ws.cell(r, 1).value == rid)
        ok("saved: Library N = Keep in the master", ws.cell(row, 14).value == "Keep", ws.cell(row, 14).value)
    else:
        ok("Library tab has flagged rows to keep", False, "none")
    ok("no unexpected window errors", not gm.ERROR_LOG.exists(), gm.ERROR_LOG.read_text(encoding="utf-8")
       if gm.ERROR_LOG.exists() else "")


if __name__ == "__main__":
    sys.exit(main())
