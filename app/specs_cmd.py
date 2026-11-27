"""Round 1: datasheet PDFs → Product Specs / Products (`run.py specs`), and `run.py compare`."""
import datetime as dt
import json
import shutil
from pathlib import Path

import openpyxl

from ui import UserError, cancelled, confirm, output_file, progress, say
from common import (folder, Caller, Doc, ProviderError, compact_output, datasheet_pdfs, find_datasheet, glob_escape,
                    now_stamp, profile_tag, quarantine, resolve_category, resolve_profile, run_folder, send_as_text,
                    template_path, write_csv)
from extract import NoTextLayer, blank_pages, estimate_tokens, pdf_texts, pdf_to_text
from prompts import build_specs_prompt, read_library, specs_schema
from providers import timing_text
from validate import BadOutput, DocText, datasheet_text, parse_ai_json, validate
from workbook import (NOT_REVIEWED_MSG, SpecDB, ensure_writable, warn_format_drift,
                      library_reviewed)


def cmd_specs(args, cfg):
    profile, pcfg = resolve_profile(cfg, args.profile, args.model)
    cat = resolve_category(cfg, args.category)
    if args.web and pcfg.get("provider") == "ollama":
        raise UserError("--web only works with a cloud profile.")

    folder = Path(args.input) if args.input else cat["datasheets"]
    pdfs = datasheet_pdfs(folder, cat["processed"])  # brand subfolders included (handoff 3b)
    only = [x.strip().casefold() for x in str(args.only or "").split(";") if x.strip()]
    if only:  # --only (24 Nov: Advanced → compare reads one datasheet with another model)
        pdfs = [p for p in pdfs if p.stem.strip().casefold() in only]
    reread = bool(args.reread)
    if reread and not args.dry_run:
        raise UserError("--reread only works with --dry-run (a product already in the master is never imported again).")
    if reread and only:  # an imported datasheet may be in processed\ by now
        from common import find_datasheet
        have = {p.stem.strip().casefold() for p in pdfs}
        pdfs += [d for d in (find_datasheet(cat, x) for x in only if x not in have) if d]
    if not pdfs:
        raise UserError(f"No PDFs found in {folder} (or its subfolders)")

    master = ensure_writable(Path(args.workbook) if args.workbook else cat["workbook"])

    db = SpecDB(master)
    _, library = read_library(db.wb)
    if not library:
        raise UserError(f"The Library sheet of {master.name} is empty – fill it in before importing datasheets.")
    compact = compact_output(pcfg)  # 26 Nov: local models write only what they find (prompts.COMPACT_RULES)
    schema = specs_schema([a.id for a in library], compact)
    attr_name = {a.id: a.name for a in library}
    existing = db.models_in_specs()

    run_tag = f"{now_stamp()}_specs_{profile_tag(cfg, profile, pcfg)}{'_dry' if args.dry_run else ''}"
    run_dir = run_folder(cfg, "specs", run_tag)
    caller = Caller(cfg, profile, pcfg, "specs", refresh=args.refresh, web=args.web)
    from verify import verifier_for
    verifier = verifier_for(cfg, args, profile, pcfg)

    all_rows, review_rows, summary, imported = [], [], [], []
    prompt_written = False

    default_text = pcfg.get("pdf_mode", "text") == "text"
    say(f"Profile: {profile} ({pcfg.get('provider')}, {pcfg.get('model')}), input: {'text' if default_text else 'PDF file'}"
          f"{', web search ON' if args.web else ''}{', short output' if compact else ''}"
          f"{', DRY RUN' if args.dry_run else ''}")
    say(f"Workbook: {master.name}  ({cat['name']})")
    if verifier:
        say(f"Verifier: {verifier.profile} ({verifier.pcfg.get('model')}) checks every Auto row against its quote")
    if not any(a.keywords for a in library):
        say("NOTE: Library columns H–J (Keywords / Exclude / Mapping) are empty – the wrong-attribute check is off.")
    warn_format_drift(db.wb, template_path(cfg))
    if not library_reviewed(db.wb):
        say(NOT_REVIEWED_MSG + "  `specs` runs anyway – products whose values are Not stated for an attribute\n"
              "  can point to a badly worded Library row. `client` stays blocked until E1 = Yes.\n")
    say(f"{len(pdfs)} PDF(s) in {folder}\n")
    not_stated = {}  # attribute → products that came back Not stated (Library trial run)
    checked = 0
    brands: dict[Path, str] = {}  # for the brand-folder offer at the end
    listed_brand = {str(m).strip().casefold(): str(b or "").strip()
                    for m, b in zip(db.products.values("Model"), db.products.values("Brand")) if m}

    stopped = False
    failed: list[tuple[str, str]] = []  # (model, reason) – shown in a message by the window
    halted = None  # the settings/connection error that ended the run early
    for n_done, pdf in enumerate(pdfs):
        if cancelled():
            stopped = True
            line = f"STOPPED by the user – {len(pdfs) - n_done} PDF(s) not read, from {pdf.stem}."
            say("\n" + line); summary.append(line)
            break
        progress(n_done, len(pdfs), pdf.stem)
        model = pdf.stem.strip()
        tag = f"[{model}]"
        if model.lower() in existing and not reread:
            brands[pdf] = listed_brand.get(model.casefold(), "")
            msg = f"SKIPPED: already in Product Specs. Delete its rows there (and in Products) to re-import it."
            say(tag, msg); summary.append(f"{model}: {msg}")
            continue

        text_mode, size_warning = send_as_text(pcfg, pdf)
        if size_warning:
            say(tag, "WARNING:", size_warning)
        blank = blank_pages(pdf)
        if blank:
            say(tag, f"WARNING: page(s) {', '.join(map(str, blank))} have almost no text – probably scanned or "
                       "images. Specs on them can't be quote-checked (file mode) or aren't sent at all (text mode).")
        prompt = build_specs_prompt(db.wb, model, text_mode, compact)
        if not prompt_written:
            run_dir.mkdir(parents=True, exist_ok=True)
            (run_dir / f"{run_tag}_prompt_example.txt").write_text(prompt, encoding="utf-8")
            prompt_written = True

        # The text is extracted in file mode too: the quote check needs it.
        doc = Doc(pdf=pdf)
        try:
            pdf_text = pdf_to_text(pdf)
        except NoTextLayer as e:
            if text_mode:
                say(tag, "FAILED:", e); summary.append(f"{model}: FAILED – {e}")
                failed.append((model, str(e)))
                continue
            pdf_text = None
            say(tag, "WARNING: no text layer, so quotes can't be checked – every stated value will be Pending.")
        if text_mode:
            doc.text = pdf_text
            est = estimate_tokens(prompt) + estimate_tokens(doc.text) + 3000  # + room for the reply
            ctx = pcfg.get("num_ctx")
            if ctx and est > ctx:
                say(tag, f"WARNING: estimated {est} tokens needed but num_ctx is {ctx} – "
                           "the input will probably be cut off. Raise num_ctx in config.toml.")

        try:
            rep, from_cache, cf = caller.get(pdf, prompt, schema, doc, text_mode, tag)
        except ProviderError as e:
            say(tag, "FAILED:", e); summary.append(f"{model}: FAILED – {e}")
            failed.append((model, str(e)))
            if e.fatal:  # configuration / connection problem – no point trying the other files
                halted = str(e)
                left = [q for q in pdfs[n_done + 1:] if q.stem.strip().lower() not in existing]
                if left:
                    line = f"STOPPED – {len(left)} more PDF(s) not tried: fix the problem above and import again."
                    say("\n" + line); summary.append(line)
                break
            continue
        for w in rep.warnings:
            say(tag, "WARNING:", w)

        try:
            res = validate(model, parse_ai_json(rep.raw), library,
                           doc=DocText(pdf_texts(pdf)) if pdf_text else None, web=args.web)
        except BadOutput as e:
            bad = quarantine(cf)  # kept for inspection; the next run calls the model again
            msg = f"FAILED: {e} (raw reply kept in {bad})"
            say(tag, msg); summary.append(f"{model}: {msg}")
            failed.append((model, f"{e} (raw reply kept in {bad})"))
            continue

        brands[pdf] = res.brand
        v_flagged = 0
        if verifier:
            v_flagged, v_warn = verifier.check_specs(res, library, pdf, tag)
            if v_warn:
                say(tag, "WARNING:", v_warn)

        if not args.dry_run:
            db.add(res, pdf.name, f"Imported by script – {profile} / {pcfg.get('model')}")
            imported.append(pdf)
        existing.add(model.lower())

        for r in res.rows:
            all_rows.append([r.model, r.id, attr_name.get(r.id, ""), r.value, r.source, r.quote, r.review,
                             "; ".join(r.reasons)])
            if r.review == "Pending":
                review_rows.append([r.model, r.id, attr_name.get(r.id, ""), r.value, r.source, r.quote,
                                    "; ".join(r.reasons)])

        checked += 1
        for r in res.rows:
            if r.value == "Not stated":
                not_stated.setdefault(r.id, []).append(model)
        stated = sum(1 for r in res.rows if r.value != "Not stated")
        line = (f"{'would add' if args.dry_run else 'added'} {len(res.rows)} rows"
                f"{' (' + res.brand + ')' if res.brand else ''}: {stated} stated, {len(res.pending)} Pending"
                f" ({len(res.quote_failures)} failed the quote check"
                f"{f', {len(res.attribute_flags)} possible wrong attribute' if res.attribute_flags else ''}"
                f"{f', {v_flagged} by the verifier' if v_flagged else ''})"
                f"{f', {len(res.config_rows)} Auto (config)' if res.config_rows else ''}"
                f"{f', {len(res.missing)} missing from reply' if res.missing else ''}"
                f"{f', dropped: ' + ', '.join(res.dropped) if res.dropped else ''}"
                f"{' [from cache]' if from_cache else f' [{rep.seconds}s, {rep.input_tokens}+{rep.output_tokens} tokens, ${rep.cost_usd}]'}")
        if rep.timing and not from_cache:
            line += f"\n    time split: {timing_text(rep.timing, rep.input_tokens, rep.output_tokens)}"
        if res.configuration:
            line += f"\n    compared at: {res.configuration}"
        if res.ai_model_name and res.ai_model_name.lower() != model.lower():
            line += f"\n    note: the model called it {res.ai_model_name!r} – stored as {model!r} (file name)"
        say(tag, line); summary.append(f"{model}: {line}")

    # ---- Library trial: attributes no datasheet in this run states (badly worded, or rarely published)
    if checked >= 2:
        never = [i for i in (a.id for a in library) if len(not_stated.get(i, [])) == checked]
        if never:
            line = (f"Not stated by any of the {checked} datasheets ({len(never)} attribute(s)) – check the Library "
                    f"wording, or accept that datasheets rarely publish it: "
                    + ", ".join(f"{i} {attr_name.get(i, '')}" for i in never))
            say("\n" + line); summary.append(line)

    # ---- reports
    hdr = ["Model", "ID", "Attribute", "Value", "Source", "Quote", "Review", "Reasons"]
    write_csv(run_dir / f"{run_tag}_rows.csv", hdr, all_rows)
    write_csv(run_dir / f"{run_tag}_review.csv",
              ["Model", "ID", "Attribute", "Value", "Source", "Quote", "Why it needs checking"], review_rows)

    out = hist = None
    if not args.dry_run and db.added:
        hist = db.save()  # 11 Nov: into the master itself, after a history copy
        out = master
        for w in db.warnings():
            say("WARNING:", w)
        if args.move_processed:
            dest = cat["processed"]
            dest.mkdir(parents=True, exist_ok=True)
            for p in imported:
                try:
                    sub = p.parent.relative_to(folder)  # keep the brand folder
                except ValueError:
                    sub = Path()
                (dest / sub).mkdir(parents=True, exist_ok=True)
                shutil.move(str(p), dest / sub / p.name)

    if not (args.move_processed and not args.dry_run) and not reread:  # moved to processed\ already otherwise
        offer_brand_folders(folder, pdfs, brands)

    (run_dir / f"{run_tag}_summary.txt").write_text("\n".join(summary), encoding="utf-8")
    progress(len(pdfs), len(pdfs))
    say()
    say(f"Rows report:   {output_file('rows', run_dir / (run_tag + '_rows.csv'))}")
    say(f"Review report: {output_file('review', run_dir / (run_tag + '_review.csv'))}  ({len(review_rows)} Pending row(s))")
    if out:
        output_file("workbook", out)
        say(f"Master updated: {out}" + (f"\n  (before this run: {hist})" if hist else ""))
        say("Open it in Excel (it recalculates on open) and set every Pending row in Product Specs to OK once "
              "checked.\nThen run.py client (or run it again – free – for a client copy made before this import).")
    elif not args.dry_run:
        say("Workbook not saved – nothing was imported.")
    return {"workbook": out, "history": hist, "pending": len(review_rows), "imported": [p.stem for p in imported],
            "stopped": stopped, "failed": failed, "halted": halted}


