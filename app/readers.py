"""Read-only views of the workbooks, for the GUI (GUI plan stage 1, 16 Nov).

    import api
    api.products(cfg)                  # Products + each product's spec values (filters on the Products screen)
    api.pending_specs(cfg)             # Product Specs rows a person still has to check (Review screen)
    api.check_rows(copy)               # Client Input rows marked CHECK: in a client copy
    api.library_flags(cfg)             # Library rows the script flagged (columns K–N)
    api.list_projects(cfg)             # one entry per client document (Start screen)
    api.category_status(cfg)           # Library reviewed?, attributes, products, rows to review (top bar)
    api.datasheet_files(cfg)           # datasheet PDFs in the category's folder, new or imported (Products screen)
    api.average_cost(cfg, "openai")    # what a datasheet has cost so far with that AI model (usage.csv)

Nothing here saves a workbook – changes go through apply.py or the commands. `category` = a name from
config.toml (None = default_category). Values come back as they are stored in the cells (formulas are
not calculated), so counts that the sheet works out with formulas are worked out here again.
"""
import datetime as dt
import json
import re
import warnings
from pathlib import Path

import openpyxl

from common import resolve_category
from prompts import read_library
from workbook import Table, library_reviewed

CI_FIRST, CI_LAST = 9, 208           # Client Input requirement rows
LIB_FIRST, LIB_LAST = 4, 153         # Library rows
CHECK_PREFIX = "CHECK:"


def _t(v) -> str:
    return "" if v is None else str(v).strip()


def open_workbook(path: Path, read_only: bool = False):
    """Plain openpyxl, for reading only (D15 is about saving: these workbooks are never saved)."""
    with warnings.catch_warnings():
        warnings.filterwarnings("ignore", message=".*extension is not supported.*")
        return openpyxl.load_workbook(path, read_only=read_only)


def reviewed(review) -> bool:
    """A spec row counts as checked when Review is OK, Auto or Auto (config) – as Products → Not reviewed counts."""
    r = _t(review).casefold()
    return r == "ok" or r.startswith("auto")


def split_list(text: str, sep: str = ";") -> list[str]:
    """'a; b (x; y); c' → ['a', 'b (x; y)', 'c'] – separators inside brackets are part of the item."""
    out, depth, cur = [], 0, ""
    for ch in text or "":
        depth += ch in "([{"
        depth -= ch in ")]}" and depth > 0
        if ch == sep and depth == 0:
            out.append(cur.strip())
            cur = ""
        else:
            cur += ch
    out.append(cur.strip())
    return [x for x in out if x]


def reason_group(reason: str) -> str:
    """The kind of a review reason, for grouping rows on the Review screen: the details (keyword lists in
    brackets, values after a colon or dash, the words a check found) are dropped.
        'wrong attribute? the quote has none of the keywords (a; b)' → 'wrong attribute? the quote has none of the keywords'
        'verifier: mismatch – says 65' → 'verifier'"""
    s = re.sub(r"\s*\([^)]*\)", "", reason or "").strip()
    s = re.split(r"\s+[–—-]\s+|:", s, maxsplit=1)[0].strip()
    s = re.sub(r"\b(mentions|returned)\b.*$", r"\1 …", s)
    return s or "(no reason given)"


def _attributes(wb) -> dict:
    """id → Attribute (Library order kept)."""
    try:
        return {a.id: a for a in read_library(wb)[1]}
    except ValueError:
        return {}


