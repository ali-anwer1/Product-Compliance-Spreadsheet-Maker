"""Deleting from the window (24 Nov, user): projects, products and old outputs go to a bin, never deleted.

    project_files(cfg, category, document, with_pdfs)  what deleting a project moves
    delete_project(cfg, category, document, with_pdfs) → the bin folder
    product_files(cfg, category, model)                 its datasheet, saved AI replies and golden file
    delete_products(cfg, category, models)              rows out of the master (history copy first) + files to the bin
    old_outputs(cfg, days) / clean_outputs(cfg, days)   run logs, compare / eval files older than N days

The bin: outputs\\_deleted\\<YYYY-MM-DD_HHMMSS> <what>\\ with every file at its path relative to the project
folder (restore = move it back) and deleted.json listing what came from where. Emptying the bin is left to the
person. The master only ever loses product rows here – never the Library (D-rule: the master holds products and
the Library, never client requirements).
"""
import datetime as dt
import json
import re
import shutil
from pathlib import Path

from common import cpath, find_datasheet, folder, glob_escape, resolve_category
from ui import UserError
from workbook import ensure_not_open, load_workbook, save_master

BIN = "_deleted"


def bin_root(cfg: dict) -> Path:
    return cpath(cfg, "outputs") / BIN


def _root(cfg: dict) -> Path:
    return Path(cfg["_dir"])


def _open_in_excel(paths: list[Path]) -> list[Path]:
    """Excel's lock files (~$name.xlsx) beside the workbooks to be moved = open in Excel."""
    out = []
    for p in paths:
        files = [p] if p.is_file() else list(p.rglob("*.xlsx")) if p.is_dir() else []
        out += [f for f in files if (f.parent / f"~${f.name}").exists()]
    return out


def to_bin(cfg: dict, label: str, paths: list[Path]) -> tuple[Path, list[dict]]:
    """Move files / folders into a new bin folder, keeping their path below the project folder."""
    root = _root(cfg)
    stamp = dt.datetime.now().strftime("%Y-%m-%d_%H%M%S")
    dest = bin_root(cfg) / (f"{stamp} " + re.sub(r'[<>:"/\\|?*]+', "_", label)[:60]).strip()
    moved = []
    for p in paths:
        if not p.exists():
            continue
        try:
            rel = p.resolve().relative_to(root.resolve())
        except ValueError:  # outside the project folder (a folder set elsewhere in config.toml)
            rel = Path("_outside") / p.name
        target = dest / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(p), str(target))
        moved.append({"from": str(p), "to": str(target)})
    if moved:
        (dest / "deleted.json").write_text(json.dumps(
            {"what": label, "when": stamp, "moved": moved,
             "restore": "Move each file back to its 'from' path (the folders below mirror the project folder)."},
            indent=2), encoding="utf-8")
    return dest, moved


# ---------------------------------------------------------------- projects
def project_files(cfg: dict, category: str, document: str, with_pdfs: bool = True) -> list[Path]:
    """The project's folder (client copies, report, project.json) and, with_pdfs, the client's documents: the
    redacted PDF / typed text in client_docs\\, the original in incoming\\, the redaction previews and the AI's
    saved replies for it (they hold the client's requirements)."""
    from client_cmd import client_dir
    from client_cmd import _safe
    cat = resolve_category(cfg, category)
    out = [client_dir(cfg, cat) / _safe(document)]
    if with_pdfs:
        cd = cat["client_docs"]
        inc = cd / cfg.get("redact", {}).get("incoming", "incoming")
        out += [cd / f"{document}.pdf", cd / f"{document}.txt", inc / f"{document}.pdf"]
        out += sorted((inc / "review").glob(f"{glob_escape(document)}_*")) if (inc / "review").exists() else []
        out += sorted(folder(cfg, "cache").glob(f"*/client/{glob_escape(document)}__*.json"))
    return [p for p in dict.fromkeys(out) if p.exists()]


def delete_project(cfg: dict, category: str, document: str, with_pdfs: bool = True) -> dict:
    files = project_files(cfg, category, document, with_pdfs)
    if not files:
        raise UserError(f"Nothing found for the project {document!r}.")
    locked = _open_in_excel(files)
    if locked:
        raise UserError("Close it in Excel first: " + ", ".join(p.name for p in locked))
    dest, moved = to_bin(cfg, f"project {document}", files)
    return {"bin": dest, "moved": moved}


