"""23 Nov: GUI stage 7a – New category in the window.

  check_names / stage_new_category (copies, never moves; redacted PDF → client_docs; typed requirements → a text
  file; refusals), new-category from typed requirements only (mock reply) and its return value, Library reviewed
  (E1) from the window, the screen in the stand-in Tk (form → Create → config read again → category switched →
  Library tab with the review strip → Mark Library reviewed).

  python tests\\test_stage7.py
"""
import json
import shutil
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from helpers import TEMPLATE, Checks, make_pdf  # noqa: E402
from test_new_category import CONFIG, LIBRARY_REPLY, SB75, SPEC, X75  # noqa: E402

import api  # noqa: E402
from gui import model  # noqa: E402
from ui import UserError  # noqa: E402


class QuietUI:
    def __init__(self):
        self.msgs = []

    def message(self, text, end="\n"):
        self.msgs.append(str(text))

    def confirm(self, q):
        return True

    def progress(self, *a):
        pass

    def file(self, *a):
        pass


def raises(fn, *a, **k) -> str:
    try:
        fn(*a, **k)
    except UserError as e:
        return str(e)
    return ""


def setup(d: Path) -> dict:
    (d / "masters" / "template").mkdir(parents=True)
    shutil.copy(TEMPLATE, d / "masters" / "template" / TEMPLATE.name)
    (d / "config.toml").write_text(CONFIG, encoding="utf-8")
    src = d / "elsewhere"
    make_pdf(src / "ALPHA SB75.pdf", SB75)
    make_pdf(src / "BETA X75.pdf", X75)
    make_pdf(src / "Client Spec.pdf", SPEC)
    (src / "old sheet.csv").write_text("Item,Requirement\nScreen size,75 inch\n", encoding="utf-8")
    mock = d / "tests" / "mock"
    mock.mkdir(parents=True)
    for n in ("doccam", "smartboard", "typed-board"):
        (mock / f"{n}.library.json").write_text(json.dumps(LIBRARY_REPLY), encoding="utf-8")
    return {"src": src, "config": d / "config.toml"}


def part_model(ok):
    ok("slug from the name", model.category_slug("Document camera / Visualiser") == "document-camera-visualiser")
    ok("prefix from the short name", model.default_id_prefix("document-camera") == "DC"
       and model.default_id_prefix("smartboard") == "SM" and model.default_id_prefix("") == "")
    p = model.new_category_problems("", "", "", "pdf", [], "", [], [])
    ok("problems: name, prefix, PDF, datasheets", len(p) == 4 and "name" in p[0] and "PDF" in p[2]
       and "datasheet" in p[3], p)
    p = model.new_category_problems("Board", "board", "BO", "typed", [], "one\ntwo", ["x.pdf"], ["board"])
    ok("problems: existing name, too few typed lines", any("already exists" in x for x in p)
       and any("at least 3" in x for x in p), p)
    ok("ready = no problems", model.new_category_problems("Doc cam", "doc-cam", "DC", "pdf", ["a.pdf"], "",
                                                          ["b.pdf"], ["smartboard"]) == [])
    rows = model.datasheet_rows(["C:/x/BenQ RE7505A.pdf", "C:/x/MAXHUB U7530.pdf", "C:/x/BenQ RM7505.pdf"])
    ok("datasheet rows: brand = first word", [r["brand"] for r in rows] == ["BenQ", "MAXHUB", "BenQ"]
       and rows[0]["product"] == "BenQ RE7505A")
    ok("brands note", "3 datasheet(s), 2 brand(s): BenQ, MAXHUB" in model.brands_note(rows))
    import datetime as dt
    ok("export name for typed requirements", model.redacted_export_name("Doc cam - typed requirements",
                                                                        dt.date(2026, 11, 23), text=True)
       == "Doc cam - typed requirements - sent 2026-11-23.txt")
    ok("Library strip texts", "NOT reviewed" in model.library_review_text(False, 3, 0)
       and "reviewed (E1 = Yes). 2 row(s) still flagged by the last check, 1 marked No change needed" in model.library_review_text(True, 2, 1))


