"""New projects (GUI stage 5, 19 Nov): what the window's step 1 needs besides `redact` and `client`.

    stage_client_pdf(cfg, pdf)               the client's PDF → incoming\\ (to redact) or client_docs\\ (already
                                              redacted by `run.py redact`) – a copy, the original stays where it is
    typed_copy(cfg, name, rows)              requirements typed in the window → a client copy, no AI call
    finish_project(copy, name, prepared_by, …)  B3 / B6 in the copy + project.json beside it

    update_typed_copy(cfg, copy, rows)       a typed project's requirements changed in the window (19 Nov fix 1)
    export_requirements(copy, out)           the requirements as a values-only .xlsx, for documentation (fix 2)
    refresh_copy(cfg, copy)                  a new copy from the current master, keeping the project's own cells (stage 6)
    set_rank_order(copy, order)              Settings B33 of a copy (stage 6)
    unticked / set_unticked(folder, …)       the products left out of Rank for this project (stage 6)

project.json (GUI plan item 6) sits in the project's folder outputs\\clients\\<category>\\<document>\\ and is
read by readers.list_projects: {"name", "prepared_by", "category", "document", "source": "pdf" | "typed",
"created", "updated", "requirements_changed": when the typed requirements were last changed, "unticked": [models]}.
"""
import datetime as dt
import hashlib
import json
import re
import shutil
from pathlib import Path

from common import resolve_category
from prompts import read_library
from ui import UserError
from validate import normalise_number
from workbook import ensure_not_open, load_workbook, save_copy

PROJECT_FILE = "project.json"
PRIORITIES = ("Mandatory", "Important", "Optional")
NUMERIC = ("MIN", "MAX", "RANGE", "COVERS")
TYPED_NOTE = "Typed by hand"


def _t(v) -> str:
    return "" if v is None else str(v).strip()


def _md5(p: Path) -> str:
    return hashlib.md5(p.read_bytes()).hexdigest()


# ---------------------------------------------------------------- the client's PDF
def stage_client_pdf(cfg: dict, pdf, category: str | None = None) -> dict:
    """Copy the chosen PDF where the commands look for it. Already redacted by `run.py redact` (its marker is in
    the PDF) → client_docs\\<category>\\ (ready for `client`); otherwise → client_docs\\<category>\\incoming\\ (for
    `redact`). The same file already there is reused; a different file with the same name is refused (the
    file name is the document's name everywhere). Returns {"path", "redacted", "name", "copied"}."""
    from redact import redaction_mark
    cat = resolve_category(cfg, category)
    src = Path(pdf)
    if not src.is_file():
        raise UserError(f"Not found: {src}")
    if src.suffix.lower() != ".pdf":
        raise UserError(f"{src.name} isn't a PDF.")
    redacted = bool(redaction_mark(src))
    folder = cat["client_docs"] if redacted else cat["client_docs"] / cfg.get("redact", {}).get("incoming", "incoming")
    folder.mkdir(parents=True, exist_ok=True)
    target = folder / src.name
    copied = False
    if target.exists():
        if target.resolve() != src.resolve() and _md5(target) != _md5(src):
            raise UserError(f"A different PDF named {src.name} is already in {folder}.\nRename your file (the name "
                            "becomes the project's document name) and choose it again.")
    else:
        shutil.copy2(src, target)
        copied = True
    return {"path": target, "redacted": redacted, "name": src.stem, "copied": copied}


# ---------------------------------------------------------------- typed requirements
class _Row:
    def __init__(self, rid, value, value2, priority, wording, note):
        self.id, self.value, self.value2, self.priority, self.wording = rid, value, value2, priority, wording
        self.confidence, self._note = "High", note

    def note_cell(self):
        return self._note


class _Typed:
    def __init__(self, rows):
        self.rows = rows
        self.reference_model = self.reference_given = None
        self.reference_flags = []


