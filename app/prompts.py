"""Builds the prompts from the workbook: datasheet extraction (Prompt 4, column G) and client-spec
mapping (Prompt 1, column A).

The rule lines are read from the constant cells of the Prompts sheet, so editing a prompt in the
workbook changes what the script sends. The first line and the attribute list are formulas in the
workbook (openpyxl can't calculate them), so they are rebuilt here from the Library sheet.
"""
from dataclasses import dataclass

LIBRARY_FIRST_ROW = 4
LIBRARY_LAST_ROW = 153
PROMPT4_COL = 7          # column G
PROMPT4_FIRST_ROW = 5    # first line (formula) – rebuilt below
ATTR_HEADER_PREFIX = "ATTRIBUTE LIST"


@dataclass
class Attribute:
    id: str
    section: str
    name: str
    unit: str
    check: str
    priority: str
    look_for: str
    # Library columns H–J – used only by the review checks in validate.py, never sent to the model
    # (so filling them in doesn't change the prompt or invalidate cached replies).
    keywords: str = ""   # H: a quote / client wording for this attribute should contain one of these
    exclude: str = ""    # I: words that suggest the quote is about a different attribute
    mapping: str = ""    # J: ranked terms → numbers for the number check, e.g. Wi-Fi 6E=6.5; stereo=2


def _t(v) -> str:
    return "" if v is None else str(v).strip()


def read_library(wb) -> tuple[str, list[Attribute]]:
    ws = wb["Library"]
    category = _t(ws["B1"].value)
    attrs = []
    for r in range(LIBRARY_FIRST_ROW, LIBRARY_LAST_ROW + 1):
        id_ = _t(ws.cell(r, 1).value).upper()
        if not id_:
            continue
        attrs.append(Attribute(
            id=id_,
            section=_t(ws.cell(r, 2).value),
            name=_t(ws.cell(r, 3).value),
            unit=_t(ws.cell(r, 4).value),
            check=_t(ws.cell(r, 5).value).upper(),
            priority=_t(ws.cell(r, 6).value),
            look_for=_t(ws.cell(r, 7).value),
            keywords=_t(ws.cell(r, 8).value),
            exclude=_t(ws.cell(r, 9).value),
            mapping=_t(ws.cell(r, 10).value),
        ))
    if not category:
        raise ValueError("Library!B1 (category name) is empty.")
    if not attrs:
        raise ValueError("The Library sheet has no attribute IDs in A4:A153.")
    return category, attrs


def _rule_lines(wb, col: int = PROMPT4_COL, first_row: int = PROMPT4_FIRST_ROW) -> list[str]:
    """Constant lines of a prompt, from the line after the first one up to and including the
    ATTRIBUTE LIST header. Formula cells are skipped (there should be none in that block)."""
    ws = wb["Prompts"]
    lines = []
    r = first_row + 1
    while r < first_row + 200:
        v = ws.cell(r, col).value
        s = "" if v is None else str(v)
        if s.startswith("="):
            r += 1
            continue
        lines.append(s)
        if s.startswith(ATTR_HEADER_PREFIX):
            return lines
        r += 1
    raise ValueError(f"Could not find the 'ATTRIBUTE LIST' line in Prompts column {'ABCDEFGH'[col - 1]}.")


# Added by the script (not in the workbook) – the schema has a required "quote" and "options" per
# row and a top-level "configuration"; validate.py checks each quote against the PDF text.
# Inserted just before the ATTRIBUTE LIST line.
QUOTE_RULES = [
    "",
    "QUOTE AND OPTION RULES (each row also has a quote field and an options field)",
    "12. Quote: for every value taken from the document, copy into quote the exact words from the document that show it, "
    "usually the label and the value together (e.g. Number of microphones 4). Copy them exactly as written: "
    "do not translate, convert, shorten, reorder or reword them. Keep the quote under 25 words.",
    "13. If the value is Not stated, leave quote empty. For a WEB: value, copy the words from the web page.",
    "14. Never make up a quote. If no words in the document support a value, the value is Not stated.",
    "15. options: when the document offers several options for this attribute (rule 9), list the ones you did not use, "
    "e.g. 6 GB / 8 GB. Leave it empty when the document gives only one value.",
    "16. configuration (top level): the configuration the values were taken from, e.g. 8GB RAM + 256GB, 5G model, "
    "extended battery. Leave it empty if the product has only one configuration.",
    "",
]


