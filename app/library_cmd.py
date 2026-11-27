"""Library draft checks, suggested fixes, and `run.py library`.

Columns the script adds to the Library (rows 4–153; A–J are the Library itself):
  K  Draft check – what the script flagged (re-written by every check run)
  L  Draft evidence – where the row came from ("client: …", "datasheet: …", "typical …")
  M  Suggested fix – one "Field → value" per line; you may edit it before approving
  N  Apply? – Yes = apply column M with `run.py library --apply`

  python run.py library            # re-check the master's Library: K flags, M suggested fixes (in the master)
  python run.py library --apply    # apply the rows with N = Yes, then re-check (in the master)
  python run.py library --suggest-keywords   # + one model call: the datasheets' wording for weak keywords

Everything is flag-only except what you approve in N. 11 Nov: the master itself is updated (columns K–N
by a check, the approved rows by --apply), after a copy to masters\\history\\.
"""
import datetime as dt
import re
from copy import copy
from dataclasses import dataclass, field
from pathlib import Path

from openpyxl.worksheet.datavalidation import DataValidation

from ui import UserError, output_file, say
from common import (folder, Caller, Doc, ProviderError, cpath, datasheet_pdfs, run_folder, quarantine, resolve_category,
                    resolve_profile, write_csv)
from extract import NoTextLayer, pdf_texts, pdf_to_text
from prompts import LIBRARY_CHECKS, LIBRARY_FIRST_ROW, LIBRARY_LAST_ROW, LIBRARY_PRIORITIES
from validate import BadOutput, DocText, _term_spans, parse_ai_json, parse_mapping, parse_terms, tokens, uncovered_lines
from workbook import ensure_writable, load_workbook, save_master

MAX_ATTRS = LIBRARY_LAST_ROW - LIBRARY_FIRST_ROW + 1
NUMERIC = ("MIN", "MAX", "RANGE", "COVERS")
COL = {"id": 1, "section": 2, "name": 3, "unit": 4, "check": 5, "priority": 6, "look_for": 7, "keywords": 8,
       "exclude": 9, "mapping": 10, "flags": 11, "evidence": 12, "fix": 13, "apply": 14}
HEADERS = {11: "Draft check – what the script flagged (re-written by run.py library)",
           12: "Draft evidence – where the row came from",
           13: "Suggested fix – edit it if you like, then Apply? = Yes",
           14: "Apply? (Yes → run.py library --apply; Keep = keep the row as it is)"}
KEEP = "Keep"  # 19 Nov: Library N = Keep – a judgement call with nothing to fix; hidden in the window, kept by `library`
FIELDS = {"unit": "Unit", "check": "Check", "priority": "Priority", "keywords": "Keywords",
          "exclude": "Exclude", "mapping": "Mapping", "look_for": "What to look for", "name": "Attribute"}
FIELD_BY_LABEL = {v.casefold(): k for k, v in FIELDS.items()}
NONE = "(none)"
ARROW = " → "
CONTEXT_MAX_LINES = 3  # evidence found on more lines than this is too ambiguous to borrow a line from

LOWER_RE = re.compile(r"\b(weight|thick\w*|(?<!color )(?<!colour )(?<!bit )depth|noise|consumption|standby|latency|response time|delay|boot\w*|"
                      r"start-?up time|bezel|lowest|minimum operating|price)\b", re.I)
HIGHER_RE = re.compile(r"\b(brightness|resolution|contrast|warranty|battery|capacity|memory|ram|storage|"
                       r"touch points?|refresh|number of|count|speed|cores|threads|viewing angle|lifespan|life|"
                       r"lifetime|highest|maximum operating|output power|power output|ports?)\b", re.I)
RANKED_RE = re.compile(r"\b(version|standard|generation|gen|class|grade|level)\b", re.I)
UNIT_RE = re.compile(r"\d(?:[\d.,]*)\s*(inches|inch|in|cm|mm|kg|g|W|VAC|V|Hz|GHz|MHz|ms|hours|h|years|GB|TB|MB|MP|"
                     r"cd/m²|cd/m2|nits|dB|°|%|pixels|points)\b", re.I)


@dataclass
class Row:
    section: str
    name: str
    unit: str
    check: str
    priority: str
    look_for: str
    keywords: str
    exclude: str
    mapping: str
    evidence: str
    origin: str          # client | datasheet | typical | "" (unknown – e.g. a row added by hand)
    id: str = ""
    letter: str = ""
    row: int = 0         # workbook row, when read from a workbook
    flags: list[str] = field(default_factory=list)
    issues: list[tuple[str, object]] = field(default_factory=list)
    context: list[str] = field(default_factory=list)  # the spec line(s) the evidence was copied from
    fix: list[tuple[str, str]] = field(default_factory=list)

    def cells(self) -> list:
        return [self.id, f"{self.letter} {self.section}".strip(), self.name, self.unit or None, self.check,
                self.priority, self.look_for, self.keywords or None, self.exclude or None, self.mapping or None]

    def flag(self, kind: str, text: str, data=None):
        self.flags.append(text)
        self.issues.append((kind, data))