def part_backend(ok, d: Path, env: dict):
    from pypdf import PdfReader, PdfWriter
    cfg = api.config(env["config"])
    src = env["src"]
    ok("check_names: defaults", api.new_category_names(cfg, "Document Camera") == ("document-camera",
                                                                                   "Document Camera", "DC"))
    ok("check_names: bad prefix", "ID prefix" in raises(api.new_category_names, cfg, "Doc cam", None, "D1"))
    ok("check_names: bad name", "Category name" in raises(api.new_category_names, cfg, "Doc", "Doc Cam"))
    ok("stage: no requirements refused", "client's requirement PDF, or type" in raises(
        api.stage_new_category, cfg, "Doc cam", datasheets=[src / "ALPHA SB75.pdf"]))
    ok("stage: no datasheet refused", "at least one product datasheet" in raises(
        api.stage_new_category, cfg, "Doc cam", client_pdfs=[src / "Client Spec.pdf"]))
    ok("stage: wrong file type refused, nothing copied", "must be .pdf" in raises(
        api.stage_new_category, cfg, "Doc cam", client_pdfs=[src / "old sheet.csv"],
        datasheets=[src / "ALPHA SB75.pdf"]) and not (d / "inputs" / "datasheets" / "doc-cam").exists())
    # a PDF redact already marked goes straight to client_docs
    marked = src / "Marked Spec.pdf"
    w = PdfWriter(clone_from=PdfReader(src / "Client Spec.pdf"))
    w.add_metadata({"/Keywords": "redacted-by-compliance-filler 2026-11-23"})
    with open(marked, "wb") as f:
        w.write(f)
    st = api.stage_new_category(cfg, "Doc cam", "doccam", client_pdfs=[src / "Client Spec.pdf", marked],
                                datasheets=[src / "ALPHA SB75.pdf", src / "BETA X75.pdf"], reference=[src / "old sheet.csv"])
    base = d / "inputs"
    ok("stage: original → incoming, marked → client_docs", (base / "client_docs/doccam/incoming/Client Spec.pdf").exists()
       and (base / "client_docs/doccam/Marked Spec.pdf").exists() and not (base / "client_docs/doccam/incoming/Marked Spec.pdf").exists())
    ok("stage: datasheets and sheet copied, originals stay", (base / "datasheets/doccam/ALPHA SB75.pdf").exists()
       and (base / "reference/doccam/old sheet.csv").exists() and (src / "ALPHA SB75.pdf").exists())
    ok("stage: returns label, prefix", st["label"] == "Doc cam" and st["prefix"] == "DO" and st["spec_text"] is None, st)
    again = api.stage_new_category(cfg, "Doc cam", "doccam", client_pdfs=[src / "Client Spec.pdf"],
                                   datasheets=[src / "ALPHA SB75.pdf"])
    ok("stage: the same files again are fine (re-run after a No)", again["name"] == "doccam")
    other = src / "x" / "ALPHA SB75.pdf"
    make_pdf(other, X75)
    ok("stage: a different file with the same name is refused", "different file with this name" in raises(
        api.stage_new_category, cfg, "Doc cam", "doccam", client_pdfs=[src / "Client Spec.pdf"], datasheets=[other]))

    # typed requirements only → new-category with the mock reply
    typed = "Screen size: at least 75 inch\nContrast ratio 3000:1\nWi-Fi 6 or higher\nSpeakers: at least 2 x 15 W"
    st = api.stage_new_category(cfg, "Typed board", client_pdfs=[], datasheets=[src / "ALPHA SB75.pdf",
                                                                                  src / "BETA X75.pdf"], typed_text=typed)
    ok("stage: typed → '<label> - typed requirements.txt'", st["spec_text"].name == "Typed board - typed requirements.txt"
       and st["spec_text"].read_text(encoding="utf-8").startswith("Screen size: at least 75") and st["name"] == "typed-board",
       st)
    ui = QuietUI()
    res = api.run("new-category", ui=ui, cfg=cfg, name=st["name"], label=st["label"], prefix=st["prefix"],
                  spec_text=str(st["spec_text"]))
    v = res.value or {}
    ok("new-category from typed requirements only: master + config", v.get("category") == "typed-board"
       and Path(v["workbook"]).exists() and v["rows"] > 0, (v, ui.msgs[-6:]))
    sent = (d / "outputs" / "logs" / "new-category" / "typed-board.txt").read_text(encoding="utf-8")
    ok("the typed lines go to the model as client specification 1", "CLIENT SPECIFICATION 1" in sent
       and "Wi-Fi 6 or higher" in sent)
    cfg = api.config(env["config"])
    ok("config.toml has the category", "typed-board" in cfg["categories"])
    lib = api.library_flags(cfg, "typed-board")
    ok("Library E1 = No after the draft", lib["reviewed"] is False)
    r = api.set_library_reviewed(cfg, True, "typed-board")
    ok("Mark reviewed: E1 = Yes, history copy", r["changed"] and r["history"] and Path(r["history"]).exists()
       and api.library_flags(cfg, "typed-board")["reviewed"] is True, r)
    r = api.set_library_reviewed(cfg, True, "typed-board")
    ok("Mark reviewed twice: nothing saved", r["changed"] is False and r["history"] is None)
    # the requirements given in New category → a project (user, 23 Nov)
    docs = api.unmapped_documents(cfg, "typed-board")
    ok("offer: the typed requirements are a client document without a project", [(x["name"], x["source"]) for x in docs]
       == [("Typed board - typed requirements", "text")], docs)
    import openpyxl
    _wb = openpyxl.load_workbook(v["workbook"], read_only=True)  # closed: Windows can't delete an open file (24 Nov)
    sid = next(r[0] for r in _wb["Library"].iter_rows(min_row=4, max_col=3, values_only=True) if r[2] == "Screen size")
    _wb.close()
    (d / "tests" / "mock" / "Typed board - typed requirements.json").write_text(json.dumps({
        "reference_model": "", "no_requirements": False, "rows": [
            {"id": sid, "value": "75", "value2": "", "priority": "Mandatory",
             "client_wording": "Screen size: at least 75 inch", "confidence": "High", "note": ""}]}), encoding="utf-8")
    res = api.run("client", ui=QuietUI(), cfg=cfg, category="typed-board", names=[docs[0]["name"]])
    copies = res.value.get("copies") or []
    ok("client maps the typed requirements (text, no PDF)", len(copies) == 1, res.value)
    if copies:
        from project import finish_project
        finish_project(copies[-1], "Typed board", "A. Tester", "typed-board", docs[0]["name"], "text")
        req = api.requirements(copies[-1])
        rows = req["rows"] if isinstance(req, dict) else req
        ok("… the requirement is in the copy, wording checked against the typed text",
           any(r["id"] == sid and str(r.get("value")).startswith("75") and not r.get("flags") for r in rows), rows[:2])
        ok("offer: nothing left once the project exists", api.unmapped_documents(cfg, "typed-board") == [])
        out = api.export_redacted(cfg, copies[-1], d / "export" / "sent")
        rec = out["record"].read_text(encoding="utf-8")
        ok("export of a typed project = the text that was sent (.txt) + record", out["pdf"].suffix == ".txt"
           and out["pdf"].read_text(encoding="utf-8").startswith("Screen size") and "Sent as typed:" in rec
           and "not redacted" in rec, rec[:400])
    lock = Path(v["workbook"]).with_name("~$" + Path(v["workbook"]).name)
    lock.write_text("x")
    ok("Mark reviewed refused while open in Excel", "open" in raises(api.set_library_reviewed, cfg, False,
                                                                     "typed-board").lower())
    lock.unlink()
    return cfg


