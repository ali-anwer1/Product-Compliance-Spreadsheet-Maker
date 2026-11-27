"""Safe writes to the compliance workbook with openpyxl.

openpyxl keeps formulas, tables, dropdowns and conditional formatting (checked by a load/save round
trip of the master), but it does not calculate anything: Excel recalculates when the copy is opened.
"""
import datetime as dt
import os
import shutil
import posixpath
import warnings
import xml.etree.ElementTree as ET
import zipfile
from copy import copy
from pathlib import Path

import openpyxl
from openpyxl.utils.cell import range_boundaries, get_column_letter
from openpyxl.formatting.rule import Rule
from openpyxl.styles import Font, PatternFill
from openpyxl.styles.differential import DifferentialStyle
from openpyxl.worksheet.datavalidation import DataValidation

from ui import UserError, say
from validate import Result

LOOKUP_LIMIT_ROW = 20000  # other sheets look up Product Specs down to this row

# Used only if the table has no data row to copy the formula from.
FALLBACK_FORMULAS = {
    "tblSpecs": {
        "Key": '=IF(OR(tblSpecs[[#This Row],[Model]]="",tblSpecs[[#This Row],[ID]]=""),"",'
               'tblSpecs[[#This Row],[Model]]&"|"&tblSpecs[[#This Row],[ID]])',
        "Check": '=IF(tblSpecs[[#This Row],[Model]]="","",IF(ISNUMBER(MATCH(tblSpecs[[#This Row],[Model]],'
                 'tblProducts[Model],0)),"","Model not in Products. ")&IF(ISNUMBER(MATCH(tblSpecs[[#This Row],[ID]],'
                 'Library!$A$4:$A$153,0)),"","ID not in Library. ")&IF(COUNTIF(tblSpecs[Key],'
                 'tblSpecs[[#This Row],[Key]])>1,"Duplicate – first row is used.",""))',
    },
    "tblProducts": {
        "Spec rows": "=COUNTIF(tblSpecs[Model],tblProducts[[#This Row],[Model]])",
        "Pending review": '=COUNTIFS(tblSpecs[Model],tblProducts[[#This Row],[Model]],tblSpecs[Review],"Pending")',
        # template of 9 Nov: an empty Review counts as not reviewed too (review finding 23)
        "Not reviewed": ('=COUNTIF(tblSpecs[Model],tblProducts[[#This Row],[Model]])'
                         '-COUNTIFS(tblSpecs[Model],tblProducts[[#This Row],[Model]],tblSpecs[Review],"OK")'
                         '-COUNTIFS(tblSpecs[Model],tblProducts[[#This Row],[Model]],tblSpecs[Review],"Auto*")'),
    },
}


# ---------------------------------------------------------------- dropdowns openpyxl would drop
# Excel saves a dropdown whose list is on ANOTHER sheet (e.g. Compliance J3 → Products!$A$4:$A$5000)
# in an x14 extension block. openpyxl can't read that block and silently drops it on save, so every
# copy lost its product pickers, override lists, Reference model and Priority dropdowns. These two
# functions read those dropdowns straight from the file and add them back as ordinary dropdowns,
# which Excel (2010+) and LibreOffice accept with cross-sheet lists.
_NS = {
    "m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main",
    "x14": "http://schemas.microsoft.com/office/spreadsheetml/2009/9/main",
    "xm": "http://schemas.microsoft.com/office/excel/2006/main",
    "pr": "http://schemas.openxmlformats.org/package/2006/relationships",
}
_R_ID = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id"


def x14_dropdowns(path: Path) -> dict[str, list[dict]]:
    """{sheet name: [dropdown settings]} for the x14 data validations in the file."""
    out = {}
    with zipfile.ZipFile(path) as z:
        for title, part in _sheet_parts(z):
            found = []
            for dv in ET.fromstring(z.read(part)).iter(f"{{{_NS['x14']}}}dataValidation"):
                f1 = dv.find("x14:formula1/xm:f", _NS)
                f2 = dv.find("x14:formula2/xm:f", _NS)
                sq = dv.find("xm:sqref", _NS)
                if sq is None or not (sq.text or "").strip():
                    continue
                found.append({
                    "type": dv.get("type", "list"), "operator": dv.get("operator"),
                    "formula1": f1.text if f1 is not None else None,
                    "formula2": f2.text if f2 is not None else None,
                    "sqref": sq.text.strip(),
                    "allow_blank": dv.get("allowBlank") == "1",
                    "showErrorMessage": dv.get("showErrorMessage") == "1",
                    "showInputMessage": dv.get("showInputMessage") == "1",
                    "errorStyle": dv.get("errorStyle"), "errorTitle": dv.get("errorTitle"),
                    "error": dv.get("error"), "promptTitle": dv.get("promptTitle"), "prompt": dv.get("prompt"),
                })
            if found:
                out[title] = found
    return out