def requirement_value(value, check: str, unit: str = "", name: str = "") -> tuple[object, str]:
    """A typed requirement value → (cell value, problem). Numbers for MIN / MAX / RANGE / COVERS (each limit in
    its own cell, converted like the client's wording: '≥ 75"' → 75), Yes / No for YESNO, text otherwise."""
    s = _t(value)
    if not s:
        return None, "no value given"
    check = (check or "").upper()
    if check in NUMERIC:
        n, _ = normalise_number(s, unit, name)
        return (n, "") if n is not None else (None, f"{s!r} isn't a number")
    if check == "YESNO":
        yn = {"yes": "Yes", "y": "Yes", "required": "Yes", "no": "No", "n": "No"}.get(s.casefold())
        return (yn, "") if yn else (None, f"{s!r} isn't Yes or No")
    return s, ""


WORDS = {"MIN": "at least", "MAX": "at most", "RANGE": "between", "COVERS": "covering", "YESNO": "",
         "CONTAINS": "includes", "EXACT": "exactly"}


def _num(v) -> str:
    return f"{v:g}" if isinstance(v, float) else str(v)


def typed_wording(attr, value, value2) -> str:
    """What the copy shows as the client's wording for a typed row (the converted values), e.g.
    'Screen size: at least 75 inch', 'Wi-Fi: required'."""
    if attr.check == "YESNO":
        return f"{attr.name}: {'required' if value == 'Yes' else 'not wanted'}"
    value, value2 = _num(value), _num(value2) if value2 is not None else ""
    unit = f" {attr.unit}" if attr.unit and attr.check in NUMERIC else ""
    word = WORDS.get(attr.check, "")
    if attr.check in ("RANGE", "COVERS") and _t(value2):
        text = f"{word} {value} and {value2}{unit}" if attr.check == "RANGE" else f"{word} {value} to {value2}{unit}"
    else:
        text = f"{word} {value}{unit}".strip()
    return f"{attr.name}: {text}"


def check_typed_rows(attrs: dict, rows: list[dict]) -> tuple[list[_Row], list[str]]:
    """Typed rows ({"id", "value", "value2", "priority"}) → copy rows, problems (all at once)."""
    out, problems, seen = [], [], set()
    today = dt.date.today().isoformat()
    for n, r in enumerate(rows, start=1):
        rid = _t(r.get("id")).upper()
        attr = attrs.get(rid)
        what = f"{n}. {attr.name if attr else rid or '?'}"
        if not attr:
            problems.append(f"{what}: choose an attribute from the Library")
            continue
        if rid in seen:
            problems.append(f"{what}: typed twice – one row per attribute")
            continue
        seen.add(rid)
        v, why = requirement_value(r.get("value"), attr.check, attr.unit, attr.name)
        if why:
            problems.append(f"{what}: {why}")
            continue
        v2 = None
        if attr.check == "RANGE" or (attr.check == "COVERS" and _t(r.get("value2"))):
            v2, why = requirement_value(r.get("value2"), attr.check, attr.unit, attr.name)
            if why:
                problems.append(f"{what}: Value 2 – {why}" + (" (a range needs both limits)" if attr.check == "RANGE" else ""))
                continue
        priority = _t(r.get("priority")).capitalize() or attr.priority or "Important"
        if priority not in PRIORITIES:
            problems.append(f"{what}: priority {priority!r} – use {', '.join(PRIORITIES)}")
            continue
        out.append(_Row(rid, v, v2, priority, typed_wording(attr, v, v2),
                        f"{TYPED_NOTE} {today}"))
    if not rows:
        problems.append("Add at least one requirement.")
    return out, problems


def library_choices(cfg: dict, category: str | None = None) -> list[dict]:
    """The Library's attributes for the typed-requirements table: [{"id", "name", "unit", "check", "priority",
    "section", "look_for", "label"}] in Library order."""
    from readers import open_workbook
    cat = resolve_category(cfg, category)
    _, attrs = read_library(open_workbook(cat["workbook"]))
    return [{"id": a.id, "name": a.name, "unit": a.unit, "check": a.check, "priority": a.priority,
             "section": a.section, "look_for": a.look_for, "label": f"{a.name}" + (f" ({a.unit})" if a.unit else "") + f"  [{a.id}]"}
            for a in attrs]


