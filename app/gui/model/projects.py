"""Projects screen and the current project: category and project rows, the requirements view, the redacted export,
the delete questions."""
import datetime as dt
from gui.model.common import FAIL, GOOD, PLAIN, WARN, _rel_list, fmt_time, fmt_value, one_line, plural


def status_tags(st: dict | None) -> list[tuple[str, str]]:
    """The top bar's tags for a category_status() result: [(text, kind)]."""
    if not st:
        return [("No category", WARN)]
    if st.get("error"):
        return [(st["error"], FAIL)]
    lib = (f"Library reviewed ({st['attributes']})", GOOD) if st["library_reviewed"] else \
          (f"Library NOT reviewed ({st['attributes']})", FAIL)
    n, r = st["products"], st["rows_to_review"]
    return [lib, (plural(n, "product"), GOOD if n else WARN), (f"{r} rows to review", WARN if r else GOOD)]


def category_row(st: dict) -> dict:
    """One row of the Start screen's categories table."""
    if st.get("error"):
        lib, kind = st["error"], FAIL
    elif st["library_reviewed"]:
        lib, kind = f"reviewed · {st['attributes']}", GOOD
    else:
        lib, kind = f"NOT reviewed · {st['attributes']}", FAIL
    return {"id": st["category"], "category": st["label"], "library": lib, "library_kind": kind,
            "products": st["products"], "to_review": st["rows_to_review"], "workbook": st["workbook"],
            "exists": st["exists"]}


def stage_kind(stage: str) -> str:
    s = (stage or "").casefold()
    if "can't" in s:
        return FAIL
    if "to check" in s or s.startswith("no requirements"):
        return WARN
    if s.startswith("ranked"):
        return GOOD
    return PLAIN


def project_row(p: dict, labels: dict | None = None) -> dict:
    """One row of the Start screen's projects table, from a list_projects() entry. `labels`: category → label."""
    return {"id": f"{p['category']}|{p['document']}", "document": p["document"],
            "project": p.get("project") or "", "category": (labels or {}).get(p["category"], p["category"]),
            "category_name": p["category"], "modified": p.get("modified"), "last_change": fmt_time(p.get("modified")),
            "stage": p.get("stage", ""), "stage_kind": stage_kind(p.get("stage", "")),
            "copy": p.get("copy"), "folder": p.get("folder"), "report": p.get("report"), "chosen": p.get("chosen", []),
            "source": p.get("source") or "pdf"}


# ---- Export redacted PDF (6b C)
TYPED_NOTHING_SENT = ("This project's requirements were typed by hand – no client document was sent to an AI model, so "
                      "there is no redacted PDF to export.")


def is_typed(row: dict | None) -> bool:
    return bool(row) and (row.get("source") or "pdf") == "typed"


def redacted_export_name(document: str, day=None, text: bool = False) -> str:
    """Save dialog's default: "<document> - redacted <YYYY-MM-DD>.pdf" (typed requirements: "… - sent ….txt")."""
    import datetime as _dt
    safe = "".join(ch if ch not in '<>:"/\\|?*' else "_" for ch in document).strip() or "document"
    return f"{safe} - {'sent' if text else 'redacted'} {(day or _dt.date.today()):%Y-%m-%d}.{'txt' if text else 'pdf'}"


# ---------------------------------------------------------------- 19 Nov fix 1: step 1 for an open project
def requirement_row(r: dict) -> dict:
    """One row of the read-only requirements table (readers.requirements)."""
    return {"id": f"{r['row']}", "rid": r["id"], "attribute": r["attribute"], "rule": r["rule"],
            "value": fmt_value(r["value"]), "value2": fmt_value(r["value2"]), "unit": r["unit"],
            "priority": r["priority_shown"], "wording": one_line(r["wording"], 200),
            "check": "CHECK" if r["flags"] else "", "_row": r}


def requirements_heading(req: dict) -> str:
    """'Smartboard · prepared by A. Tester · typed by hand · 12 requirements (2 to check)'"""
    n = len(req["rows"])
    checks = sum(1 for r in req["rows"] if r["flags"])
    parts = [req.get("category_label") or "", f"prepared by {req['prepared_by']}" if req.get("prepared_by") else "",
             "typed by hand" if req["source"] == "typed" else f"from {req['document']}.pdf",
             plural(n, "requirement") + (f" ({checks} to check)" if checks else "")]
    return " · ".join(p for p in parts if p)


def _when(v):
    if isinstance(v, dt.datetime):
        return v
    try:
        return dt.datetime.fromisoformat(str(v)) if v else None
    except ValueError:
        return None


def requirements_stale(info: dict, ranked_at) -> bool:
    """The typed requirements were changed after the last ranking (Rank again)."""
    changed, ranked = _when((info or {}).get("requirements_changed")), _when(ranked_at)
    return bool(changed and ranked and changed > ranked)


def delete_project_question(row: dict, files, root, bin_dir) -> str:
    return (f"Delete the project {row['document']}?\n\nThese move to the bin – the project disappears from the list:\n"
            f"{_rel_list(files, root)}\n\nNothing is deleted for good: the bin is {bin_dir}. To undo, move the files "
            "back (deleted.json in the bin says where from). Products and the master are not touched.")


def delete_products_question(models: list[str], files, root, bin_dir) -> str:
    names = ", ".join(models[:6]) + (f" and {len(models) - 6} more" if len(models) > 6 else "")
    return (f"Delete {len(models)} product(s) – {names}?\n\n• Their rows are removed from the master's Products and "
            "Product Specs (a copy of the master is kept in masters\\history\\ first).\n• These move to the bin:\n"
            f"{_rel_list(files, root) or '  (no files)'}\n\nClient copies made earlier keep these products until they "
            f"are refreshed from the master. Bin: {bin_dir}.")


def clean_question(items, days: int, root, bin_dir) -> str:
    return (f"Move {len(items)} run folder(s) / file(s) not changed for {days} days to the bin?\n\n"
            f"{_rel_list(items, root)}\n\nusage.csv (the AI cost log) and the window's own files stay. Bin: {bin_dir}.")
