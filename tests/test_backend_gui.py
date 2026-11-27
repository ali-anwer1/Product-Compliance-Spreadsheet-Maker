"""GUI back end (GUI plan stage 1, 16 Nov): readers, review decisions, rank --models, Stop, the Quote column.

  python tests\\test_backend_gui.py
"""
import hashlib
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from helpers import Checks, make_category  # noqa: E402

import api  # noqa: E402
import readers  # noqa: E402
from ui import UserError  # noqa: E402
from workbook import Table, load_workbook, x14_dropdowns  # noqa: E402


class FakeUI:
    def __init__(self, stop_after=None):
        self.lines, self.steps, self.stop_after = [], [], stop_after

    def message(self, text, end="\n"):
        self.lines.append(text)

    def confirm(self, question):
        return False

    def progress(self, done, total, label=""):
        self.steps.append((done, total, label))

    def file(self, kind, path):
        pass

    def cancelled(self):  # Stop pressed once `stop_after` PDFs have started
        return self.stop_after is not None and len([s for s in self.steps if s[2]]) >= self.stop_after


def md5(p: Path) -> str:
    return hashlib.md5(p.read_bytes()).hexdigest()


def spec_cells(master: Path, model: str, rid: str) -> dict:
    t = Table(load_workbook(master), "tblSpecs")
    for k, (m, i) in enumerate(zip(t.values("Model"), t.values("ID"))):
        if m == model and i == rid:
            return {h: t.values(h)[k] for h in t.headers}
    return {}


def expect_error(ok, name, fn, text):
    try:
        fn()
        ok(name, False, "no error")
    except UserError as e:
        ok(name, text in str(e), str(e))


