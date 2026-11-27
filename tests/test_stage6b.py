"""21 Nov: GUI stage 6b (handoff section 4 item 2).

  A  Review → Client requirements: the typed table's columns (Attribute · Rule · Requirement · Up to · Unit),
     the hint + example under the table, Other ID as a Library drop-down; apply_check_fixes refuses Up to on a
     rule that isn't a range and names the fields as the window does
  C  Export redacted PDF: project.export_redacted / redacted_pdf / the record; refusals (typed project, missing
     file, no redaction marker, the source itself); the buttons on step 1 and Projects
  B  Choosing the AI model: resolve_profile(model=…), profile_tag, the model id in the cache key, ollama_models /
     ai_models / run.py models (Ollama stood in), compare and eval per model, the verifier follows the run's model,
     redact --llm refuses anything not local, the top bar's drop-down (every installed local model, mock hidden,
     remembered, ↻) and the model passed to specs
"""
import sys
import tempfile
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


CHOICES = [
    {"id": "TS-A01", "name": "Screen size", "unit": "inch", "check": "MIN", "look_for": "Diagonal in inches.",
     "label": "Screen size (inch)  [TS-A01]"},
    {"id": "TS-P01", "name": "Input voltage", "unit": "V", "check": "COVERS", "look_for": "",
     "label": "Input voltage (V)  [TS-P01]"},
]


def part_a_model(ok):
    crow = {"row": 9, "id": "TS-A01", "attribute": "Screen size", "check": "MIN", "unit": "inch", "value": 75.0,
            "value2": None, "priority": "Mandatory", "wording": "at least 75 inch", "confidence": "Medium",
            "flags": ["confidence Medium"], "note": ""}
    t = model.check_table_row(crow, None, CHOICES)
    ok("A: columns as the typed table", t["attr"] == "TS-A01  Screen size" and t["rule"] == "at least"
       and t["value"] == "75" and t["value2"] == "" and t["unit"] == "inch" and t["new_id"] == "", t)
    ok("A: Other ID drop-down = keep + the Library labels", model.other_id_choices(CHOICES)
       == [model.KEEP_ATTRIBUTE, CHOICES[0]["label"], CHOICES[1]["label"]])
    ok("A: label → ID, keep → ''", model.other_id_from_label(CHOICES[1]["label"], CHOICES) == "TS-P01"
       and model.other_id_from_label(model.KEEP_ATTRIBUTE, CHOICES) == "")
    edits = {}
    model.set_check_edit(edits, crow, "new_id", "TS-P01")
    t = model.check_table_row(crow, edits["TS-A01"], CHOICES)
    ok("A: re-mapped → Rule / Unit / Other ID follow the new attribute", t["rule"] == "must cover"
       and t["unit"] == "V" and t["new_id"] == CHOICES[1]["label"] and t["_tick"], t)
    d = model.check_detail(crow, edits["TS-A01"], CHOICES, {})
    ok("A: detail says re-mapped, and the new rule's hint", "Re-mapped: TS-A01 Screen size → TS-P01 Input voltage" in d
       and "must cover" in d and "Up to: not used" not in d, d)
    ok("A: re-mapped → check_fixes sends new_id", model.check_fixes([crow], edits) == [{"id": "TS-A01", "new_id": "TS-P01"}])
    model.set_check_edit(edits, crow, "new_id", "")
    ok("A: keep this attribute removes the re-map (row stays ticked)", "new_id" not in edits["TS-A01"]
       and edits["TS-A01"]["done"] and model.check_fixes([crow], edits) == [{"id": "TS-A01"}], edits)
    model.set_check_edit(edits, crow, "new_id", "ts-a01")
    ok("A: Other ID = its own ID is no re-map", "new_id" not in edits["TS-A01"])
    d = model.check_detail(crow, None, CHOICES, {"TS-A01": ("65–86 inch", 16)})
    ok("A: detail = rule, unit, what to type, the products' example", "TS-A01 Screen size – rule: at least, unit: inch" in d
       and "your 16 products: 65–86 inch" in d and "Client's wording: “at least 75 inch”" in d
       and "Flagged: confidence Medium" in d, d)
    ok("A: detail says Up to isn't used for a MIN rule", "Up to: not used for “at least” – leave it empty." in d, d)
    crow2 = {**crow, "value2": 80}
    ok("A: … and asks to clear a Value 2 that is there", "it holds 80 now: clear it" in
       model.check_detail(crow2, None, CHOICES, {}))
    cov = {**crow, "id": "TS-P01", "attribute": "Input voltage", "check": "COVERS", "unit": "V"}
    ok("A: a range rule uses Up to (no 'not used')", "Up to: not used" not in model.check_detail(cov, None, CHOICES, {}))
    ok("A: Library example when no product has a value", "the Library's \"What to look for\": Diagonal in inches."
       in model.check_detail(crow, None, CHOICES, {}))
    new = {**crow, "id": "NEW-01", "attribute": "(new requirement)", "check": "", "unit": ""}
    nd = model.check_detail(new, None, CHOICES, {})
    t = model.check_table_row(new, None, CHOICES)
    ok("A: a NEW- row: pick an attribute in Other ID", "not in the Library – pick the attribute it belongs to (Edit… → Map to another attribute)"
       in nd and t["rule"] == "" and t["unit"] == "", (nd, t))
    ok("A: empty detail explains the cells", "Map to another attribute" in model.check_detail(None))