def _sheet_parts(z) -> list[tuple[str, str]]:
    """(sheet name, xml part) for every worksheet in the open zip."""
    names = set(z.namelist())
    wbx = ET.fromstring(z.read("xl/workbook.xml"))
    rels = ET.fromstring(z.read("xl/_rels/workbook.xml.rels"))
    target = {r.get("Id"): r.get("Target", "") for r in rels.findall("pr:Relationship", _NS)}
    out = []
    for sh in wbx.find("m:sheets", _NS).findall("m:sheet", _NS):
        t = target.get(sh.get(_R_ID), "")
        part = t.lstrip("/") if t.startswith("/") else posixpath.normpath(posixpath.join("xl", t))
        if part in names:
            out.append((sh.get("name"), part))
    return out


# ---------------------------------------------------------------- conditional formats openpyxl would drop
# Excel moves a conditional format whose formula points at ANOTHER sheet (e.g. Summary A2:P2 →
# Library!$E$1<>"Yes", the review banner) into an x14 extension block when it saves the file. openpyxl
# drops that block ("Conditional Formatting extension is not supported and will be removed"), so every
# copy lost the banner. Found 10 Nov 2026 on the smartboard master after the user saved it in Excel.
# Expression and cell-value rules are read here and added back as ordinary rules (Excel 2010+ and
# LibreOffice accept cross-sheet references there). Other x14 rule kinds (data bars, icon sets) are
# not used in the template and are reported by name only.
_X14 = f"{{{_NS['x14']}}}"


def _dxf(el) -> DifferentialStyle | None:
    if el is None:
        return None
    m = f"{{{_NS['m']}}}"
    font = fill = None
    f = el.find(f"{m}font")
    if f is not None:
        col = f.find(f"{m}color")
        font = Font(b=f.find(f"{m}b") is not None, i=f.find(f"{m}i") is not None,
                    color=col.get("rgb") if col is not None and col.get("rgb") else None)
    pf = el.find(f"{m}fill/{m}patternFill")
    if pf is not None:
        bg, fg = pf.find(f"{m}bgColor"), pf.find(f"{m}fgColor")
        rgb = (bg if bg is not None else fg)
        if rgb is not None and rgb.get("rgb"):
            fill = PatternFill(bgColor=rgb.get("rgb"))  # conditional formats: Excel reads bgColor only
    return DifferentialStyle(font=font, fill=fill)


def x14_conditional_formats(path: Path) -> tuple[dict[str, list[dict]], list[str]]:
    """({sheet name: [rule settings]}, [skipped rule descriptions]) for the x14 conditional formats."""
    out, skipped = {}, []
    with zipfile.ZipFile(path) as z:
        for title, part in _sheet_parts(z):
            found = []
            for cf in ET.fromstring(z.read(part)).iter(f"{_X14}conditionalFormatting"):
                sq = cf.find("xm:sqref", _NS)
                if sq is None or not (sq.text or "").strip():
                    continue
                for rule in cf.findall(f"{_X14}cfRule"):
                    kind = rule.get("type")
                    if kind not in ("expression", "cellIs"):
                        skipped.append(f"{title} {sq.text.strip()} ({kind})")
                        continue
                    found.append({"sqref": sq.text.strip(), "type": kind, "operator": rule.get("operator"),
                                  "formula": [f.text for f in rule.findall("xm:f", _NS) if f.text],
                                  "stopIfTrue": rule.get("stopIfTrue") == "1",
                                  "priority": int(rule.get("priority") or 1),
                                  "dxf": _dxf(rule.find(f"{_X14}dxf"))})
            if found:
                out[title] = found
    return out, skipped


