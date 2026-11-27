"""Write a person's review decisions into the workbooks, for the GUI (GUI plan stage 1, 16 Nov).

    import api
    api.apply_spec_decisions(cfg, [{"model": "BenQ RE7505A", "id": "SM-A13", "decision": "Fix", "value": "50"}])
    api.apply_check_fixes(copy, [{"id": "SM-A14", "value": 73}])
    api.apply_library_marks(cfg, [{"id": "SM-A05", "apply": True, "fix": "Keywords → brightness; nits"}])

Both check every decision first and write nothing if one is wrong (UserError listing them all), refuse a
workbook open in Excel, and save with workbook.load_workbook / save_* (dropdowns and conditional formats
kept, D15). The master gets a history copy first (masters\\history\\…_before-review.xlsx); a client copy is
saved in place, as `rank` does. No model call, no messages – the results say what was done.
"""
import datetime as dt
from pathlib import Path

from common import resolve_category
from prompts import read_library
from ui import UserError
from validate import NEW_ID_RE, normalise_number, parse_span, span_text
from workbook import Table, ensure_not_open, load_workbook, save_copy, save_master

DECISIONS = {"ok": "OK", "fix": "Fix", "not stated": "Not stated"}
PRIORITIES = {"mandatory": "Mandatory", "important": "Important", "optional": "Optional"}
CI_FIRST, CI_LAST = 9, 208
STALE_NOTE = ("Client copies made before this keep their old spec values – run  client \"<PDF name>\"  again "
              "(free) before ranking.")


def _t(v) -> str:
    return "" if v is None else str(v).strip()


def _today() -> str:
    return dt.date.today().isoformat()


def _fmt(v) -> str:
    if isinstance(v, float) and v.is_integer():
        return str(int(v))
    return _t(v)



def cell_value(value, check: str, unit: str = "", name: str = "") -> tuple[object, str]:
    """A typed value → (what goes in the cell, problem). The same forms `specs` writes: a real number for
    MIN / MAX / RANGE (converted like the datasheet values: '≥ 450 cd/m²' → 450, '3840 × 2160' → 2160),
    '100 to 240' for COVERS, Yes / No for YESNO, text otherwise."""
    s = _t(value)
    if not s:
        return None, "no value given"
    if s.casefold() == "not stated":
        return "Not stated", ""
    check = (check or "").upper()
    if check in ("MIN", "MAX", "RANGE"):
        n, _ = normalise_number(value, unit, name)
        return (n, "") if n is not None else (None, f"{s!r} isn't one number")
    if check == "COVERS":
        span = parse_span(value)
        return (span_text(*span), "") if span else (None, f"{s!r} isn't a range (e.g. 100 to 240) or one number")
    if check == "YESNO":
        yn = {"yes": "Yes", "y": "Yes", "no": "No", "n": "No"}.get(s.casefold())
        return (yn, "") if yn else (None, f"{s!r} isn't Yes or No")
    return s, ""