def check_copy(cfg, p) -> Path:
    """A client copy of TEST Client Spec with two CHECK rows (TS-A01 and TS-A02)."""
    api.run("client", ui=QuietUI(), cfg=cfg)
    copy = api.newest_copy(cfg, "TEST Client Spec")
    wb = load_workbook(copy)
    ci = wb["Client Input"]
    for r in range(9, 20):
        if ci.cell(r, 1).value in ("TS-A01", "TS-A02"):
            ci.cell(r, 7).value = "CHECK: confidence Medium"
    save_copy(wb, copy)
    return copy


def part_a_apply(ok, cfg, copy):
    msg = raises(api.apply_check_fixes, copy, [{"id": "TS-A01", "value2": "90"}])
    ok("A: Up to on a MIN row is refused, nothing saved", "Up to is only for a range (between / must cover)" in msg
       and "TS-A01 is MIN" in msg and api.check_rows(copy)["rows"][0]["value2"] is None, msg)
    msg = raises(api.apply_check_fixes, copy, [{"id": "TS-A01", "value": "big"}])
    ok("A: errors name the window's field (Requirement)", "TS-A01: Requirement:" in msg and "value:" not in msg, msg)
    wb = load_workbook(copy)
    ci = wb["Client Input"]
    row = next(r for r in range(9, 20) if ci.cell(r, 1).value == "TS-A01")
    ci.cell(row, 3).value = 99
    save_copy(wb, copy)
    msg = raises(api.apply_check_fixes, copy, [{"id": "TS-A01"}])
    ok("A: ✓ as it is refused while Up to holds a value on a MIN row", "Up to holds 99 but TS-A01 is MIN" in msg, msg)
    r = api.apply_check_fixes(copy, [{"id": "TS-A01", "value2": ""}])
    ci = load_workbook(copy)["Client Input"]
    ok("A: clearing Up to on a MIN row is allowed", r["changed"] == 1 and ci.cell(row, 3).value is None
       and not str(ci.cell(row, 7).value).startswith("CHECK"), ci.cell(row, 7).value)