# ---------------------------------------------------------------- Products screen
def products(cfg: dict, category: str | None = None) -> dict:
    """Every product of the category's master with its spec values, for the Products screen's table and filters.

    {"workbook": Path, "category": name, "library_reviewed": bool,
     "attributes": [{"id", "section", "name", "unit", "check"}],
     "products": [{"model", "brand", "configuration", "datasheet", "date_checked", "notes",
                   "spec_rows", "not_reviewed", "values": {id: value}}]}"""
    cat = resolve_category(cfg, category)
    wb = open_workbook(cat["workbook"])
    attrs = _attributes(wb)
    specs, prods = Table(wb, "tblSpecs"), Table(wb, "tblProducts")
    values, rows, unrev = {}, {}, {}
    for m, i, v, rv in zip(specs.values("Model"), specs.values("ID"), specs.values("Value"), specs.values("Review")):
        model = _t(m).casefold()
        if not model:
            continue
        rows[model] = rows.get(model, 0) + 1
        unrev[model] = unrev.get(model, 0) + (not reviewed(rv))
        if _t(i):
            values.setdefault(model, {}).setdefault(_t(i).upper(), v)  # the first row of an ID is the one used
    col = {h: prods.values(h) if h in prods.col else [None] * len(prods.values("Model"))
           for h in ("Model", "Brand", "Configuration", "Datasheet", "Date checked", "Notes")}
    out = []
    for k, m in enumerate(col["Model"]):
        model = _t(m)
        if not model:
            continue
        d = col["Date checked"][k]
        out.append({"model": model, "brand": _t(col["Brand"][k]), "configuration": _t(col["Configuration"][k]),
                    "datasheet": _t(col["Datasheet"][k]),
                    "date_checked": d.date() if isinstance(d, dt.datetime) else d,
                    "notes": _t(col["Notes"][k]), "spec_rows": rows.get(model.casefold(), 0),
                    "not_reviewed": unrev.get(model.casefold(), 0), "values": values.get(model.casefold(), {})})
    try:
        label = read_library(wb)[0]
    except ValueError:
        label = ""
    return {"workbook": cat["workbook"], "category": cat["name"], "label": label, "library_reviewed": library_reviewed(wb),
            "attributes": [{"id": a.id, "section": a.section, "name": a.name, "unit": a.unit, "check": a.check}
                           for a in attrs.values()],
            "products": out}


def category_status(cfg: dict, category: str | None = None) -> dict:
    """What the top bar and the Start screen's categories table show about one category (17 Nov, GUI stage 2).

    {"category", "label", "workbook", "exists", "library_reviewed", "attributes", "products", "rows_to_review",
     "error": text when the master can't be read}"""
    cat = resolve_category(cfg, category)
    out = {"category": cat["name"], "label": cat["name"].capitalize(), "workbook": cat["workbook"],
           "exists": cat["workbook"].exists(), "library_reviewed": False, "attributes": 0, "products": 0,
           "rows_to_review": 0, "error": ""}
    if not out["exists"]:
        out["error"] = f"master not found: {cat['workbook'].name}"
        return out
    try:
        p = products(cfg, cat["name"])
    except Exception as e:  # open in Excel with a lock, damaged … – the window must still start
        out["error"] = f"can't read {cat['workbook'].name}: {e}"
        return out
    out.update(label=p["label"] or out["label"], library_reviewed=p["library_reviewed"], attributes=len(p["attributes"]),
               products=len(p["products"]), rows_to_review=sum(d["not_reviewed"] for d in p["products"]))
    return out


def datasheet_files(cfg: dict, category: str | None = None, imported_models=None) -> dict:
    """The datasheet PDFs in the category's folder (brand subfolders included, processed\\ not) and whether each
    is already a product in the master. imported_models: the Products names, if already read.

    {"folder": Path, "files": [{"path", "model", "folder": brand subfolder or "", "imported": bool}],
     "new": [those not imported], "error": text (e.g. the same name in two folders)}"""
    from common import datasheet_pdfs
    from ui import UserError
    cat = resolve_category(cfg, category)
    out = {"folder": cat["datasheets"], "files": [], "new": [], "error": ""}
    if imported_models is None:
        try:
            imported_models = [p["model"] for p in products(cfg, cat["name"])["products"]]
        except Exception as e:
            out["error"] = f"can't read the master: {e}"
            imported_models = []
    have = {m.casefold() for m in imported_models}
    try:
        pdfs = datasheet_pdfs(cat["datasheets"], cat["processed"])
    except UserError as e:
        out["error"] = str(e)
        return out
    for p in pdfs:
        rel = p.parent.relative_to(cat["datasheets"])
        f = {"path": p, "model": p.stem.strip(), "folder": "" if str(rel) == "." else str(rel),
             "imported": p.stem.strip().casefold() in have}
        out["files"].append(f)
        if not f["imported"]:
            out["new"].append(f)
    return out


def datasheet_path(cfg: dict, model: str, category: str | None = None) -> Path | None:
    """The PDF a product was imported from (datasheets folder, brand subfolders or processed\\)."""
    from common import find_datasheet
    return find_datasheet(resolve_category(cfg, category), model)