def _norm_folder(s: str) -> str:
    return "".join(ch for ch in s.casefold() if ch.isalnum())


def _safe_folder(s: str) -> str:
    return "".join("_" if ch in '<>:"/\\|?*' else ch for ch in s).strip().rstrip(". ")


def brand_moves(folder: Path, pdfs: list[Path], brands: dict[Path, str]) -> tuple[list[tuple[Path, Path, bool]], list[str]]:
    """Plan for datasheets that sit loose in folder: (pdf, destination, folder is new). An existing
    subfolder whose name matches the brand (case and punctuation ignored, e.g. Benq = BenQ) is reused.
    Also returns notes: files that can't move, and files already in a folder of another brand."""
    subdirs = {_norm_folder(d.name): d for d in folder.iterdir() if d.is_dir()} if folder.exists() else {}
    moves, notes = [], []
    for pdf in pdfs:
        brand = (brands.get(pdf) or "").strip()
        if not pdf.exists():
            continue
        if pdf.parent != folder:  # already in a subfolder: never moved, only reported
            if brand and brand.casefold() != "not stated" and _norm_folder(pdf.parent.name) != _norm_folder(brand):
                notes.append(f"{pdf.relative_to(folder)}: the datasheet says brand {brand!r} – left where it is")
            continue
        if not brand or brand.casefold() == "not stated" or not _safe_folder(brand):
            notes.append(f"{pdf.name}: no brand found – left where it is")
            continue
        dest_dir = subdirs.get(_norm_folder(brand))
        new = dest_dir is None
        if new:
            dest_dir = folder / _safe_folder(brand)
            subdirs[_norm_folder(brand)] = dest_dir
        if (dest_dir / pdf.name).exists():
            notes.append(f"{pdf.name}: {dest_dir.name}\\{pdf.name} already exists – left where it is")
            continue
        moves.append((pdf, dest_dir / pdf.name, new))
    return moves, notes