def load_workbook(path: Path):
    """openpyxl.load_workbook (formulas kept) + the cross-sheet dropdowns openpyxl would drop."""
    with warnings.catch_warnings():
        warnings.filterwarnings("ignore", message="Data Validation extension is not supported")
        warnings.filterwarnings("ignore", message="Conditional Formatting extension is not supported")
        wb = openpyxl.load_workbook(path)  # NOT data_only – formulas must be kept
    cfs, skipped = x14_conditional_formats(path)
    for title, rules in cfs.items():
        if title not in wb.sheetnames:
            continue
        ws = wb[title]
        for d in rules:
            ws.conditional_formatting.add(d["sqref"], Rule(
                type=d["type"], operator=d["operator"], formula=d["formula"], stopIfTrue=d["stopIfTrue"],
                priority=d["priority"], dxf=d["dxf"]))
    if skipped:
        say("WARNING: conditional formats this script can't keep (they won't be in the copy): " + ", ".join(skipped))
    for title, dvs in x14_dropdowns(path).items():
        if title not in wb.sheetnames:
            continue
        ws = wb[title]
        for d in dvs:
            dv = DataValidation(
                type=d["type"], operator=d["operator"], formula1=d["formula1"],
                formula2=None if d["type"] == "list" else d["formula2"], allow_blank=d["allow_blank"],
                showErrorMessage=d["showErrorMessage"], showInputMessage=d["showInputMessage"],
                errorStyle=d["errorStyle"], errorTitle=d["errorTitle"], error=d["error"],
                promptTitle=d["promptTitle"], prompt=d["prompt"])
            for rng in d["sqref"].split():
                dv.add(rng)
            ws.add_data_validation(dv)
    return wb


def save_copy(wb, out: Path) -> Path:
    out.parent.mkdir(parents=True, exist_ok=True)
    tmp = out.with_suffix(".tmp")
    wb.save(tmp)
    os.replace(tmp, out)
    return out


# 11 Nov (D14 changed, user's decision): `specs` and `library` update the master itself. Before each write
# the master as it was is copied to masters\history\ – the newest HISTORY_KEEP copies per master are kept.
HISTORY_KEEP = 10


def save_master(wb, path: Path, command: str) -> Path | None:
    """Save `wb` over `path`, after copying the current file to <folder>/history/<stem>_<time>_before-<command>.xlsx.
    Returns the history copy."""
    hist = None
    if path.exists():
        hdir = path.parent / "history"
        hdir.mkdir(parents=True, exist_ok=True)
        stamp = dt.datetime.now().strftime("%Y%m%d-%H%M%S")
        hist = hdir / f"{path.stem}_{stamp}_before-{command}.xlsx"
        shutil.copy2(path, hist)
        old = sorted(hdir.glob(f"{glob_escape(path.stem)}_*_before-*.xlsx"), key=lambda p: p.name)
        for p in old[:-HISTORY_KEEP]:
            try:
                p.unlink()
            except OSError:
                pass
    save_copy(wb, path)
    return hist


def glob_escape(s: str) -> str:
    return "".join(f"[{ch}]" if ch in "[]*?" else ch for ch in s)


# 11 Nov: 10 product slots on Compliance (was 6). (value, result, override) columns; P7–P10 sit after the
# hidden helper columns AC:AG.
PRODUCT_SLOTS = [("J", "K", "L"), ("M", "N", "O"), ("P", "Q", "R"), ("S", "T", "U"), ("V", "W", "X"),
                 ("Y", "Z", "AA"), ("AH", "AI", "AJ"), ("AK", "AL", "AM"), ("AN", "AO", "AP"), ("AQ", "AR", "AS")]


class WorkbookLocked(UserError):
    """Excel (or another program) has the workbook open. A UserError, so the window shows it with Retry."""


def ensure_not_open(path: Path):
    """Refuse to run while Excel has the workbook open – openpyxl would not merge the user's edits.
    Raises WorkbookLocked (a UserError)."""
    path = Path(path)
    lock_names = {"~$" + path.name, "~$" + path.name[2:]}
    for n in lock_names:
        if (path.parent / n).exists():
            raise WorkbookLocked(f"{path.name} looks open in Excel (lock file {n} exists). Close it and run again.")
    try:
        with open(path, "r+b"):
            pass
    except PermissionError:
        raise WorkbookLocked(f"{path.name} is locked by another program (probably Excel). Close it and run again.")