def _t(v) -> str:
    return "" if v is None else str(v).strip()


def _hits(cell: str, toks: list[str]) -> list[str]:
    return [" ".join(t) + ("*" if p else "") for t, p in parse_terms(cell) if _term_spans(t, p, toks)]


def keyword_terms(cell: str) -> list[str]:
    return [t.strip() for t in re.split(r"[;\n]", cell or "") if t.strip()]


# ---------------------------------------------------------------- evidence → the spec line it came from
def spec_lines(text: str) -> list[tuple[str, list[str]]]:
    out = []
    for line in text.splitlines():
        s = line.strip()
        if s and not re.match(r"^---\s*Page\s+\d+\s*---$", s):
            out.append((s, tokens(s)))
    return out


def _contains_seq(hay: list[str], needle: list[str]) -> bool:
    n = len(needle)
    return n > 0 and any(hay[i:i + n] == needle for i in range(len(hay) - n + 1))


def context_for(evidence: str, lines: list[tuple[str, list[str]]]) -> list[str]:
    """The spec line(s) that contain the evidence word for word. A table often puts the label and the
    value in separate cells, and the model may copy only the value ("75 inches") – the line gives back
    the label ("A1 Panel Size 75 inches"). Empty when not found or found on too many lines."""
    ev = tokens(evidence)
    if not ev:
        return []
    found = [s for s, toks in lines if _contains_seq(toks, ev)]
    return found if len(found) <= CONTEXT_MAX_LINES else []


RES_PAIR_RE = re.compile(r"\b\d{3,5}\s*[x×*]\s*\d{3,5}\b")