# ---------------------------------------------------------------- Product Specs (the master)
def apply_spec_decisions(cfg: dict, decisions: list[dict], category: str | None = None) -> dict:
    """Review decisions → the master's Product Specs. Each decision: {"model", "id", "decision": "OK" | "Fix" |
    "Not stated", "value": the new value (Fix only)}.
      OK          Review = OK (the value was right).
      Fix         Value = the new value (converted as `specs` does), Review = OK, Source + "corrected by hand <date> (was …)".
      Not stated  Value = Not stated, Review = OK, Source + "set to Not stated by hand <date> (was …)".
    The row is found by model + ID (the first row, the one the sheet uses). "Why it needs checking" and the
    quote are kept. Returns {"workbook", "history", "changed", "note"}."""
    cat = resolve_category(cfg, category)
    path = cat["workbook"]
    if not decisions:
        return {"workbook": path, "history": None, "changed": 0, "note": ""}
    ensure_not_open(path)
    wb = load_workbook(path)
    attrs = {a.id: a for a in read_library(wb)[1]}
    t = Table(wb, "tblSpecs")
    first = {}  # (model, id) casefolded → sheet row
    for k, (m, i) in enumerate(zip(t.values("Model"), t.values("ID"))):
        if _t(m) and _t(i):
            first.setdefault((_t(m).casefold(), _t(i).casefold()), t.hdr_row + 1 + k)

    problems, plan, seen = [], [], set()
    for n, d in enumerate(decisions, start=1):
        model, rid = _t(d.get("model")), _t(d.get("id")).upper()
        what = f"{n}. {model or '?'} {rid or '?'}"
        kind = DECISIONS.get(_t(d.get("decision")).casefold())
        row = first.get((model.casefold(), rid.casefold()))
        if not kind:
            problems.append(f"{what}: decision must be OK, Fix or Not stated (got {d.get('decision')!r})")
            continue
        if row is None:
            problems.append(f"{what}: no such row in Product Specs")
            continue
        if row in seen:
            problems.append(f"{what}: decided twice")
            continue
        seen.add(row)
        new = None
        if kind == "Fix":
            a = attrs.get(rid)
            new, why = cell_value(d.get("value"), a.check if a else "", a.unit if a else "", a.name if a else "")
            if why:
                problems.append(f"{what}: {why}")
                continue
        plan.append((row, kind, new))
    if problems:
        raise UserError("Nothing was saved – fix these decisions first:\n  " + "\n  ".join(problems))

    c = t.col
    for row, kind, new in plan:
        old = t.ws.cell(row, c["Value"]).value
        src = t.ws.cell(row, c["Source"])
        if kind == "Fix" or (kind == "Not stated" and _t(old).casefold() != "not stated"):
            value = new if kind == "Fix" else "Not stated"
            if _fmt(value) != _fmt(old):
                label = "corrected by hand" if kind == "Fix" else "set to Not stated by hand"
                src.value = (f"{_t(src.value)} | " if _t(src.value) else "") + f"{label} {_today()} (was {_fmt(old) or 'empty'})"
            t.ws.cell(row, c["Value"]).value = value
        t.ws.cell(row, c["Review"]).value = "OK"
    hist = save_master(wb, path, "review")
    return {"workbook": path, "history": hist, "changed": len(plan), "note": STALE_NOTE}


# ---------------------------------------------------------------- datasheets (Products screen, 17 Nov)
def add_datasheets(cfg: dict, paths: list, category: str | None = None) -> dict:
    """Copy datasheet PDFs into the category's datasheets folder (never move: the originals stay where they
    were). The file name is the product's name, so a name that is already in the folder (any brand subfolder,
    or processed\\) or already a product in the master is skipped with the reason.
    Returns {"folder", "added": [Path], "skipped": [(file name, reason)]}."""
    import shutil
    from common import find_datasheet
    from readers import products as read_products
    cat = resolve_category(cfg, category)
    dest = cat["datasheets"]
    try:
        have = {p["model"].casefold() for p in read_products(cfg, cat["name"])["products"]}
    except Exception:
        have = set()
    added, skipped, names = [], [], set()
    for src in (Path(p) for p in paths):
        key = src.stem.strip().casefold()
        if src.suffix.lower() != ".pdf":
            skipped.append((src.name, "not a PDF"))
        elif not src.is_file():
            skipped.append((src.name, "file not found"))
        elif key in names:
            skipped.append((src.name, "chosen twice"))
        elif key in have:
            skipped.append((src.name, "already a product in the master"))
        elif find_datasheet(cat, src.stem):
            skipped.append((src.name, "a datasheet with this name is already in the folder"))
        else:
            dest.mkdir(parents=True, exist_ok=True)
            target = dest / src.name
            shutil.copy2(src, target)
            added.append(target)
            names.add(key)
    return {"folder": dest, "added": added, "skipped": skipped}