def offer_brand_folders(folder: Path, pdfs: list[Path], brands: dict[Path, str]):
    """After the datasheets have been read: offer to move loose ones into brand subfolders (y/N).
    Only moves, never renames; N (or no answer) leaves every file where it is."""
    moves, notes = brand_moves(folder, pdfs, brands)
    if not moves:
        for n in notes:
            say("note:", n)
        return
    say(f"\nBrand folders – {len(moves)} datasheet(s) in {folder.name}\\ are not in a brand folder yet:")
    new_dirs = set()
    for src, dest, new in moves:
        say(f"    {src.name:45} → {dest.parent.name}\\{'   (new folder)' if new and dest.parent not in new_dirs else ''}")
        if new:
            new_dirs.add(dest.parent)
    for n in notes:
        say("    note:", n)
    if not confirm("Move them? Files are only moved, never renamed; the workbook is not affected. [y/N]"):
        say("Left where they are.")
        return
    done = 0
    for src, dest, _ in moves:
        try:
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.move(str(src), dest)
            done += 1
        except OSError as e:
            say(f"    could not move {src.name}: {e}")
    say(f"Moved {done} of {len(moves)}.")


def cmd_compare(args, cfg):
    """Side-by-side CSV of the latest cached reply per profile for one model (file stem)."""
    cat = resolve_category(cfg, args.category)
    master = Path(args.workbook) if args.workbook else cat["workbook"]
    wb = openpyxl.load_workbook(master, read_only=True)
    _, library = read_library(wb)
    wb.close()

    cache_root = folder(cfg, "cache")
    wanted = {x.strip().replace("/", " ", 1).casefold() for x in str(args.with_models or "").split(";")
              if x.strip()}  # --with "profile/model; …" (24 Nov)
    found = {}  # "profile model" → newest reply: one column group per AI model, also several in one profile (6b)
    for f in cache_root.glob(f"*/specs/{glob_escape(args.model)}__*.json"):
        if f.name.endswith(".bad.json"):
            continue
        try:
            ai = json.loads(f.read_text(encoding="utf-8")).get("model") or "?"
        except (OSError, ValueError):
            continue
        key = f"{f.parts[-3]} {ai}"
        if wanted and key.casefold() not in wanted:
            continue
        if key not in found or f.stat().st_mtime > found[key].stat().st_mtime:
            found[key] = f
    if not found:
        raise UserError(f"No cached replies for {args.model!r} under {cache_root}. Run `specs` (or --dry-run) first.")

    # The PDF text, for the quote check
    pdf = find_datasheet(cat, args.model)  # brand subfolders included
    doc = datasheet_text(pdf)
    if doc is None:
        say(f"Note: {args.model}.pdf not found in {cat['datasheets']} (or has no text) – "
              "quotes are reported as not checked.")

    results, meta = {}, {}
    for prof, f in sorted(found.items()):
        d = json.loads(f.read_text(encoding="utf-8"))
        meta[prof] = {"seconds": d.get("seconds"), "tokens": d.get("output_tokens"),
                      "split": timing_text(d.get("timing") or {}, d.get("input_tokens") or 0, d.get("output_tokens") or 0)}
        try:
            res = validate(args.model, parse_ai_json(d["raw"]), library, doc=doc,
                           web=bool(d.get("web", False)), allow_no_quotes=True)
            results[prof] = {r.id: r for r in res.rows}
            if not res.quote_checked:
                say(f"{prof}: reply was cached before the quote check – quote check skipped for it.")
        except BadOutput as e:
            say(f"{prof}: reply unusable – {e}")
    profs = list(results)
    if not profs:
        raise UserError(f"No usable reply for {args.model!r}.")
    # 26 Nov (user): how close each reply is to the cloud model's – a guide for choosing and tuning local models
    ref = next((p for p in profs if cfg.get("profiles", {}).get(p.split(" ", 1)[0], {}).get("provider")
                not in (None, "ollama", "mock")), None)
    stats = {p: {**meta[p], **(cloud_agreement(results[p], results[ref]) if ref and p != ref else {})} for p in profs}
    for p in profs:
        s = stats[p]
        took = f"{s['seconds']:.0f} s, {s['tokens']} tokens written" if s.get("seconds") else "time not recorded"
        if s.get("split"):
            took += f" ({s['split']})"
        vs = (f" – vs {ref}: {s['same']} of {s['cloud_found']} the same, {s['missed']} missed, {s['different']} "
              f"different, {s['extra']} where it found none ({s['unchecked']} of these would go in unchecked as Auto)"
              if "same" in s else "")
        say(f"  {p}: {took}{vs}")
    out = folder(cfg, "logs") / "compare" / f"compare_{args.model}.xlsx"
    diff = write_compare_xlsx(out, args.model, library, profs, results, pdf, stats, ref)
    say(f"Compared {', '.join(profs)}: {diff} of {len(library)} attributes differ.\n{output_file('compare', out)}")
    return {"differ": diff, "stats": stats, "reference": ref}