# ---------------------------------------------------------------- checks (flag only)
def check_rows(rows: list[Row], client: DocText | None, sheets: DocText | None,
               sheet_tokens: list[list[str]], lines: list[tuple[str, list[str]]]) -> None:
    for r in rows:
        r.flags, r.issues = [], []
        r.context = context_for(r.evidence, lines) if r.evidence and r.origin in ("client", "") else []
    ev_tokens = {id(r): tokens(" ".join([r.evidence, *r.context])) for r in rows}
    seen: dict[str, str] = {}
    for r in rows:
        own = ev_tokens[id(r)]
        key = " ".join(tokens(r.name))
        if key in seen:
            r.flag("dup", f"same attribute name as {seen[key]} – merge or delete one")
        seen.setdefault(key, r.id)
        if r.check not in LIBRARY_CHECKS:
            r.flag("check_invalid", f"check type {r.check or '(empty)'} is not one of {', '.join(LIBRARY_CHECKS)}")
        if r.priority not in LIBRARY_PRIORITIES:
            r.flag("prio", f"default priority {r.priority or '(empty)'} – use Important or Optional "
                           "(Mandatory is set per client)")

        lo, hi = LOWER_RE.search(r.name), HIGHER_RE.search(r.name)
        if r.check == "MIN" and lo and not hi:
            r.flag("dir", f"MIN (higher is better), but '{lo.group(0)}' is usually lower-is-better – MAX?", "MAX")
        if r.check == "MAX" and hi and not lo:
            r.flag("dir", f"MAX (lower is better), but '{hi.group(0)}' is usually higher-is-better – MIN?", "MIN")

        if r.check in NUMERIC and not r.unit:
            r.flag("no_unit", "numeric check without a unit – values can't be compared")
        # 13 Nov: a W × H resolution is compared as its vertical lines (3840 × 2160 → 2160) – say so in the unit
        if (r.check in ("MIN", "MAX", "RANGE") and RES_PAIR_RE.search(" ".join([r.evidence, *r.context, r.name]))
                and not re.search(r"\bmp\b|mega|line|vertical", r.unit or "", re.I)):
            r.flag("res_unit", "resolution: values like 3840 × 2160 are compared as vertical lines (2160) – "
                               "unit 'lines (vertical)'")
        if r.check in ("YESNO", "CONTAINS", "MANUAL") and r.unit:
            r.flag("unit_on_text", f"unit '{r.unit}' on a {r.check} check – numeric check, or remove the unit?")

        if r.mapping:
            if not parse_mapping(r.mapping):
                r.flag("map_form", "mapping isn't in term=number form (e.g. Wi-Fi 6E=6.5; Wi-Fi 7=7)")
            elif r.check != "MIN":
                r.flag("map_check", f"has a mapping (ranked values) but the check is {r.check} – ranked values are MIN")
        elif r.check == "MIN" and RANKED_RE.search(r.name):
            r.flag("ranked", "looks ranked (version / standard) but has no mapping – the number check can't read it")

        if not r.keywords:
            r.flag("no_kw", "no keywords – the wrong-attribute check is off for this row")
        else:
            terms = keyword_terms(r.keywords)
            short = [t for t in terms if len(re.sub(r"[\W_]", "", t.rstrip("*"))) < 2]
            if short:
                r.flag("kw_short", f"keyword(s) too short to mean anything: {', '.join(short)}", short)
            for term in terms:
                if term in short:
                    continue
                others = [o.id for o in rows if o is not r and ev_tokens[id(o)] and _hits(term, ev_tokens[id(o)])]
                if len(others) >= 3:
                    r.flag("kw_broad", f"keyword '{term}' also matches the evidence of {len(others)} other rows "
                                       f"({', '.join(others[:4])}{'…' if len(others) > 4 else ''}) – too broad", term)
            if own and r.evidence and not _hits(r.keywords, own):
                r.flag("kw_own", "none of the keywords is in its own evidence"
                                 f"{' or its spec line' if r.context else ''} – correct quotes would be flagged")
            if sheet_tokens and not any(_hits(r.keywords, toks) for toks in sheet_tokens):
                r.flag("kw_no_sheet", "no datasheet contains any keyword – add the datasheets' wording "
                                      "(or datasheets rarely state it)")

        if r.origin == "typical":
            backed = r.evidence and ((client and client.contains(r.evidence)) or (sheets and sheets.contains(r.evidence)))
            if not backed:
                r.flag("typical", "not in the sample documents (typical for the category) – keep only if tenders ask for it")
        elif r.origin in ("client", "datasheet"):
            if not r.evidence:
                r.flag("no_evidence", f"evidence_from is {r.origin} but no evidence was given")
            else:
                in_client = bool(client and client.contains(r.evidence))
                in_sheets = bool(sheets and sheets.contains(r.evidence))
                if not in_client and not in_sheets:
                    r.flag("ev_missing", "evidence not found in the documents – the attribute may be invented")
                elif r.origin == "client" and not in_client:
                    r.flag("ev_sheet", "evidence is from a datasheet, not the client spec")


def uncovered(spec_texts: list[str], rows: list[Row]) -> list[tuple[int, str]]:
    """Requirement-like spec lines that no row's evidence (or the line it came from) covers."""
    wordings = [w for r in rows for w in [r.evidence, *r.context] if w]
    out = []
    for t in spec_texts:
        out += uncovered_lines(t, wordings)
    return out


# ---------------------------------------------------------------- suggested fixes
def suggest(r: Row) -> list[tuple[str, str]]:
    """Edits for the flags the script can fix mechanically: (field, new value). Nothing for judgement
    calls (typical rows, invented evidence, duplicates, ranked attributes without a mapping)."""
    edits: list[tuple[str, str]] = []
    kinds = dict(r.issues) if r.issues else {}
    # keywords: drop too-short ones and single-word too-broad ones, as long as a keyword that still
    # matches the row's own evidence (or line) is left – never strip a row down to nothing useful
    drop = set()
    for kind, data in r.issues:
        if kind == "kw_short":
            drop |= set(data)
        elif kind == "kw_broad" and len(tokens(data)) == 1:
            drop.add(data)
    if drop:
        keep = [t for t in keyword_terms(r.keywords) if t not in drop]
        own = tokens(" ".join([r.evidence, *r.context]))
        still_matches = (not own) or any(_hits(t, own) for t in keep)
        if keep and still_matches:
            edits.append(("keywords", "; ".join(keep)))
    if "dir" in kinds:
        edits.append(("check", kinds["dir"]))
    if "unit_on_text" in kinds:
        edits.append(("unit", NONE))
    if "no_unit" in kinds:
        m = UNIT_RE.search(" ".join([r.evidence, *r.context]))
        if m:
            unit = {"inches": "inch", "in": "inch", "cd/m2": "cd/m²", "vac": "V"}.get(m.group(1).lower(), m.group(1))
            edits.append(("unit", unit))
    if "res_unit" in kinds:
        edits.append(("unit", "lines (vertical)"))
    if "prio" in kinds and r.priority.casefold() == "mandatory":
        edits.append(("priority", "Important"))
    return edits


