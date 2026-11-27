"""A product's saved AI replies (26 Nov, user): see them, use one of them for the master, delete one.

    saved_replies(cfg, category, product)              [{key, profile, model, created, files, in_master}]
    use_reply(cfg, category, product, key, dry_run)    the product's Product Specs rows replaced by that reply
    delete_reply(cfg, category, product, key)          that model's saved replies for the product → the bin

`key` is "profile/model" (as readers.cached_models). The master doesn't record which reply its values came from;
the Products row's Notes does ("Imported by script – openai / gpt-6-luna"), and use_reply rewrites it.
Using a reply makes no AI call: it is checked by the same rules as an import (quote check, keywords – Auto /
Pending). A row the person set to OK keeps OK when the new value is the same; a changed value takes the new
review. A history copy of the master is saved first. Client copies keep the old values until refreshed.
"""
import datetime as dt
import json
import re
from pathlib import Path

from common import find_datasheet, folder, glob_escape, resolve_category
from ui import UserError

NOTE = "Imported by script – {profile} / {model}"
_NOTE_RE = re.compile(r"Imported by script – (\S+) / (.+?)(?: \||$)")


def _model_id(m) -> str:
    return "?" if m in (None, "", "None") else str(m)


def _files(cfg: dict, product: str) -> dict[str, list[tuple[Path, dict]]]:
    """key → [(cache file, its JSON)] newest first, for one product's `specs` replies."""
    out: dict[str, list] = {}
    for f in folder(cfg, "cache").glob(f"*/specs/{glob_escape(product)}__*.json"):
        if f.name.endswith(".bad.json") or f.name.split("__")[0].casefold() != product.casefold():
            continue
        try:
            d = json.loads(f.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        out.setdefault(f"{f.parts[-3]}/{_model_id(d.get('model'))}", []).append((f, d))
    for v in out.values():
        v.sort(key=lambda x: x[0].stat().st_mtime, reverse=True)
    return out


def master_key(cfg: dict, category: str | None, product: str) -> str | None:
    """"profile/model" the master's values came from (its Products Notes), None if not known."""
    import openpyxl
    from workbook import Table
    cat = resolve_category(cfg, category)
    if not cat["workbook"].exists():
        return None
    wb = openpyxl.load_workbook(cat["workbook"])  # tables need the full workbook
    try:
        t = Table(wb, "tblProducts")
        for m, note in zip(t.values("Model"), t.values("Notes")):
            if str(m or "").strip().casefold() == product.casefold():
                hit = _NOTE_RE.search(str(note or ""))
                return f"{hit.group(1)}/{_model_id(hit.group(2).strip())}" if hit else None
    finally:
        wb.close()
    return None


def saved_replies(cfg: dict, category: str | None, product: str) -> list[dict]:
    """One entry per AI model with a saved reply for the product, newest reply first within each."""
    in_master = master_key(cfg, category, product)
    out = []
    for key, items in sorted(_files(cfg, product).items()):
        f, d = items[0]
        created = d.get("created") or dt.datetime.fromtimestamp(f.stat().st_mtime).isoformat(timespec="seconds")
        prof, mod = key.split("/", 1)
        out.append({"key": key, "profile": prof, "model": mod, "created": created, "files": [x[0] for x in items],
                    "in_master": key == in_master})
    return out


def _same(a, b) -> bool:
    try:
        return abs(float(a) - float(b)) < 1e-9
    except (TypeError, ValueError):
        return str(a if a is not None else "").strip().casefold() == str(b if b is not None else "").strip().casefold()


def use_reply(cfg: dict, category: str | None, product: str, key: str, dry_run: bool = False) -> dict:
    """Replace the product's Product Specs rows with the newest saved reply of `key`. dry_run = only count:
    {rows, changed, kept_ok, lost_ok, pending, history}."""
    from prompts import read_library
    from validate import BadOutput, datasheet_text, parse_ai_json, validate
    from workbook import SpecDB, ensure_not_open, save_master
    from cleanup import _remove_rows
    cat = resolve_category(cfg, category)
    master = cat["workbook"]
    items = _files(cfg, product).get(key)
    if not items:
        raise UserError(f"No saved reply from {key.replace('/', ' – ', 1)} for {product}.")
    f, d = items[0]
    db = SpecDB(master)
    _, library = read_library(db.wb)
    old = {}
    for m, i, v, r in zip(db.specs.values("Model"), db.specs.values("ID"), db.specs.values("Value"),
                          db.specs.values("Review")):
        if str(m or "").strip().casefold() == product.casefold():
            old[str(i)] = (v, str(r or ""))
    if not old:
        raise UserError(f"{product} isn't in the master – import it on Products first.")
    pdf = find_datasheet(cat, product)
    doc = datasheet_text(pdf)
    try:
        res = validate(product, parse_ai_json(d["raw"]), library, doc=doc, web=bool(d.get("web", False)))
    except (BadOutput, KeyError) as e:
        raise UserError(f"That reply can't be used: {e}")
    changed = kept = 0
    for r in res.rows:
        was = old.get(r.id)
        if was is None or not _same(was[0], r.value):
            changed += 1
        elif was[1] == "OK":
            r.review, r.reasons = "OK", []
            kept += 1
    lost = sum(1 for v, rv in old.values() if rv == "OK") - kept
    out = {"rows": len(res.rows), "changed": changed, "kept_ok": kept, "lost_ok": lost,
           "pending": len(res.pending), "history": None, "reply": f}
    if dry_run:
        return out
    ensure_not_open(master)
    _remove_rows(db.specs, {product.casefold()})
    prof, mod = key.split("/", 1)
    note = NOTE.format(profile=prof, model=mod)
    db.add(res, pdf.name if pdf else "", note)
    if res.configuration:
        note += f" | Compared at: {res.configuration} (best configuration offered)"
    t = db.products
    for r in range(t.hdr_row + 1, t.max_row + 1):
        if str(t.ws.cell(r, t.col["Model"]).value or "").strip().casefold() == product.casefold():
            t.ws.cell(r, t.col["Notes"]).value = note
            t.ws.cell(r, t.col["Date checked"]).value = dt.date.today()
            if res.brand:
                t.ws.cell(r, t.col["Brand"]).value = res.brand
            if "Configuration" in t.col:
                t.ws.cell(r, t.col["Configuration"]).value = res.configuration or None
            break
    out["history"] = save_master(db.wb, master, "use-reply")
    return out


def delete_reply(cfg: dict, category: str | None, product: str, key: str) -> dict:
    """Move every saved reply of `key` for the product to the bin. The master is not touched."""
    from cleanup import to_bin
    items = _files(cfg, product).get(key)
    if not items:
        raise UserError(f"No saved reply from {key.replace('/', ' – ', 1)} for {product}.")
    in_master = master_key(cfg, category, product) == key
    dest, moved = to_bin(cfg, f"replies {product} {key.replace('/', ' ')}", [x[0] for x in items])
    return {"bin": dest if moved else None, "moved": moved, "in_master": in_master}