# Short output for local models (26 Nov, user: local imports took 2.5–7 min, nearly all of it spent WRITING ~4,000
# tokens – a row per attribute with page + section, quote and options, Not stated ones included).
# First try (26 Nov 15:35): rows only for what the document gives – 2.4× faster, but qwen3.5:4b then skipped whole
# groups (16 of the cloud's 44 values missed instead of 4). Now: a row for EVERY attribute as before (that keeps the
# model going through the whole list), but slim – a Not stated row is just id + value, a found value has page and
# quote, no section text, options only when rule 9 applies. validate.py reads both forms.
# Result (26 Nov 15:54, Hisense 75WE3FE, qwen3.5:4b): 272 s (full reply 347 s), 3,222 tokens; against the cloud's 44
# values 39 the same, 2 missed, 19 extra, 1 unchecked (full reply: 38 / 4 / 24 / 5). Also tried (16:04): each row as a
# list without key names – only 9 % shorter (2,943 tokens, 238 s), and qwen mixed up the positions (a note where the
# quote belongs, 62 quotes not found). Key names cost few tokens; dropped.
# Also tried (26 Nov 20:13): the Library in 4 calls of 24 attributes – 327 s (+20 %), and less accurate (38 same,
# 4 missed, 18 extra, 4 unchecked vs 39 / 2 / 13 / 1 in one call); reverted.
COMPACT_SHAPE = ('{"model": "<the model name above>", "brand": "<manufacturer>", "configuration": "<the configuration '
                 'compared, or empty>", "rows": [{"id": "<ID>", "value": "<value>", "page": <page number>, '
                 '"quote": "<the exact words from the document>"}, {"id": "<ID>", "value": "Not stated"}]}')
COMPACT_RULES = [
    "",
    "SHORT ROWS – this run (overrides the shape above and the rules on Source)",
    "C1. Still one row for EVERY attribute in the list, in the same order (rule 1).",
    "C2. A value from the document: id, value, page and quote. page = the number of the page the quote is on (the "
    "document text marks each page with --- Page N ---). No section headings, no notes.",
    "C3. Not stated: write only the id and \"value\": \"Not stated\" – no page, no quote.",
    "C4. Add \"options\": \"<the other options>\" to a row only when rule 9 applies.",
]


def build_specs_prompt(wb, model_name: str, text_mode: bool, compact: bool = False) -> str:
    """compact = the short output for local models (COMPACT_RULES, specs_schema(compact=True))."""
    category, attrs = read_library(wb)
    where = "the document text at the end of this message" if text_mode else "the attached document"
    first = f"You are extracting specifications for a {category.lower()} from {where}, to fill a product database."
    body = [l.replace("{{MODEL}}", model_name) for l in _rule_lines(wb)]
    if compact:
        body = [COMPACT_SHAPE if l.startswith('{"model"') else
                l.replace("All values are strings.", "All values are strings except page.") for l in body]
    body = body[:-1] + QUOTE_RULES + (COMPACT_RULES + [""] if compact else []) + body[-1:]  # last = ATTRIBUTE LIST
    attr_lines = [
        f"{a.id} | {a.name} | {a.unit or '-'} | {a.check} | {a.look_for}" for a in attrs
    ]
    return "\n".join([first, *body, *attr_lines])


def specs_schema(attr_ids: list[str], compact: bool = False) -> dict:
    """JSON schema for structured output. IDs are limited to the Library list. compact = the short rows for local
    models: id and value always; page (a number), quote and options only when there is one."""
    if compact:
        return {
            "type": "object",
            "properties": {
                "model": {"type": "string"},
                "brand": {"type": "string"},
                "configuration": {"type": "string"},
                "rows": {"type": "array", "items": {
                    "type": "object",
                    "properties": {"id": {"type": "string", "enum": attr_ids}, "value": {"type": "string"},
                                   "page": {"type": "integer"}, "quote": {"type": "string"},
                                   "options": {"type": "string"}},
                    "required": ["id", "value"],
                    "additionalProperties": False}},
            },
            "required": ["model", "brand", "configuration", "rows"],
            "additionalProperties": False,
        }
    return {
        "type": "object",
        "properties": {
            "model": {"type": "string"},
            "brand": {"type": "string"},
            "configuration": {"type": "string"},
            "rows": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "id": {"type": "string", "enum": attr_ids},
                        "value": {"type": "string"},
                        "source": {"type": "string"},
                        "quote": {"type": "string"},
                        "options": {"type": "string"},
                    },
                    "required": ["id", "value", "source", "quote", "options"],
                    "additionalProperties": False,
                },
            },
        },
        "required": ["model", "brand", "configuration", "rows"],
        "additionalProperties": False,
    }