def fix_text(edits: list[tuple[str, str]]) -> str | None:
    return "\n".join(f"{FIELDS[f]}{ARROW}{v}" for f, v in edits) or None


FIX_SEPARATORS = ("→", "->", "=>", ":", "=")  # 19 Nov: → can't be typed on a keyboard – : = -> work too


def split_fix_line(line: str) -> tuple[str, str] | None:
    """'Keywords: a; b' / 'Keywords = a' / 'Keywords -> a' / 'Keywords → a' → ('Keywords', 'a'); the first
    separator wins (a value may contain ':' – '16:9')."""
    best = None
    for sep in FIX_SEPARATORS:
        i = line.find(sep)
        if i > 0 and (best is None or (i, -len(sep)) < (best[0], -len(best[1]))):
            best = (i, sep)
    if not best:
        return None
    return line[:best[0]].strip(), line[best[0] + len(best[1]):].strip()


def parse_fix(text: str) -> tuple[list[tuple[str, str]], list[str]]:
    """'Field: value' lines (or →, =, ->) → [(field, value)], [problems]."""
    edits, problems = [], []
    for line in str(text or "").splitlines():
        if not line.strip():
            continue
        parts = split_fix_line(line)
        if not parts:
            problems.append(f"no ':' in: {line.strip()} (write Field: new value)")
            continue
        label, value = parts
        f = FIELD_BY_LABEL.get(label.casefold())
        if not f:
            problems.append(f"unknown field {label!r} (use {', '.join(FIELDS.values())})")
            continue
        if value == NONE:
            value = ""
        if f == "check" and value.upper() not in LIBRARY_CHECKS:
            problems.append(f"check {value!r} is not one of {', '.join(LIBRARY_CHECKS)}")
            continue
        if f == "priority" and value.capitalize() not in LIBRARY_PRIORITIES:
            problems.append(f"priority {value!r} – use Important or Optional")
            continue
        edits.append((f, value.upper() if f == "check" else value.capitalize() if f == "priority" else value))
    return edits, problems


# ---------------------------------------------------------------- reference sheet (local only)
REF_MIN_WORDS, REF_MAX_WORDS = 2, 10


def reference_labels(folder: Path) -> list[tuple[str, str]]:
    """(file, text) for label-like cells (columns A–C) in old compliance sheets (xlsx / xlsm / csv).
    Read here only – never sent to the AI."""
    out, seen = [], set()
    if not folder.exists():
        return out
    for f in sorted(folder.iterdir()):
        cells = []
        try:
            if f.suffix.lower() in (".xlsx", ".xlsm"):
                import openpyxl
                wb = openpyxl.load_workbook(f, read_only=True, data_only=True)
                for ws in wb.worksheets:
                    for row in ws.iter_rows(max_col=3, values_only=True):
                        cells += [v for v in row if isinstance(v, str)]
                wb.close()
            elif f.suffix.lower() == ".csv":
                import csv
                with open(f, newline="", encoding="utf-8-sig", errors="replace") as fh:
                    for row in csv.reader(fh):
                        cells += row[:3]
            else:
                continue
        except Exception as e:  # a broken reference file must not stop the run
            out.append((f.name, f"(could not read: {e})"))
            continue
        for c in cells:
            s = " ".join(c.split())
            n = len(tokens(s))
            if not (REF_MIN_WORDS <= n <= REF_MAX_WORDS) or s.startswith("=") or s.casefold() in seen:
                continue
            seen.add(s.casefold())
            out.append((f.name, s))
    return out


def unmatched_reference(labels: list[tuple[str, str]], rows: list[Row]) -> list[tuple[str, str]]:
    stop = {"the", "of", "and", "or", "for", "a", "to", "in", "with", "type", "yes", "no"}
    names = [{t for t in tokens(r.name) if t not in stop and len(t) > 2} for r in rows]
    out = []
    for f, s in labels:
        toks = tokens(s)
        ts = set(toks)
        if any(r.keywords and _hits(r.keywords, toks) for r in rows):
            continue
        if any(n and (n <= ts or len(n & ts) >= 2) for n in names):
            continue
        out.append((f, s))
    return out


# ---------------------------------------------------------------- workbook
def _origin_evidence(cell: str) -> tuple[str, str]:
    s = _t(cell)
    m = re.match(r"^(client|datasheet)\s*:\s*(.*)$", s, re.S | re.I)
    if m:
        return m.group(1).lower(), m.group(2).strip()
    if s.lower().startswith("typical"):
        return "typical", ""
    return "", ""