def project_exists(cfg: dict, name: str, category: str | None = None) -> Path | None:
    from client_cmd import client_dir
    from workbook import safe_name
    folder = client_dir(cfg, resolve_category(cfg, category)) / safe_name(name)
    return folder if folder.exists() and any(folder.glob("*.xlsx")) else None


def typed_copy(cfg: dict, name: str, rows: list[dict], category: str | None = None) -> Path:
    """A client copy from requirements typed in the window – no AI call, nothing to redact. The copy is made
    from the master exactly as `client` makes one (Client Input A9:G…, earlier client's pickers / overrides
    cleared); the client's wording column says what was typed, the note "Typed by hand <date>"."""
    from client_cmd import client_dir
    from workbook import ClientSheet
    cat = resolve_category(cfg, category)
    name = _t(name)
    if not name:
        raise UserError("Give the project a name.")
    if project_exists(cfg, name, category):
        raise UserError(f"A project named {name!r} already exists – choose another name, or open it on the Projects screen.")
    sheet = ClientSheet(cat["workbook"])
    _, attrs = read_library(sheet.wb)
    built, problems = check_typed_rows({a.id: a for a in attrs}, rows)
    if problems:
        raise UserError("Nothing was saved – fix these requirements first:\n  " + "\n  ".join(problems))
    if len(built) > sheet.LAST_ROW - sheet.FIRST_ROW + 1:
        raise UserError(f"At most {sheet.LAST_ROW - sheet.FIRST_ROW + 1} requirements fit in Client Input.")
    sheet.fill(_Typed(built), "(typed requirements)", name)
    return sheet.save(client_dir(cfg, cat), name)


# ---------------------------------------------------------------- B3 / B6 + project.json
def finish_project(copy: Path, name: str, prepared_by: str, category: str, document: str, source: str) -> dict:
    """Write the project name (B3) and Prepared by (B6) into the client copy (saved in place, like `rank`), and
    project.json beside it. Returns the project.json content."""
    copy = Path(copy)
    ensure_not_open(copy)
    wb = load_workbook(copy)
    ci = wb["Client Input"]
    ci["B3"] = _t(name) or None
    ci["B6"] = _t(prepared_by) or None
    save_copy(wb, copy)
    now = dt.datetime.now().isoformat(timespec="seconds")
    pj = copy.parent / PROJECT_FILE
    data = {}
    if pj.exists():
        try:
            data = json.loads(pj.read_text(encoding="utf-8"))
        except Exception:
            data = {}
    data.update({"name": _t(name), "prepared_by": _t(prepared_by), "category": category, "document": document,
                 "source": source, "updated": now})
    data.setdefault("created", now)
    pj.write_text(json.dumps(data, indent=1, ensure_ascii=False), encoding="utf-8")
    return data


# ---------------------------------------------------------------- 19 Nov fixes: a project's requirements
# The rule each check type stands for, in the words the window and the export use (fix 4)
RULE_WORDS = {"MIN": "at least", "MAX": "at most", "RANGE": "between", "COVERS": "must cover", "YESNO": "Yes / No",
              "CONTAINS": "contains", "MANUAL": "free text"}


def read_project(folder: Path) -> dict:
    """project.json of a project folder ({} when there is none or it can't be read)."""
    pj = Path(folder) / PROJECT_FILE
    try:
        return json.loads(pj.read_text(encoding="utf-8")) if pj.exists() else {}
    except (OSError, ValueError):
        return {}


def write_project(folder: Path, **fields) -> dict:
    """Merge fields into project.json (created when missing) and write it."""
    data = read_project(folder)
    data.update(fields)
    (Path(folder) / PROJECT_FILE).write_text(json.dumps(data, indent=1, ensure_ascii=False), encoding="utf-8")
    return data


