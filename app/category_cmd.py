"""`run.py new-category <name>` – set up a new device category in one run.

  1. folders: datasheets\\<name>\\ (brand subfolders allowed), client_docs\\<name>\\incoming\\,
     reference\\<name>\\ (optional old compliance sheet – read on this laptop only, never sent to the AI).
     Missing folders are created; if files are missing the run stops and says where to put them.
  2. the client spec is redacted first (same preview and y/N as `run.py redact`) – it goes to the model.
  3. ONE model call drafts the Library (template Prompt 3 as JSON) from the redacted spec(s) and one
     datasheet per brand. The script numbers the rows (<PREFIX>-A01 …) – IDs are never left to the model.
  4. checks (flag only, nothing is changed except a Mandatory default priority): check direction,
     units, ranked attributes and mapping, keyword quality, evidence found in the documents,
     spec lines no row covers, reference-sheet labels no row matches.
  5. writes masters\\<Label>_Compliance_Master.xlsx (a copy of the template; Library E1 stays No; flags in
     Library column K, evidence in L, suggested fixes in M, Apply? in N – see library_cmd.py) and adds
     [categories.<name>] to config.toml (backup first).

Refuses a category that is already in config.toml, or whose workbook already exists.
`--dry-run` stops after step 4 (CSV reports only). Re-running uses the cached reply (`--refresh` to call again).
"""
import datetime as dt
import re
import shutil
import tomllib
from pathlib import Path

from ui import UserError, output_file, say
from common import (folder, CLOUD_PROVIDERS, Caller, Doc, ProviderError, datasheet_pdfs, now_stamp, run_folder, quarantine,
                    resolve_profile, template_path)
from extract import NoTextLayer, estimate_tokens, pdf_texts, pdf_to_text
from library_cmd import (MAX_ATTRS, Row, prepare_columns, print_summary, reference_labels, report, run_checks,
                         unmatched_reference, write_annotations)
from prompts import LIBRARY_CHECKS, LIBRARY_FIRST_ROW, LIBRARY_PRIORITIES, build_library_prompt, library_schema
from validate import BadOutput, DocText, parse_ai_json, tokens
from workbook import load_workbook, save_copy

NAME_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{1,30}$")
PREFIX_RE = re.compile(r"^[A-Z]{2,3}$")
MAX_SPECS = 3                                         # Prompt 3 asks for 2–3 sample client specs
MAX_DOC_CHARS = 20000                                 # per document sent – long brochures are cut


def _t(v) -> str:
    return "" if v is None else str(v).strip()


def default_prefix(name: str) -> str:
    words = [w for w in re.split(r"[-_]+", name) if w]
    p = "".join(w[0] for w in words[:3]) if len(words) > 1 else name[:2]
    return re.sub(r"[^A-Za-z]", "X", p).upper()


def category_paths(cfg: dict, name: str, label: str) -> dict:
    stem = re.sub(r"[^\w-]+", "_", label).strip("_") or name
    inputs = folder(cfg, "inputs")                    # 11 Nov: inputs\datasheets\<name> etc.
    ds = inputs / "datasheets" / name
    return {"name": name, "workbook": folder(cfg, "masters") / f"{stem}_Compliance_Master.xlsx", "datasheets": ds,
            "processed": ds / "processed", "client_docs": inputs / "client_docs" / name,
            "incoming": inputs / "client_docs" / name / cfg.get("redact", {}).get("incoming", "incoming"),
            "reference": inputs / "reference" / name}


def check_names(cfg: dict, label: str, name: str | None = None, prefix: str | None = None) -> tuple[str, str, str]:
    """(name, label, prefix) checked as cmd_new_category does – raises UserError. Name defaults from the label
    ("Document camera" → document-camera), prefix from the name (DC)."""
    label = (label or "").strip()
    name = (name or re.sub(r"[^a-z0-9]+", "-", label.casefold()).strip("-")[:31] or "").strip().lower()
    if not NAME_RE.match(name):
        raise UserError(f"Category name {name!r}: use 2–31 lower-case letters, digits, - or _ (e.g. smartboard).")
    cats = cfg.get("categories") or {}
    if name in cats:
        raise UserError(f"Category {name!r} is already set up (workbook {cats[name].get('workbook')}). Choose another name.")
    label = label or name.replace("-", " ").replace("_", " ").title()
    prefix = (prefix or default_prefix(name)).strip().upper()
    if not PREFIX_RE.match(prefix):
        raise UserError(f"ID prefix {prefix!r}: use 2–3 letters (e.g. SB).")
    p = category_paths(cfg, name, label)
    if p["workbook"].exists():
        raise UserError(f"{p['workbook'].name} already exists in {p['workbook'].parent}. Choose another name, or move "
                        "that workbook first – a new category never overwrites one.")
    return name, label, prefix