def part_a_remap(ok, cfg, copy):
    """Re-mapping keeps the row's value – it must fit the new attribute's rule."""
    wb = load_workbook(copy)
    ci = wb["Client Input"]
    row = next(r for r in range(9, 20) if ci.cell(r, 1).value == "TS-D01")  # CONTAINS "Android"
    ci.cell(row, 7).value = "CHECK: test"
    save_copy(wb, copy)
    msg = raises(api.apply_check_fixes, copy, [{"id": "TS-D01", "new_id": "TS-E01"}])
    ok("A: re-map to a MIN attribute with a text value is refused", "Requirement doesn't fit TS-E01 Battery capacity (MIN)"
       in msg, msg)
    r = api.apply_check_fixes(copy, [{"id": "TS-D01", "new_id": "TS-E01", "value": "5000"}])
    ci = load_workbook(copy)["Client Input"]
    ok("A: … with a value typed it is saved under the new ID", r["changed"] == 1 and ci.cell(row, 1).value == "TS-E01"
       and ci.cell(row, 2).value == 5000, (ci.cell(row, 1).value, ci.cell(row, 2).value))
    r = api.apply_check_fixes(copy, [{"id": "TS-E01", "new_id": "TS-D01"}])
    ok("A: re-map back to CONTAINS keeps 5000 (any text fits)", r["changed"] == 1)


def mark_redacted(pdf: Path, day: str = "2026-11-20"):
    """Give a test PDF redact's marker (pypdf – PyMuPDF isn't in the cloud workspace)."""
    from pypdf import PdfReader, PdfWriter
    w = PdfWriter(clone_from=PdfReader(pdf))
    w.add_metadata({"/Keywords": f"redacted-by-compliance-filler {day}"})
    with open(pdf, "wb") as f:
        w.write(f)


def part_c_model(ok):
    import datetime as dt
    ok("C: default export name", model.redacted_export_name("Tender: A/B", dt.date(2026, 11, 23))
       == "Tender_ A_B - redacted 2026-11-23.pdf")
    ok("C: typed rows recognised", model.is_typed({"source": "typed"}) and not model.is_typed({"source": "pdf"})
       and not model.is_typed({}) and not model.is_typed(None))
    row = model.project_row({"category": "c", "document": "D", "source": "typed"})
    ok("C: project_row carries source (default pdf)", row["source"] == "typed"
       and model.project_row({"category": "c", "document": "D"})["source"] == "pdf")


def part_c(ok, td, cfg, p, copy):
    out_dir = Path(td) / "export"
    msg = raises(api.export_redacted, cfg, copy, out_dir / "x")
    ok("C: a PDF without redact's marker is refused", "has no redaction marker" in msg and not out_dir.exists(), msg)
    src = p["client_docs"] / "TEST Client Spec.pdf"
    mark_redacted(src)
    api.run("client", ui=QuietUI(), cfg=cfg, names=["TEST Client Spec"])  # sent again: the marked file
    copy = api.newest_copy(cfg, "TEST Client Spec")
    r = api.export_redacted(cfg, copy, out_dir / "Tender - redacted")
    ok("C: exported as .pdf, a copy (the source stays)", r["pdf"] == out_dir / "Tender - redacted.pdf"
       and r["pdf"].read_bytes() == src.read_bytes() and src.exists(), r)
    rec = r["record"].read_text(encoding="utf-8")
    ok("C: record beside it", r["record"] == out_dir / "Tender - redacted - record.txt", r["record"])
    ok("C: record: redaction date, hash, every call, the exact file, runs", "Redacted on:     2026-11-20" in rec
       and "SHA-256" in rec and rec.count("mock / None") + rec.count("mock / ") >= 2 and "(test" in rec
       and "This exact file (same hash) is what the model read" in rec and "Mapping runs" in rec, rec)
    ok("C: record names what is not exported", "Not exported: the original" in rec and "incoming" in rec)
    ok("C: no removed text / original in the export folder", sorted(x.name for x in out_dir.iterdir())
       == ["Tender - redacted - record.txt", "Tender - redacted.pdf"])
    msg = raises(api.export_redacted, cfg, copy, src)
    ok("C: exporting onto the redacted PDF itself is refused", "is the redacted PDF itself" in msg, msg)
    r2 = api.export_redacted(cfg, copy.parent, out_dir / "folder.pdf", record=False)
    ok("C: a project folder works too; record can be left out", r2["pdf"].exists() and r2["record"] is None)
    hidden = src.with_name("moved.pdf")
    src.rename(hidden)
    msg = raises(api.export_redacted, cfg, copy, out_dir / "y.pdf")
    hidden.rename(src)
    ok("C: a missing redacted PDF is refused", "The redacted PDF isn't there" in msg, msg)
    typed = api.typed_copy(cfg, "Typed 6b", [{"id": "TS-A01", "value": "75", "priority": "Mandatory"}])
    api.finish_project(typed, "Typed 6b", "A. Tester", "test", "Typed 6b", "typed")
    msg = raises(api.export_redacted, cfg, typed, out_dir / "t.pdf")
    ok("C: a typed project is refused – nothing was sent", "typed by hand" in msg and not (out_dir / "t.pdf").exists(), msg)
    return copy