def read_rows(ws) -> list[Row]:
    rows = []
    for r in range(LIBRARY_FIRST_ROW, LIBRARY_LAST_ROW + 1):
        v = {k: _t(ws.cell(r, c).value) for k, c in COL.items()}
        if not v["id"]:
            continue
        m = re.match(r"^([A-Z])\s+(.*)$", v["section"])
        origin, ev = _origin_evidence(v["evidence"])
        rows.append(Row(section=m.group(2) if m else v["section"], letter=m.group(1) if m else "",
                        name=v["name"], unit=v["unit"], check=v["check"].upper(), priority=v["priority"],
                        look_for=v["look_for"], keywords=v["keywords"], exclude=v["exclude"],
                        mapping=v["mapping"], evidence=ev, origin=origin, id=v["id"], row=r))
    return rows


def prepare_columns(ws):
    """Headers K–N and the Yes / Keep dropdown in N (idempotent; a 'Yes'-only dropdown from before 19 Nov is widened)."""
    for col, head in HEADERS.items():
        h = ws.cell(LIBRARY_FIRST_ROW - 1, col)
        h.value = head
        h._style = copy(ws.cell(LIBRARY_FIRST_ROW - 1, 10)._style)
        ws.column_dimensions[chr(ord("A") + col - 1)].width = 16 if col == 14 else 55
    rng = f"N{LIBRARY_FIRST_ROW}:N{LIBRARY_LAST_ROW}"
    listed = f'"Yes,{KEEP}"'
    found = [d for d in ws.data_validations.dataValidation if str(d.sqref) == rng]
    for d in found:
        d.formula1 = listed
    if not found:
        dv = DataValidation(type="list", formula1=listed, allow_blank=True)
        dv.add(rng)
        ws.add_data_validation(dv)


def write_annotations(ws, rows: list[Row], evidence_too: bool):
    """K flags, M suggested fix, N cleared (and L evidence for a new draft) for each row."""
    for r in rows:
        row = r.row
        cells = {11: ("CHECK: " + " | ".join(r.flags)) if r.flags else None, 13: fix_text(r.fix), 14: None}
        if evidence_too:
            cells[12] = f"{r.origin}: {r.evidence}" if r.evidence else "typical for the category (no document)"
        for col, val in cells.items():
            c = ws.cell(row, col)
            c.value = val
            c._style = copy(ws.cell(row, 10)._style)
            c.alignment = copy(ws.cell(row, 7).alignment)


# ---------------------------------------------------------------- documents of a category
def _text(pdf: Path) -> str | None:
    try:
        return pdf_to_text(pdf)
    except NoTextLayer:
        return None


def category_documents(cat: dict, max_specs: int = 3):
    """(spec texts, client DocText, datasheet DocText, datasheet token lists) – local reading only."""
    specs = [p for p in sorted(cat["client_docs"].glob("*.pdf")) if p.is_file()][:max_specs]
    spec_texts = [t for t in (_text(p) for p in specs) if t]
    client = DocText([v for p in specs for v in pdf_texts(p)]) if spec_texts else None
    sheets_pdfs = datasheet_pdfs(cat["datasheets"], cat.get("processed"))
    sheet_texts = [(p, t) for p, t in ((p, _text(p)) for p in sheets_pdfs) if t]
    sheets = DocText([v for p, _ in sheet_texts for v in pdf_texts(p)]) if sheet_texts else None
    return spec_texts, client, sheets, sheet_texts


def run_checks(rows, spec_texts, client, sheets, sheet_tokens) -> list[tuple[int, str]]:
    lines = [x for t in spec_texts for x in spec_lines(t)]
    check_rows(rows, client, sheets, sheet_tokens, lines)
    for r in rows:
        r.fix = suggest(r)
    return uncovered(spec_texts, rows)


def report(path: Path, rows: list[Row], gaps: list[tuple[int, str]], ref_missing=(), applied=()):
    hdr = ["ID", "Section", "Attribute", "Unit", "Check", "Default priority", "What to look for", "Keywords",
           "Exclude", "Mapping", "From", "Evidence", "Spec line", "Check before E1 = Yes", "Suggested fix"]
    out = [[*r.cells(), r.origin, r.evidence, " / ".join(r.context), " | ".join(r.flags),
            (fix_text(r.fix) or "").replace("\n", " ; ")] for r in rows]
    out += [[*[""] * 10, "client spec", line, "", f"page {pg}: no Library row covers this requirement line", ""]
            for pg, line in gaps]
    out += [[*[""] * 10, f"reference {f}", s, "", "no Library row matches this label", ""] for f, s in ref_missing]
    out += [[rid, "", "", "", "", "", "", "", "", "", "applied", text, "", "", ""] for rid, text in applied]
    write_csv(path, hdr, out)