# ---------------------------------------------------------------- round 2: client document → Client Input
PROMPT1_COL = 1          # column A
PROMPT1_FIRST_ROW = 5    # first line (formula) – rebuilt below
NEW_IDS = [f"NEW-{i:02d}" for i in range(1, 21)]
PRIORITIES = ["Mandatory", "Important", "Optional"]
CONFIDENCES = ["High", "Medium", "Low"]

# Replaces Prompt 1's OUTPUT lines (a pipe-delimited table) – the script needs JSON.
CLIENT_OUTPUT = [
    "OUTPUT: return ONLY a JSON object – no text before or after it and no code fences – in exactly this shape:",
    '{"reference_model": "<the client\'s current or named product, or empty>", "no_requirements": false, '
    '"rows": [{"id": "<ID>", "value": "<requirement value>", "value2": "<RANGE or COVERS upper limit, or empty>", '
    '"priority": "Mandatory|Important|Optional", "client_wording": "<the client\'s exact words>", '
    '"confidence": "High|Medium|Low", "note": "<note, or empty>"}]}',
    "All values are strings. 'Row' in the rules below means one object in rows. The table columns named in the rules "
    "map to these fields: Requirement value = value, Value 2 = value2, Client wording = client_wording.",
]

# Added just before the ATTRIBUTE LIST line. They override rule 10's table-only wording.
CLIENT_JSON_RULES = [
    "",
    "JSON RULES (these take priority over the table wording above)",
    "14. reference_model: if the document names the client's current product, or a product the requirements are "
    "written around (e.g. \"replace our existing <brand> <model>\", \"<brand> <model> or equivalent\"), "
    "copy that product name exactly as written in the document. Otherwise leave it empty. Put it here, not in Note.",
    "15. no_requirements: true only when the document gives a product name and no requirements (rule 10) – "
    "rows is then empty. Otherwise false.",
    "16. client_wording: copy the client's words for that requirement exactly as they appear in the document – the "
    "label and the value together where there is one (e.g. Weight: Maximum 1.5 kg). Do not shorten, reorder, "
    "translate, convert, correct or join separate parts with '...'. Keep it to that one requirement.",
    "17. Never make up a requirement or its wording. A requirement you cannot quote from the document must not be in rows.",
    "18. If you converted a unit or number, say so in note (e.g. converted 4 ft to 1.2 m).",
    "",
]


def _replace_output_lines(lines: list[str], replacement: list[str] | None = None) -> list[str]:
    """Swap the OUTPUT line and its table header line for the JSON instruction."""
    replacement = CLIENT_OUTPUT if replacement is None else replacement
    for i, line in enumerate(lines):
        if line.strip().upper().startswith("OUTPUT"):
            j = i + 1
            while j < len(lines) and not lines[j].strip():
                j += 1
            if j < len(lines) and "|" in lines[j]:
                return lines[:i] + replacement + lines[j + 1:]
            return lines[:i] + replacement + lines[i + 1:]
    raise ValueError("Could not find the OUTPUT line of the prompt in the Prompts sheet.")


def build_client_prompt(wb, text_mode: bool) -> str:
    category, attrs = read_library(wb)
    where = "at the end of this message" if text_mode else "attached"
    first = (f"You are helping fill in a product compliance sheet for a {category.lower()}. "
             f"The client's requirement document is {where}.")
    body = _replace_output_lines(_rule_lines(wb, PROMPT1_COL, PROMPT1_FIRST_ROW))
    body = body[:-1] + CLIENT_JSON_RULES + body[-1:]  # last line is the ATTRIBUTE LIST header
    attr_lines = [f"{a.id} | {a.name} | {a.unit or '-'} | {a.check} | {a.look_for}" for a in attrs]
    attr_lines += [f"NEW-01 … NEW-20 | Additional requirement that matches no attribute above | - | MANUAL | see rule 7"]
    return "\n".join([first, *body, *attr_lines])


def client_schema(attr_ids: list[str]) -> dict:
    return {
        "type": "object",
        "properties": {
            "reference_model": {"type": "string"},
            "no_requirements": {"type": "boolean"},
            "rows": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "id": {"type": "string", "enum": attr_ids + NEW_IDS},
                        "value": {"type": "string"},
                        "value2": {"type": "string"},
                        "priority": {"type": "string", "enum": PRIORITIES},
                        "client_wording": {"type": "string"},
                        "confidence": {"type": "string", "enum": CONFIDENCES},
                        "note": {"type": "string"},
                    },
                    "required": ["id", "value", "value2", "priority", "client_wording", "confidence", "note"],
                    "additionalProperties": False,
                },
            },
        },
        "required": ["reference_model", "no_requirements", "rows"],
        "additionalProperties": False,
    }