def _same_value(a, b) -> bool:
    try:
        return abs(float(a) - float(b)) < 1e-9
    except (TypeError, ValueError):
        pass
    from validate import parse_span
    sa, sb = parse_span(str(a)), parse_span(str(b))  # "100 to 240 V" = "100 to 240"
    return (sa is not None and sa == sb) or _norm(a) == _norm(b)


def cloud_agreement(rows: dict, ref: dict) -> dict:
    """One reply against the cloud model's reply for the same datasheet (26 Nov) – a guide, not the truth: the cloud
    can be wrong too. On the attributes the cloud found a value for: same / missed (Not stated here) / different;
    extra = a value where the cloud found none; unchecked = differences (different or extra) that would go into the
    master as Auto, i.e. without anyone being asked to look."""
    def stated(r):
        return r is not None and _norm(r.value) not in ("", "not stated")
    out = dict(cloud_found=0, same=0, missed=0, different=0, extra=0, unchecked=0)
    for id_, c in ref.items():
        r = rows.get(id_)
        if stated(c):
            out["cloud_found"] += 1
            if not stated(r):
                out["missed"] += 1
            elif _same_value(r.value, c.value):
                out["same"] += 1
            else:
                out["different"] += 1
                out["unchecked"] += r.review != "Pending"
        elif stated(r):
            out["extra"] += 1
            out["unchecked"] += r.review != "Pending"
    return out