def ensure_writable(path) -> Path:
    """The workbook exists and Excel doesn't have it open – else a UserError (refactor 26 Nov: 3 copies)."""
    path = Path(path)
    if not path.exists():
        raise UserError(f"Workbook not found: {path}")
    ensure_not_open(path)
    return path


def _t(v) -> str:
    return "" if v is None else str(v).strip()


class Table:
    """A thin wrapper around an Excel table that can append rows and grow its range."""

    def __init__(self, wb, name: str):
        for ws in wb.worksheets:
            if name in ws.tables:
                self.ws, self.tbl, self.name = ws, ws.tables[name], name
                break
        else:
            raise KeyError(f"Table {name} not found in the workbook.")
        self.min_col, self.hdr_row, self.max_col, self.max_row = range_boundaries(self.tbl.ref)
        self.headers = [_t(self.ws.cell(self.hdr_row, c).value) for c in range(self.min_col, self.max_col + 1)]
        self.col = {h: self.min_col + i for i, h in enumerate(self.headers)}
        self.template_row = self.hdr_row + 1
        self.formulas = self._find_formulas()

    def _find_formulas(self) -> dict:
        fallback = FALLBACK_FORMULAS.get(self.name, {})
        out = {}
        for h in fallback:
            if h not in self.col:
                continue
            for r in range(self.hdr_row + 1, self.max_row + 1):
                v = self.ws.cell(r, self.col[h]).value
                if isinstance(v, str) and v.startswith("=") and "[#This Row]" in v:
                    out[h] = v  # same text in every row because it uses [#This Row]
                    break
            else:
                out[h] = fallback[h]
        return out

    def values(self, header: str) -> list:
        c = self.col[header]
        return [self.ws.cell(r, c).value for r in range(self.hdr_row + 1, self.max_row + 1)]

    def _row_is_blank(self, r: int) -> bool:
        return all(
            _t(self.ws.cell(r, self.col[h]).value) == "" for h in self.headers if h not in self.formulas
        )

    def append(self, rows: list[dict]):
        """Fill blank placeholder rows inside the table first, then add rows below it."""
        targets = [r for r in range(self.hdr_row + 1, self.max_row + 1) if self._row_is_blank(r)]
        extra = len(rows) - len(targets)
        if extra > 0:
            start = self.max_row + 1
            for r in range(start, start + extra):
                for c in range(self.min_col, self.max_col + 1):
                    if self.ws.cell(r, c).value not in (None, ""):
                        raise RuntimeError(
                            f"{self.ws.title}!{get_column_letter(c)}{r} below table {self.name} is not empty – "
                            "can't extend the table. Move that content and run again.")
            targets += list(range(start, start + extra))

        for r, data in zip(targets, rows):
            for h in self.headers:
                cell = self.ws.cell(r, self.col[h])
                tmpl = self.ws.cell(self.template_row, self.col[h])
                if r != self.template_row and tmpl.has_style:
                    cell._style = copy(tmpl._style)
                if h in self.formulas:
                    cell.value = self.formulas[h]
                elif h in data:
                    cell.value = data[h]
                    if isinstance(data[h], dt.date):
                        cell.number_format = "yyyy-mm-dd"

        new_max = max(self.max_row, max(targets))
        if new_max > self.max_row:
            self._grow(new_max)

    def _grow(self, new_max: int):
        first, last = get_column_letter(self.min_col), get_column_letter(self.max_col)
        self.tbl.ref = f"{first}{self.hdr_row}:{last}{new_max}"
        if self.tbl.autoFilter is not None:
            self.tbl.autoFilter.ref = self.tbl.ref
        # Extend dropdowns (e.g. Review = Pending/Auto/OK) that stop above the new last row
        for dv in self.ws.data_validations.dataValidation:
            for rng in dv.sqref.ranges:
                if rng.min_row <= self.template_row <= rng.max_row and rng.max_row < new_max \
                        and self.min_col <= rng.min_col <= self.max_col:
                    rng.expand(down=new_max - rng.max_row)
        self.max_row = new_max