def part_screen(ok, d: Path, env: dict):
    import importlib
    import test_gui_logic as tg
    tg.fake_tkinter()
    for m in [k for k in sys.modules if k.startswith("gui.") and k != "gui.model"]:
        sys.modules.pop(m, None)
    gm = importlib.import_module("gui.main")
    gm.STATE_FILE, gm.ERROR_LOG = d / "state.json", d / "gui_errors.log"
    cfg = api.config(env["config"])
    app = gm.App(cfg)
    tg.CLOCK.run(30)
    infos = []
    app.info = infos.append
    app.cat_var.set(model.NEW_CATEGORY)
    app._category_chosen()
    nc = app.screens.get("new_category")
    ok("top bar New category… opens the screen", app.shown == "new_category" and nc is not None)
    ok("Create is off until the form is complete", nc.go_btn.cget("state") == "disabled"
       and "Still needed" in nc.go_note.cget("text"), nc.go_note.cget("text"))
    nc.label.set("Smart board")
    ok("short name and prefix filled in from the name", nc.name.get() == "smart-board" and nc.prefix.get() == "SB",
       (nc.name.get(), nc.prefix.get()))
    nc.name.set("smartboard")
    ok("typed short name kept, prefix follows", nc.name.get() == "smartboard" and nc.prefix.get() == "SM")
    nc.prefix.set("SX")
    nc.label.set("Smart boards")
    ok("typed prefix kept when the name changes", nc.prefix.get() == "SX" and nc.name.get() == "smartboard")
    nc.prefix.set("SB")
    src = env["src"]
    nc.pdfs = [str(src / "Client Spec.pdf")]
    nc.sheets = [str(src / "ALPHA SB75.pdf"), str(src / "BETA X75.pdf")]
    nc._update()
    ok("datasheet table + brands", len(nc.sheet_table.rows) == 2 and "2 brand(s): ALPHA, BETA" in nc.sheet_note.cget("text"),
       nc.sheet_note.cget("text"))
    ok("ready", nc.go_btn.cget("state") == "normal" and nc.go_note.cget("text").startswith("Ready"),
       nc.go_note.cget("text"))
    # the original PDF must be redacted: redact needs PyMuPDF (not in the cloud workspace) – use an already redacted one
    nc.pdfs = [str(src / "Marked Spec.pdf")]
    (d / "tests" / "mock" / "smartboard.library.json").write_text(json.dumps(LIBRARY_REPLY), encoding="utf-8")
    nc.create()
    tg.CLOCK.run(80)
    ok("created: config read again, category switched", app.category == "smartboard"
       and "smartboard" in app.cfg["categories"] and "smartboard" in app.cat_box.cget("values"),
       (app.category, list(app.cfg.get("categories", {})), app.screen_log if hasattr(app, "screen_log") else ""))
    ok("created: next steps shown", any("is set up" in x and "Mark Library reviewed" in x for x in infos), infos)
    ok("created: Library tab open", app.shown == "review" and app.current == "library")
    ok("created: the form is empty again", nc.label.get() == "" and nc.sheets == [])
    tg.CLOCK.run(40)
    rv = app.screens["review"]
    ok("Library strip: not reviewed, button on", "NOT reviewed" in rv.gate_text.cget("text")
       and rv.mark_btn.cget("state") == "normal", rv.gate_text.cget("text"))
    import gui.screens.review as rs
    rs.messagebox.askyesno = lambda *a, **k: True
    offers = []
    gm.widgets.ProjectOfferDialog = lambda parent, docs, prepared, on_create: offers.append(((docs, prepared, on_create),))
    rv.mark_reviewed()
    tg.CLOCK.run(60)
    ok("Mark Library reviewed → E1 = Yes, strip green, button off", api.library_flags(app.cfg, "smartboard")["reviewed"]
       and rv.mark_btn.cget("state") == "disabled" and "Library reviewed" in rv.gate_text.cget("text"),
       rv.gate_text.cget("text"))
    ok("after Mark reviewed: the project offer comes up", bool(offers) and offers[-1][0][0][0]["name"] == "Marked Spec",
       offers)
    lib = api.library_flags(app.cfg, "smartboard")
    import openpyxl
    _wb = openpyxl.load_workbook(lib["workbook"], read_only=True)  # closed: Windows can't delete an open file (24 Nov)
    sid = next(r[0] for r in _wb["Library"].iter_rows(min_row=4, max_col=3, values_only=True) if r[2] == "Screen size")
    _wb.close()
    (d / "tests" / "mock" / "Marked Spec.json").write_text(json.dumps({
        "reference_model": "", "no_requirements": False, "rows": [
            {"id": sid, "value": "75", "value2": "", "priority": "Mandatory",
             "client_wording": "Screen size: minimum 75 inch", "confidence": "High", "note": ""}]}), encoding="utf-8")
    docs, prepared, on_create = offers[-1][0]
    ok("offer: project name without the typed suffix", gm.widgets.project_name_for("Doc cam - typed requirements")
       == "Doc cam" and gm.widgets.project_name_for("Marked Spec") == "Marked Spec")
    on_create(docs[0], "Smart project", "A. Tester")
    tg.CLOCK.run(80)
    ok("Create project → the project is open on step 2", app.project is not None
       and app.project.get("document") == "Marked Spec" and app.shown == "products", (app.project, app.shown))
    ok("no unexpected window errors", not gm.ERROR_LOG.exists(), gm.ERROR_LOG.read_text(encoding="utf-8")
       if gm.ERROR_LOG.exists() else "")


def main() -> int:
    ok = Checks()
    part_model(ok)
    with tempfile.TemporaryDirectory() as td:
        d = Path(td)
        env = setup(d)
        part_backend(ok, d, env)
        try:
            import tkinter  # noqa: F401
            print("note real Tk available – the screen is checked on the laptop (needs a display)")
        except ImportError:
            part_screen(ok, d, env)
    return ok.done()


if __name__ == "__main__":
    sys.exit(main())