# ---------------------------------------------------------------- Client Input (a client copy)
def apply_check_fixes(copy: Path, fixes: list[dict]) -> dict:
    """Fixes for CHECK: rows → the client copy's Client Input. Each fix: {"id": the row's ID, and any of
    "value", "value2", "priority" (Mandatory / Important / Optional), "new_id" (map the requirement to another
    Library attribute)}. A fix with nothing else just confirms the row. Every fixed row's note (column G)
    loses its "CHECK: …" part and starts with "Checked by hand <date>" (the model's own note is kept), so the
    row no longer counts as to check. Returns {"copy", "changed", "remaining"} (CHECK rows left)."""
    copy = Path(copy)
    if not fixes:
        return {"copy": copy, "changed": 0, "remaining": None}
    ensure_not_open(copy)
    wb = load_workbook(copy)
    attrs = {a.id: a for a in read_library(wb)[1]}
    ci = wb["Client Input"]
    rows = {}  # id casefolded → first row (the one Compliance uses)
    for r in range(CI_FIRST, CI_LAST + 1):
        rid = _t(ci.cell(r, 1).value)
        if rid:
            rows.setdefault(rid.casefold(), r)

    problems, plan = [], []
    taken = set(rows)
    for n, f in enumerate(fixes, start=1):
        rid = _t(f.get("id")).upper()
        what = f"{n}. {rid or '?'}"
        row = rows.get(rid.casefold())
        if row is None:
            problems.append(f"{what}: no such ID in Client Input")
            continue
        new_id = _t(f.get("new_id")).upper() or rid
        if new_id != rid:
            if new_id not in attrs and not NEW_ID_RE.match(new_id):
                problems.append(f"{what}: {new_id} is not a Library ID (or NEW-01 … NEW-20)")
                continue
            if new_id.casefold() in taken:
                problems.append(f"{what}: {new_id} already has a row in Client Input")
                continue
            taken.discard(rid.casefold())
            taken.add(new_id.casefold())
        a = attrs.get(new_id)
        cells = {}
        if new_id != rid:
            cells[1] = new_id
        for key, col, label in (("value", 2, "Requirement"), ("value2", 3, "Up to")):  # the window's names (21 Nov)
            if key in f:
                if _t(f[key]) == "":
                    cells[col] = None
                    continue
                if key == "value2" and a and a.check.upper() not in ("RANGE", "COVERS"):
                    problems.append(f"{what}: Up to is only for a range (between / must cover) – {a.id} is "
                                    f"{a.check}: leave Up to empty")
                    continue
                v, why = cell_value(f[key], a.check if a else "", a.unit if a else "", a.name if a else "")
                if why or v == "Not stated":
                    problems.append(f"{what}: {label}: {why or 'a requirement value cannot be Not stated'}")
                else:
                    cells[col] = v
        if "priority" in f:
            p = PRIORITIES.get(_t(f["priority"]).casefold())
            if p:
                cells[4] = p
            else:
                problems.append(f"{what}: priority must be Mandatory, Important or Optional (got {f['priority']!r})")
        if a:  # the row as it will be saved must fit its attribute – also a ✓ without edits, or a re-map (21 Nov)
            v2 = cells[3] if 3 in cells else ci.cell(row, 3).value
            if a.check.upper() not in ("RANGE", "COVERS") and _t(v2) and "value2" not in f:
                problems.append(f"{what}: Up to holds {_t(v2)} but {a.id} is {a.check} (not a range): clear Up to")
            cur = ci.cell(row, 2).value
            if new_id != rid and "value" not in f and _t(cur):
                _, why = cell_value(cur, a.check, a.unit, a.name)
                if why:
                    problems.append(f"{what}: Requirement doesn't fit {a.id} {a.name} ({a.check}): {why} – type the "
                                    "value for the new attribute")
        plan.append((row, cells))
    if problems:
        raise UserError("Nothing was saved – fix these first:\n  " + "\n  ".join(problems))

    from readers import split_note
    for row, cells in plan:
        for col, v in cells.items():
            ci.cell(row, col).value = v
        _, note = split_note(ci.cell(row, 7).value)
        if note.startswith("Checked by hand"):  # fixed again: one mark, not two
            note = note.partition(" | ")[2].strip()
        ci.cell(row, 7).value = f"Checked by hand {_today()}" + (f" | {note}" if note else "")
    remaining = sum(1 for r in range(CI_FIRST, CI_LAST + 1)
                    if _t(ci.cell(r, 1).value) and _t(ci.cell(r, 7).value).upper().startswith("CHECK:"))
    save_copy(wb, copy)
    return {"copy": copy, "changed": len(plan), "remaining": remaining}