def print_summary(rows: list[Row], gaps, ref_missing=()):
    flagged = [r for r in rows if r.flags]
    fixable = [r for r in rows if r.fix]
    say(f"Checks: {len(flagged)} of {len(rows)} rows flagged ({len(fixable)} with a suggested fix in column M), "
          f"{len(gaps)} spec line(s) not covered"
          f"{f', {len(ref_missing)} reference label(s) not matched' if ref_missing else ''}")
    kinds: dict[str, int] = {}
    for r in flagged:
        for k, _ in r.issues:
            kinds[k] = kinds.get(k, 0) + 1
    names = {"kw_broad": "keyword too broad", "kw_short": "keyword too short", "typical": "typical row (no document)",
             "kw_no_sheet": "no datasheet has a keyword", "kw_own": "keywords miss own evidence",
             "dir": "MIN/MAX direction", "no_unit": "no unit", "unit_on_text": "unit on a text check",
             "ranked": "ranked, no mapping", "ev_missing": "evidence not found", "dup": "duplicate name",
             "prio": "priority", "map_form": "mapping form", "map_check": "mapping on a non-MIN check",
             "no_kw": "no keywords", "no_evidence": "no evidence", "ev_sheet": "evidence from a datasheet",
             "check_invalid": "invalid check type"}
    if kinds:
        say("  " + " · ".join(f"{names.get(k, k)} {n}" for k, n in sorted(kinds.items(), key=lambda x: -x[1])))
    for pg, line in gaps[:8]:
        say(f"  not covered (p.{pg}): {line[:100]}")


# ---------------------------------------------------------------- AI keyword suggestions (--suggest-keywords)
KW_DOC_CHARS = 12000   # per datasheet sent
KW_MAX_TERMS = 5
KEYWORD_PROMPT = """You help maintain the keyword lists of a product compliance checklist.

Each attribute below has keywords that a datasheet quote for that attribute should contain. For some,
none of the keywords appear in any datasheet, or a keyword is so general that it also fits other
attributes. For each attribute, list the words or short phrases (1–4 words) that THESE datasheets use
for it.

RULES
1. Copy each phrase exactly as it is written in a datasheet. Never invent wording.
2. Prefer the label words a datasheet uses for this attribute (e.g. "Touch points", "Multi-touch"),
   not values, numbers or units on their own.
3. Leave out words that would equally describe another attribute in the list or a common neighbour
   (e.g. "USB" alone, "Display", "Support").
4. At most 5 per attribute. An empty list is correct when no datasheet mentions the attribute.
5. OUTPUT: return ONLY a JSON object, no text before or after it:
   {"rows": [{"id": "<attribute ID>", "keywords": ["<phrase>", ...], "note": "<short reason, or empty>"}]}

ATTRIBUTES (ID | attribute | unit | check type | what to look for | current keywords | problem):
{rows}

The datasheets are at the end of this message. Each starts with a line beginning with ===."""


def keyword_schema() -> dict:
    s = {"type": "string"}
    row = {"id": s, "keywords": {"type": "array", "items": s}, "note": s}
    return {"type": "object", "properties": {"rows": {"type": "array", "items": {
        "type": "object", "properties": row, "required": list(row), "additionalProperties": False}}},
        "required": ["rows"], "additionalProperties": False}


def keyword_targets(rows: list[Row]) -> list[tuple[Row, str]]:
    """Rows whose keywords no datasheet uses, or that keep a broad keyword the script can't remove."""
    out = []
    for r in rows:
        kinds = {k for k, _ in r.issues}
        has_kw_fix = any(f == "keywords" for f, _ in r.fix)
        if "kw_no_sheet" in kinds or "no_kw" in kinds:
            out.append((r, "no datasheet uses any keyword"))
        elif "kw_broad" in kinds and not has_kw_fix:
            broad = [d for k, d in r.issues if k == "kw_broad"]
            out.append((r, "too broad: " + ", ".join(broad)))
    return out