class SpecDB:
    def __init__(self, path: Path):
        self.path = path
        self.wb = load_workbook(path)  # formulas and all dropdowns kept
        self.specs = Table(self.wb, "tblSpecs")
        self.products = Table(self.wb, "tblProducts")
        for t, need in ((self.specs, ["Model", "ID", "Value", "Source", "Review"]),
                        (self.products, ["Model", "Brand", "Datasheet", "Date checked", "Notes"])):
            missing = [h for h in need if h not in t.col]
            if missing:
                raise KeyError(f"Table {t.name} is missing column(s): {', '.join(missing)}")
        self.added = 0
        self._add_config_review_option()

    def _add_config_review_option(self):
        """Older masters list Pending / Auto / OK in the Review dropdown – add Auto (config)."""
        for dv in self.specs.ws.data_validations.dataValidation:
            if (dv.formula1 or "").replace(" ", "") == '"Pending,Auto,OK"':
                dv.formula1 = '"Pending,Auto,Auto (config),OK"'

    def models_in_specs(self) -> set[str]:
        return {_t(v).lower() for v in self.specs.values("Model") if _t(v)}

    def add(self, res: Result, source_file: str, note: str):
        why = "Why it needs checking" in self.specs.col  # 13 Nov – masters made before then have no such column
        quote = "Quote" in self.specs.col  # 16 Nov – the datasheet's words behind the value (for the GUI's Review)
        self.specs.append([
            {"Model": r.model, "ID": r.id, "Value": r.value, "Source": r.source, "Review": r.review,
             **({"Why it needs checking": "; ".join(r.reasons) if r.review == "Pending" else ""} if why else {}),
             **({"Quote": r.quote or ""} if quote else {})}
            for r in res.rows
        ])
        listed = {_t(v).lower() for v in self.products.values("Model") if _t(v)}
        if res.configuration:
            note += f" | Compared at: {res.configuration} (best configuration offered)"
        if res.model.lower() not in listed:
            row = {"Model": res.model, "Brand": res.brand, "Datasheet": source_file,
                   "Date checked": dt.date.today(), "Notes": note}
            if "Configuration" in self.products.col and res.configuration:
                row["Configuration"] = res.configuration  # review finding 29
            self.products.append([row])
        self.added += 1

    def warnings(self) -> list[str]:
        if self.specs.max_row > LOOKUP_LIMIT_ROW:
            return [f"Product Specs now ends at row {self.specs.max_row}, past row {LOOKUP_LIMIT_ROW} that the "
                    "other sheets look up. Extend those ranges in the workbook."]
        return []

    def save(self) -> Path | None:
        """Into the workbook itself (the master), with a history copy first. Returns the history copy."""
        return save_master(self.wb, self.path, "specs")


# ---------------------------------------------------------------- Library review gate
REVIEW_FLAG = ("Library", "E1")  # Yes once a person has checked every Library row


def library_reviewed(wb) -> bool:
    sheet, cell = REVIEW_FLAG
    if sheet not in wb.sheetnames:
        return False
    return str(wb[sheet][cell].value or "").strip().casefold() == "yes"


NOT_REVIEWED_MSG = (
    "\n" + "!" * 78 + "\n"
    "  THE LIBRARY OF THIS WORKBOOK HAS NOT BEEN REVIEWED\n"
    "  Every result in this category depends on it: a wrong check type (MIN instead of MAX) or a wrong\n"
    "  unit silently flips pass/fail for every product and every tender.\n"
    "  Open the Library sheet, check every row, then set Library!E1 to Yes.\n"
    + "!" * 78 + "\n")


# ---------------------------------------------------------------- format check against the master template
FORMAT_SHEETS = ("Compliance", "Summary", "Client Input", "Products", "Product Specs")


def _formulas(ws) -> dict:
    out = {}
    for row in ws.iter_rows():
        for c in row:
            v = getattr(c.value, "text", c.value)
            if isinstance(v, str) and v.startswith("="):
                out[c.coordinate] = v
    return out


def warn_format_drift(wb, template: Path):
    """Say so when a workbook's format differs from the master template (specs, client)."""
    drift = format_differences(wb, template)
    if drift:
        say("WARNING: this workbook's format differs from the master template – results may not be comparable "
            "with other categories:\n  - " + "\n  - ".join(drift))


