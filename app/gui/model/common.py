"""Shared by every screen: the step list, sorting and filtering, times, saved settings, the "changed, not saved"
marks."""
import datetime as dt
from pathlib import Path


# (key, label in the step list, build stage that brings it – None = built)
STEPS = [
    ("start", "Projects", None),
    ("project", "1  Project & requirements", None),
    ("products", "2  Products", None),
    ("review", "3  Review", None),
    ("rank", "4  Rank", None),
    ("library", "Library", None),
    ("advanced", "Advanced", 7),
]
LOWER_STEPS = ("library", "advanced")  # shown at the bottom of the step list

COMING = {
    "project": "Start a project: the client's requirement PDF (redacted, then mapped) or requirements you type, "
               "for an existing or a new category.",
    "products": "Choose the products to compare – filters by brand, model, any Library attribute (e.g. screen size "
                "≥ 75) and \"only fully reviewed\" – and import new datasheets.",
    "review": "Check the rows the script couldn't confirm: product spec values (grouped by reason, with the "
              "datasheet's quote), the client requirements marked CHECK, and the Library's flags.",
    "rank": "Rank the chosen products against the client's requirements, see why each one placed where it did, "
            "and open the Excel copy and the client report.",
    "library": "Review the category's Library: the script's flags, suggested fixes, and Apply.",
    "advanced": "Model comparison, accuracy scoring (eval), the tests, and the AI profiles.",
}

GOOD, WARN, FAIL, PLAIN = "good", "warn", "fail", "plain"


def placeholder_text(key: str) -> tuple[str, str]:
    """(title, body) of a step that isn't built yet."""
    label, stage = next(((lb, st) for k, lb, st in STEPS if k == key), (key, None))
    title = label.split("  ", 1)[-1]
    return title, f"Comes in build stage {stage}.\n\n{COMING.get(key, '')}\n\nUntil then, use the command line " \
                  f"(python run.py …) for this step."


def plural(n: int, word: str) -> str:
    return f"{n} {word}" + ("" if n == 1 else "s")


def fmt_time(t) -> str:
    """17 Nov 2026, 11:02"""
    if not isinstance(t, dt.datetime):
        return ""
    return f"{t.day} {t.strftime('%b %Y, %H:%M')}"


def filter_rows(rows: list[dict], query: str, fields=("document", "project", "category", "stage")) -> list[dict]:
    """Rows containing every word of the query (any case) in one of the fields."""
    words = (query or "").casefold().split()
    if not words:
        return list(rows)
    out = []
    for r in rows:
        hay = " ".join(str(r.get(f) or "") for f in fields).casefold()
        if all(w in hay for w in words):
            out.append(r)
    return out


def _sortable(v):
    if isinstance(v, bool):
        return (0, int(v))
    if isinstance(v, (int, float)):
        return (0, v)
    if isinstance(v, (dt.datetime, dt.date)):
        return (1, v.isoformat())
    if isinstance(v, Path):
        return (2, str(v).casefold())
    return (2, str(v).casefold())


def sort_rows(rows: list[dict], key: str, descending: bool = False, by: dict | None = None) -> list[dict]:
    """Sort table rows by a column; empty values always last. `by` maps a shown column to the field to sort on
    (e.g. "last_change" → "modified", so dates sort as dates, not as text)."""
    field = (by or {}).get(key, key)
    full = [r for r in rows if r.get(field) not in (None, "")]
    empty = [r for r in rows if r.get(field) in (None, "")]
    try:
        full.sort(key=lambda r: _sortable(r.get(field)), reverse=descending)
    except TypeError:  # mixed kinds: compare as text
        full.sort(key=lambda r: str(r.get(field)).casefold(), reverse=descending)
    return full + empty


NO_CHANGE = "No change needed"   # was "Keep as is" – the Library flag was looked at, the row is fine as it is


def duration_text(seconds: float) -> str:
    """3725 → "1 h 2 min", 95 → "1 min 35 s", 12.4 → "12 s"."""
    s = int(round(seconds or 0))
    if s >= 3600:
        return f"{s // 3600} h {s % 3600 // 60} min"
    if s >= 60:
        return f"{s // 60} min {s % 60} s"
    return f"{s} s"


def progress_text(done: int, total: int, label: str = "") -> str:
    if total:
        return f"{label} ({done} of {total})" if label else f"{done} of {total}"
    return label


# ---------------------------------------------------------------- top bar (17 Nov, stage 3)
NEW_CATEGORY = "New category…"  # last entry of the category drop-down


def middle_ellipsis(text: str, limit: int = 36) -> str:
    """'Attachment 1 - Smartboard Technical Specification' → 'Attachment 1 - Smartb…ical Specification'."""
    text = text or ""
    if len(text) <= limit:
        return text
    keep = limit - 1
    head = (keep + 1) // 2
    return text[:head].rstrip() + "…" + text[len(text) - (keep - head):].lstrip()


# ---------------------------------------------------------------- remembered settings
STATE_DEFAULT = {"category": "", "profile": "", "model": "", "unticked": {}, "prepared_by": "", "show_mock": False,
                 "task_models": {}}


def load_state(path: Path) -> dict:
    """outputs\\logs\\gui\\state.json – last category and AI model, products un-ticked per category.
    Anything unreadable = defaults (it only holds conveniences)."""
    import json
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {k: (dict(v) if isinstance(v, dict) else v) for k, v in STATE_DEFAULT.items()}
    out = {k: (dict(v) if isinstance(v, dict) else v) for k, v in STATE_DEFAULT.items()}
    if isinstance(data, dict):
        for k in out:
            if isinstance(data.get(k), type(out[k])):
                out[k] = data[k]
    out["unticked"] = {str(c): [str(m) for m in ms] for c, ms in out["unticked"].items() if isinstance(ms, list)}
    return out


def save_state(path: Path, state: dict):
    import json
    try:
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        tmp = Path(path).with_suffix(".tmp")
        tmp.write_text(json.dumps(state, indent=1, ensure_ascii=False), encoding="utf-8")
        tmp.replace(path)
    except OSError:
        pass  # a convenience file – never stop the window for it


def fmt_value(v) -> str:
    if v is None:
        return ""
    if isinstance(v, float) and v.is_integer():
        return str(int(v))
    if isinstance(v, (dt.datetime, dt.date)):
        return f"{v.day} {v.strftime('%b %Y')}"
    return str(v)


def _number(v):
    if isinstance(v, bool):
        return None
    if isinstance(v, (int, float)):
        return float(v)
    s = str(v or "").strip().replace(",", "")
    try:
        return float(s)
    except ValueError:
        return None


def one_line(text, limit: int = 0) -> str:
    s = " ".join(str(text or "").split())
    return s if not limit or len(s) <= limit else s[:limit - 1] + "…"


def unsaved_text(counts: dict) -> str:
    """counts {"Product specs": n, …} → 'Product specs: 3, Library: 1' (tabs with unsaved changes only)."""
    return ", ".join(f"{k}: {v}" for k, v in counts.items() if v)


CHANGED = "changed"  # the table tag for rows changed but not saved (yellow)
CHANGED_NOTE = "Yellow = changed, not saved yet"


# ---- deleting (24 Nov, user): everything goes to the bin (outputs\_deleted\), nothing is deleted for good
def _rel_list(files, root, limit: int = 8) -> str:
    from pathlib import Path
    names = []
    for f in files:
        try:
            names.append(str(Path(f).relative_to(root)))
        except ValueError:
            names.append(str(f))
    more = f"\n  … and {len(names) - limit} more" if len(names) > limit else ""
    return "\n".join(f"  {n}" for n in names[:limit]) + more
