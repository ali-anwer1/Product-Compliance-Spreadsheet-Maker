"""GUI stage 4 (18 Nov): the Review screen and the API key.

  - credentials (a stand-in store), providers.api_key / key_source / check_key (stand-in openai module)
  - apply_library_marks + library --apply
  - gui.model: spec groups / decisions / checks, client fixes, Library marks
  - the Review screen in the stand-in Tk (cloud workspace only – with a real Tk it is checked on the laptop):
    decide and save spec rows, fix a CHECK row, apply a Library fix, unsaved changes, Library step, API key dialog

  python tests\\test_review.py
"""
import os
import sys
import tempfile
import types
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from helpers import Checks, make_category  # noqa: E402

import api  # noqa: E402
import credentials  # noqa: E402
import providers  # noqa: E402
from gui import model  # noqa: E402
from ui import UserError  # noqa: E402
from workbook import load_workbook, save_copy  # noqa: E402


class QuietUI:
    def message(self, text, end="\n"): pass
    def confirm(self, q): return False
    def progress(self, *a): pass
    def file(self, *a): pass


def fake_openai(raise_on_retrieve=None):
    m = types.ModuleType("openai")
    class _E(Exception):
        pass
    m.AuthenticationError = type("AuthenticationError", (_E,), {})
    m.PermissionDeniedError = type("PermissionDeniedError", (_E,), {})
    m.NotFoundError = type("NotFoundError", (_E,), {})

    class _Client:
        def __init__(self, **k):
            self.models = self

        def retrieve(self, name):
            if m.raise_this:
                raise m.raise_this
            return {"id": name}
    m.OpenAI = _Client
    m.raise_this = raise_on_retrieve
    return m