def screens(ok, td, cfg, copy):
    """The screens in the stand-in Tk: A (Client requirements) and C (Export redacted PDF)."""
    wb = load_workbook(copy)  # the newest copy (C mapped the PDF again): one CHECK row for the A screen checks
    ci = wb["Client Input"]
    for r in range(9, 20):
        if ci.cell(r, 1).value == "TS-A02":
            ci.cell(r, 7).value = "CHECK: confidence Medium"
    save_copy(wb, copy)
    app, tg, gm = screens_a(ok, td, cfg, copy)
    sys.modules["tkinter.filedialog"].asksaveasfilename = lambda **k: str(Path(td) / "saved" / k["initialfile"])
    app.show("project")
    tg.CLOCK.run(30)
    rq = app.screens["requirements"]
    ok("C screen: step 1 of a PDF project – Export redacted PDF active", rq.redacted_btn.cget("state") == "normal",
       rq.redacted_btn.cget("state"))
    app.export_redacted(app.project)
    tg.CLOCK.run(30)
    saved = sorted(x.name for x in (Path(td) / "saved").iterdir()) if (Path(td) / "saved").exists() else []
    ok("C screen: PDF + record written where chosen, default name", saved == [
        f"{model.redacted_export_name('TEST Client Spec')[:-4]} - record.txt", model.redacted_export_name("TEST Client Spec")],
       saved)
    typed = next(x for x in api.list_projects(cfg) if x["document"] == "Typed 6b")
    app.set_project(model.project_row(typed))
    app.show("project")
    tg.CLOCK.run(30)
    ok("C screen: a typed project – the button is off", rq.redacted_btn.cget("state") == "disabled",
       rq.redacted_btn.cget("state"))
    infos = []
    app.info = infos.append
    app.export_redacted(app.project)
    ok("C screen: a typed project – the message says nothing was sent", infos == [model.TYPED_NOTHING_SENT], infos)
    ok("C screen: no unexpected window errors", not gm.ERROR_LOG.exists(), gm.ERROR_LOG.read_text(encoding="utf-8")
       if gm.ERROR_LOG.exists() else "")


