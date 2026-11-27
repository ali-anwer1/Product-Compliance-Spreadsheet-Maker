"""Products screen: the table, its filters, the import question and import failures."""
from gui.model.common import _number, fmt_value


# ---------------------------------------------------------------- Products screen
OPS = ["at least", "at most", "equals", "contains"]
NO_ATTRIBUTE = "(any attribute)"


def attribute_label(a: dict) -> str:
    return f"{a['id']}  {a['name']}" + (f" ({a['unit']})" if a.get("unit") else "")


def product_rows(data: dict, unticked, new_models=()) -> list[dict]:
    """Rows of the Products table from readers.products(); ticked = not in `unticked` (new products are ticked)."""
    off = {m.casefold() for m in unticked}
    rows = []
    for p in data.get("products", []):
        rows.append({"id": p["model"], "model": p["model"], "brand": p["brand"], "configuration": p["configuration"],
                     "added": fmt_value(p["date_checked"]), "added_sort": p["date_checked"],
                     "to_review": p["not_reviewed"], "values": p["values"],
                     "_tick": p["model"].casefold() not in off})
    return rows


def matches(value, op: str, wanted: str) -> bool | None:
    """Does a product value pass the attribute filter? None = the wanted value isn't usable for this op
    (e.g. 'at least' with text). A range value ('100 to 240') passes 'at least' on its upper end and
    'at most' on its lower end; Not stated / empty never passes."""
    if value is None or str(value).strip() == "" or str(value).strip().casefold() == "not stated":
        return False
    if op in ("at least", "at most"):
        w = _number(wanted)
        if w is None:
            return None
        n = _number(value)
        if n is None:
            from validate import parse_span
            span = parse_span(value)
            if not span:
                return False
            n = span[1] if op == "at least" else span[0]
        return n >= w if op == "at least" else n <= w
    if op == "equals":
        w, n = _number(wanted), _number(value)
        if w is not None and n is not None:
            return n == w
        return str(value).strip().casefold() == str(wanted).strip().casefold()
    if op == "contains":
        return str(wanted).strip().casefold() in str(value).casefold()
    return None


def filter_products(rows: list[dict], text: str = "", brands=None, attr: str = "", op: str = "at least",
                    wanted: str = "", reviewed_only: bool = False) -> tuple[list[dict], str]:
    """(rows shown, note). brands = the ticked brand names (None = all); attr = a Library ID or ''."""
    words = (text or "").casefold().split()
    note = ""
    use_attr = bool(attr) and str(wanted).strip() != ""
    if use_attr and matches("1", op, wanted) is None:
        note, use_attr = f"Type a number for “{op}”.", False
    out = []
    for r in rows:
        if words and not all(w in r["model"].casefold() for w in words):
            continue
        if brands is not None and r["brand"] not in brands:
            continue
        if reviewed_only and r["to_review"]:
            continue
        if use_attr and not matches(r["values"].get(attr), op, wanted):
            continue
        out.append(r)
    return out, note


def selection_text(rows: list[dict], shown: list[dict]) -> str:
    n = sum(1 for r in rows if r["_tick"])
    extra = f" · {len(shown)} shown" if len(shown) != len(rows) else ""
    return f"{n} of {len(rows)} selected – Rank compares only these{extra}"


def import_question(n: int, profile_label_text: str, local: bool, avg: dict | None = None) -> str:
    """The Yes/No question before an import; avg = readers.average_cost() for that profile."""
    where = "on this laptop (local model)" if local else "to the cloud AI model"
    cost = ""
    if avg and avg.get("calls"):
        cost = (f"\n\nSo far a datasheet has taken about {avg['seconds']:.0f} s"
                + ("" if local else f" and cost about US${avg['cost']:.3f}") + f" ({avg['calls']} earlier call(s)).")
    return (f"Read {n} new datasheet(s) with {profile_label_text}?\n\nEach datasheet is one AI call, sent {where}. "
            f"You can press Stop between datasheets.{cost}")


def key_problem(halted) -> bool:
    """The run stopped because of the API key (refused, or none set) – the window then offers Set API key…"""
    t = str(halted or "").casefold()
    return "api key" in t and ("refused" in t or "no api key" in t)


def failure_text(failed, halted=None, what: str = "datasheet", shown: int = 6, limit: int = 300) -> str:
    """The message box after a run in which files failed. failed = [(name, reason)] from specs/client."""
    if not failed:
        return ""
    def short(t):
        t = " ".join(str(t).split())
        return t if len(t) <= limit else t[:limit - 1] + "…"
    lines = [f"{len(failed)} {what}(s) failed:"]
    lines += [f"• {name} – {short(reason)}" for name, reason in failed[:shown]]
    if len(failed) > shown:
        lines.append(f"• … and {len(failed) - shown} more – see the log at the bottom of the window.")
    if halted:
        lines.append("\nThe run stopped there: this is a settings or connection problem, so the other files "
                     "would have failed the same way. Fix it, then run again – files already done are skipped.")
    else:
        lines.append("\nThe other files were processed. Run again to retry the failed ones – files already done "
                     "are skipped.")
    return "\n".join(lines)