def _same(a, b) -> bool:
    """Two cell values the same requirement? (75 = 75.0 = '75'; text any case; empty = None)"""
    if _t(a) == "" and _t(b) == "":
        return True
    try:
        return float(a) == float(b)
    except (TypeError, ValueError):
        return _t(a).casefold() == _t(b).casefold()



def update_typed_copy(cfg: dict, copy, rows: list[dict]) -> dict:
    """A typed project's requirements changed in the window (step 1 → Edit requirements): the rows
    ({"id", "value", "value2", "priority"} – the whole new list) replace Client Input A9:G… of the same copy, in
    place (like `rank`). Checked like typed_copy: every problem at once, nothing saved if one is wrong; refused
    while the copy is open in Excel, and for a project mapped from a PDF (its corrections go through Review →
    Client requirements). A row that didn't change keeps its wording and note; a new or changed one gets
    "Typed by hand <today>". Compliance (picks, overrides) is left alone – Rank again afterwards.
    Returns {"copy", "added", "changed", "removed": [IDs], "saved": bool}."""
    copy = Path(copy)
    info = read_project(copy.parent)
    if info.get("source") != "typed":
        raise UserError(f"{copy.parent.name} was mapped from the client's PDF – its requirements are corrected on "
                        "Review → Client requirements, not edited here.")
    ensure_not_open(copy)
    wb = load_workbook(copy)
    _, attrs = read_library(wb)
    built, problems = check_typed_rows({a.id: a for a in attrs}, rows)
    if problems:
        raise UserError("Nothing was saved – fix these requirements first:\n  " + "\n  ".join(problems))
    ci = wb["Client Input"]
    first, last = 9, 208
    if len(built) > last - first + 1:
        raise UserError(f"At most {last - first + 1} requirements fit in Client Input.")
    old = {}
    for r in range(first, last + 1):
        rid = _t(ci.cell(r, 1).value).upper()
        if rid and rid not in old:
            old[rid] = [ci.cell(r, c).value for c in range(1, 8)]
    added, changed, cells = [], [], []
    for b in built:
        o = old.get(b.id)
        if o and _same(o[1], b.value) and _same(o[2], b.value2) and _same(o[3], b.priority):
            cells.append(o)  # unchanged: wording and note as they were
            continue
        (changed if o else added).append(b.id)
        cells.append([b.id, b.value, b.value2, b.priority, b.wording, b.confidence, b.note_cell()])
    removed = [rid for rid in old if rid not in {b.id for b in built}]
    if not (added or changed or removed) and [c[0] for c in cells] == list(old):
        return {"copy": copy, "added": [], "changed": [], "removed": [], "saved": False}
    for r in range(first, last + 1):
        for c in range(1, 8):
            ci.cell(r, c).value = None
    for i, vals in enumerate(cells):
        for c, v in enumerate(vals, start=1):
            ci.cell(first + i, c).value = v
    save_copy(wb, copy)
    now = dt.datetime.now().isoformat(timespec="seconds")
    write_project(copy.parent, updated=now, requirements_changed=now)
    return {"copy": copy, "added": added, "changed": changed, "removed": removed, "saved": True}