def screens_a(ok, td, cfg, copy):
    import importlib
    import test_gui_logic as tg
    tg.fake_tkinter()
    for m in [k for k in sys.modules if k.startswith("gui.") and k != "gui.model"]:
        sys.modules.pop(m, None)
    gm = importlib.import_module("gui.main")
    gm.STATE_FILE, gm.ERROR_LOG = Path(td) / "state.json", Path(td) / "gui_errors.log"
    app = gm.App(cfg)
    tg.CLOCK.run(30)
    proj = next(x for x in api.list_projects(cfg) if x["document"] == "TEST Client Spec")
    app.set_project(model.project_row(proj))
    app.show("review")
    tg.CLOCK.run(60)
    rv = app.screens["review"]
    rows = rv.check_table.rows
    heads = [c[1] for c in rv.check_table.columns]
    ok("A screen: the column headings (7b: tick = Done, fewer columns)", heads[:6] == [
        "Done", "Attribute", "Rule", "Requirement ✎", "Up to ✎", "Unit"] and "Value 2 ✎" not in heads, heads)
    ok("A screen: the CHECK row with rule and unit", len(rows) == 1 and rows[0]["attr"] == "TS-A02  Weight"
       and rows[0]["rule"] == "at most" and rows[0]["unit"] == "kg", rows)
    _, _, fields = model.check_form(rows[0]["_row"], None, rv.choices, rv.examples)
    other = next(f for f in fields if f["key"] == "new_id")
    ok("A screen: the Edit form's 'Map to another attribute' holds the Library", other["choices"][0] == model.KEEP_ATTRIBUTE
       and "Battery capacity (mAh)  [TS-E01]" in other["choices"] and other["filter"])
    rv._check_selected(rows[0])
    det = rv.check_detail.cget("text")
    ok("A screen: hint under the table with an example", "rule: at most, unit: kg" in det and "Example –" in det
       and "Up to: not used" in det, det)
    rv._check_edited(rows[0], "new_id", "Battery capacity (mAh)  [TS-E01]")
    ok("A screen: picking a label stores the ID, Rule / Unit follow", rv.check_edits["TS-A02"]["new_id"] == "TS-E01"
       and rows[0]["rule"] == "at least" and rows[0]["unit"] == "mAh" and "Re-mapped" in rv.check_detail.cget("text"),
       (rv.check_edits, rows[0]))
    rv._check_edited(rows[0], "new_id", model.KEEP_ATTRIBUTE)
    ok("A screen: keep this attribute undoes it", "new_id" not in rv.check_edits["TS-A02"] and rows[0]["unit"] == "kg")
    rv.save_checks()
    tg.CLOCK.run(60)
    ok("A screen: ✓ saved, no CHECK rows left", api.check_rows(api.newest_copy(cfg, "TEST Client Spec"))["rows"] == [])
    ok("A screen: no unexpected window errors", not gm.ERROR_LOG.exists(), gm.ERROR_LOG.read_text(encoding="utf-8")
       if gm.ERROR_LOG.exists() else "")
    return app, tg, gm


# ---------------------------------------------------------------- B: choosing the AI model
class FakeResponse:
    def __init__(self, status=200, data=None):
        self.status_code, self._data = status, data or {}

    def json(self):
        return self._data


TAGS = {"models": [
    {"name": "qwen3.5:4b", "size": 3_400_000_000, "details": {"parameter_size": "4.7B", "quantization_level": "Q4_K_M"}},
    {"name": "qwen3:8b", "size": 5_200_000_000, "details": {"parameter_size": "8.2B", "quantization_level": "Q4_K_M"}},
    {"name": "big:14b", "size": 12 * 1024 ** 3, "details": {"parameter_size": "14B"}}]}


def fake_ollama(running: bool = True):
    """Stand in for Ollama's GET /api/tags (no network in the tests)."""
    import providers
    import requests

    def get(url, timeout=None):
        if not running:
            raise requests.ConnectionError("refused")
        assert url.endswith("/api/tags"), url
        return FakeResponse(200, TAGS)
    providers.requests.get = get


def b_cfg(cfg: dict) -> dict:
    """The test config with a local (Ollama) and a cloud profile added."""
    return dict(cfg, profiles=dict(cfg["profiles"], local={"provider": "ollama", "model": "qwen3.5:4b",
                                                           "host": "http://localhost:11434", "pdf_mode": "text"},
                                   openai={"provider": "openai", "model": "gpt-6-luna", "api_key_env": "X"}))