def main() -> int:
    ok = Checks()

    # ---------------------------------------------------------------- API key
    real_store = credentials.STORE
    credentials.STORE = credentials.MemoryStore()
    saved_env = os.environ.pop("CF_TEST_KEY", None)
    try:
        pcfg = {"provider": "openai", "model": "m", "api_key_env": "CF_TEST_KEY"}
        ok("no key anywhere", providers.api_key(pcfg) is None and providers.key_source(pcfg) == "")
        os.environ["CF_TEST_KEY"] = "env-key-0000000000"
        ok("environment variable used when nothing is saved", providers.api_key(pcfg) == "env-key-0000000000"
           and providers.key_source(pcfg) == "environment")
        credentials.save("CF_TEST_KEY", "  sk-saved-1234567890  ")
        ok("saved key wins over the environment variable", providers.api_key(pcfg) == "sk-saved-1234567890"
           and providers.key_source(pcfg) == "saved")
        ok("stored under the program's own name", "Compliance Agent: CF_TEST_KEY" in credentials.STORE.items)
        ok("masked shows only the ends", credentials.masked("sk-saved-1234567890") == "sk-…7890")
        for bad in ("", "sk-a b", "sk-a\nb"):
            try:
                credentials.save("CF_TEST_KEY", bad)
                got = False
            except credentials.CredentialError:
                got = True
            ok(f"refused key {bad!r}", got)
        ok("remove", credentials.remove("CF_TEST_KEY") and providers.api_key(pcfg) == "env-key-0000000000"
           and not credentials.remove("CF_TEST_KEY"))
        os.environ.pop("CF_TEST_KEY")
        try:
            sys.modules.setdefault("openai", fake_openai())
            providers.OpenAIResponses(pcfg)
            got = None
        except providers.ProviderError as e:
            got = e
        ok("no key → says where to set it", got is not None and got.fatal and "Set API key" in str(got), got)

        saved_mod = sys.modules.get("openai")
        credentials.save("CF_TEST_KEY", "sk-saved-1234567890")
        try:
            fo = fake_openai()
            sys.modules["openai"] = fo
            ok("check_key: accepted", "accepted" in providers.check_key(pcfg))
            for err, want in ((fo.AuthenticationError("401"), "refused the API key"),
                              (fo.NotFoundError("404"), "not for model")):
                fo.raise_this = err
                try:
                    providers.check_key(pcfg)
                    got = None
                except providers.ProviderError as e:
                    got = e
                ok(f"check_key: {type(err).__name__}", got is not None and want in str(got), got)
        finally:
            if saved_mod is None:
                sys.modules.pop("openai", None)
            else:
                sys.modules["openai"] = saved_mod
        ok("key_problem: refused / none set → offer Set API key", model.key_problem("OpenAI refused the API key (x)")
           and model.key_problem("No API key: set one …") and not model.key_problem("bad reply"))
    finally:
        credentials.STORE = real_store
        os.environ.pop("CF_TEST_KEY", None)
        if saved_env is not None:
            os.environ["CF_TEST_KEY"] = saved_env

    # ---------------------------------------------------------------- gui.model (no Tk)
    rows = [{"row": 5, "model": "A 1", "id": "X-01", "attribute": "Size", "check": "MIN", "unit": "inch", "value": 75,
             "source": "s", "quote": "75 inch", "review": "Pending", "why": "", "reasons": ["r1"], "groups": ["g1"]},
            {"row": 6, "model": "A 1", "id": "X-02", "attribute": "OS", "check": "CONTAINS", "unit": "", "value": "x",
             "source": "", "quote": "", "review": "", "why": "", "reasons": ["r2", "r1"], "groups": ["g2", "g1"]},
            {"row": 7, "model": "B 2", "id": "X-01", "attribute": "Size", "check": "MIN", "unit": "inch", "value": 65,
             "source": "", "quote": "65\"", "review": "", "why": "", "reasons": ["r1"], "groups": ["g1"]}]
    g = model.spec_groups(rows)
    ok("spec groups: each row once (first reason), biggest first", [(x["group"], x["count"]) for x in g]
       == [("g1", 2), ("g2", 1)], g)
    ok("spec groups: product filter", [x["count"] for x in model.spec_groups(rows, "B 2")] == [1])
    dec = {}
    model.set_spec_decision(dec, rows[0], "OK")
    model.set_spec_decision(dec, rows[2], "", "sixty")   # typing a value = Fix
    ok("typing a new value means Fix", dec[model.spec_key(rows[2])] == {"decision": "Fix", "value": "sixty"}, dec)
    out, problems = model.spec_decisions(rows, dec)
    ok("Fix value checked before saving (MIN needs a number)", len(problems) == 1 and "B 2 X-01" in problems[0], problems)
    model.set_spec_decision(dec, rows[2], "Fix", "65 in")
    out, problems = model.spec_decisions(rows, dec)
    ok("decisions for apply", not problems and out == [{"model": "A 1", "id": "X-01", "decision": "OK"},
                                                      {"model": "B 2", "id": "X-01", "decision": "Fix", "value": "65 in"}], out)
    model.set_spec_decision(dec, rows[0], "")
    ok("Undecided removes the decision", model.spec_key(rows[0]) not in dec)
    gr = model.spec_group_rows(g, dec)
    ok("groups table counts decided rows", gr[0]["id"] == model.ALL_GROUPS and gr[0]["count"] == 3 and gr[0]["decided"] == 1
       and gr[1]["decided"] == 1, gr)
    ok("detail lists every reason and the quote", "r2; r1" in model.spec_detail(rows[1]) and
       "75 inch" in model.spec_detail(rows[0]))
    crow = {"row": 9, "id": "X-01", "attribute": "Size", "check": "MIN", "unit": "inch", "value": 75.0, "value2": None,
            "priority": "Mandatory", "wording": "at least 75 inch", "confidence": "Medium", "flags": ["f"], "note": ""}
    edits = {}
    model.set_check_edit(edits, crow, "done", True)
    ok("✓ alone confirms the row as it is", model.check_fixes([crow], edits) == [{"id": "X-01"}])
    model.set_check_edit(edits, crow, "value", "75")
    model.set_check_edit(edits, crow, "priority", "Important")
    ok("unchanged value left out, changed priority kept", model.check_fixes([crow], edits)
       == [{"id": "X-01", "priority": "Important"}], model.check_fixes([crow], edits))
    model.set_check_edit(edits, crow, "done", False)
    ok("un-ticked row not saved", model.check_fixes([crow], edits) == [])
    lrow = {"row": 4, "id": "X-01", "attribute": "Size", "unit": "inch", "check": "MIN", "priority": "Important",
            "keywords": "size", "exclude": "", "flags": ["f1", "f2"], "origin": "", "fix": "Keywords → a; b\nUnit → in",
            "apply": False}
    t = model.library_table_row(lrow, None)
    ok("Library fix on one line", t["fix"] == "Keywords → a; b" + model.FIX_SEP + "Unit → in" and t["_tick"] is False, t)
    ok("Library: nothing changed → no marks", model.library_marks([lrow], {"X-01": {"apply": False}}) == [])
    ok("Library: tick → mark", model.library_marks([lrow], {"X-01": {"apply": True}}) == [{"id": "X-01", "apply": True, "keep": False}])
    ok("Library: edited fix → mark with the fix", model.library_marks([lrow], {"X-01": {"fix": "Unit → in"}})
       == [{"id": "X-01", "apply": False, "keep": False, "fix": "Unit → in"}])
    ok("unsaved text", model.unsaved_text({"Product specs": 2, "Library": 0, "Client requirements": 1})
       == "Product specs: 2, Client requirements: 1")

    # ---------------------------------------------------------------- apply_library_marks + library --apply
    with tempfile.TemporaryDirectory() as td:
        p = make_category(Path(td), reviewed=True)
        cfg = api.config(p["config"])
        wb = load_workbook(p["master"])
        ws = wb["Library"]
        ws.cell(4, 11).value = "CHECK: keyword too broad"
        ws.cell(4, 13).value = "Keywords → screen size; diagonal"
        save_copy(wb, p["master"])
        flags = api.library_flags(cfg)["rows"]
        ok("library_flags sees the injected flag", [f["id"] for f in flags] == ["TS-A01"], flags)
        for marks, want in (([{"id": "TS-XX", "apply": True}], "no such ID"),
                            ([{"id": "TS-A01", "apply": True, "fix": "Colour → red"}], "unknown field"),
                            ([{"id": "TS-A01", "apply": True, "fix": ""}], "no fix")):
            try:
                api.apply_library_marks(cfg, marks)
                got = ""
            except UserError as e:
                got = str(e)
            ok(f"apply_library_marks refuses: {want}", want in got and "Nothing was saved" in got, got)
        r = api.apply_library_marks(cfg, [{"id": "TS-A01", "apply": True}])
        ws = load_workbook(p["master"])["Library"]
        ok("tick → N = Yes, M kept, history copy", ws.cell(4, 14).value == "Yes" and r["history"] and r["history"].exists()
           and "library-marks" in r["history"].name and ws.cell(4, 13).value == "Keywords → screen size; diagonal", r)
        ok("same marks again → nothing changed, no history copy",
           api.apply_library_marks(cfg, [{"id": "TS-A01", "apply": True}])["history"] is None)
        res = api.run("library", ui=QuietUI(), cfg=cfg, apply=True)
        ws = load_workbook(p["master"])["Library"]
        ok("library --apply then applies it", res.value["applied"] == 1 and ws.cell(4, 8).value == "screen size; diagonal",
           (res.value, ws.cell(4, 8).value))
        api.apply_library_marks(cfg, [{"id": "TS-A02", "apply": False, "fix": "Unit → g"}])
        ws = load_workbook(p["master"])["Library"]
        ok("an edited fix without a tick is saved, not applied", ws.cell(5, 13).value == "Unit → g"
           and not ws.cell(5, 14).value and ws.cell(5, 4).value == "kg")

    # ---------------------------------------------------------------- the Review screen (stand-in Tk)
    try:
        import tkinter  # noqa: F401
        print("note real Tk available – the Review screen is checked on the laptop (needs a display)")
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
        api.run("client", ui=QuietUI(), cfg=cfg)
        project = api.list_projects(cfg)[0]
        # a CHECK row in the copy and a Library flag in the master
        wb = load_workbook(project["copy"])
        ci = wb["Client Input"]
        check_row = next(r for r in range(9, 209) if ci.cell(r, 1).value)
        check_id = str(ci.cell(check_row, 1).value).upper()
        ci.cell(check_row, 7).value = "CHECK: priority word not found | model note"
        save_copy(wb, project["copy"])
        wb = load_workbook(p["master"])
        wb["Library"].cell(4, 11).value = "CHECK: keyword too broad"
        wb["Library"].cell(4, 13).value = "Keywords → screen size; diagonal"
        save_copy(wb, p["master"])

        gm.STATE_FILE, gm.ERROR_LOG = Path(td) / "state.json", Path(td) / "gui_errors.log"
        app = gm.App(cfg)
        tg.CLOCK.run(30)
        app.show("review")
        tg.CLOCK.run(30)
        rv = app.screens["review"]
        ok("Review: pending spec rows read", len(rv.specs) == 3 and rv.group_table.rows[0]["count"] == 3,
           [r["id"] for r in rv.specs])
        ok("Review: groups listed", len(rv.group_table.rows) >= 2, rv.group_table.rows)
        ok("Review: no project → client tab says so", rv.checks["rows"] == [] and "No project" in
           rv.client_title.cget("text"))
        ok("Review: Library flag read", [r["id"] for r in rv.lib_table.rows] == ["TS-A01"], rv.lib_table.rows)

        rv.mark_specs("OK", selected=False)
        ok("Mark all shown OK", all(r["decision"] == "OK" for r in rv.spec_table.rows) and rv.unsaved()["Product specs"] == 3)
        c01 = next(r for r in rv.spec_table.rows if r["_row"]["id"] == "TS-C01")
        rv._spec_edited(c01, "new_value", "cold")
        n = len(tg.MESSAGES)
        rv.save_specs()
        ok("a Fix that isn't a number → warning, nothing saved", tg.MESSAGES[n:] and tg.MESSAGES[-1][0] == "showwarning"
           and "TS-C01" in tg.MESSAGES[-1][1][1] and len(api.pending_specs(cfg)["rows"]) == 3, tg.MESSAGES[n:])
        rv._spec_edited(c01, "new_value", "-20")
        ok("typing a value made it Fix", c01["decision"] == "Fix")
        rv.save_specs()
        tg.CLOCK.run(60)
        pend = api.pending_specs(cfg)["rows"]
        specs = api.products(cfg)["products"]
        beta = next(x for x in specs if x["model"] == "TEST Beta 200")
        ok("Save decisions: nothing left to check, the fix is in the master", pend == [] and beta["values"]["TS-C01"] == -20
           and rv.specs == [] and rv.spec_dec == {}, (pend, beta["values"].get("TS-C01")))

        # client requirements
        start = app.screens["start"]
        app.set_project(model.project_row(project))
        app.show("review")
        tg.CLOCK.run(30)
        ok("Client tab: the CHECK row of the open project", [r["id"] for r in rv.check_table.rows] == [check_id],
           rv.check_table.rows)
        row = rv.check_table.rows[0]
        rv._check_edited(row, "priority", "Optional")
        ok("an edit ticks the row", row["_tick"] and rv.unsaved()["Client requirements"] == 1)
        rv.save_checks()
        tg.CLOCK.run(60)
        ci = load_workbook(project["copy"])["Client Input"]
        ok("Save: priority written, CHECK note cleared", ci.cell(check_row, 4).value == "Optional"
           and str(ci.cell(check_row, 7).value).startswith("Checked by hand") and rv.check_table.rows == [],
           (ci.cell(check_row, 4).value, ci.cell(check_row, 7).value))

        # Library
        app.show("library")
        ok("Library step = the Review screen", app.current == "library" and app.screen() is rv
           and "review" in app.screens and "library" not in app.screens)
        lrow = rv.lib_table.rows[0]
        lrow["_tick"] = True
        rv._lib_toggled(lrow)
        rv.save_library()
        tg.CLOCK.run(90)
        lib = load_workbook(p["master"])["Library"]
        ok("Apply ticked fixes: marked and applied", lib.cell(4, 8).value == "screen size; diagonal",
           lib.cell(4, 8).value)

        # unsaved changes
        rv.lib_edits["TS-A01"] = {"fix": "Unit → cm"}
        rv.lib = {"rows": [dict(api.library_flags(cfg)["rows"][0] if api.library_flags(cfg)["rows"] else
                                {"id": "TS-A01", "fix": "", "apply": False})], "reviewed": True}
        ok("unsaved changes listed", "Library: 1" in app.unsaved_review(), app.unsaved_review())
        n = len(tg.MESSAGES)
        ok("closing asks first (answer yes → discards)", app.confirm_discard("Close the window")
           and tg.MESSAGES[-1][0] == "askyesno" and app.unsaved_review() == "", tg.MESSAGES[n:])

        # API key dialog
        real_store = credentials.STORE
        credentials.STORE = credentials.MemoryStore()
        try:
            from gui import dialogs
            ok("cloud_keys: one entry per key name", dialogs.cloud_keys({"profiles": {
                "a": {"provider": "openai"}, "b": {"provider": "openai", "api_key_env": "OPENAI_API_KEY"},
                "c": {"provider": "ollama"}}}) == {"OPENAI_API_KEY": "a"})
            d = dialogs.ApiKeyDialog(app)
            d.key.set("sk-test-key-1234567890")
            d.save()
            ok("Set API key: saved in the store, field emptied", credentials.get("OPENAI_API_KEY") == "sk-test-key-1234567890"
               and d.key.get() == "")
            ok("key status says which key is used", "Saved in Windows Credential Manager (sk-…7890)" in
               dialogs.key_status(cfg, "OPENAI_API_KEY"))
            d.remove()
            ok("Remove saved key", credentials.get("OPENAI_API_KEY") is None)
        finally:
            credentials.STORE = real_store
    return ok.done()


if __name__ == "__main__":
    sys.exit(main())