# ---------------------------------------------------------------- Library (the master, 18 Nov – GUI stage 4)
def apply_library_marks(cfg: dict, marks: list[dict], category: str | None = None) -> dict:
    """The Library tab's choices → the master's Library columns M (suggested fix) and N (Apply?), ready for
    `library --apply`. Each mark: {"id", "apply": True / False, "keep": True / False (19 Nov: N = Keep – the row
    stays as it is), "fix": the edited fix text (optional – left as it is when missing)}. A ticked row needs a fix that `library --apply` can read ('Field → value' lines);
    every mark is checked first and nothing is saved if one is wrong. History copy first
    (…_before-library-marks.xlsx). Returns {"workbook", "history", "ticked", "kept", "changed"}."""
    from library_cmd import COL, KEEP, parse_fix
    cat = resolve_category(cfg, category)
    path = cat["workbook"]
    if not marks:
        return {"workbook": path, "history": None, "ticked": 0, "changed": 0}
    ensure_not_open(path)
    wb = load_workbook(path)
    ws = wb["Library"]
    rows = {}
    for r in range(4, ws.max_row + 1):
        rid = _t(ws.cell(r, COL["id"]).value).upper()
        if rid:
            rows.setdefault(rid, r)
    problems, plan, seen = [], [], set()
    for n, m in enumerate(marks, start=1):
        rid = _t(m.get("id")).upper()
        what = f"{n}. {rid or '?'}"
        row = rows.get(rid)
        if row is None:
            problems.append(f"{what}: no such ID in the Library")
            continue
        if row in seen:
            problems.append(f"{what}: marked twice")
            continue
        seen.add(row)
        fix = _t(m["fix"]).replace("\r\n", "\n") if "fix" in m and m["fix"] is not None else \
            _t(ws.cell(row, COL["fix"]).value)
        tick, keep = bool(m.get("apply")), bool(m.get("keep"))
        if tick and keep:
            problems.append(f"{what}: ticked to apply and marked Keep as is – choose one")
            continue
        if tick:
            edits, bad = parse_fix(fix)
            if bad or not edits:
                problems.append(f"{what}: " + ("; ".join(bad) if bad else "ticked, but there is no fix to apply"))
                continue
        plan.append((row, fix, tick, keep))
    if problems:
        raise UserError("Nothing was saved – fix these Library rows first:\n  " + "\n  ".join(problems))
    changed = 0
    for row, fix, tick, keep in plan:
        m_cell, n_cell = ws.cell(row, COL["fix"]), ws.cell(row, COL["apply"])
        new_n = "Yes" if tick else (KEEP if keep else None)
        if _t(m_cell.value) != fix or _t(n_cell.value) != _t(new_n):
            changed += 1
        m_cell.value = fix or None
        n_cell.value = new_n
    hist = save_master(wb, path, "library-marks") if changed else None
    return {"workbook": path, "history": hist, "ticked": sum(1 for p in plan if p[2]),
            "kept": sum(1 for p in plan if p[3]), "changed": changed}


def set_library_reviewed(cfg: dict, reviewed: bool = True, category: str | None = None) -> dict:
    """Library E1 = Yes (a person has checked every Library row – D22) or No, from the window (stage 7, 23 Nov).
    History copy first (…_before-library-reviewed.xlsx); refused while the master is open in Excel.
    Returns {"workbook", "history", "reviewed", "changed", "flagged": rows still flagged and not kept}."""
    from workbook import REVIEW_FLAG, library_reviewed
    from readers import library_flags
    cat = resolve_category(cfg, category)
    path = cat["workbook"]
    flagged = sum(1 for r in library_flags(cfg, cat["name"])["rows"] if r["flags"] and not r["keep"])
    ensure_not_open(path)
    wb = load_workbook(path)
    if library_reviewed(wb) == reviewed:
        return {"workbook": path, "history": None, "reviewed": reviewed, "changed": False, "flagged": flagged}
    sheet, cell = REVIEW_FLAG
    wb[sheet][cell].value = "Yes" if reviewed else "No"
    hist = save_master(wb, path, "library-reviewed")
    return {"workbook": path, "history": hist, "reviewed": reviewed, "changed": True, "flagged": flagged}
