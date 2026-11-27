"""New project and New category: typed requirements (rules, hints, examples), the PDF status, the new category's
checks."""
from pathlib import Path
from gui.model.common import NO_CHANGE, _number, fmt_value


# ---- New category (stage 7, 23 Nov)
def category_slug(label: str) -> str:
    """"Document camera" → "document-camera" (the folders' and config.toml's name)."""
    import re as _re
    return _re.sub(r"[^a-z0-9]+", "-", (label or "").casefold()).strip("-")[:31]


def default_id_prefix(name: str) -> str:
    from category_cmd import default_prefix
    return default_prefix(name) if name else ""


def datasheet_rows(paths: list) -> list[dict]:
    """The New category screen's datasheet list: file, product (= file name), brand (first word)."""
    out = []
    for p in paths:
        p = Path(p)
        out.append({"id": str(p), "file": p.name, "product": p.stem, "brand": (p.stem.split() or [p.stem])[0]})
    return out


def new_category_problems(label: str, name: str, prefix: str, source: str, pdfs: list, typed: str,
                          sheets: list, existing: list[str]) -> list[str]:
    """What is still missing before *Create category* can run (shown under the form; empty = ready)."""
    import re as _re
    out = []
    if not (label or "").strip():
        out.append("type the category's name (A)")
    elif not _re.fullmatch(r"[a-z0-9][a-z0-9_-]{1,30}", name or ""):
        out.append("short name: 2–31 lower-case letters, digits, - or _ (A)")
    elif name in existing:
        out.append(f"a category called {name!r} already exists (A)")
    if not _re.fullmatch(r"[A-Za-z]{2,3}", prefix or ""):
        out.append("ID prefix: 2–3 letters (A)")
    if source == "pdf" and not pdfs:
        out.append("choose the client's requirement PDF (B)")
    if source == "typed" and len([ln for ln in (typed or "").splitlines() if ln.strip()]) < 3:
        out.append("type at least 3 requirements, one per line (B)")
    if not sheets:
        out.append("add at least one product datasheet (C)")
    return out


def brands_note(sheets: list[dict], limit: int = 4) -> str:
    brands = sorted({r["brand"] for r in sheets}, key=str.casefold)
    if not brands:
        return "No datasheets yet."
    sent = min(len(brands), limit)
    return (f"{len(sheets)} datasheet(s), {len(brands)} brand(s): {', '.join(brands)}. One datasheet per brand "
            f"({sent}) goes to the AI model with the requirements, to learn the datasheets' wording.")


NEW_CATEGORY_DONE = ("The category {label} is set up: its master workbook and its draft Library ({rows} attributes, "
                     "{flagged} flagged by the script).\n\nNext:\n"
                     "1. Check every Library row – Review → Library shows the flagged ones; open the Library in Excel "
                     "for the rest (check type, unit, priority, keywords).\n"
                     "2. Mark Library reviewed (Library tab) – until then mapping a client document is blocked. "
                     "The window then offers a project from the requirements you gave here.\n"
                     "3. Products → Import the datasheets, then Review and Rank.")


def library_review_text(reviewed: bool, flagged: int, kept: int) -> str:
    """The line at the top of the Library tab (stage 7): where the Library stands and what to do."""
    if reviewed:
        return (f"Library reviewed (E1 = Yes). {flagged} row(s) still flagged by the last check"
                f"{f', {kept} marked {NO_CHANGE}' if kept else ''}. Fixes here change the master; check again after.")
    return ("Library NOT reviewed yet – mapping client documents is blocked. Check every row: the flagged ones here, "
            "the rest in Excel (Open the Library in Excel). Then press Mark Library reviewed.")


# ---------------------------------------------------------------- New project (stage 5, 19 Nov)
CHECK_HINTS = {
    "MIN": "type the smallest value the client accepts in Requirement",
    "MAX": "type the largest value the client accepts in Requirement",
    "RANGE": "Requirement = the lowest, Up to = the highest value the client accepts",
    "COVERS": "the range the product must cover: Requirement = from, Up to = to (Up to empty = it must include "
              "Requirement)",
    "YESNO": "Yes if the client requires it, No if the client doesn't want it",
    "CONTAINS": "a word the product's value must contain (e.g. Android)",
    "MANUAL": "free text – a person compares it",
}
# (c) when the category has no products with a value and the Library row says nothing: an example per rule
GENERIC_EXAMPLE = {"MIN": "a number – for \"at least 75 inch\" type 75", "MAX": "a number – for \"at most 30 kg\" type 30",
                   "RANGE": "two numbers – for \"between 10 and 20\" type 10 and 20 in Up to",
                   "COVERS": "two numbers – for \"100–240 V\" type 100 and 240 in Up to", "YESNO": "Yes",
                   "CONTAINS": "a word, e.g. Android", "MANUAL": "the client's words"}
NUMERIC_CHECKS = ("MIN", "MAX", "RANGE", "COVERS")


def rule_for(check: str) -> str:
    """MIN → 'at least' … (the Rule column, 19 Nov fix 4)."""
    from project import RULE_WORDS
    return RULE_WORDS.get((check or "").upper(), check or "")


