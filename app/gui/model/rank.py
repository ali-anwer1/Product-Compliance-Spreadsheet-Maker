"""Rank screen: rows, scores, statuses and the Why? text."""
from gui.model.common import FAIL, GOOD, PLAIN, WARN, plural


# ---------------------------------------------------------------- stage 6: Rank screen
STATUS_KINDS = (("FULLY COMPLIANT", GOOD), ("COMPLIANT", GOOD), ("BEST AVAILABLE", WARN), ("REVIEW", WARN),
                ("UNREVIEWED", WARN), ("PARTIAL", FAIL), ("LIBRARY NOT", FAIL))


def status_kind(status: str) -> str:
    s = (status or "").upper()
    return next((k for prefix, k in STATUS_KINDS if s.startswith(prefix)), PLAIN)


def score_text(score) -> str:
    return "" if score is None else f"{score * 100:.1f} %"


def score_bar(score, width: int = 10) -> str:
    """A text bar for the table (Tk's table can't draw one): ██████░░░░"""
    if score is None:
        return ""
    n = max(0, min(width, round(score * width)))
    return "█" * n + "░" * (width - n)


def rank_row(d: dict) -> dict:
    return {"id": d["model"], "rank": d["rank"], "star": "★" if d.get("slot") else "", "model": d["model"],
            "brand": d.get("brand", ""), "score": score_text(d.get("score")), "bar": score_bar(d.get("score")),
            "score_n": -1 if d.get("score") is None else d["score"], "status": d.get("status", ""),
            "kind": status_kind(d.get("status", "")), "mand": d.get("mand_fails", 0), "ns": d.get("not_stated", 0),
            "slot_n": 0 if d.get("slot") else 1, "_d": d}


RANK_SORT_BY = {"score": "score_n", "bar": "score_n", "star": "slot_n"}


def _item_name(item: str) -> str:
    """'SM-A01 Screen size (M)' → 'Screen size (Mandatory)'"""
    s = item.strip()
    head, _, rest = s.partition(" ")
    s = rest if rest and "-" in head else s
    return s[:-4] + " (Mandatory)" if s.endswith(" (M)") else s


def why_text(d: dict | None, top: int = 0) -> str:
    """The Why? panel for one ranked product."""
    if not d:
        return "Select a product to see why it placed where it did."
    lines = [f"#{d['rank']}  {d['model']}" + (f"  ({d['brand']})" if d.get("brand") else ""),
             f"Score {score_text(d.get('score')) or '–'} · {d.get('status', '')}" +
             (f" · in Compliance ({d['slot']})" if d.get("slot") else ""), ""]
    mf = d.get("mand_fail_items") or []
    lines.append(f"Mandatory requirements missed ({len(mf)}):" if mf else "Misses no Mandatory requirement.")
    lines += [f"  • {_item_name(x)}" for x in mf]
    other = [x for x in (d.get("fail_items") or []) if not x.endswith(" (M)")]
    if other:
        lines += ["", f"Other requirements failed ({len(other)}):"] + [f"  • {_item_name(x)}" for x in other]
    ns = d.get("ns_items") or []
    lines += ["", f"Not stated in the datasheet ({len(ns)}) – ask the vendor:" if ns else "Every value is stated."]
    lines += [f"  • {_item_name(x)}" for x in ns]
    if d.get("review"):
        lines += ["", f"{d['review']} result(s) need a person (Override in Excel) before they count."]
    if d.get("unreviewed"):
        lines += [f"{d['unreviewed']} spec row(s) not reviewed yet (Review → Product specs)."]
    return "\n".join(lines)


def not_stated_list(d: dict | None, project: str = "") -> str:
    """What *Copy not-stated list* puts on the clipboard – to paste into a message to the vendor."""
    if not d or not d.get("ns_items"):
        return ""
    head = f"{d['model']} – values not stated in the datasheet" + (f" (for {project})" if project else "") + ":"
    return "\n".join([head] + [f"- {_item_name(x)}" for x in d["ns_items"]])


def rank_button_text(n: int) -> str:
    return f"Rank {plural(n, 'selected product')}"


def rank_notes(results: dict | None, master_newer: bool, stale: bool, ticked: int, total: int,
               missing: list[str] | None = None) -> list[str]:
    """One line each: what the person should know before ranking."""
    out = []
    if master_newer:
        out.append("The master changed after this copy was made (new or corrected product data) – the copy is refreshed "
                   "from it before ranking (tick below).")
    if missing:
        out.append(f"{plural(len(missing), 'ticked product')} not in this copy yet ({', '.join(missing[:3])}"
                   f"{' …' if len(missing) > 3 else ''}) – the copy is refreshed first.")
    if stale:
        out.append("The requirements were changed after this ranking – rank again.")
    if total and ticked < total:
        out.append(f"{ticked} of {total} products ticked on step 2 Products – only these are ranked.")
    if results is not None and not results.get("ranked"):
        out.append("Not ranked yet.")
    elif results and not results.get("complete"):
        out.append("The full ranking (CSV) wasn't found – showing the top products from the Ranking sheet.")
    return out