def format_differences(wb, template: Path, limit: int = 8) -> list[str]:
    """Where a category workbook has drifted from the template: missing sheets, or formulas that
    differ on the calculating sheets. Data and Library contents are ignored. [] = same format."""
    if not template.exists():
        return [f"template {template} not found – format not checked"]
    t = openpyxl.load_workbook(template)  # formulas only, so plain openpyxl is enough
    diffs = [f"sheet {n!r} is missing" for n in t.sheetnames if n not in wb.sheetnames]
    for name in FORMAT_SHEETS:
        if name not in wb.sheetnames or name not in t.sheetnames:
            continue
        a, b = _formulas(t[name]), _formulas(wb[name])
        if name in ("Products", "Product Specs"):  # table rows below the first data row are data
            a = {k: v for k, v in a.items() if int("".join(ch for ch in k if ch.isdigit())) <= 4}
            b = {k: v for k, v in b.items() if int("".join(ch for ch in k if ch.isdigit())) <= 4}
        bad = sorted(k for k in a if b.get(k) != a[k]) + sorted(k for k in b if k not in a)
        if bad:
            diffs.append(f"{name}: {len(bad)} formula cell(s) differ from the template (e.g. {', '.join(bad[:3])})")
    t.close()
    return diffs[:limit]


# ---------------------------------------------------------------- round 2: Client Input
class ClientSheet:
    """Fills Client Input A9:G208 and B2/B4/B5/B7 in a copy of the master. Columns H–J (formulas) are
    left alone. Anything a previous client could have left in the master – B3 / B6, the reference-model
    note, the Compliance product pickers and override columns – is cleared (review finding 12)."""
    PICKERS = tuple(f"{v}3" for v, _, _ in PRODUCT_SLOTS)
    OVERRIDE_COLS = tuple(o for _, _, o in PRODUCT_SLOTS)
    OVERRIDE_ROWS = (15, 185)
    REF_NOTE = "D7"
    SHEET = "Client Input"
    FIRST_ROW, LAST_ROW = 9, 208
    INPUT_COLS = 7  # A–G

    def __init__(self, path: Path):
        self.path = path
        self.wb = load_workbook(path)
        if self.SHEET not in self.wb.sheetnames:
            raise KeyError(f"Sheet {self.SHEET!r} not found in {path.name}.")
        self.ws = self.wb[self.SHEET]

    def products(self) -> list[str]:
        return [_t(v) for v in Table(self.wb, "tblProducts").values("Model") if _t(v)]

    def fill(self, res, pdf_name: str, label: str):
        ws = self.ws
        for r in range(self.FIRST_ROW, self.LAST_ROW + 1):
            for c in range(1, self.INPUT_COLS + 1):
                ws.cell(r, c).value = None
        for i, row in enumerate(res.rows):
            r = self.FIRST_ROW + i
            for c, v in enumerate([row.id, row.value, row.value2, row.priority or None, row.wording or None,
                                   row.confidence or None, row.note_cell() or None], start=1):
                ws.cell(r, c).value = v
        ws["B2"] = label
        ws["B4"] = pdf_name
        ws["B5"] = dt.date.today()
        ws["B5"].number_format = "yyyy-mm-dd"
        ws["B7"] = res.reference_model or None
        ws["B3"] = None
        ws["B6"] = None
        note = ws[self.REF_NOTE]
        note.value = None
        if res.reference_given and res.reference_flags:
            note.value = "CHECK: " + "; ".join(res.reference_flags)
            note.font = Font(bold=True, color="C00000")
        cleared = 0
        if "Compliance" in self.wb.sheetnames:
            co = self.wb["Compliance"]
            for c in self.PICKERS:
                co[c].value = None
            for col in self.OVERRIDE_COLS:
                for r in range(self.OVERRIDE_ROWS[0], self.OVERRIDE_ROWS[1] + 1):
                    if co[f"{col}{r}"].value not in (None, ""):
                        co[f"{col}{r}"].value = None
                        cleared += 1
        return cleared

    def save(self, out_dir: Path, label: str) -> Path:
        """11 Nov: one folder per client document – <out_dir>\\<PDF name>\\<PDF name>_<time>.xlsx (out_dir is
        already per category); the newest copy in the folder is the current one."""
        stamp = dt.datetime.now().strftime("%Y%m%d-%H%M%S")
        safe = safe_name(label)
        return save_copy(self.wb, out_dir / safe / f"{safe}_{stamp}.xlsx")


def safe_name(label: str) -> str:
    # Windows drops trailing dots / spaces from folder names (19 Nov: "XYZ Corp." → folder "XYZ Corp"), so the
    # folder and the file names inside it would differ – strip them here
    return "".join(ch if ch not in '<>:"/\\|?*' else "_" for ch in label).strip().rstrip(". ") or "client"