def _numbers(v) -> list[float]:
    """The numbers in a stored spec value: 75 → [75]; '100 to 240' → [100, 240]; text / Not stated → []."""
    if isinstance(v, bool) or v is None:
        return []
    if isinstance(v, (int, float)):
        return [float(v)]
    s = str(v).strip()
    parts = s.split(" to ") if " to " in s else [s]
    out = []
    for x in parts:
        n = _number(x)
        if n is None:
            return []
        out.append(n)
    return out


def value_examples(data: dict | None) -> dict:
    """{attribute id: (example text, products with a value)} from api.products(): numbers as lowest–highest
    ("65–86 inch"), text as up to 3 distinct values. Not stated / empty values are left out."""
    if not data:
        return {}
    out = {}
    for a in data.get("attributes", []):
        vals = [p["values"].get(a["id"]) for p in data.get("products", [])]
        vals = [v for v in vals if v not in (None, "") and str(v).strip().casefold() != "not stated"]
        if not vals:
            continue
        unit = f" {a['unit']}" if a.get("unit") else ""
        if a.get("check") in NUMERIC_CHECKS:
            nums = [n for v in vals for n in _numbers(v)]
            if not nums:
                continue
            lo, hi = min(nums), max(nums)
            text = f"{lo:g}{unit}" if lo == hi else f"{lo:g}–{hi:g}{unit}"
        else:
            seen = []
            for v in vals:
                t = fmt_value(v)
                if t.casefold() not in [x.casefold() for x in seen]:
                    seen.append(t)
            text = ", ".join(seen[:3]) + (" …" if len(seen) > 3 else "")
        out[a["id"]] = (text, len(vals))
    return out


def attribute_hint(choice: dict | None, examples: dict | None = None) -> str:
    """The text under the typed table for the chosen attribute: rule, unit, what to type, and an example –
    (a) the category's products' values, (b) the Library's "What to look for", (c) a generic one – saying which."""
    if not choice:
        return ("Double-click a row for a form: pick the attribute from the Library (type a few letters to narrow the "
                "list), then type the Requirement. Priority empty = the Library's default.")
    check = (choice.get("check") or "").upper()
    unit = f", unit: {choice['unit']}" if choice.get("unit") else ""
    what = CHECK_HINTS.get(check, "the value the client asks for")
    head = f"{choice['name']} – rule: {rule_for(check)}{unit}. {what[:1].upper()}{what[1:]}."
    ex = (examples or {}).get(choice.get("id"))
    if ex:
        text, n = ex
        tail = f"Example – {'your product' if n == 1 else f'your {n} products'}: {text}."
    elif (choice.get("look_for") or "").strip():
        tail = f"Example – the Library's \"What to look for\": {choice['look_for'].strip()}"
    else:
        tail = f"Example – {GENERIC_EXAMPLE.get(check, 'the value the client asks for')}."
    return f"{head}\n{tail}"


def filter_choices(choices: list[str], text: str) -> list[str]:
    """The drop-down's labels containing every typed word (any case, any order) – typing narrows the list."""
    words = (text or "").casefold().split()
    return [c for c in choices if all(w in c.casefold() for w in words)]


def pick_choice(choices: list[str], text: str) -> str | None:
    """What a typed drop-down cell becomes: the label typed exactly (any case), or the only label left by the filter;
    None = not one label from the list (the cell isn't changed)."""
    t = (text or "").strip()
    exact = next((c for c in choices if c.casefold() == t.casefold()), None)
    if exact or not t:
        return exact
    left = filter_choices(choices, t)
    return left[0] if len(left) == 1 else None


def typed_table_row(n: int, r: dict, choices: list[dict] | None = None) -> dict:
    by_label = {c["label"]: c for c in (choices or [])}
    c = by_label.get(r.get("attr", ""))
    return {"id": str(n), "attr": r.get("attr", ""), "rule": rule_for(c["check"]) if c else r.get("rule", ""),
            "value": r.get("value", ""), "value2": r.get("value2", ""), "priority": r.get("priority", "")}


def typed_rows_from_requirements(rows: list[dict], choices: list[dict]) -> list[dict]:
    """A typed project's requirements (readers.requirements) → the typed table's rows, to edit them again."""
    by_id = {c["id"]: c for c in choices}
    out = []
    for n, r in enumerate(rows, start=1):
        c = by_id.get(r["id"])
        out.append({"id": str(n), "attr": c["label"] if c else r["id"], "rule": rule_for(c["check"]) if c else "",
                    "value": r.get("typed_value", ""), "value2": r.get("typed_value2", ""),
                    "priority": r.get("priority", "")})
    return out


def typed_rows_for_api(rows: list[dict], choices: list[dict]) -> list[dict]:
    """The typed table → typed_copy's rows (attribute label → Library ID); rows left completely empty are dropped."""
    by_label = {c["label"]: c["id"] for c in choices}
    out = []
    for r in rows:
        if not any(str(r.get(k, "")).strip() for k in ("attr", "value", "value2", "priority")):
            continue
        out.append({"id": by_label.get(r.get("attr", ""), ""), "value": r.get("value", ""),
                    "value2": r.get("value2", ""), "priority": r.get("priority", "")})
    return out


def pdf_status(staged: dict | None, provider: str = "") -> str:
    if not staged:
        return "No PDF chosen."
    if staged.get("redacted"):
        return f"{staged['name']}.pdf – already redacted: it goes straight to mapping."
    return (f"{staged['name']}.pdf – will be redacted on this laptop first: the preview opens and you confirm before "
            f"anything is sent{' to ' + provider if provider else ''}.")