def export_requirements(copy, out) -> Path:
    """The project's requirements as a plain workbook for documentation (fix 2): project, prepared by, date,
    category, then one row per requirement (attribute, rule, value(s), unit, priority, wording). Values only."""
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font, PatternFill
    from readers import requirements
    req = requirements(copy)
    out = Path(out)
    if out.suffix.lower() != ".xlsx":
        out = out.with_suffix(".xlsx")
    if out.exists():
        ensure_not_open(out)
    wb = Workbook()
    ws = wb.active
    ws.title = "Requirements"
    ws["A1"] = "Client requirements"
    ws["A1"].font = Font(bold=True, size=14)
    meta = [("Project", req["project"] or req["document"]), ("Prepared by", req["prepared_by"]),
            ("Date", dt.date.today()), ("Category", req["category_label"]),
            ("Requirements from", "typed by hand" if req["source"] == "typed" else f"{req['document']}.pdf")]
    for i, (k, v) in enumerate(meta, start=3):
        ws.cell(i, 1, k).font = Font(bold=True)
        ws.merge_cells(start_row=i, start_column=1, end_row=i, end_column=2)
        ws.cell(i, 3, v).alignment = Alignment(horizontal="left")
    ws["C5"].number_format = "d mmm yyyy"
    heads = ["No.", "ID", "Attribute", "Rule", "Requirement", "Up to", "Unit", "Priority", "Client wording"]
    top = 3 + len(meta) + 1
    fill = PatternFill("solid", fgColor="DDEBF7")
    for c, h in enumerate(heads, start=1):
        cell = ws.cell(top, c, h)
        cell.font, cell.fill = Font(bold=True), fill
    for n, r in enumerate(req["rows"], start=1):
        vals = [n, r["id"], r["attribute"], r["rule"], r["value"], r["value2"], r["unit"], r["priority_shown"],
                r["wording"]]
        for c, v in enumerate(vals, start=1):
            cell = ws.cell(top + n, c, None if v == "" else v)
            cell.alignment = Alignment(vertical="top", wrap_text=c in (3, 9))
    for col, w in zip("ABCDEFGHI", (5, 10, 34, 12, 13, 10, 10, 18, 60)):
        ws.column_dimensions[col].width = w
    ws.freeze_panes = ws.cell(top + 1, 1)
    ws.auto_filter.ref = f"A{top}:I{top + max(len(req['rows']), 1)}"
    out.parent.mkdir(parents=True, exist_ok=True)
    wb.save(out)
    return out


# ---------------------------------------------------------------- stage 6: Rank
STAMP_RE = re.compile(r"^(?P<base>.+)_(?P<stamp>\d{8}-\d{6})\.xlsx$", re.I)


def copy_made(copy) -> dt.datetime:
    """When a client copy was made from the master: the time in its name (`rank` and the window save into the
    copy later, so its file time says nothing about the master's data in it); the file time for an odd name."""
    copy = Path(copy)
    m = STAMP_RE.match(copy.name)
    if m:
        try:
            return dt.datetime.strptime(m["stamp"], "%Y%m%d-%H%M%S")
        except ValueError:
            pass
    return dt.datetime.fromtimestamp(copy.stat().st_mtime)


def master_changed(cfg: dict, copy, category: str | None = None) -> bool:
    """True when the category's master was saved after this copy was made from it (an import, review decisions,
    a Library change) – the copy may lack new or corrected product data."""
    master = resolve_category(cfg, category)["workbook"]
    if not master.exists():
        return False
    return dt.datetime.fromtimestamp(master.stat().st_mtime) > copy_made(copy) + dt.timedelta(seconds=1)


SETTINGS_KEPT = [f"B{r}" for r in (*range(5, 11), *range(18, 21), 33)]  # scores, weights, Rank order