def average_cost(cfg: dict, profile: str, task: str = "specs", model: str | None = None) -> dict:
    """Average cost and time per call of one task with a profile's current model (or `model`, 6b), from
    outputs\\logs\\usage.csv. {"calls": n, "cost": US$ per call or None, "seconds": per call or None}"""
    import csv
    from common import folder
    model = model or str(cfg.get("profiles", {}).get(profile, {}).get("model", ""))
    path = folder(cfg, "logs") / "usage.csv"
    costs, secs = [], []
    try:
        with open(path, encoding="utf-8-sig", newline="") as f:
            for row in csv.DictReader(f):
                if row.get("task") == task and row.get("profile") == profile and row.get("model") == model:
                    try:
                        costs.append(float(row.get("cost_usd") or 0))
                        secs.append(float(row.get("seconds") or 0))
                    except ValueError:
                        pass
    except OSError:
        pass
    n = len(costs)
    return {"calls": n, "cost": sum(costs) / n if n else None, "seconds": sum(secs) / n if n else None}


# ---------------------------------------------------------------- Review screen: Product specs
def pending_specs(cfg: dict, category: str | None = None) -> dict:
    """Product Specs rows still to check (Review Pending or empty), in sheet order.

    {"workbook": Path, "rows": [{"row", "model", "id", "attribute", "check", "unit", "value", "source", "quote",
                                 "review", "why", "reasons": [...], "groups": [...]}]}
    "groups" = reason_group() of each reason; a row with several reasons is in several groups. "quote" is
    empty for rows imported before the Quote column (16 Nov) and for masters without it."""
    cat = resolve_category(cfg, category)
    wb = open_workbook(cat["workbook"])
    attrs = _attributes(wb)
    t = Table(wb, "tblSpecs")
    get = {h: (t.values(h) if h in t.col else None) for h in
           ("Model", "ID", "Value", "Source", "Review", "Quote", "Why it needs checking")}
    out = []
    for k, m in enumerate(get["Model"]):
        if not _t(m) or reviewed(get["Review"][k]):
            continue
        rid = _t(get["ID"][k]).upper()
        a = attrs.get(rid)
        why = _t(get["Why it needs checking"][k]) if get["Why it needs checking"] else ""
        reasons = split_list(why)
        out.append({"row": t.hdr_row + 1 + k, "model": _t(m), "id": rid, "attribute": a.name if a else "",
                    "check": a.check if a else "", "unit": a.unit if a else "", "value": get["Value"][k],
                    "source": _t(get["Source"][k]), "quote": _t(get["Quote"][k]) if get["Quote"] else "",
                    "review": _t(get["Review"][k]), "why": why, "reasons": reasons,
                    "groups": [reason_group(x) for x in reasons] or ["(no reason recorded)"]})
    return {"workbook": cat["workbook"], "rows": out}


# ---------------------------------------------------------------- Review screen: Client requirements
def split_note(note: str) -> tuple[list[str], str]:
    """Client Input column G: 'CHECK: a; b | the model's note' → (['a', 'b'], "the model's note")."""
    s = _t(note)
    if not s.upper().startswith(CHECK_PREFIX):
        return [], s
    s = s[len(CHECK_PREFIX):].strip()
    flags, _, rest = s.partition(" | ")
    return split_list(flags), rest.strip()


def check_rows(copy: Path) -> dict:
    """The rows of a client copy's Client Input that are marked CHECK: (and the Reference model note in D7).

    {"copy": Path, "reference_model": B7, "reference_note": D7 when it says CHECK, "rows": [{"row", "id",
     "attribute", "check", "unit", "value", "value2", "priority", "wording", "confidence", "flags": [...],
     "note": the model's note}]}"""
    copy = Path(copy)
    wb = open_workbook(copy)
    attrs = _attributes(wb)
    ci = wb["Client Input"]
    rows = []
    for r in range(CI_FIRST, CI_LAST + 1):
        rid = _t(ci.cell(r, 1).value).upper()
        flags, note = split_note(ci.cell(r, 7).value)
        if not rid or not flags:
            continue
        a = attrs.get(rid)
        rows.append({"row": r, "id": rid, "attribute": a.name if a else ("(new requirement)" if rid.startswith("NEW-") else ""),
                     "check": a.check if a else "", "unit": a.unit if a else "",
                     "value": ci.cell(r, 2).value, "value2": ci.cell(r, 3).value, "priority": _t(ci.cell(r, 4).value),
                     "wording": _t(ci.cell(r, 5).value), "confidence": _t(ci.cell(r, 6).value),
                     "flags": flags, "note": note})
    ref_note = _t(ci["D7"].value)
    return {"copy": copy, "reference_model": _t(ci["B7"].value),
            "reference_note": ref_note if ref_note.upper().startswith(CHECK_PREFIX) else "", "rows": rows}