def stage_new_category(cfg: dict, label: str, name: str | None = None, prefix: str | None = None,
                       client_pdfs=(), datasheets=(), reference=(), typed_text: str = "") -> dict:
    """Window (stage 7, 23 Nov): put a new category's files where `new-category` reads them – COPIES, never moves.
    Client PDFs → client_docs\\<name>\\incoming\\ (one carrying `redact`'s marker → client_docs\\<name>\\ directly),
    datasheets → datasheets\\<name>\\, an old compliance sheet → reference\\<name>\\, typed requirements →
    client_docs\\<name>\\<label> - typed requirements.txt (a client document `client` maps too). A file already there with the same name and content is fine;
    a different one is refused (the file name is the key everywhere). Returns the paths + {"spec_text"}."""
    from redact import redaction_mark
    name, label, prefix = check_names(cfg, label, name, prefix)
    pdfs, sheets, refs = [Path(x) for x in client_pdfs], [Path(x) for x in datasheets], [Path(x) for x in reference]
    typed_text = (typed_text or "").strip()
    if not pdfs and not typed_text:
        raise UserError("Add the client's requirement PDF, or type the requirements.")
    if len(pdfs) > MAX_SPECS:
        raise UserError(f"At most {MAX_SPECS} client PDFs (the draft uses {MAX_SPECS}).")
    if not sheets:
        raise UserError("Add at least one product datasheet (PDF) – the draft needs the datasheets' wording.")
    problems = []
    for group, ext in ((pdfs, (".pdf",)), (sheets, (".pdf",)), (refs, (".xlsx", ".csv"))):
        seen = set()
        for f in group:
            if f.suffix.lower() not in ext:
                problems.append(f"{f.name}: must be {' or '.join(ext)}")
            elif not f.is_file():
                problems.append(f"{f.name}: file not found")
            elif f.name.casefold() in seen:
                problems.append(f"{f.name}: chosen twice")
            seen.add(f.name.casefold())
    if problems:
        raise UserError("Nothing was copied:\n" + "\n".join(f"  {x}" for x in problems))
    p = category_paths(cfg, name, label)
    plan = []
    for f in pdfs:
        plan.append((f, (p["client_docs"] if redaction_mark(f) else p["incoming"]) / f.name))
    plan += [(f, p["datasheets"] / f.name) for f in sheets] + [(f, p["reference"] / f.name) for f in refs]
    for src, dst in plan:
        if dst.exists() and dst.read_bytes() != src.read_bytes():
            problems.append(f"{dst.name}: a different file with this name is already in {dst.parent}")
    if problems:
        raise UserError("Nothing was copied:\n" + "\n".join(f"  {x}" for x in problems))
    for d in (p["datasheets"], p["incoming"], p["reference"]):
        d.mkdir(parents=True, exist_ok=True)
    for src, dst in plan:
        if not dst.exists():
            shutil.copy2(src, dst)
    spec_text = None
    if typed_text:
        from client_cmd import TYPED_SUFFIX
        safe = re.sub(r'[<>:"/\\\\|?*]+', "_", label).strip(" .") or name
        spec_text = p["client_docs"] / f"{safe}{TYPED_SUFFIX}"
        spec_text.write_text(typed_text + "\n", encoding="utf-8")
    return {**p, "label": label, "prefix": prefix, "spec_text": spec_text,
            "copied": [dst for _, dst in plan]}


def brand_of(pdf: Path, folder: Path) -> str:
    """Brand folder name, or the first word of the file name for a loose datasheet."""
    rel = pdf.relative_to(folder)
    return rel.parts[0] if len(rel.parts) > 1 else (pdf.stem.split() or [pdf.stem])[0]


# ---------------------------------------------------------------- documents
def _text(pdf: Path) -> str | None:
    try:
        return pdf_to_text(pdf)
    except NoTextLayer:
        return None


def _cut(text: str) -> str:
    return text if len(text) <= MAX_DOC_CHARS else text[:MAX_DOC_CHARS] + "\n[… rest of the document cut]"