def suggest_keywords(cfg, args, cat, rows: list[Row], sheet_texts: list[tuple[Path, str]]):
    """One model call. Sends only Library rows (no client evidence) and datasheet text. A suggested
    phrase is kept only if it appears in at least one datasheet, isn't already a keyword, has more
    than one letter, and doesn't also match the evidence of 3+ other rows. Kept phrases are added to
    the row's Keywords fix in column M – approved like any other fix."""
    targets = keyword_targets(rows)
    if not targets:
        say("Keyword suggestions: no row needs them.")
        return
    if not sheet_texts:
        say("Keyword suggestions skipped: no datasheet with text.")
        return
    profile, pcfg = resolve_profile(cfg, args.profile, args.model)
    lines = "\n".join(f"{r.id} | {r.name} | {r.unit or '-'} | {r.check} | {r.look_for or '-'} | "
                      f"{r.keywords or '-'} | {why}" for r, why in targets)
    prompt = KEYWORD_PROMPT.replace("{rows}", lines)
    text = "\n\n".join(f"=== DATASHEET: {p.stem} ===\n"
                        + (t if len(t) <= KW_DOC_CHARS else t[:KW_DOC_CHARS] + "\n[… cut]") for p, t in sheet_texts)
    logs = folder(cfg, "logs")
    inp = logs / "library" / f"{cat['name']}.txt"  # what the model gets – also the cache key
    inp.parent.mkdir(parents=True, exist_ok=True)
    inp.write_text(prompt + "\n\n" + text, encoding="utf-8")
    say(f"Keyword suggestions: {len(targets)} rows, {len(sheet_texts)} datasheets → {profile} ({pcfg.get('model')})")
    caller = Caller(cfg, profile, pcfg, "keywords", refresh=args.refresh)
    try:
        rep, from_cache, cf = caller.get(inp, prompt, keyword_schema(), Doc(pdf=inp, text=text, tag="keywords"),
                                         True, "[keywords]")
        data = parse_ai_json(rep.raw)
        if not isinstance(data.get("rows"), list):
            raise BadOutput("no rows")
    except ProviderError as e:
        say(f"WARNING: keyword suggestions failed ({e}) – the rest of the check is unaffected.")
        return
    except BadOutput as e:
        say(f"WARNING: unusable keyword reply ({e}, kept in {quarantine(cf)}) – the rest is unaffected.")
        return
    by_id = {r.id: r for r, _ in targets}
    toks = [tokens(t) for _, t in sheet_texts]
    ev = {r.id: tokens(" ".join([r.evidence, *r.context])) for r in rows}
    kept = rejected = 0
    for d in data["rows"]:
        r = by_id.get(str(d.get("id", "")).strip())
        if r is None:
            continue
        base = next((v for f, v in r.fix if f == "keywords"), r.keywords)
        have = {t.casefold() for t in keyword_terms(base)}
        add = []
        for phrase in (d.get("keywords") or [])[:KW_MAX_TERMS]:
            phrase = " ".join(str(phrase).replace(";", " ").split())
            if (not phrase or phrase.casefold() in have or len(re.sub(r"[\W_]", "", phrase)) < 2
                    or not any(_hits(phrase, t) for t in toks)
                    or sum(1 for o in rows if o is not r and ev[o.id] and _hits(phrase, ev[o.id])) >= 3):
                rejected += 1
                continue
            add.append(phrase)
            have.add(phrase.casefold())
        if add:
            kept += len(add)
            new = "; ".join([*keyword_terms(base), *add])
            r.fix = [(f, v) for f, v in r.fix if f != "keywords"] + [("keywords", new)]
            r.flags.append(f"AI-suggested keywords, found in the datasheets: {', '.join(add)}")
    say(f"  {kept} phrase(s) kept, {rejected} dropped (not in any datasheet, duplicate, or too broad)"
          f"{' [from cache]' if from_cache else f' [{rep.seconds}s, ${rep.cost_usd}]'}")