# ---------------------------------------------------------------- Review screen: Library
def library_flags(cfg: dict, category: str | None = None) -> dict:
    """Library rows with a flag (K) or a suggested fix (M), as `run.py library` last wrote them.

    {"workbook": Path, "reviewed": E1 = Yes, "rows": [{"row", "id", "section", "attribute", "unit", "check",
     "priority", "keywords", "exclude", "look_for", "mapping", "flags": [...], "origin": L, "fix": M,
     "apply": N = Yes, "keep": N = Keep (19 Nov – kept as it is; the window hides these rows)}]}"""
    cat = resolve_category(cfg, category)
    wb = open_workbook(cat["workbook"])
    ws = wb["Library"]
    out = []
    for r in range(LIB_FIRST, LIB_LAST + 1):
        rid = _t(ws.cell(r, 1).value).upper()
        k, m = _t(ws.cell(r, 11).value), _t(ws.cell(r, 13).value)
        if not rid or not (k or m):
            continue
        flags = k[len(CHECK_PREFIX):].strip() if k.upper().startswith(CHECK_PREFIX) else k
        out.append({"row": r, "id": rid, "section": _t(ws.cell(r, 2).value), "attribute": _t(ws.cell(r, 3).value),
                    "unit": _t(ws.cell(r, 4).value), "check": _t(ws.cell(r, 5).value).upper(),
                    "priority": _t(ws.cell(r, 6).value), "keywords": _t(ws.cell(r, 8).value),
                    "exclude": _t(ws.cell(r, 9).value), "look_for": _t(ws.cell(r, 7).value),
                    "mapping": _t(ws.cell(r, 10).value),
                    "flags": [x.strip() for x in flags.split(" | ") if x.strip()],
                    "origin": _t(ws.cell(r, 12).value), "fix": m,
                    "apply": _t(ws.cell(r, 14).value).casefold() == "yes",
                    "keep": _t(ws.cell(r, 14).value).casefold() == "keep"})
    return {"workbook": cat["workbook"], "reviewed": library_reviewed(wb), "rows": out}


# ---------------------------------------------------------------- Start screen: previous projects
def newest_copy(cfg: dict, document: str, category: str | None = None) -> Path | None:
    """The current (newest) client copy of a client document (PDF name without .pdf), or None."""
    from client_cmd import client_copies, client_dir
    found = client_copies(client_dir(cfg, resolve_category(cfg, category)), document.removesuffix(".pdf"))
    return found[-1] if found else None


def _copy_summary(copy: Path) -> dict:
    """What the Start screen shows about one client copy – read-only mode, a few cells only."""
    wb = open_workbook(copy, read_only=True)
    try:
        ci = wb["Client Input"]
        b3_b6 = [r[0] for r in ci.iter_rows(min_row=3, max_row=6, min_col=2, max_col=2, values_only=True)]
        head = dict(zip(("B3", "B4", "B5", "B6"), b3_b6))
        n_req = n_check = 0
        for rid, *_, note in ci.iter_rows(min_row=CI_FIRST, max_row=CI_LAST, min_col=1, max_col=7, values_only=True):
            if _t(rid):
                n_req += 1
                n_check += _t(note).upper().startswith(CHECK_PREFIX)
        chosen = []
        if "Compliance" in wb.sheetnames:
            from workbook import PRODUCT_SLOTS
            from openpyxl.utils import column_index_from_string as ci_
            row3 = next(wb["Compliance"].iter_rows(min_row=3, max_row=3, max_col=ci_("AQ"), values_only=True), ())
            chosen = [_t(row3[ci_(v) - 1]) for v, _, _ in PRODUCT_SLOTS if ci_(v) <= len(row3) and _t(row3[ci_(v) - 1])]
        ranked = False
        if "Ranking" in wb.sheetnames:
            first = next(wb["Ranking"].iter_rows(min_row=5, max_row=5, max_col=2, values_only=True), ())
            ranked = any(_t(x) for x in first)
    finally:
        wb.close()
    return {"project": _t(head.get("B3")), "prepared_by": _t(head.get("B6")), "requirements": n_req,
            "check_rows": n_check, "chosen": chosen, "ranked": ranked}