# ---------------------------------------------------------------- products
def product_files(cfg: dict, category: str, model: str) -> list[Path]:
    """The product's datasheet (datasheets\\ or processed\\), its saved AI replies (every model) and golden file."""
    cat = resolve_category(cfg, category)
    out = []
    pdf = find_datasheet(cat, model)
    if pdf:
        out.append(pdf)
    out += sorted(f for f in folder(cfg, "cache").glob(f"*/specs/{glob_escape(model)}__*") if f.is_file())
    gold = cpath(cfg, cfg.get("eval", {}).get("dir", "inputs/golden")) / cat["name"] / f"{model}.csv"
    if gold.exists():
        out.append(gold)
    return out


def _remove_rows(table, models: set[str]) -> int:
    """Take a product's rows out of an Excel table: the rows below move up, the freed rows at the end are left
    blank (the next import fills blank rows first). Formula columns are left as they are."""
    cols = [h for h in table.headers if h not in table.formulas]
    first = table.hdr_row + 1
    def cell(r, h):
        return table.ws.cell(r, table.col[h])
    rows = [{h: (cell(r, h).value, cell(r, h).number_format) for h in cols} for r in range(first, table.max_row + 1)]
    keep = [r for r in rows if str((r.get("Model") or (None,))[0] or "").strip().casefold() not in models]
    gone = len(rows) - len(keep)
    if gone:
        for i, r in enumerate(range(first, table.max_row + 1)):
            src = keep[i] if i < len(keep) else {}
            for h in cols:
                value, fmt = src.get(h, (None, None))
                cell(r, h).value = value
                if fmt:
                    cell(r, h).number_format = fmt  # dates stay dates
    return gone


def delete_products(cfg: dict, category: str, models: list[str]) -> dict:
    """Remove products from the category's master (Products + Product Specs rows; a history copy first) and move
    their files to the bin. Client copies made earlier keep them until they are refreshed from the master."""
    from workbook import Table
    cat = resolve_category(cfg, category)
    master = cat["workbook"]
    want = {m.strip().casefold() for m in models if m.strip()}
    if not want:
        raise UserError("No product chosen.")
    ensure_not_open(master)
    files = [f for m in models for f in product_files(cfg, category, m)]
    wb = load_workbook(master)
    specs, prods = Table(wb, "tblSpecs"), Table(wb, "tblProducts")
    n_specs, n_prods = _remove_rows(specs, want), _remove_rows(prods, want)
    hist = save_master(wb, master, "delete-products") if (n_specs or n_prods) else None
    label = f"products {models[0]}" + (f" +{len(models) - 1}" if len(models) > 1 else "")
    dest, moved = to_bin(cfg, label, files)
    if moved and hist:
        info = dest / "deleted.json"
        data = json.loads(info.read_text(encoding="utf-8"))
        data["master_before"] = str(hist)
        info.write_text(json.dumps(data, indent=2), encoding="utf-8")
    return {"spec_rows": n_specs, "product_rows": n_prods, "history": hist, "bin": dest if moved else None,
            "moved": moved}


# ---------------------------------------------------------------- old outputs
KEEP_IN_LOGS = {"usage.csv", "gui"}  # the cost log and the window's state / error log stay


def old_outputs(cfg: dict, days: int) -> list[Path]:
    """Run folders (logs\\<command>\\<month>\\<run>\\) and compare / eval files not changed for `days` days."""
    logs = folder(cfg, "logs")
    if not logs.exists():
        return []
    cutoff = dt.datetime.now().timestamp() - days * 86400
    out = []
    for top in sorted(logs.iterdir()):
        if top.name in KEEP_IN_LOGS or top.name == BIN:
            continue
        if top.is_file():
            if top.stat().st_mtime < cutoff:
                out.append(top)
            continue
        for p in sorted(top.rglob("*")):  # the deepest item that is old as a whole: a run folder or a file
            if any(p.is_relative_to(q) for q in out):
                continue
            if p.is_dir() and p.parent != top and _newest(p) < cutoff:
                out.append(p)
            elif p.is_file() and p.stat().st_mtime < cutoff and not any(p.is_relative_to(q) for q in out):
                out.append(p)
    return out


def _newest(d: Path) -> float:
    times = [f.stat().st_mtime for f in d.rglob("*") if f.is_file()]
    return max(times) if times else d.stat().st_mtime


def clean_outputs(cfg: dict, days: int) -> dict:
    items = old_outputs(cfg, days)
    if not items:
        return {"bin": None, "moved": []}
    dest, moved = to_bin(cfg, f"outputs older than {days} days", items)
    return {"bin": dest, "moved": moved}