def part_b(ok, td, cfg, p):
    import json as _json
    import requests
    from common import Caller, Doc, profile_tag, resolve_profile
    import providers
    from models_cmd import ai_models
    real_get = requests.get
    bc = b_cfg(cfg)
    name, pc = resolve_profile(bc, "local", "qwen3:8b")
    ok("B: --model replaces the profile's model for the run only", name == "local" and pc["model"] == "qwen3:8b"
       and bc["profiles"]["local"]["model"] == "qwen3.5:4b" and pc["num_ctx" if "num_ctx" in pc else "host"])
    ok("B: the configured model (or none) leaves the profile as it is",
       resolve_profile(bc, "local", "qwen3.5:4b")[1] is bc["profiles"]["local"]
       and resolve_profile(bc, "local")[1] is bc["profiles"]["local"])
    ok("B: the mock profile has no model to choose", "no model to choose" in raises(resolve_profile, bc, "mock", "x"))
    ok("B: run tags name a chosen model", profile_tag(bc, "local", pc) == "local-qwen3-8b"
       and profile_tag(bc, "local", bc["profiles"]["local"]) == "local" and profile_tag(bc, "mock", {}) == "mock")

    # the model id is part of the cache key: a second model of one profile never gets the first one's reply
    pdf = next(p["datasheets"].rglob("TEST Alpha 100.pdf"))  # specs moved it into a brand folder
    mock = {**cfg["profiles"]["mock"], "dir": str(p["mock"])}
    c1 = Caller(cfg, "mock", {**mock, "model": "m-a"}, "specs", refresh=False)
    c2 = Caller(cfg, "mock", {**mock, "model": "m-b"}, "specs", refresh=False)
    doc = Doc(pdf=pdf, text="x")
    _, cached1, f1 = c1.get(pdf, "prompt", {"type": "object"}, doc, True, "[t]")
    _, cached2, f2 = c2.get(pdf, "prompt", {"type": "object"}, doc, True, "[t]")
    _, cached1b, _ = c1.get(pdf, "prompt", {"type": "object"}, doc, True, "[t]")
    ok("B: cache key holds the model – two models, two replies; the same model is cached", f1 != f2 and not cached1
       and not cached2 and cached1b, (f1.name, f2.name))
    ok("B: each cached reply says its model", _json.loads(f1.read_text(encoding="utf-8"))["model"] == "m-a"
       and _json.loads(f2.read_text(encoding="utf-8"))["model"] == "m-b")

    # Ollama's installed models
    fake_ollama(True)
    models, err = providers.ollama_models(bc["profiles"]["local"])
    ok("B: ollama_models lists name, size, parameters", err == "" and [m["name"] for m in models]
       == ["big:14b", "qwen3.5:4b", "qwen3:8b"] and models[2]["params"] == "8.2B" and models[2]["size"] == 5_200_000_000,
       models)
    entries = ai_models(bc)
    ok("B: ai_models – local with its installed models, cloud, no mock", [e["profile"] for e in entries]
       == ["local", "openai"] and len(entries[0]["models"]) == 3 and entries[1]["where"] == "cloud", entries)
    ch = model.ai_model_choices(entries)
    labels = [c["label"] for c in ch]
    ok("B: drop-down – one entry per installed model, 'not validated', size, cloud last", labels == [
        "local – big:14b (14B, 12.0 GB, may not fit) – not validated",
        "local – qwen3.5:4b (4.7B, 3.2 GB) – not validated",
        "local – qwen3:8b (8.2B, 4.8 GB) – not validated",
        "openai – gpt-6-luna (cloud)"], labels)
    ok("B: pick – remembered model, else the configured one", model.pick_ai_choice(ch, "local", "qwen3:8b")["model"]
       == "qwen3:8b" and model.pick_ai_choice(ch, "local", "gone:1b")["model"] == "qwen3.5:4b"
       and model.pick_ai_choice(ch, "nope", None, "openai")["profile"] == "openai")
    res = api.run("models", ui=QuietUI(), cfg=bc)
    ok("B: run.py models returns the same list", [e["profile"] for e in res.value] == ["local", "openai"])
    fake_ollama(False)
    entries = ai_models(bc)
    ch = model.ai_model_choices(entries)
    ok("B: Ollama not running → the configured model only, saying so", [c["label"] for c in ch][0]
       == "local – qwen3.5:4b (Ollama not running) – not validated" and len(ch) == 2 and entries[0]["error"], ch)
    ok("B: not asked yet → configured model, plain", model.ai_model_choices(ai_models(bc, check_local=False))[0]["label"]
       == "local – qwen3.5:4b (local) – not validated")
    fake_ollama(True)
    TAGS["models"] = TAGS["models"][2:]  # only big:14b
    ch = model.ai_model_choices(ai_models(bc))
    ok("B: the configured model not installed is listed as such", "local – qwen3.5:4b (not installed) – not validated"
       in [c["label"] for c in ch], [c["label"] for c in ch])
    requests.get = real_get
    providers.requests.get = real_get

    # specs with a model for the mock profile is refused; the verifier follows the run's model
    ok("B: specs --model on mock refused", "no model to choose" in raises(api.run, "specs", ui=QuietUI(), cfg=cfg,
                                                                          model="x", dry_run=True))
    from verify import Verifier
    ok("B: verifier uses the run's model (no [verify] profile)", Verifier(bc, "local", run_model="qwen3:8b").pcfg["model"]
       == "qwen3:8b")
    bv = dict(bc, verify={"profile": "openai"})
    ok("B: … but a [verify] profile keeps its own model", Verifier(bv, "local", run_model="qwen3:8b").pcfg["model"]
       == "gpt-6-luna")
    from redact import local_llm
    ok("B: redact --llm: a cloud profile is refused", "cloud profile" in raises(local_llm, bc, True, "openai"))
    bx = dict(bc, profiles=dict(bc["profiles"], other={"provider": "someapi", "model": "m"}))
    ok("B: redact --llm: any provider that isn't local is refused", "cloud profile" in raises(local_llm, bx, True, "other"))
    ok("B: redact --llm with another local model", local_llm(bc, True, "local", "qwen3:8b")[1]["model"] == "qwen3:8b")

    # compare and eval: one result per AI model, also two models of one profile
    from common import folder
    import helpers
    root = folder(cfg, "cache") / "local" / "specs"
    root.mkdir(parents=True, exist_ok=True)
    for m, h in (("qwen3.5:4b", "aaa"), ("qwen3:8b", "bbb")):
        (root / f"TEST Alpha 100__{h}__p1.json").write_text(_json.dumps({"profile": "local", "model": m,
                                                                        "raw": helpers.ALPHA_REPLY}), encoding="utf-8")
    from evaluate import _latest_caches
    ok("B: eval reads the newest reply per AI model", sorted(_latest_caches(cfg, "local", "TEST Alpha 100"))
       == ["qwen3.5:4b", "qwen3:8b"])
    res = api.run("compare", ui=QuietUI(), cfg=cfg, model="TEST Alpha 100")
    out = res.file("compare")
    head = ""
    if out:  # 24 Nov: a workbook – one value column per AI model on the Compare sheet
        import openpyxl
        wb = openpyxl.load_workbook(out, read_only=True)
        head = " | ".join(str(v) for row in wb["Compare"].iter_rows(values_only=True) for v in row if v)
        wb.close()
    ok("B: compare – a column per AI model", "local qwen3.5:4b" in head and "local qwen3:8b" in head, head[:300])