def stage_text(p: dict) -> str:
    """Where a project stands, in the words the Start screen shows."""
    if not p["requirements"]:
        return "No requirements mapped"
    checks = f"{p['check_rows']} requirement(s) to check" if p["check_rows"] else ""
    if p["report"]:
        done = "Ranked – client report written"
    elif p["ranked"]:
        done = "Ranked"
    elif p["chosen"]:
        done = f"{len(p['chosen'])} product(s) chosen"
    else:
        return checks or "Ready to rank"
    return f"{done} · {checks}" if checks else done


def list_projects(cfg: dict) -> list[dict]:
    """One entry per client document of every category (outputs\\clients\\<category>\\<PDF name>\\), newest first.

    [{"category", "document", "folder", "copy": newest copy, "copies": n, "modified": datetime, "project": B3,
      "prepared_by": B6, "requirements": n, "check_rows": n, "chosen": [Compliance row 3], "ranked": bool,
      "report": newest client report or None, "stage": text, "error": text if the copy can't be read}]
    A project.json in the folder (GUI plan item 6, not built yet) adds or overrides fields."""
    from client_cmd import client_copies, client_dir, is_client_copy
    out = []
    for name in cfg.get("categories", {}):
        base = client_dir(cfg, resolve_category(cfg, name))
        if not base.exists():
            continue
        for folder in sorted(d for d in base.iterdir() if d.is_dir()):
            copies = client_copies(base, folder.name)
            copies = [c for c in copies if c.parent == folder]
            if not copies:
                continue
            copy = copies[-1]
            reports = sorted((p for p in folder.glob("*_report_*.xlsx") if not p.name.startswith("~$")),
                             key=lambda p: p.stat().st_mtime)
            p = {"category": name, "document": folder.name, "folder": folder, "copy": copy, "copies": len(copies),
                 "modified": dt.datetime.fromtimestamp(max(c.stat().st_mtime for c in copies + reports)),
                 "report": reports[-1] if reports and reports[-1].stat().st_mtime >= copy.stat().st_mtime else None,
                 "error": ""}
            try:
                p.update(_copy_summary(copy))
            except Exception as e:  # a damaged or foreign file must not hide the other projects
                p.update({"project": "", "prepared_by": "", "requirements": 0, "check_rows": 0, "chosen": [],
                          "ranked": False, "error": f"can't read {copy.name}: {e}"})
            pj = folder / "project.json"
            if pj.exists():
                try:
                    p.update({k: v for k, v in json.loads(pj.read_text(encoding="utf-8")).items() if k not in ("copy", "folder")})
                except (OSError, ValueError) as e:
                    p["error"] = f"project.json unreadable: {e}"
            p["stage"] = "Can't read the copy" if p["error"] else stage_text(p)
            out.append(p)
    out.sort(key=lambda p: p["modified"], reverse=True)
    return out