def refresh_copy(cfg: dict, copy, category: str | None = None) -> Path:
    """A new client copy made from the current master (its Products, Product Specs and Library), carrying this
    project's own cells from the old copy: Client Input B2–B7, D7 and A9:G208, Settings scores / weights / Rank
    order (B5–B10, B18–B20, B33), and Compliance's picks (row 3) and overrides. The old copy stays in the folder;
    the new one is the newest, so it is the current copy. Works for typed and PDF projects alike (no AI call)."""
    import time
    from workbook import ClientSheet
    copy = Path(copy)
    cat = resolve_category(cfg, category)
    old = load_workbook(copy)
    sheet = ClientSheet(cat["workbook"])
    new = sheet.wb
    oc, nc = old["Client Input"], new["Client Input"]
    for r in range(sheet.FIRST_ROW, sheet.LAST_ROW + 1):
        for c in range(1, sheet.INPUT_COLS + 1):
            nc.cell(r, c).value = oc.cell(r, c).value
    for ref in ("B2", "B3", "B4", "B5", "B6", "B7", sheet.REF_NOTE):
        nc[ref].value = oc[ref].value
        if ref == sheet.REF_NOTE and oc[ref].font is not None:
            from copy import copy as _copy
            nc[ref].font = _copy(oc[ref].font)
    if "Settings" in old.sheetnames and "Settings" in new.sheetnames:
        for ref in SETTINGS_KEPT:
            v = old["Settings"][ref].value
            if v is not None and not (isinstance(v, str) and v.startswith("=")):
                new["Settings"][ref].value = v
    if "Compliance" in old.sheetnames and "Compliance" in new.sheetnames:
        oco, nco = old["Compliance"], new["Compliance"]
        for ref in sheet.PICKERS:
            nco[ref].value = oco[ref].value
        for col in sheet.OVERRIDE_COLS:
            for r in range(sheet.OVERRIDE_ROWS[0], sheet.OVERRIDE_ROWS[1] + 1):
                nco[f"{col}{r}"].value = oco[f"{col}{r}"].value
    m = STAMP_RE.match(copy.name)
    base = m["base"] if m else copy.stem
    when = dt.datetime.now()
    target = copy.parent / f"{base}_{when:%Y%m%d-%H%M%S}.xlsx"
    while target.exists():  # two refreshes in one second
        time.sleep(1)
        when = dt.datetime.now()
        target = copy.parent / f"{base}_{when:%Y%m%d-%H%M%S}.xlsx"
    out = save_copy(new, target)
    write_project(copy.parent, updated=when.isoformat(timespec="seconds"), refreshed=when.isoformat(timespec="seconds"))
    return out


def set_rank_order(copy, order: str) -> bool:
    """Settings B33 (Rank order) of a client copy. True = changed and saved; False = it already said that.
    Refused while the copy is open in Excel, and for a copy made before 17 Nov (no Rank order cell – Refresh)."""
    from rank_cmd import MANDATORY_FIRST, ORDER_CELL, SCORE_FIRST
    if order not in (MANDATORY_FIRST, SCORE_FIRST):
        raise UserError(f"Rank order must be {MANDATORY_FIRST!r} or {SCORE_FIRST!r}, not {order!r}.")
    copy = Path(copy)
    ensure_not_open(copy)
    wb = load_workbook(copy)
    sheet, cell = ORDER_CELL
    ws = wb[sheet] if sheet in wb.sheetnames else None
    label = _t(ws[f"A{cell[1:]}"].value) if ws else ""
    if not label.casefold().startswith("rank order"):
        raise UserError(f"{copy.name} was made before the Rank order setting existed (17 Nov). Refresh the copy from "
                        "the master first – the Rank screen offers it.")
    if _t(ws[cell].value).casefold() == order.casefold():
        return False
    ws[cell].value = order
    save_copy(wb, copy)
    return True


def unticked(folder) -> list[str] | None:
    """The products left out of Rank for this project (Products screen), or None when the project has no choice
    of its own yet (the window then starts from the category's)."""
    v = read_project(folder).get("unticked")
    return list(v) if isinstance(v, list) else None


def set_unticked(folder, models) -> None:
    write_project(folder, unticked=sorted({str(m) for m in models}, key=str.casefold))


# ---------------------------------------------------------------- 6b C: export the redacted PDF (21–23 Nov)
def project_info(folder_or_copy, category: str | None = None) -> dict:
    """{"folder", "document", "source" (pdf / typed), "name", "category"} of a project folder or a copy in it."""
    p = Path(folder_or_copy)
    folder = p.parent if p.suffix.lower() == ".xlsx" else p
    info = read_project(folder)
    return {"folder": folder, "document": _t(info.get("document")) or folder.name,
            "source": _t(info.get("source")) or "pdf", "name": _t(info.get("name")),
            "category": category or _t(info.get("category")) or None}