# ---------------------------------------------------------------- command
def cmd_library(args, cfg):
    cat = resolve_category(cfg, args.category)
    master = Path(cat["workbook"])
    src = ensure_writable(cpath(cfg, args.workbook) if args.workbook else master)
    wb = load_workbook(src)
    if "Library" not in wb.sheetnames:
        raise UserError(f"{src.name} has no Library sheet.")
    ws = wb["Library"]
    rows = read_rows(ws)
    if not rows:
        raise UserError("The Library is empty.")
    say(f"Category: {cat['name']}   {'applying to' if args.apply else 'checking'}: {src.name}   {len(rows)} Library rows"
          f"{'   APPLY' if args.apply else ''}")

    applied, problems = [], []
    if args.apply:
        for r in rows:
            if _t(ws.cell(r.row, COL["apply"]).value).casefold() not in ("yes", "y"):
                continue
            edits, bad = parse_fix(ws.cell(r.row, COL["fix"]).value)
            if bad or not edits:
                problems.append((r.id, "; ".join(bad) or "Apply? = Yes but column M is empty"))
                continue
            for f, v in edits:
                ws.cell(r.row, COL[f]).value = v or None
                setattr(r, f, v)
            applied.append((r.id, fix_text(edits).replace("\n", " ; ")))
        if not applied and not problems:
            raise UserError(f"No row in {src.name} has Apply? = Yes in column N – nothing to apply (did you save the file?).")

    spec_texts, client, sheets, sheet_texts = category_documents(cat)
    sheet_tokens = [tokens(t) for _, t in sheet_texts]
    if not spec_texts:
        say(f"NOTE: no redacted client spec with text in {cat['client_docs']} – evidence and coverage checks skipped.")
    gaps = run_checks(rows, spec_texts, client, sheets, sheet_tokens)
    if args.suggest_keywords:
        suggest_keywords(cfg, args, cat, rows, sheet_texts)
    ref_missing = unmatched_reference(reference_labels(cat["reference"]), rows)
    prepare_columns(ws)
    before = {r.row: (ws.cell(r.row, COL["fix"]).value, ws.cell(r.row, COL["apply"]).value,
                      ws.cell(r.row, COL["flags"]).value) for r in rows}
    write_annotations(ws, rows, evidence_too=False)
    # 19 Nov: N = Keep (a person decided the row stays as it is) survives a check – while its flags are the same.
    # A different flag means something changed: Keep is dropped so the person sees it.
    kept, keep_dropped = [], []
    for r in rows:
        m, n, k = before[r.row]
        if _t(n).casefold() != KEEP.casefold():
            continue
        if _t(ws.cell(r.row, COL["flags"]).value) == _t(k) and r.flags:
            ws.cell(r.row, COL["fix"]).value, ws.cell(r.row, COL["apply"]).value = m, KEEP
            kept.append(r.id)
        elif r.flags:
            keep_dropped.append(r.id)
    if not args.apply:  # a check leaves approved rows (N = Yes, M maybe edited by hand) for --apply
        for r in rows:
            m, n, _k = before[r.row]
            if str(n or "").strip().casefold() in ("yes", "y"):
                ws.cell(r.row, COL["fix"]).value, ws.cell(r.row, COL["apply"]).value = m, n

    stamp = dt.datetime.now().strftime("%Y%m%d-%H%M%S")
    hist = save_master(wb, src, "library-apply" if args.apply else "library")
    out = src
    run_tag = f"{stamp}_library_{cat['name']}{'_apply' if args.apply else ''}"
    csv_path = run_folder(cfg, "library", run_tag) / f"{run_tag}_review.csv"
    report(csv_path, rows, gaps, ref_missing, applied)

    open_flags = sum(1 for r in rows if r.flags and r.id not in kept)
    if str(ws["E1"].value or "").strip().casefold() == "yes" and open_flags:
        say(f"WARNING: Library E1 is Yes (reviewed) but {open_flags} rows are still flagged (not kept as they are). "
              "E1 = Yes unblocks `client` – set it only once every row has been checked.")
    applied_ids = {rid for rid, _ in applied}
    still = [{"id": r.id, "attribute": r.name, "flags": list(r.flags)} for r in rows if r.id in applied_ids and r.flags]
    if args.apply:
        say(f"Applied {len(applied)} row(s).")
        for rid, why in problems:
            say(f"  NOT applied {rid}: {why}")
        for x in still:  # 19 Nov: a fix applied, but the check is still true (e.g. no datasheet has the new keyword)
            say(f"  {x['id']}: still flagged – {' | '.join(x['flags'])}. If nothing more can be fixed (e.g. datasheets "
                f"don't state it), mark it Keep as is.")
    if kept:
        say(f"{len(kept)} row(s) kept as they are (Library N = Keep): {', '.join(kept)}.")
    if keep_dropped:
        say(f"Keep removed – the flags changed since: {', '.join(keep_dropped)}. Look at them again.")
    print_summary(rows, gaps, ref_missing)
    output_file("workbook", out)
    say(f"\nUpdated: {out}" + (f"\n  (before this run: {hist})" if hist else "") + f"\nReport:  {output_file('review', csv_path)}")
    say("Next: open it → Library. Column M = suggested fix (edit it if you like), column N = Apply?.\n"
          "  Bulk: filter column M (e.g. 'Keywords →'), select the N cells, type Yes, Ctrl+Enter. Save, close,\n"
          "  then  python run.py library --apply. Rows without a fix in M need your own edit.\n"
          "  When every row is checked: set E1 = Yes.")
    return {"workbook": out, "history": hist, "flagged": sum(1 for r in rows if r.flags), "applied": len(applied),
            "still_flagged": still, "kept": kept, "keep_dropped": keep_dropped,
            "not_applied": [{"id": rid, "why": why} for rid, why in problems]}