# ---------------------------------------------------------------- step 1: the open project's requirements (19 Nov)
def requirements(copy: Path) -> dict:
    """Every requirement in a client copy's Client Input, for the step 1 view and the export.

    {"copy", "document" (B4 without .pdf, or the folder), "project" (B3), "prepared_by" (B6), "date" (B5),
     "category_label" (Library B1), "source": "typed" | "pdf" (project.json; a copy without one = pdf),
     "info": project.json, "rows": [{"row", "id", "attribute", "unit", "check", "rule", "value", "value2",
     "priority" (as typed – empty = the Library's), "priority_shown", "wording", "note", "flags", "typed_value",
     "typed_value2"}]}"""
    from project import RULE_WORDS, read_project
    copy = Path(copy)
    wb = open_workbook(copy)
    attrs = _attributes(wb)
    try:
        label = read_library(wb)[0]
    except ValueError:
        label = ""
    ci = wb["Client Input"]
    rows = []
    for r in range(CI_FIRST, CI_LAST + 1):
        rid = _t(ci.cell(r, 1).value).upper()
        if not rid:
            continue
        a = attrs.get(rid)
        flags, note = split_note(ci.cell(r, 7).value)
        pri = _t(ci.cell(r, 4).value)
        default = a.priority if a else ""
        v, v2 = ci.cell(r, 2).value, ci.cell(r, 3).value
        rows.append({"row": r, "id": rid,
                     "attribute": a.name if a else ("(new requirement)" if rid.startswith("NEW-") else "(not in the Library)"),
                     "unit": a.unit if a else "", "check": a.check if a else "",
                     "rule": RULE_WORDS.get(a.check, a.check) if a else "",
                     "value": "" if v is None else v, "value2": "" if v2 is None else v2, "priority": pri,
                     "priority_shown": pri or (f"{default} (Library)" if default else ""),
                     "wording": _t(ci.cell(r, 5).value), "note": note, "flags": flags,
                     "typed_value": _cell_text(v), "typed_value2": _cell_text(v2)})
    info = read_project(copy.parent)
    doc = _t(ci["B4"].value).removesuffix(".pdf") if _t(ci["B4"].value) and not _t(ci["B4"].value).startswith("(") \
        else copy.parent.name
    b5 = ci["B5"].value
    return {"copy": copy, "document": doc, "project": _t(ci["B3"].value), "prepared_by": _t(ci["B6"].value),
            "date": b5.date() if isinstance(b5, dt.datetime) else b5, "category_label": label,
            "source": info.get("source") or "pdf", "info": info, "rows": rows}


def _cell_text(v) -> str:
    """A stored value as the typed table shows it again (75.0 → '75')."""
    if v is None:
        return ""
    if isinstance(v, float) and v.is_integer():
        return str(int(v))
    return str(v)


def copy_models(copy: Path) -> list[str]:
    """The products in a client copy's Products table (what `rank` can rank)."""
    wb = open_workbook(Path(copy))
    return [_t(m) for m in Table(wb, "tblProducts").values("Model") if _t(m)]


# ---------------------------------------------------------------- stage 6: the Rank screen
RANK_CSV_RE = re.compile(r"Full list:\s*(\S+?_ranking\.csv)")


def _items(text) -> list[str]:
    return [x.strip() for x in _t(text).split(";") if x.strip()]


def _int(v) -> int:
    try:
        return int(float(v))
    except (TypeError, ValueError):
        return 0


def _score(v):
    try:
        return float(v) if _t(v) != "" else None
    except (TypeError, ValueError):
        return None


def _ranked_row(get) -> dict:
    """One product of a ranking, from the CSV or the Ranking sheet (get(column heading) → value), with the keys
    `rank` returns in value["ranked"]."""
    return {"rank": _int(get("Rank")), "model": _t(get("Model")), "brand": _t(get("Brand")), "score": _score(get("Score")),
            "status": _t(get("Status")), "mand_fails": _int(get("Mandatory FAILS")),
            "mand_fail_items": _items(get("Mandatory failed items")),
            "mand_ns": _int(get("Mandatory NOT STATED / CLARIFY")), "fails": _int(get("All FAILS")),
            "not_stated": _int(get("All NOT STATED")), "review": _int(get("To review")),
            "unreviewed": _int(get("Spec rows not reviewed")), "slot": _t(get("In Compliance")),
            "ns_items": _items(get("Not stated items") or get("Not stated items (follow up)")),
            "fail_items": _items(get("Failed items"))}