def redacted_pdf(cfg: dict, folder_or_copy, category: str | None = None) -> Path:
    """The redacted PDF a project was mapped from (inputs\\client_docs\\<category>\\<document>.pdf). Refuses a typed
    project, a missing file and a PDF without `redact`'s marker – never the original by mistake."""
    from redact import redaction_mark
    info = project_info(folder_or_copy, category)
    if info["source"] == "typed":
        raise UserError(f"{info['name'] or info['document']} was typed by hand – no client document was sent to an AI "
                        "model, so there is no redacted PDF to export.")
    cat = resolve_category(cfg, info["category"])
    if info["source"] == "text":  # typed requirements of a new category (stage 7) – sent as typed, no marker
        txt = cat["client_docs"] / f"{info['document']}.txt"
        if not txt.is_file():
            raise UserError(f"The typed requirements that were sent aren't there: {txt}")
        return txt
    pdf = cat["client_docs"] / f"{info['document']}.pdf"
    if not pdf.is_file():
        raise UserError(f"The redacted PDF isn't there: {pdf}\n(It is written by redact; the window's New project does "
                        "this. Moved or renamed?)")
    if not redaction_mark(pdf):
        raise UserError(f"{pdf.name} in {pdf.parent} has no redaction marker, so it may not be a redacted copy – it "
                        "was not exported. Redact it (New project, or python run.py redact) first.")
    return pdf