def pick_datasheets(pdfs: list[Path], folder: Path, limit: int) -> tuple[list[tuple[str, Path, str]], list[str]]:
    """One datasheet per brand – the one with the most text (most attributes) – up to limit brands.
    Returns ([(brand, pdf, text)], notes)."""
    best: dict[str, tuple[Path, str]] = {}
    notes = []
    for p in pdfs:
        t = _text(p)
        if t is None:
            notes.append(f"{p.name}: no text layer – not used for the draft")
            continue
        b = brand_of(p, folder)
        key = b.casefold()
        if key not in best or len(t) > len(best[key][1]):
            best[key] = (p, t)
    brands = sorted(best)
    if len(brands) > limit:
        notes.append(f"{len(brands)} brands found – the draft uses the first {limit} (--max-datasheets): "
                     + ", ".join(brands[:limit]))
    out = [(brand_of(best[k][0], folder), best[k][0], best[k][1]) for k in brands[:limit]]
    return out, notes


def bundle(specs: list[tuple[Path, str]], sheets: list[tuple[str, Path, str]]) -> str:
    """The text the model gets. Client specs are numbered – their file names are never sent (finding 1)."""
    parts = []
    for i, (_, t) in enumerate(specs, start=1):
        parts.append(f"=== CLIENT SPECIFICATION {i} (redacted) ===\n{_cut(t)}")
    for brand, p, t in sheets:
        parts.append(f"=== DATASHEET: {p.stem} (brand: {brand}) ===\n{_cut(t)}")
    return "\n\n".join(parts)


# ---------------------------------------------------------------- reply → rows
def draft_rows(data: dict, prefix: str) -> tuple[list[Row], list[str]]:
    """Normalise the reply, group by section, assign IDs. Returns (rows, notes)."""
    raw = data.get("rows")
    if not isinstance(raw, list) or not raw:
        raise BadOutput("the reply has no rows")
    notes, rows = [], []
    for d in raw:
        if not isinstance(d, dict):
            continue
        name = _t(d.get("attribute"))
        if not name:
            notes.append("a row without an attribute name was dropped")
            continue
        section = re.sub(r"^[A-Z](?:[\s.:)-]+)(?=\w)", "", _t(d.get("section"))) or "General"
        r = Row(section=section, name=name, unit=_t(d.get("unit")), check=_t(d.get("check")).upper(),
                     priority=_t(d.get("priority")).capitalize(), look_for=_t(d.get("look_for")),
                     keywords=_t(d.get("keywords")), exclude=_t(d.get("exclude")), mapping=_t(d.get("mapping")),
                     evidence=_t(d.get("evidence")), origin=_t(d.get("evidence_from")).lower() or "typical")
        if r.check not in LIBRARY_CHECKS:
            r.flag("draft_check", f"check type {r.check or '(empty)'} is not valid – set to MANUAL")
            r.check = "MANUAL"
        if r.priority not in LIBRARY_PRIORITIES:
            r.flag("draft_prio", f"default priority was {r.priority or '(empty)'} – set to Important "
                                 "(Mandatory is set per client)")
            r.priority = "Important"
        rows.append(r)

    order: list[str] = []
    for r in rows:
        if r.section.casefold() not in [s.casefold() for s in order]:
            order.append(r.section)
    if len(order) > 26:
        notes.append(f"{len(order)} sections – only 26 letters, so the last {len(order) - 25} were merged into Z")
    letter = {}
    for i, s in enumerate(order):
        letter[s.casefold()] = chr(ord("A") + min(i, 25))
    rows.sort(key=lambda r: letter[r.section.casefold()])  # stable: keeps the model's order inside a section
    count: dict[str, int] = {}
    for r in rows:
        r.letter = letter[r.section.casefold()]
        r.section = next(s for s in order if s.casefold() == r.section.casefold())
        count[r.letter] = count.get(r.letter, 0) + 1
        r.id = f"{prefix}-{r.letter}{count[r.letter]:02d}"
    if len(rows) > MAX_ATTRS:
        notes.append(f"the reply has {len(rows)} attributes – the Library holds {MAX_ATTRS}; the last "
                     f"{len(rows) - MAX_ATTRS} were left out (see the draft CSV)")
    return rows, notes