def rank_results(cfg: dict, copy: Path) -> dict:
    """The last ranking of a client copy, so an already-ranked project shows without running `rank` again.

    Read from the full ranking CSV named in the copy's Ranking A3 (every product); if that file is gone, from
    the Ranking sheet (the top N only – "complete" False). {"copy", "ranked": [...], "complete", "csv",
    "ranked_at": datetime or None, "order": Settings B33, "chosen": Compliance row 3, "report": the newest client
    report written after the copy was last saved, or None}"""
    import csv
    from common import folder, run_folder
    from rank_cmd import RANK_FIRST, RANK_HEADS, RANK_SHEET, read_order
    copy = Path(copy)
    wb = open_workbook(copy)
    out = {"copy": copy, "ranked": [], "complete": False, "csv": None, "ranked_at": None, "order": read_order(wb),
           "chosen": [], "report": None}
    if "Compliance" in wb.sheetnames:
        from workbook import PRODUCT_SLOTS
        co = wb["Compliance"]
        out["chosen"] = [_t(co[f"{v}3"].value) for v, _, _ in PRODUCT_SLOTS if _t(co[f"{v}3"].value)]
    if RANK_SHEET not in wb.sheetnames:
        return out
    ws = wb[RANK_SHEET]
    m = RANK_CSV_RE.search(_t(ws["A3"].value))
    if m:
        name = m.group(1)
        path = run_folder(cfg, "rank", name.removesuffix("_ranking.csv")) / name
        if not path.exists():  # moved by hand: look anywhere under logs\rank
            path = next((folder(cfg, "logs") / "rank").rglob(name), path) if (folder(cfg, "logs") / "rank").exists() else path
        if path.exists():
            with open(path, encoding="utf-8-sig", newline="") as f:
                out["ranked"] = [_ranked_row(row.get) for row in csv.DictReader(f) if _t(row.get("Model"))]
            out.update(complete=True, csv=path, ranked_at=dt.datetime.fromtimestamp(path.stat().st_mtime))
    if not out["ranked"]:
        heads = [_t(ws.cell(4, c).value) or RANK_HEADS[c - 1] for c in range(1, len(RANK_HEADS) + 1)]
        for r in range(RANK_FIRST, RANK_FIRST + 200):
            vals = {h: ws.cell(r, c).value for c, h in enumerate(heads, start=1)}
            if not _t(vals.get("Model")):
                break
            out["ranked"].append(_ranked_row(vals.get))
        if out["ranked"]:
            out["ranked_at"] = dt.datetime.fromtimestamp(copy.stat().st_mtime)
    reports = sorted((p for p in copy.parent.glob("*_report_*.xlsx") if not p.name.startswith("~$")),
                     key=lambda p: p.stat().st_mtime)
    if reports:
        out["report"] = reports[-1]
    return out


# ---------------------------------------------------------------- Advanced tab (stage 7c, 24 Nov)
def cached_products(cfg: dict, category: str | None = None) -> list[str]:
    """Products with a cached `specs` reply (any profile / model) – what compare and eval can look at.
    Only the category's products when its master can be read; sorted."""
    from common import folder
    names = {f.name.split("__")[0] for f in folder(cfg, "cache").glob("*/specs/*.json")
             if not f.name.endswith(".bad.json")}
    try:
        mine = {p["model"] for p in products(cfg, category)["products"]}
        names = names & mine if mine else names
    except Exception:  # noqa: BLE001 – no category / master yet: every cached name
        pass
    return sorted(names, key=str.casefold)


def usage_summary(cfg: dict) -> dict:
    """outputs\\logs\\usage.csv summed per month and AI model: {"rows": [{"month", "model" ("profile / model"),
    "calls", "cost", "seconds"}] newest month first, "total": US$, "file": Path}."""
    import csv
    from common import folder
    f = folder(cfg, "logs") / "usage.csv"
    groups: dict = {}
    total = 0.0
    if f.exists():
        with open(f, newline="", encoding="utf-8-sig") as fh:
            for r in csv.DictReader(fh):
                key = ((r.get("time") or "")[:7], f"{r.get('profile', '')} / {r.get('model', '')}")
                g = groups.setdefault(key, {"calls": 0, "cost": 0.0, "seconds": 0.0})
                g["calls"] += 1
                for k, col in (("cost", "cost_usd"), ("seconds", "seconds")):
                    try:
                        g[k] += float(r.get(col) or 0)
                    except ValueError:
                        pass
    rows = [{"month": m, "model": mod, **g} for (m, mod), g in groups.items()]
    rows.sort(key=lambda r: (r["month"], r["cost"]), reverse=True)
    total = sum(r["cost"] for r in rows)
    return {"rows": rows, "total": total, "file": f}


def cached_models(cfg: dict, product: str) -> set[str]:
    """"profile/model" of every saved `specs` reply for one product (24 Nov: Advanced → Compare)."""
    import json
    from common import folder, glob_escape
    out = set()
    for f in folder(cfg, "cache").glob(f"*/specs/{glob_escape(product)}__*.json"):
        if f.name.endswith(".bad.json"):
            continue
        try:
            out.add(f"{f.parts[-3]}/{json.loads(f.read_text(encoding='utf-8')).get('model') or '?'}")
        except (OSError, ValueError):
            pass
    return out