def _file_sha256(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def redaction_record(cfg: dict, pdf: Path, info: dict, exported_to: Path | None = None) -> str:
    """The bookkeeping record that goes beside an exported redacted PDF: what was sent, when, to which model.
    From the PDF's marker, usage.csv (every model call, by file name), the reply cache (which proves the call was
    made from this exact file: the cache name holds the file's hash) and the `client` run summaries.
    No removed text, no original."""
    import csv
    from common import folder as cfolder, glob_escape, sha
    from redact import redaction_mark
    data = pdf.read_bytes()
    typed = pdf.suffix.lower() == ".txt"
    mark = "" if typed else redaction_mark(pdf)
    when = next((w for w in mark.split() if re.fullmatch(r"\d{4}-\d{2}-\d{2}", w)), "")
    profiles = cfg.get("profiles", {})

    def where(profile: str) -> str:
        prov = _t(profiles.get(profile, {}).get("provider"))
        return {"openai": "cloud", "ollama": "local – stayed on this laptop", "mock": "test"}.get(prov, prov or "?")

    lines = ["Redacted client document – record", "",
             f"Exported:        {dt.datetime.now():%Y-%m-%d %H:%M}" + (f"  →  {exported_to.name}" if exported_to else ""),
             f"Project:         {info['name'] or info['document']}",
             f"Document:        {pdf.name}   (category: {info['category'] or cfg.get('default_category', '')})",
             f"{'Sent as typed:' if typed else 'Redacted copy:'}   {pdf}",
             "Redacted on:     – (requirements typed by the user, not redacted)" if typed else
             f"Redacted on:     {when or '(date not in the marker)'}",
             f"Size / SHA-256:  {len(data):,} bytes / {_file_sha256(pdf)}", ""]
    usage = cfolder(cfg, "logs") / "usage.csv"
    sends = []
    if usage.exists():
        with open(usage, newline="", encoding="utf-8-sig") as f:
            for r in csv.DictReader(f):
                if r.get("task") == "client" and r.get("file") == pdf.name:
                    sends.append(r)
    lines.append("Sent to an AI model (outputs\\logs\\usage.csv – every call with this file name):")
    if sends:
        for r in sends:
            try:
                cost = f", US${float(r.get('cost_usd') or 0):.4f}" if float(r.get("cost_usd") or 0) > 0 else ""
            except ValueError:
                cost = ""
            lines.append(f"  {r.get('time', '').replace('T', ' ')[:16]}  {r.get('profile')} / {r.get('model') or '–'}  "
                         f"({where(r.get('profile', ''))}{cost})")
    else:
        lines.append("  none logged – not mapped yet, or mapped from a saved reply only")
    hits = []
    for f in cfolder(cfg, "cache").glob(f"*/client/{glob_escape(pdf.stem)}__{sha(data)}__*.json"):
        try:
            meta = json.loads(f.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        hits.append(f"{_t(meta.get('created')).replace('T', ' ')[:16]}  {meta.get('profile') or f.parts[-3]} / "
                    f"{meta.get('model') or '–'}  ({where(meta.get('profile') or f.parts[-3])})")
    lines.append("")
    if hits:
        lines.append("This exact file (same hash) is what the model read – saved replies made from it:")
        lines += [f"  {h}" for h in sorted(hits)]
    elif sends:
        lines.append("No saved reply matches this exact file: the calls above were made from an earlier version of "
                     "a file with this name (redacted again since?).")
    runs = []
    for s in sorted(cfolder(cfg, "logs").glob("client/*/*/*_summary.txt")):
        try:
            if any(ln.startswith(f"{pdf.stem}:") for ln in s.read_text(encoding="utf-8").splitlines()):
                runs.append(s.parent.name)
        except OSError:
            pass
    if runs:
        lines += ["", "Mapping runs (outputs\\logs\\client\\…): " + ", ".join(runs)]
    lines += ["", "Not exported: the original (…\\incoming\\), the redaction preview and the list of removed text –",
              "they show the client's details and stay on this laptop."]
    return "\n".join(lines) + "\n"


def export_redacted(cfg: dict, folder_or_copy, out, category: str | None = None, record: bool = True) -> dict:
    """Copy a PDF project's redacted PDF to `out` (.pdf added) for bookkeeping, with a record beside it
    ("<name> - record.txt"). Never moves, never exports the original or the preview. Returns {"pdf", "record"}."""
    info = project_info(folder_or_copy, category)
    src = redacted_pdf(cfg, folder_or_copy, category)
    out = Path(out)
    if out.suffix.lower() != src.suffix.lower():  # .pdf – or .txt for typed requirements (stage 7)
        out = out.with_name(out.name + src.suffix.lower())
    cat = resolve_category(cfg, info["category"])
    original = cat["client_docs"] / cfg.get("redact", {}).get("incoming", "incoming") / src.name
    for p, what in ((src, "the redacted PDF itself"), (original, "the client's original")):
        if out.exists() and p.exists() and out.resolve() == p.resolve():
            raise UserError(f"Choose another place or name – {out} is {what}.")
    out.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src, out)
    rec = None
    if record:
        rec = out.with_name(f"{out.stem} - record.txt")
        rec.write_text(redaction_record(cfg, src, info, exported_to=out), encoding="utf-8")
    return {"pdf": out, "record": rec, "source": src}


# ---------------------------------------------------------------- stage 7: a project from a new category's requirements
def unmapped_documents(cfg: dict, category: str | None = None) -> list[dict]:
    """Client documents of a category that are ready for `client` but have no project yet: redacted PDFs in
    client_docs\\<category>\\ and requirements typed for the new category (… - typed requirements.txt).
    [{"name": document (file name without extension), "path", "source": "pdf" / "text"}] – offered as a project
    once the Library is reviewed (the user, 23 Nov)."""
    from client_cmd import TYPED_SUFFIX, client_copies, client_dir
    cat = resolve_category(cfg, category)
    folder = cat["client_docs"]
    if not folder.exists():
        return []
    out_dir = client_dir(cfg, cat)
    docs = sorted(p for p in list(folder.glob("*.pdf")) + list(folder.glob(f"*{TYPED_SUFFIX}")) if p.is_file())
    return [{"name": p.stem, "path": p, "source": "text" if p.suffix.lower() == ".txt" else "pdf"}
            for p in docs if not client_copies(out_dir, p.stem)]