# ---------------------------------------------------------------- outputs
def write_master(template: Path, out: Path, label: str, rows: list[Row]) -> Path:
    wb = load_workbook(template)  # keeps the cross-sheet dropdowns
    ws = wb["Library"]
    ws["B1"] = label
    if "Prompts" in wb.sheetnames:
        wb["Prompts"]["E3"] = label
    prepare_columns(ws)
    for i, r in enumerate(rows[:MAX_ATTRS]):
        r.row = LIBRARY_FIRST_ROW + i
        for c, v in enumerate(r.cells(), start=1):
            ws.cell(r.row, c).value = v
    write_annotations(ws, rows[:MAX_ATTRS], evidence_too=True)
    out.parent.mkdir(parents=True, exist_ok=True)
    return save_copy(wb, out)


def add_to_config(cfg: dict, name: str, paths: dict, today: str) -> tuple[Path, bool]:
    """Insert [categories.<name>] before [workbook] (backup first); set default_category if none is set.
    Returns (backup path, default set). Restores the backup if the result doesn't parse."""
    path = cfg["_dir"] / "config.toml"
    raw = path.read_bytes()
    text = raw.decode("utf-8")
    nl = "\r\n" if "\r\n" in text else "\n"
    text = text.replace("\r\n", "\n")
    backup = cfg["_dir"] / "backups" / f"{today}_new-category-{name}" / "config.toml"
    backup.parent.mkdir(parents=True, exist_ok=True)
    backup.write_bytes(raw)

    base = cfg["_dir"]
    rel = lambda p: p.relative_to(base).as_posix()
    block = (f"[categories.{name}]   # added by run.py new-category, {today}\n"
             f'workbook    = "{rel(paths["workbook"])}"\n'
             f'datasheets  = "{rel(paths["datasheets"])}"      # brand subfolders allowed\n'
             f'client_docs = "{rel(paths["client_docs"])}"     # redacted PDFs; originals in incoming\\\n\n')
    m = re.search(r"(?m)^\[(?:workbook|client)\]", text)
    text = text[:m.start()] + block + text[m.start():] if m else text.rstrip("\n") + "\n\n" + block

    set_default = cfg.get("default_category") is None
    if set_default:
        line = f'default_category = "{name}"   # set by new-category – other categories: --category <name>'
        m = re.search(r"(?m)^#\s*default_category\s*=.*$", text)
        if m:
            text = text[:m.start()] + line + text[m.end():]
        else:
            m = re.search(r"(?m)^\[", text)
            text = text[:m.start()] + line + "\n\n" + text[m.start():]
    try:
        new = tomllib.loads(text)
        assert name in new.get("categories", {})
    except Exception as e:
        path.write_bytes(raw)
        raise UserError(f"Could not add the category to config.toml ({e}) – left unchanged. Add the block by hand:\n{block}")
    path.write_bytes(text.replace("\n", nl).encode("utf-8"))
    return backup, set_default