# ---------------------------------------------------------------- new category: sample documents → Library draft
PROMPT3_COL = 5          # column E
PROMPT3_FIRST_ROW = 5    # first line (formula, uses E3) – rebuilt below
LIBRARY_CHECKS = ["MIN", "MAX", "RANGE", "COVERS", "YESNO", "CONTAINS", "MANUAL"]
LIBRARY_PRIORITIES = ["Important", "Optional"]
EVIDENCE_FROM = ["client", "datasheet", "typical"]

LIBRARY_OUTPUT = [
    "OUTPUT: return ONLY a JSON object – no text before or after it and no code fences – in exactly this shape:",
    '{"notes": "<rule 11 remarks, or empty>", "rows": [{"section": "<section name>", "attribute": "<attribute>", '
    '"unit": "<unit or empty>", "check": "MIN|MAX|RANGE|COVERS|YESNO|CONTAINS|MANUAL", "priority": "Important|Optional", '
    '"look_for": "<what to look for>", "keywords": "<keywords>", "exclude": "<exclude words, or empty>", '
    '"mapping": "<term=number pairs, or empty>", "evidence": "<exact words from one document, or empty>", '
    '"evidence_from": "client|datasheet|typical"}]}',
    "All values are strings. The table columns named in the rules map to these fields: Check type = check, "
    "Default priority = priority, What to look for = look_for, Keywords = keywords, Exclude = exclude, Mapping = mapping.",
]
LIBRARY_RULE1 = ("1. Section: a short section name (e.g. Display, Connectivity, Audio). Do not write IDs – the script "
                 "numbers the attributes in the order you list them, so list them section by section.")
LIBRARY_JSON_RULES = [
    "",
    "JSON RULES (these take priority over the table wording above)",
    "13. evidence: copy the exact words from ONE of the documents that this attribute is based on – the client "
    "specification's wording when it has one, otherwise a datasheet's – usually the label and the value together "
    "(e.g. Brightness: 400 cd/m2). In a table, copy the label cell and the value cell together (e.g. Panel Size "
    "75 inches), not only the value. Copy them exactly as written: do not translate, shorten, reorder or reword them. "
    "Keep it under 25 words.",
    "14. evidence_from: client (the words are from a client specification), datasheet (from a datasheet), or typical "
    "(no document has it; added because it typically appears for this category – leave evidence empty).",
    "15. Every requirement in the client specification(s) should be covered by an attribute. Leave out price, "
    "delivery and payment terms.",
    "16. notes: the remark asked for in rule 11, or anything the reviewer should know. Otherwise empty.",
    "",
]


def _prompt3_lines(wb) -> list[str]:
    """Constant lines of Prompt 3 (Prompts column E) after its first line, up to the last non-empty one."""
    ws = wb["Prompts"]
    lines = []
    for r in range(PROMPT3_FIRST_ROW + 1, PROMPT3_FIRST_ROW + 120):
        v = ws.cell(r, PROMPT3_COL).value
        s = "" if v is None else str(v)
        if not s.startswith("="):
            lines.append(s)
    while lines and not lines[-1].strip():
        lines.pop()
    if not lines:
        raise ValueError("Prompt 3 (Prompts column E) is empty in the template.")
    return lines


def build_library_prompt(template_wb, label: str) -> str:
    """Prompt 3 of the template, adapted for the script: JSON output, script-assigned IDs, evidence."""
    first = (f"Create a requirement checklist (attribute library) for comparing {label} products against "
             "client specifications.")
    body = [l.replace("the attached sample", "the sample") for l in _prompt3_lines(template_wb)]
    body = _replace_output_lines(body, LIBRARY_OUTPUT)
    body = [LIBRARY_RULE1 if l.strip().startswith("1. ID") else l for l in body]
    at = next((i for i, l in enumerate(body) if l.strip().lower().startswith("check types used")), len(body))
    body = body[:at] + LIBRARY_JSON_RULES + body[at:]
    tail = ["", "The sample documents are at the end of this message. Each starts with a line beginning with ===."]
    return "\n".join([first, *body, *tail])


def library_schema() -> dict:
    s = {"type": "string"}
    row = {"section": s, "attribute": s, "unit": s, "check": {"type": "string", "enum": LIBRARY_CHECKS},
           "priority": {"type": "string", "enum": LIBRARY_PRIORITIES}, "look_for": s, "keywords": s,
           "exclude": s, "mapping": s, "evidence": s,
           "evidence_from": {"type": "string", "enum": EVIDENCE_FROM}}
    return {
        "type": "object",
        "properties": {"notes": s, "rows": {"type": "array", "items": {
            "type": "object", "properties": row, "required": list(row), "additionalProperties": False}}},
        "required": ["notes", "rows"],
        "additionalProperties": False,
    }
