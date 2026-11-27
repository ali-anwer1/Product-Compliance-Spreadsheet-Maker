"""Round 2: redacted client requirement PDF → Client Input in a per-client copy of the master
(`run.py client`).

One PDF = one client copy (output/clients/<category>/<PDF name>/<PDF name>_<time>.xlsx). The model only maps requirements
to Library IDs; the workbook formulas decide compliance once you pick products in Compliance row 3.
"""
from pathlib import Path

import openpyxl

from ui import UserError, cancelled, output_file, progress, say
from common import (CLOUD_PROVIDERS, Caller, Doc, ProviderError, cpath, glob_escape, now_stamp, run_folder, quarantine,
                    profile_tag, resolve_category, resolve_profile, send_as_text, template_path, write_csv)
from extract import NoTextLayer, blank_pages, estimate_tokens, pdf_texts, pdf_to_text
from prompts import build_client_prompt, client_schema, read_library
from validate import BadOutput, DocText, parse_ai_json, uncovered_lines, validate_client
from workbook import (NOT_REVIEWED_MSG, ClientSheet, Table, ensure_writable, library_reviewed,
                      warn_format_drift)


def _products(master: Path) -> list[str]:
    wb = openpyxl.load_workbook(master)  # values only needed; dropdowns don't matter here
    try:
        return [str(v).strip() for v in Table(wb, "tblProducts").values("Model") if v and str(v).strip()]
    finally:
        wb.close()


def _safe(label: str) -> str:
    from workbook import safe_name
    return safe_name(label)


def client_dir(cfg: dict, cat: dict) -> Path:
    """11 Nov: output\\clients\\<category>\\<PDF name>\\<PDF name>_<time>.xlsx."""
    return cpath(cfg, cfg.get("client", {}).get("output_dir", "outputs/clients")) / cat["name"]


def client_copies(out_dir: Path, stem: str) -> list[Path]:
    """Client copies of one document, oldest first (the 10 Nov flat layout output\\clients\\<name>_<time>.xlsx
    is still found)."""
    safe = _safe(stem)
    found = list((out_dir / safe).glob(f"{glob_escape(safe)}_*.xlsx")) + list(out_dir.parent.glob(f"{glob_escape(safe)}_*.xlsx"))
    return sorted((p for p in found if is_client_copy(p)), key=lambda p: p.stat().st_mtime)


TYPED_SUFFIX = " - typed requirements.txt"  # a new category's typed requirements (category_cmd.stage_new_category)


def is_typed_doc(p: Path) -> bool:
    return p.name.endswith(TYPED_SUFFIX) or p.suffix.lower() == ".txt"


def is_client_copy(p: Path) -> bool:
    """Not Excel's lock file, not a client report (13 Nov: <PDF name>_report_<time>.xlsx in the same folder)."""
    return not p.name.startswith("~$") and "_report_" not in p.name


def _pick(pdfs: list[Path], args, out_dir: Path, folder: Path) -> list[Path]:
    """Which PDFs to map (review finding 4). Named on the command line → only those. Otherwise only the
    PDFs that have no client copy yet; --all re-runs every PDF (free from the cache)."""
    names = [n.strip() for n in (args.names or []) if n.strip()]
    if names:
        want = {n.casefold().removesuffix(".pdf") for n in names}
        picked = [p for p in pdfs if p.stem.casefold() in want]
        missing = want - {p.stem.casefold() for p in picked}
        if missing:
            raise UserError(f"Not found in {folder}: {', '.join(sorted(missing))}\n"
                     f"PDFs there: {', '.join(p.stem for p in pdfs)}")
        return picked
    if args.all or args.dry_run:
        return pdfs
    done = [p for p in pdfs if client_copies(out_dir, p.stem)]
    todo = [p for p in pdfs if p not in done]
    if done:
        say(f"Skipping {len(done)} PDF(s) that already have a client copy in {out_dir}: "
              f"{', '.join(p.stem for p in done)}\n(name one to redo it:  run.py client \"{done[0].stem}\", or use --all)\n")
    if not todo:
        raise UserError("Nothing new to map.")
    return todo