def screens_b(ok, td, cfg):
    """The top bar's AI model drop-down in the stand-in Tk."""
    import importlib
    import test_gui_logic as tg
    tg.fake_tkinter()
    for m in [k for k in sys.modules if k.startswith("gui.") and k != "gui.model"]:
        sys.modules.pop(m, None)
    gm = importlib.import_module("gui.main")
    gm.STATE_FILE, gm.ERROR_LOG = Path(td) / "state_b.json", Path(td) / "gui_errors_b.log"
    TAGS["models"] = [
        {"name": "qwen3.5:4b", "size": 3_400_000_000, "details": {"parameter_size": "4.7B"}},
        {"name": "qwen3:8b", "size": 5_200_000_000, "details": {"parameter_size": "8.2B"}}]
    fake_ollama(True)
    bc = b_cfg(cfg)
    app = gm.App(bc)
    tg.CLOCK.run(30)
    vals = app.ai_box.cget("values")
    ok("B screen: every installed local model + cloud, no mock", list(vals) == [
        "local – qwen3.5:4b (4.7B, 3.2 GB) – not validated", "local – qwen3:8b (8.2B, 4.8 GB) – not validated",
        "openai – gpt-6-luna (cloud)"], vals)
    ok("B screen: starts on the default profile's model", app.profile == "mock" or app.ai_choice is not None)
    app.profile_var.set("local – qwen3:8b (8.2B, 4.8 GB) – not validated")
    app.save_state()
    ok("B screen: a non-configured local model → profile local, model passed", app.profile == "local"
       and app.ai_model == "qwen3:8b")
    import json as _json
    st = _json.loads(gm.STATE_FILE.read_text(encoding="utf-8"))
    ok("B screen: remembered (profile + model)", st["profile"] == "local" and st["model"] == "qwen3:8b", st)
    ok("B screen: tooltip says not validated", "not validated" in app.ai_tip.text)
    app.profile_var.set("local – qwen3.5:4b (4.7B, 3.2 GB) – not validated")
    ok("B screen: the configured model → no model option", app.profile == "local" and app.ai_model is None)
    app.profile_var.set("local – qwen3:8b (8.2B, 4.8 GB) – not validated")
    TAGS["models"] = TAGS["models"] + [{"name": "llama3.2:3b", "size": 2_000_000_000, "details": {"parameter_size": "3.2B"}}]
    app.refresh_models()
    tg.CLOCK.run(30)
    ok("B screen: ↻ lists a newly pulled model and keeps the choice", "local – llama3.2:3b (3.2B, 1.9 GB) – not validated"
       in app.ai_box.cget("values") and app.ai_model == "qwen3:8b", (app.ai_box.cget("values"), app.ai_model))
    calls = []
    app.run_command = lambda command, label, on_done=None, **o: calls.append((command, o)) or True
    import gui.screens.products as ps
    ps.messagebox.askyesno = lambda *a, **k: True
    pr = app.screens.get("products") or (app.show("products") or app.screens["products"])
    tg.CLOCK.run(30)
    pr.files = {"new": [Path("x.pdf")], "error": ""}
    try:
        pr.import_new()
    except Exception as e:  # noqa: BLE001 – the check below reports it
        calls.append(("error", str(e)))
    ok("B screen: Import passes the chosen model to specs", calls and calls[-1][0] == "specs"
       and calls[-1][1].get("model") == "qwen3:8b" and calls[-1][1].get("profile") == "local", calls)
    fake_ollama(False)
    app.refresh_models()
    tg.CLOCK.run(30)
    ok("B screen: Ollama stopped → configured model only; the chosen one falls back to it",
       app.ai_box.cget("values")[0] == "local – qwen3.5:4b (Ollama not running) – not validated" and app.ai_model is None)
    ok("B screen: no unexpected window errors", not gm.ERROR_LOG.exists(), gm.ERROR_LOG.read_text(encoding="utf-8")
       if gm.ERROR_LOG.exists() else "")


def main() -> int:
    ok = Checks()
    part_a_model(ok)
    part_c_model(ok)
    with tempfile.TemporaryDirectory() as td:
        p = make_category(Path(td), reviewed=True)
        cfg = api.config(p["config"])
        api.run("specs", ui=QuietUI(), cfg=cfg)
        copy = check_copy(cfg, p)
        part_a_apply(ok, cfg, copy)
        part_a_remap(ok, cfg, copy)
        copy = part_c(ok, td, cfg, p, copy)
        part_b(ok, td, cfg, p)
        try:
            import tkinter  # noqa: F401
            print("note real Tk available – the screens are checked on the laptop (needs a display)")
        except ImportError:
            screens(ok, td, cfg, copy)
            screens_b(ok, td, cfg)
    return ok.done()


if __name__ == "__main__":
    sys.exit(main())