def main() -> int:
    ok = Checks()

    # ---- split / group helpers
    ok("split_list keeps ';' inside brackets",
       readers.split_list("wrong attribute? none of the keywords (a; b); number not in the quote")
       == ["wrong attribute? none of the keywords (a; b)", "number not in the quote"])
    ok("reason_group drops the details",
       readers.reason_group("wrong attribute? the quote has none of the keywords (screen; display)")
       == "wrong attribute? the quote has none of the keywords"
       and readers.reason_group("verifier: mismatch – says 65") == "verifier"
       and readers.reason_group("wrong attribute? the quote mentions box") == "wrong attribute? the quote mentions …")
    ok("split_note", readers.split_note("CHECK: confidence Medium; no wording | the model's note")
       == (["confidence Medium", "no wording"], "the model's note") and readers.split_note("plain") == ([], "plain"))

    with tempfile.TemporaryDirectory() as td:
        p = make_category(Path(td), reviewed=True)
        cfg, master = api.config(p["config"]), p["master"]
        api.run("specs", ui=FakeUI(), cfg=cfg)

        # ---- Quote column (16 Nov): written by specs
        a01 = spec_cells(master, "TEST Alpha 100", "TS-A01")
        ok("specs writes the quote", a01.get("Quote") == "Display: 10.1 inch", a01)

        # ---- products()
        pr = api.products(cfg)
        models = {d["model"]: d for d in pr["products"]}
        ok("products: both, with brand and values", set(models) == {"TEST Alpha 100", "TEST Beta 200"}
           and models["TEST Alpha 100"]["brand"] == "TEST" and models["TEST Alpha 100"]["values"]["TS-A01"] == 10.1,
           models.get("TEST Alpha 100"))
        ok("products: attributes in Library order", [a["id"] for a in pr["attributes"]][:2] == ["TS-A01", "TS-A02"])

        # ---- pending_specs()
        pend = api.pending_specs(cfg)["rows"]
        beta = [r for r in pend if r["model"] == "TEST Beta 200"]
        ok("pending: Beta's flagged rows, each with a reason and group", beta and all(r["reasons"] and r["groups"] for r in beta),
           [(r["id"], r["why"]) for r in pend])
        ok("pending count = products' not_reviewed", len(pend) == sum(d["not_reviewed"] for d in pr["products"]),
           (len(pend), [d["not_reviewed"] for d in pr["products"]]))
        c01 = next((r for r in beta if r["id"] == "TS-C01"), None)
        ok("pending: attribute name, check and quote", c01 and c01["attribute"].startswith("Operating temperature")
           and c01["check"] == "MAX" and c01["quote"] == "Operating temperature 20 °C", c01)

        # ---- apply_spec_decisions(): all-or-nothing
        before = md5(master)
        expect_error(ok, "decisions: a bad one saves nothing", lambda: api.apply_spec_decisions(cfg, [
            {"model": "TEST Beta 200", "id": "TS-C01", "decision": "OK"},
            {"model": "TEST Beta 200", "id": "TS-A01", "decision": "Fix", "value": "about eight"},
            {"model": "Nobody", "id": "TS-A01", "decision": "OK"},
            {"model": "TEST Beta 200", "id": "TS-B01", "decision": "Maybe"}]), "Nothing was saved")
        ok("decisions: master unchanged after the refusal", md5(master) == before)
        lock = master.parent / ("~$" + master.name)
        lock.write_text("")
        expect_error(ok, "decisions: refused while open in Excel",
                     lambda: api.apply_spec_decisions(cfg, [{"model": "TEST Beta 200", "id": "TS-C01", "decision": "OK"}]),
                     "open in Excel")
        lock.unlink()

        dv_before = sum(len(v) for v in x14_dropdowns(master).values())
        r = api.apply_spec_decisions(cfg, [
            {"model": "TEST Beta 200", "id": "TS-C01", "decision": "Fix", "value": "-20 °C"},
            {"model": "TEST Beta 200", "id": "TS-E01", "decision": "Not stated"},
            {"model": "TEST Beta 200", "id": "TS-A02", "decision": "ok"}])
        ok("decisions: history copy before-review", r["history"] and r["history"].exists()
           and "before-review" in r["history"].name and r["changed"] == 3, r)
        c01 = spec_cells(master, "TEST Beta 200", "TS-C01")
        ok("Fix: number converted, Review OK, Source says so, Why + quote kept",
           c01["Value"] == -20 and c01["Review"] == "OK" and "corrected by hand" in c01["Source"]
           and "(was 20)" in c01["Source"] and c01["Why it needs checking"] and c01["Quote"], c01)
        e01 = spec_cells(master, "TEST Beta 200", "TS-E01")
        ok("Not stated: Review OK, Source unchanged when the value already was Not stated",
           e01["Value"] == "Not stated" and e01["Review"] == "OK" and "by hand" not in (e01["Source"] or ""), e01)
        ok("OK: Review OK", spec_cells(master, "TEST Beta 200", "TS-A02")["Review"] == "OK")
        ok("decisions: cross-sheet dropdowns survive", sum(len(v) for v in x14_dropdowns(master).values()) == dv_before,
           (dv_before, sum(len(v) for v in x14_dropdowns(master).values())))
        left = {(x["model"], x["id"]) for x in api.pending_specs(cfg)["rows"]}
        ok("decided rows are no longer pending", not left & {("TEST Beta 200", "TS-C01"), ("TEST Beta 200", "TS-E01"),
                                                             ("TEST Beta 200", "TS-A02")}, left)
        ok("decisions: the stale-copy note", "client" in r["note"])

        # ---- library_flags(): a unit on a Yes/No row is flagged, with a suggested fix
        wb = load_workbook(master)
        wb["Library"]["D6"] = "dB"  # TS-B01 Wi-Fi (YESNO)
        wb.save(master)
        ok("library flags: none before a library run", api.library_flags(cfg)["rows"] == [])
        api.run("library", ui=FakeUI(), cfg=cfg)
        lf = api.library_flags(cfg)
        b01 = next((x for x in lf["rows"] if x["id"] == "TS-B01"), None)
        ok("library flags: the flagged row with flag, fix and Apply? = No", lf["reviewed"] and b01 and b01["flags"]
           and "Unit" in b01["fix"] and b01["apply"] is False and b01["check"] == "YESNO", lf["rows"])

        # ---- client copy: check_rows() / apply_check_fixes()
        copy = api.run("client", ui=FakeUI(), cfg=cfg).file("workbook")
        ok("newest_copy finds it", api.newest_copy(cfg, "TEST Client Spec") == copy)
        wb = load_workbook(copy)
        ci = wb["Client Input"]
        rows = {ci.cell(r, 1).value: r for r in range(9, 30) if ci.cell(r, 1).value}
        ci.cell(rows["TS-A01"], 7).value = "CHECK: confidence Medium | Minimum given as 10 inch."
        ci.cell(rows["TS-A02"], 7).value = "CHECK: wrong attribute? the client wording mentions box"
        wb.save(copy)
        cr = api.check_rows(copy)
        ids = {x["id"]: x for x in cr["rows"]}
        ok("check_rows: the CHECK rows with flags and note", {"TS-A01", "TS-A02"} <= set(ids)
           and ids["TS-A01"]["flags"] == ["confidence Medium"] and ids["TS-A01"]["note"] == "Minimum given as 10 inch."
           and ids["TS-A01"]["attribute"] == "Screen size", cr["rows"])
        ok("check_rows: the reference-model note (close match)", cr["reference_note"].startswith("CHECK"), cr["reference_note"])

        n_check = len(cr["rows"])
        before = md5(copy)
        expect_error(ok, "fixes: bad ones save nothing", lambda: api.apply_check_fixes(copy, [
            {"id": "TS-A01", "value": "ten-ish"}, {"id": "TS-A02", "priority": "Urgent"},
            {"id": "TS-A02", "new_id": "TS-Z99"}, {"id": "TS-B01", "new_id": "TS-A01"}]), "Nothing was saved")
        ok("fixes: copy unchanged after the refusal", md5(copy) == before)
        r = api.apply_check_fixes(copy, [{"id": "TS-A01", "value": "12 inch", "priority": "important"},
                                         {"id": "TS-A02"}])
        ci = load_workbook(copy)["Client Input"]
        a01 = [ci.cell(rows["TS-A01"], c).value for c in (2, 4, 7)]
        ok("fixes: value converted, priority set, CHECK removed, model note kept",
           a01 == [12, "Important", f"Checked by hand {__import__('datetime').date.today().isoformat()} | Minimum given as 10 inch."], a01)
        ok("fixes: confirm-only clears CHECK", not str(ci.cell(rows["TS-A02"], 7).value).startswith("CHECK"))
        ok("fixes: remaining count", r["changed"] == 2 and r["remaining"] == n_check - 2, r)
        r = api.apply_check_fixes(copy, [{"id": "TS-A01", "new_id": "NEW-01", "value": ""}])
        ci = load_workbook(copy)["Client Input"]
        ok("fixes: re-map to another ID; one 'Checked by hand' mark", ci.cell(rows["TS-A01"], 1).value == "NEW-01"
           and str(ci.cell(rows["TS-A01"], 7).value).count("Checked by hand") == 1, ci.cell(rows["TS-A01"], 7).value)

        # ---- list_projects()
        projects = api.list_projects(cfg)
        ok("list_projects: the client document", len(projects) == 1 and projects[0]["document"] == "TEST Client Spec"
           and projects[0]["copy"] == copy and projects[0]["requirements"] >= 5 and not projects[0]["error"], projects)
        ok("list_projects: stage before ranking", projects[0]["stage"] in ("Ready to rank",) or "to check" in projects[0]["stage"],
           projects[0]["stage"])

        # ---- rank --models
        expect_error(ok, "rank --models: unknown product", lambda: api.run("rank", ui=FakeUI(), cfg=cfg, models=["TEST Gamma"]),
                     "TEST Gamma")
        r = api.run("rank", ui=FakeUI(), cfg=cfg, models="test beta 200; ", top=2)
        ok("rank --models: only the chosen, own spelling", [d["model"] for d in r.value["ranked"]] == ["TEST Beta 200"]
           and r.value["models"] == ["TEST Beta 200"], [d["model"] for d in r.value["ranked"]])
        ok("rank --models: the CSV lists only them", r.file("ranking").read_text(encoding="utf-8-sig").count("TEST ") == 1)
        r = api.run("rank", ui=FakeUI(), cfg=cfg, top=2)
        ok("rank without --models: every product", len(r.value["ranked"]) == 2 and r.value["models"] is None)
        projects = api.list_projects(cfg)
        ok("list_projects: ranked + report after rank", projects[0]["ranked"] and projects[0]["report"]
           and projects[0]["stage"] == "Ranked – client report written" and len(projects[0]["chosen"]) == 2, projects[0])

    # ---- Stop between PDFs
    with tempfile.TemporaryDirectory() as td:
        p = make_category(Path(td), reviewed=True)
        cfg = api.config(p["config"])
        u = FakeUI(stop_after=1)
        r = api.run("specs", ui=u, cfg=cfg)
        ok("Stop: only the first PDF imported and saved", r.value["imported"] == ["TEST Alpha 100"] and r.value["stopped"]
           and r.file("workbook") == p["master"], r.value)
        ok("Stop: said so", any("STOPPED" in t for t in u.lines), u.lines[-5:])
        ok("no Stop: stopped is False", api.run("specs", ui=FakeUI(), cfg=cfg).value["stopped"] is False)
        r = api.run("client", ui=FakeUI(stop_after=0), cfg=cfg)
        ok("Stop before the first client PDF: nothing mapped", r.value["copies"] == [] and r.value["stopped"], r.value)

    # ---- failures reported back (17 Nov: an expired key showed only as one log line)
    import providers
    with tempfile.TemporaryDirectory() as td:
        p = make_category(Path(td), reviewed=True)
        cfg = api.config(p["config"])
        (Path(td) / "tests" / "mock" / "TEST Alpha 100.json").unlink()  # → a non-fatal failure for Alpha
        r = api.run("specs", ui=FakeUI(), cfg=cfg)
        ok("non-fatal failure: listed, the other file still imported",
           [f[0] for f in r.value["failed"]] == ["TEST Alpha 100"] and r.value["imported"] == ["TEST Beta 200"]
           and r.value["halted"] is None, r.value)
        import helpers
        (Path(td) / "tests" / "mock" / "TEST Alpha 100.json").write_text(helpers.ALPHA_REPLY, encoding="utf-8")
        r = api.run("specs", ui=FakeUI(), cfg=cfg)
        ok("no failure: empty list", r.value["failed"] == [] and r.value["imported"] == ["TEST Alpha 100"], r.value)

    with tempfile.TemporaryDirectory() as td:
        p = make_category(Path(td), reviewed=True)
        cfg = api.config(p["config"])
        real = providers.Mock.call
        def refused(self, *a, **k):
            raise providers.ProviderError("OpenAI refused the API key (expired, revoked or mistyped).", fatal=True)
        providers.Mock.call = refused
        try:
            u = FakeUI()
            r = api.run("specs", ui=u, cfg=cfg)
            ok("fatal failure: halted, first file listed, the second not tried",
               len(r.value["failed"]) == 1 and r.value["failed"][0][0] == "TEST Alpha 100"
               and "refused the API key" in (r.value["halted"] or "") and r.value["imported"] == [], r.value)
            ok("fatal failure: says how many were not tried",
               any("STOPPED – 1 more PDF(s) not tried" in t for t in u.lines), u.lines[-8:])
            r = api.run("client", ui=FakeUI(), cfg=cfg)
            ok("client: fatal failure reported the same way",
               len(r.value["failed"]) == 1 and r.value["halted"] and r.value["copies"] == [], r.value)
        finally:
            providers.Mock.call = real

    # ---- OpenAI: an expired key gets its own message and stops the run (fake openai module)
    import types
    fake = types.ModuleType("openai")
    class _E(Exception):
        pass
    fake.AuthenticationError = type("AuthenticationError", (_E,), {})
    fake.PermissionDeniedError = type("PermissionDeniedError", (_E,), {})
    fake.NotFoundError = type("NotFoundError", (_E,), {})
    class _Client:
        def __init__(self, **k):
            self.responses = self
        def create(self, **k):
            raise fake.raise_this
    fake.OpenAI = _Client
    saved = sys.modules.get("openai")
    sys.modules["openai"] = fake
    import os
    os.environ["CF_TEST_KEY"] = "test-value"
    try:
        prov = providers.OpenAIResponses({"model": "m", "api_key_env": "CF_TEST_KEY"})
        doc = providers.Doc(pdf=Path("x.pdf"), text="t")
        for err, want in ((fake.AuthenticationError("401 expired_secret_key"), "refused the API key"),
                          (fake.NotFoundError("404"), "check the model id")):
            fake.raise_this = err
            try:
                prov.call("p", {}, doc)
                got = None
            except providers.ProviderError as e:
                got = e
            ok(f"OpenAI {type(err).__name__}: own message, fatal", got is not None and got.fatal and want in str(got),
               got)
    finally:
        os.environ.pop("CF_TEST_KEY", None)
        if saved is None:
            sys.modules.pop("openai", None)
        else:
            sys.modules["openai"] = saved
    return ok.done()


if __name__ == "__main__":
    sys.exit(main())