# ---- the compare workbook (24 Nov, user: the CSV with 5 columns per model was hard to read)
def _norm(v) -> str:
    return str(v if v is not None else "").strip().casefold()


def write_compare_xlsx(out: Path, product: str, library, profs: list[str], results: dict, pdf, stats=None,
                       ref=None) -> int:
    """Sheet "Compare": a summary per AI model, then one row per attribute with one value column per model –
    rows where the models differ first (orange), then those they agree on, then those no model found (grey).
    Yellow value = the script couldn't confirm it (Pending); red text = its quote isn't in the PDF.
    Sheet "Details": every reply row with its source, quote, review and reasons (filterable). Returns the
    number of attributes that differ."""
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.utils import get_column_letter
    bold, grey = Font(bold=True), Font(color="808080")
    red = Font(color="C00000")
    fill = {k: PatternFill("solid", fgColor=c) for k, c in
            (("head", "D9E1F2"), ("differ", "FCE4D6"), ("pending", "FFF2CC"), ("none", "F2F2F2"))}
    wrap = Alignment(wrap_text=True, vertical="top", horizontal="left")

    def stated(r) -> bool:
        return r is not None and _norm(r.value) not in ("", "not stated")

    rows, diff = [], 0
    for a in library:
        rs = [results[p].get(a.id) for p in profs]
        found = any(stated(r) for r in rs)
        differ = len({_norm(r.value) if stated(r) else "" for r in rs}) > 1
        diff += differ
        rows.append((0 if differ else 1 if found else 2, a, rs, differ, found))
    rows.sort(key=lambda x: x[0])  # stable: Library order inside each group

    wb = Workbook()
    ws = wb.active
    ws.title = "Compare"
    ws["A1"] = f"{product} – AI models compared"
    ws["A1"].font = Font(bold=True, size=14)
    ws["A2"] = (f"Datasheet: {pdf.name if pdf else 'not found – quotes not checked'} · "
                f"{dt.datetime.now():%d %b %Y %H:%M} · {diff} of {len(library)} attributes differ")
    ws["A2"].font = grey
    ws["A3"] = ("Orange row = the models differ · yellow value = the script couldn't confirm it (Pending) · "
                "red text = its quote isn't in the PDF · grey = no model found a value")
    ws["A3"].font = grey
    r0 = 5
    stats = stats or {}
    extra = (["Seconds", "Tokens written"] + ([f"Same as {ref}", "Missed", "Different", "Found where the cloud didn't",
                                               "Differences that would go in as Auto"] if ref else [])
             + ["Time split (Ollama)"])
    heads = ["AI model", "Values found", "Not stated", "To check (Pending)", "Quote not found"] + extra
    for c, h in enumerate(heads, 1):
        ws.cell(r0, c, h).font = bold
        ws.cell(r0, c).fill = fill["head"]
        ws.cell(r0, c).alignment = wrap
    for i, p in enumerate(profs, 1):
        rs, s = list(results[p].values()), stats.get(p, {})
        vals = [p, sum(stated(r) for r in rs), sum(not stated(r) for r in rs), sum(r.review == "Pending" for r in rs),
                sum(any("quote not found" in x for x in r.reasons) for r in rs), s.get("seconds"), s.get("tokens")]
        if ref:
            vals += ([f"{s['same']} of {s['cloud_found']}", s["missed"], s["different"], s["extra"], s["unchecked"]]
                     if "same" in s else ["(the reference)"] + [None] * 4)
        vals.append(s.get("split") or None)
        for c, v in enumerate(vals, 1):
            ws.cell(r0 + i, c, v).alignment = wrap
    t0 = r0 + len(profs) + 2
    head = ["ID", "Attribute", "Check", *profs, "Models agree?"]
    for c, h in enumerate(head, 1):
        ws.cell(t0, c, h).font = bold
        ws.cell(t0, c).fill = fill["head"]
        ws.cell(t0, c).alignment = wrap
    for i, (_, a, rs, differ, found) in enumerate(rows, 1):
        r = t0 + i
        ws.cell(r, 1, a.id)
        ws.cell(r, 2, a.name)
        ws.cell(r, 3, a.check)
        for j, x in enumerate(rs):
            c = ws.cell(r, 4 + j, (x.value if stated(x) else "–") if x else "–")
            c.alignment = wrap
            if x and stated(x) and x.review == "Pending":
                c.fill = fill["pending"]
            if x and any("quote not found" in y for y in x.reasons):
                c.font = red
        ws.cell(r, 4 + len(profs), "DIFFER" if differ else "yes" if found else "none found")
        for c in range(1, 5 + len(profs)):
            cell = ws.cell(r, c)
            cell.alignment = wrap
            if differ and cell.fill.fgColor.rgb in (None, "00000000"):
                cell.fill = fill["differ"]
            if not found:
                cell.font = grey
                cell.fill = fill["none"]
    widths = [10, 34, 10] + [26] * len(profs) + [14]
    widths[0] = max(10, min(40, max(len(p) for p in profs) + 2))  # 26 Nov: the summary's model names in column A
    for c, w in enumerate(widths, 1):
        ws.column_dimensions[get_column_letter(c)].width = w
    ws.freeze_panes = ws.cell(t0 + 1, 4)
    for sh in (ws,):
        sh.page_setup.orientation = "landscape"
        sh.page_setup.fitToWidth, sh.page_setup.fitToHeight = 1, 0
        sh.sheet_properties.pageSetUpPr.fitToPage = True
    ws.auto_filter.ref = f"A{t0}:{get_column_letter(len(head))}{t0 + len(rows)}"

    det = wb.create_sheet("Details")
    dh = ["ID", "Attribute", "AI model", "Value", "Review", "Why it needs checking", "Source", "Quote"]
    det.append(dh)
    for c in range(1, len(dh) + 1):
        det.cell(1, c).font = bold
        det.cell(1, c).fill = fill["head"]
    for _, a, rs, _, _ in rows:
        for p, x in zip(profs, rs):
            if x is not None:
                det.append([a.id, a.name, p, x.value, x.review, "; ".join(x.reasons), x.source, x.quote])
    for c, w in enumerate([10, 30, 26, 22, 10, 40, 14, 60], 1):
        det.column_dimensions[get_column_letter(c)].width = w
    det.freeze_panes = "D2"
    det.auto_filter.ref = f"A1:H{det.max_row}"
    out.parent.mkdir(parents=True, exist_ok=True)
    tmp = out.with_suffix(".tmp")
    wb.save(tmp)
    import os
    os.replace(tmp, out)
    return diff