def cmd_client(args, cfg):
    profile, pcfg = resolve_profile(cfg, args.profile, args.model)
    cat = resolve_category(cfg, args.category)
    cloud = pcfg.get("provider") in CLOUD_PROVIDERS

    # ---- privacy gate (handoff decision 9): cloud only once the user has confirmed it in config.toml
    if cloud and not cfg.get("client", {}).get("cloud_ok", False):
        raise UserError(f"Profile {profile!r} sends client documents to {pcfg.get('provider')}. Client documents must be "
                 "redacted first.\nOnce that is your process, set  cloud_ok = true  under [client] in config.toml.")

    folder = Path(args.input) if args.input else cat["client_docs"]
    if not folder.exists():
        folder.mkdir(parents=True, exist_ok=True)
        raise UserError(f"Created {folder} – put the redacted client requirement PDFs there and run again.")
    # client documents: redacted PDFs, and requirements typed for a new category (stage 7: "<label> - typed
    # requirements.txt", written by the window – sent as typed, never redacted)
    pdfs = sorted(p for p in list(folder.glob("*.pdf")) + list(folder.glob(f"*{TYPED_SUFFIX}")) if p.is_file())
    if not pdfs:
        raise UserError(f"No PDFs found in {folder}")
    out_dir = client_dir(cfg, cat)
    pdfs = _pick(pdfs, args, out_dir, folder)

    master = ensure_writable(Path(args.workbook) if args.workbook else cat["workbook"])

    wb = openpyxl.load_workbook(master)
    warn_format_drift(wb, template_path(cfg))
    if not library_reviewed(wb):
        raise UserError(NOT_REVIEWED_MSG + f"  `client` is blocked until then ({master.name}). `specs` still runs, so the\n"
                 "  datasheets can help you check the Library.")
    _, library = read_library(wb)
    if not library:
        raise UserError(f"The Library sheet of {master.name} is empty – fill it in first.")
    schema = client_schema([a.id for a in library])
    products = _products(master)

    run_tag = f"{now_stamp()}_client_{profile_tag(cfg, profile, pcfg)}{'_dry' if args.dry_run else ''}"
    run_dir = run_folder(cfg, "client", run_tag)
    caller = Caller(cfg, profile, pcfg, "client", refresh=args.refresh)
    from verify import verifier_for
    verifier = verifier_for(cfg, args, profile, pcfg)

    say(f"Profile: {profile} ({pcfg.get('provider')}, {pcfg.get('model')}){', DRY RUN' if args.dry_run else ''}")
    say(f"Workbook: {master.name}  ({cat['name']}, {len(library)} Library attributes, {len(products)} products)")
    if cloud:
        say(f"REMINDER: these PDFs go to {pcfg.get('provider')} – they must already be redacted.")
    elif pcfg.get("provider") == "ollama":
        say("NOTE: local models have not been validated for client mapping (16 Oct test: qwen3.5:4b mapped "
              "real text to the wrong attributes). Review every row.")
    if verifier:
        say(f"Verifier: {verifier.profile} ({verifier.pcfg.get('model')}) checks every unflagged row against its wording")
    say(f"{len(pdfs)} PDF(s) in {folder}\n")

    all_rows, review_rows, summary, outputs = [], [], [], []
    prompt_written = False
    stopped = False
    failed: list[tuple[str, str]] = []  # (document, reason) – shown in a message by the window
    halted = None  # the settings/connection error that ended the run early
    for n_done, pdf in enumerate(pdfs):
        if cancelled():
            stopped = True
            line = f"STOPPED by the user – {len(pdfs) - n_done} PDF(s) not mapped, from {pdf.stem}."
            say("\n" + line); summary.append(line)
            break
        progress(n_done, len(pdfs), pdf.stem)
        label = pdf.stem.strip()
        tag = f"[{label}]"

        typed = is_typed_doc(pdf)
        blank = []
        if typed:  # requirements the user typed: their own text, sent as typed (the window says: no client details)
            pdf_text = pdf.read_text(encoding="utf-8-sig")
            if not pdf_text.strip():
                say(tag, "FAILED: the typed requirements are empty"); summary.append(f"{label}: FAILED – empty")
                failed.append((label, "the typed requirements are empty"))
                continue
            text_mode, size_warning = True, ""
        else:
            if cloud:
                from redact import redaction_mark
                if not redaction_mark(pdf):
                    say(tag, "WARNING: this PDF wasn't produced by `run.py redact` – make sure it is redacted "
                               "before it goes to the cloud.")

            # The text is needed even in file mode: client wording is checked against it.
            try:
                pdf_text = pdf_to_text(pdf)
            except NoTextLayer as e:
                say(tag, "FAILED:", e); summary.append(f"{label}: FAILED – {e}")
                failed.append((label, str(e)))
                continue

            blank = blank_pages(pdf)
            if blank:
                say(tag, f"WARNING: page(s) {', '.join(map(str, blank))} have almost no text – probably scanned. "
                           "Requirements on them are NOT mapped and the coverage check can't see them.")

            text_mode, size_warning = send_as_text(pcfg, pdf)
        if size_warning:
            say(tag, "WARNING:", size_warning)
        prompt = build_client_prompt(wb, text_mode)
        if not prompt_written:
            run_dir.mkdir(parents=True, exist_ok=True)
            (run_dir / f"{run_tag}_prompt_example.txt").write_text(prompt, encoding="utf-8")
            prompt_written = True
        doc = Doc(pdf=pdf, text=pdf_text if text_mode else None)
        if text_mode and pcfg.get("num_ctx"):
            est = estimate_tokens(prompt) + estimate_tokens(pdf_text) + 4000
            if est > pcfg["num_ctx"]:
                say(tag, f"WARNING: estimated {est} tokens needed but num_ctx is {pcfg['num_ctx']} – "
                           "the input will probably be cut off. Raise num_ctx in config.toml.")

        try:
            rep, from_cache, cf = caller.get(pdf, prompt, schema, doc, text_mode, tag)
        except ProviderError as e:
            say(tag, "FAILED:", e); summary.append(f"{label}: FAILED – {e}")
            failed.append((label, str(e)))
            if e.fatal:
                halted = str(e)
                if n_done + 1 < len(pdfs):
                    line = (f"STOPPED – {len(pdfs) - n_done - 1} more PDF(s) not tried: fix the problem above "
                            "and run again.")
                    say("\n" + line); summary.append(line)
                break
            continue
        for w in rep.warnings:
            say(tag, "WARNING:", w)

        try:
            res = validate_client(parse_ai_json(rep.raw), library,
                                  DocText([pdf_text] if typed else pdf_texts(pdf)), products)
        except BadOutput as e:
            bad = quarantine(cf)
            msg = f"FAILED: {e} (raw reply kept in {bad})"
            say(tag, msg); summary.append(f"{label}: {msg}")
            failed.append((label, f"{e} (raw reply kept in {bad})"))
            continue

        v_flagged = 0
        if verifier:
            v_flagged, v_warn = verifier.check_client(res, library, pdf, tag)
            if v_warn:
                say(tag, "WARNING:", v_warn)

        # Coverage (suggestion 3): requirement-like lines that no row's client wording covers
        gaps = uncovered_lines(pdf_text, [r.wording for r in res.rows])

        for r in res.rows:
            line = [label, r.id, r.attribute, r.check, r.value, r.value2, r.priority, r.wording,
                    r.confidence, r.note, "; ".join(r.flags)]
            all_rows.append(line)
            if r.flags:
                review_rows.append(line)
        for page in blank:
            gap_line = [label, "(not mapped)", "", "", "", "", "", "", "", f"page {page}",
                        "page has no text (scanned?) – read it and add its requirements by hand"]
            all_rows.append(gap_line)
            review_rows.append(gap_line)
        for page, text in gaps:
            gap_line = [label, "(not mapped)", "", "", "", "", "", text, "", f"page {page}",
                        "no row covers this line – check whether it's a requirement the model skipped"]
            all_rows.append(gap_line)
            review_rows.append(gap_line)
        if res.reference_given:
            ref_line = [label, "B7", "Reference model", "", res.reference_given, res.reference_model, "", "", "", "",
                        "; ".join(res.reference_flags)]
            all_rows.append(ref_line)
            if res.reference_flags:
                review_rows.append(ref_line)

        out = None
        if not args.dry_run:
            sheet = ClientSheet(master)
            cleared = sheet.fill(res, pdf.name, label)
            if cleared:
                say(tag, f"WARNING: the master holds {cleared} Compliance override(s) from an earlier client – "
                           "cleared in this copy. The master should hold products and the Library only.")
            out = sheet.save(out_dir, label)
            outputs.append(output_file("workbook", out))

        msg = (f"{len(res.rows)} requirement row(s), {len(res.flagged)} to check"
               f"{f' ({v_flagged} by the verifier)' if v_flagged else ''}"
               f", {len(gaps)} requirement-like line(s) not mapped"
               f"{f', dropped: ' + '; '.join(res.dropped) if res.dropped else ''}")
        if res.reference_given:
            msg += (f"\n    reference model: {res.reference_given!r} → "
                    f"{('B7 = ' + repr(res.reference_model)) if res.reference_model else 'B7 left empty'}"
                    f"{' (' + '; '.join(res.reference_flags) + ')' if res.reference_flags else ''}")
        if res.no_requirements:
            msg += "\n    the document only names a product – Compliance uses the Reference model's specs."
        for w in res.warnings:
            msg += f"\n    WARNING: {w}"
        msg += " [from cache]" if from_cache else f" [{rep.seconds}s, {rep.input_tokens}+{rep.output_tokens} tokens, ${rep.cost_usd}]"
        if out:
            msg += f"\n    → {out}"
        say(tag, msg); summary.append(f"{label}: {msg}")

    hdr = ["Document", "ID", "Attribute", "Check", "Value", "Value 2", "Priority", "Client wording",
           "Confidence", "Note", "Why it needs checking"]
    write_csv(run_dir / f"{run_tag}_rows.csv", hdr, all_rows)
    write_csv(run_dir / f"{run_tag}_review.csv", hdr, review_rows)
    (run_dir / f"{run_tag}_summary.txt").write_text("\n".join(summary), encoding="utf-8")
    progress(len(pdfs), len(pdfs))
    say()
    say(f"Rows report:   {output_file('rows', run_dir / (run_tag + '_rows.csv'))}")
    say(f"Review report: {output_file('review', run_dir / (run_tag + '_review.csv'))}  ({len(review_rows)} row(s) to check)")
    if outputs:
        say("Open the copy in Excel, type B3 (Project) and B6 (Prepared by), fix rows marked CHECK in column G, "
              "then  python run.py rank  to put the best-ranked products in Compliance row 3\n(or pick up to 10 there yourself).")
    return {"copies": outputs, "to_check": len(review_rows), "stopped": stopped, "failed": failed,
            "halted": halted}