# ---------------------------------------------------------------- command
def cmd_new_category(args, cfg):
    name, label, prefix = check_names(cfg, args.label, args.name.strip().lower(), args.prefix)
    p = category_paths(cfg, name, label)
    # typed requirements (stage 7): a UTF-8 text the user wrote – no redaction, so no client details in it
    spec_text = Path(args.spec_text) if args.spec_text else None
    if spec_text is not None and not spec_text.is_file():
        raise UserError(f"Typed requirements file not found: {spec_text}")
    typed = spec_text.read_text(encoding="utf-8-sig").strip() if spec_text else ""
    template = template_path(cfg)
    if not template.exists():
        raise UserError(f"Master template not found: {template}")

    created = [d for d in (p["datasheets"], p["incoming"], p["reference"]) if not d.exists()]
    for d in created:
        d.mkdir(parents=True, exist_ok=True)
    datasheets = datasheet_pdfs(p["datasheets"], p["processed"])
    originals = sorted(x for x in p["incoming"].glob("*.pdf") if x.is_file()) if p["incoming"].exists() else []
    redacted = sorted(x for x in p["client_docs"].glob("*.pdf") if x.is_file())
    if not datasheets or not (originals or redacted or typed):
        base = cfg["_dir"]
        say(f"{'Created the folders for' if created else 'Folders for'} {name!r}. Put the files in, then run this again:")
        say(f"  {p['datasheets'].relative_to(base)}\\   product datasheets (one PDF per model, file name = model "
              f"name; brand subfolders allowed){'  – EMPTY' if not datasheets else ''}")
        say(f"  {p['incoming'].relative_to(base)}\\   the client's requirement PDF, as received"
              f"{'  – EMPTY' if not (originals or redacted or typed) else ''}")
        say(f"  {p['reference'].relative_to(base)}\\   optional: an old compliance sheet (.xlsx) – read on this "
              "laptop only, never sent to the AI")
        return None

    profile, pcfg = resolve_profile(cfg, args.profile, args.model)
    cloud = pcfg.get("provider") in CLOUD_PROVIDERS
    if cloud and not cfg.get("client", {}).get("cloud_ok", False):
        raise UserError(f"Profile {profile!r} would send the client spec to {pcfg.get('provider')}. Set  cloud_ok = true  "
                 "under [client] in config.toml once redaction is your process (handoff decision 9).")
    say(f"New category: {name}   label: {label}   IDs: {prefix}-A01 …   profile: {profile} ({pcfg.get('model')})"
          f"{'   DRY RUN' if args.dry_run else ''}")

    # ---- 1. redact the client spec(s) that have no redacted copy yet
    todo = [o for o in originals if not (p["client_docs"] / o.name).exists()]
    if todo:
        try:
            import pymupdf
        except ImportError:
            raise UserError("Redacting the client spec needs PyMuPDF (pip install pymupdf) – or put a redacted copy in "
                     f"{p['client_docs']}.")
        from redact import _keep_list, local_llm, redact_pdfs
        keep = _keep_list(cfg, p, extra=sorted({brand_of(d, p["datasheets"]) for d in datasheets} |
                                               {d.stem for d in datasheets}))
        say(f"\nStep 1 – redact the client spec before it goes to the model ({len(todo)} PDF):")
        redact_pdfs(cfg, pymupdf, todo, p["client_docs"], p["incoming"] / "review", keep,
                    local_llm(cfg, args.llm, args.llm_profile, args.llm_model),
                    args.refresh)
        redacted = sorted(x for x in p["client_docs"].glob("*.pdf") if x.is_file())
    if not redacted and not typed:
        raise UserError("No redacted client spec – the Library draft needs one. Run again and answer Yes at the preview "
                 f"(or put a redacted copy in {p['client_docs']}).")
    if len(redacted) > MAX_SPECS:
        say(f"NOTE: {len(redacted)} client specs – the draft uses the first {MAX_SPECS}.")
    specs = []
    for s in redacted[:MAX_SPECS]:
        t = _text(s)
        if t is None:
            say(f"WARNING: {s.name} has no text layer – not used.")
            continue
        if cloud:
            from redact import redaction_mark
            if not redaction_mark(s):
                say(f"WARNING: {s.name} wasn't produced by `run.py redact` – make sure it is redacted.")
        specs.append((s, t))
    if typed:
        if cloud:
            say("NOTE: the typed requirements are sent as typed (not redacted) – they must not name the client.")
        specs.append((spec_text, typed))
    if not specs:
        raise UserError("No usable client spec (no text layer).")

    # ---- 2. one datasheet per brand
    sheets, notes = pick_datasheets(datasheets, p["datasheets"], args.max_datasheets)
    for n in notes:
        say("NOTE:", n)
    if not sheets:
        raise UserError("No datasheet with a text layer – the draft needs at least one.")
    say(f"\nStep 2 – draft the Library from {len(specs)} client spec(s) and {len(sheets)} datasheet(s): "
          + ", ".join(s[1].stem for s in sheets))

    # ---- 3. one model call
    import openpyxl
    twb = openpyxl.load_workbook(template)
    prompt = build_library_prompt(twb, label)
    twb.close()
    text = bundle(specs, sheets)
    logs = folder(cfg, "logs")
    run_tag = f"{now_stamp()}_new-category_{name}{'_dry' if args.dry_run else ''}"
    run_dir = run_folder(cfg, "new-category", run_tag)
    run_dir.mkdir(parents=True, exist_ok=True)
    inp = logs / "new-category" / f"{name}.txt"  # what the model gets (redacted) – also the cache key
    inp.parent.mkdir(parents=True, exist_ok=True)
    inp.write_text(text, encoding="utf-8")
    (run_dir / f"{run_tag}_prompt.txt").write_text(prompt, encoding="utf-8")
    est = estimate_tokens(prompt) + estimate_tokens(text) + 12000  # + room for the reply
    if pcfg.get("num_ctx") and est > pcfg["num_ctx"]:
        say(f"WARNING: about {est} tokens needed but num_ctx is {pcfg['num_ctx']} – the input will be cut off. "
              "Use a cloud profile, or --max-datasheets 2.")
    caller = Caller(cfg, profile, pcfg, "library", refresh=args.refresh)
    try:
        rep, from_cache, cf = caller.get(inp, prompt, library_schema(), Doc(pdf=inp, text=text, tag="library"),
                                         True, "[library]")
    except ProviderError as e:
        raise UserError(f"Model call failed: {e}")
    for w in rep.warnings:
        say("WARNING:", w)
    try:
        data = parse_ai_json(rep.raw)
        rows, row_notes = draft_rows(data, prefix)
    except BadOutput as e:
        bad = quarantine(cf)
        raise UserError(f"The reply can't be used: {e} (kept in {bad}). Run again to call the model again.")
    say(f"  {len(rows)} attributes in {len({r.letter for r in rows})} sections"
          f"{' [from cache]' if from_cache else f' [{rep.seconds}s, {rep.input_tokens}+{rep.output_tokens} tokens, ${rep.cost_usd}]'}")

    # ---- 4. checks (+ suggested fixes)
    client_doc = DocText([v for s, t in specs for v in (pdf_texts(s) if s.suffix.lower() == ".pdf" else [t])])
    sheet_doc = DocText([v for _, pdf, _ in sheets for v in pdf_texts(pdf)])
    draft = {id(r): (list(r.flags), list(r.issues)) for r in rows}  # made by draft_rows – keep them
    gaps = run_checks(rows, [t for _, t in specs], client_doc, sheet_doc, [tokens(t) for _, _, t in sheets])
    for r in rows:
        f, i = draft[id(r)]
        r.flags, r.issues = f + r.flags, i + r.issues
    ref_missing = unmatched_reference(reference_labels(p["reference"]), rows)
    notes = list(row_notes)
    if data.get("notes"):
        notes.append(f"model's note: {data['notes']}")
    if len(rows) < 30:
        notes.append(f"only {len(rows)} attributes – Prompt 3 aims for 30–60; a thin Library gives thin comparisons")
    flagged = [r for r in rows if r.flags]
    review_csv = run_dir / f"{run_tag}_library_review.csv"
    report(review_csv, rows, gaps, ref_missing)
    say("\nStep 3 – ", end="")
    print_summary(rows, gaps, ref_missing)
    for n in notes:
        say("NOTE:", n)
    say(f"\nReview report: {output_file('review', review_csv)}")

    if args.dry_run:
        say("DRY RUN – no workbook written, config.toml unchanged.")
        return {"dry_run": True, "rows": len(rows), "flagged": len(flagged)}

    # ---- 5. workbook + config
    out = write_master(template, p["workbook"], label, rows)
    backup, default_set = add_to_config(cfg, name, p, dt.date.today().isoformat())
    base = cfg["_dir"]
    output_file("workbook", out)
    say(f"\nCategory {name!r} is set up:")
    say(f"  workbook:    {out.relative_to(base)}   (Library E1 = No – `client` stays blocked until you set it to Yes)")
    say(f"  config.toml: [categories.{name}] added{f', default_category = {name!r}' if default_set else ''}"
          f"   (backup: {backup.relative_to(base)})")
    say("\nNext:")
    say(f"  1. Open {out.relative_to(base)} → Library. Check EVERY row (check type, unit, priority, keywords).")
    say(f"     K = what the script flagged ({len(flagged)} rows), L = where each row came from, M = suggested fix,")
    say("     N = Apply?. Mark N = Yes (in bulk: filter M, select N, type Yes, Ctrl+Enter), save, close, then")
    say("     python run.py library --apply  (applies them in the master, after a history copy). Edit the rest by")
    say("     hand. When every row is checked, set E1 = Yes.")
    cat_opt = "" if default_set else f" --category {name}"
    say(f"  2. python run.py specs{cat_opt} --dry-run   (trial run – attributes no datasheet states point to wording to fix)")
    say(f"  3. python run.py specs{cat_opt}   → products added to the master → review its Pending rows")
    say(f"  4. python run.py client{cat_opt}  (the redacted spec is already in {p['client_docs'].relative_to(base)}\\)")
    return {"category": name, "label": label, "prefix": prefix, "workbook": out, "rows": len(rows),
            "flagged": len(flagged), "default_set": default_set}
