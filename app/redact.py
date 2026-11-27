"""Pre-flight redaction of client requirement PDFs (`run.py redact`).

  client_docs\\<category>\\incoming\\<doc>.pdf    the original, as received (never sent anywhere)
        │  1. find: patterns + the [redact] names list + (optional, --llm) a LOCAL model
        │  2. review: a list of findings + a preview PDF with every box drawn on the original
        │  3. you confirm (y/N)
        │  4. redact: text removed (not just covered), images removed, metadata / links /
        │     comments / bookmarks / attachments stripped
        │  5. check: the output is re-read, and nothing found in step 1 may remain
        ▼
  client_docs\\<category>\\<doc>.pdf             ready for `run.py client`

Why each part:
- The detection is the union of three methods because a miss is a leak: patterns are reliable for
  emails / phones / IC numbers / company suffixes, the names list catches the client's own name
  however it's written, and the local model catches what has no pattern (a project name, a person
  without a title). The local model only flags; every flag must be found verbatim in the page
  text, so it can't invent anything to remove, and it never sees the cloud.
- apply_redactions() deletes the text under the box. A black rectangle drawn in Word or a PDF
  viewer often leaves the text selectable underneath – that is the leak this command exists for.
- Word's PDF export writes Author / Title / Company into the metadata; text redaction doesn't touch
  them. Logos, letterheads, stamps and signatures are images; the text check can't see them.
- Step 5 is the safety net for step 1–4: a name split over two lines or hyphenated may not be
  located on the page, and then it is still in the text. The output is refused if anything remains.

The output carries a marker in its metadata (keywords). `run.py client` warns before sending a
PDF without it to the cloud.
"""
import csv
import datetime as dt
import os
import re
from dataclasses import dataclass, field
from pathlib import Path

from ui import UserError, cancelled, confirm, output_file, progress, say
from common import CLOUD_PROVIDERS, Caller, Doc, ProviderError, cpath, resolve_category, resolve_profile

MARK = "redacted-by-compliance-filler"


def redaction_mark(pdf: Path) -> str:
    """The marker written by this command ('' if absent or unreadable). Uses pypdf so it works
    without PyMuPDF."""
    try:
        from pypdf import PdfReader
        meta = PdfReader(pdf).metadata or {}
        kw = str(meta.get("/Keywords", "") or "")
        return kw if MARK in kw else ""
    except Exception:
        return ""


# ---------------------------------------------------------------- detection
STATES = (r"Kuala Lumpur|Putrajaya|Cyberjaya|Selangor|Johor Bahru|Johor|Pulau Pinang|Penang|Perak|Pahang|Kedah|"
          r"Kelantan|Terengganu|Melaka|Malacca|Negeri Sembilan|Sabah|Sarawak|Perlis|Labuan|Shah Alam|"
          r"Petaling Jaya|Subang Jaya|Ipoh|Kuching|Kota Kinabalu|Seremban|Alor Setar|Kuantan|Kota Bharu|"
          r"Kuala Terengganu|George Town|Klang|Bangi|Kajang|Nilai|Miri|Sibu|Sandakan|Tawau")
_CAP = r"(?:\(?[A-Z][\w&'’.()-]*)"
_JOIN = r"(?:&|and|dan|of|the|bagi|AND|DAN|OF|THE|BAGI)"
# Title Case or CAPITALS only ("Jabatan", "JABATAN") – lower case "office" / "department" in a
# requirement sentence is not a name.
_ORG = ["Kementerian", "Jabatan", "Agensi", "Majlis", "Lembaga", "Suruhanjaya", "Perbadanan", "Universiti", "Kolej",
        "Sekolah", "Hospital", "Klinik", "Bahagian", "Pejabat", "Institut", "Akademi", "Polis", "Angkatan", "Kerajaan",
        "Pihak Berkuasa", "Ministry", "Department", "Agency", "Council", "Commission", "Authority", "University",
        "Institute", "Bureau"]
_ORG_WORDS = "|".join(w for o in _ORG for w in (o, o.upper()))
PATTERNS = [
    ("email", re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")),
    ("website", re.compile(r"\b(?:https?://|www\.)[^\s<>()\"']+")),
    ("IC number", re.compile(r"\b\d{6}-\d{2}-\d{4}\b")),
    ("phone / fax", re.compile(r"(?<![\w.])(?:\+?6?0)[ \t-]?\d{1,2}[ \t-]?\d{3,4}[ \t-]?\d{3,4}(?![\w.])")),
    ("company", re.compile(rf"\b{_CAP}(?:[ \t]+(?:{_CAP}|{_JOIN})){{0,6}}[ \t]+(?:Sdn\.?[ \t]*Bhd\.?|Berhad|Bhd\.?|"
                           r"Corporation|Corp\.|Inc\.|Ltd\.?|Limited|PLC|LLC|Pte\.?[ \t]*Ltd\.?)")),
    ("organisation", re.compile(
        rf"\b(?:{_ORG_WORDS})(?:[ \t]+{_JOIN})*(?:[ \t]+{_CAP})(?:[ \t]+(?:{_CAP}|{_JOIN}))*")),
    ("person (title)", re.compile(
        r"\b(?:Encik|En\.|Puan|Pn\.|Cik|Tuan|Dato'?|Dato’|Datuk|Datin|Tan Sri|Puan Sri|Dr\.|Ir\.|Ts\.|Mr\.|Mrs\.|"
        rf"Ms\.|Prof\.)[ \t]+{_CAP}(?:[ \t]+(?:{_CAP}|bin|binti|bt\.?|a/l|a/p)){{0,6}}")),
    ("person (bin / binti)", re.compile(
        rf"\b{_CAP}(?:[ \t]+{_CAP}){{0,3}}[ \t]+(?:bin|binti|bt\.|a/l|a/p)[ \t]+{_CAP}(?:[ \t]+{_CAP}){{0,3}}")),
    ("address", re.compile(rf"\b\d{{5}},?[ \t]+(?:{_CAP}[ \t]+){{0,3}}(?:{STATES})\b")),
]
REF_RE = re.compile(r"(?i:\b(?:no\.?[ \t]*)?(?:rujukan|ruj\.?|ref(?:erence)?\.?|tender|sebut[ \t]*harga|quotation|"
                    r"rfq|rfp|fail|file)[ \t]*(?:no\.?|number|bil\.?)?[ \t]*[:.]?[ \t]*)"
                    r"([A-Z0-9][A-Z0-9/().:\-]{2,}[0-9][A-Z0-9/().:\-]*)")
# Street words mark a line as an address when it also has a digit ("No. 3, Jalan Duta").
STREET_RE = re.compile(r"(?i)\b(?:jalan|jln\.?|lorong|persiaran|lebuh|lebuhraya|taman|wisma|menara|kompleks|"
                       r"presint|peti surat|p\.?\s?o\.?\s?box)\b")
# Building words are also ordinary words in Malay specs ("Aras kebisingan" = noise level, "tingkat
# perlindungan" = protection level, "dalam bangunan" = indoor). They count only next to a street word,
# a postcode or a state (review finding 2).
LEVEL_RE = re.compile(r"(?i)\b(?:bangunan|aras|tingkat|blok)\b")
POSTCODE_STATE_RE = re.compile(rf"\b\d{{5}}\b|\b(?:{STATES})\b")


def is_address_line(line: str) -> bool:
    if STREET_RE.search(line):
        return bool(re.search(r"\d", line))
    return bool(LEVEL_RE.search(line) and POSTCODE_STATE_RE.search(line))
TRIM_RE = re.compile(r"^(?:&|and|dan|of|the|bagi)\s+|\s+(?:&|and|dan|of|the|bagi)$|[\s,;:]+$", re.I)


# Regulators and standards bodies that requirements name ("SIRIM / MCMC type approval") – never the client.
DEFAULT_KEEP = ["SIRIM", "SIRIM QAS International", "MCMC", "SKMM", "Malaysian Communications and Multimedia Commission (MCMC)",
                "Suruhanjaya Komunikasi dan Multimedia Malaysia (SKMM)", "Suruhanjaya Tenaga", "Energy Commission",
                "Federal Communications Commission (FCC)", "European Commission", "CyberSecurity Malaysia", "Standards Malaysia",
                "Microsoft", "Google", "Zoom", "Android Enterprise"]


def _short(text: str) -> bool:
    """A one-word finding of 4 characters or fewer ("KC", "KKM") – matched as a whole word only,
    so it isn't boxed inside other words."""
    return " " not in text.strip() and len(text.strip()) <= 4


@dataclass
class Finding:
    text: str
    kind: str
    source: str                       # pattern / names list / local AI
    pages: set = field(default_factory=set)
    boxes: int = 0                    # rectangles located on the pages


def _norm(s: str) -> str:
    return " ".join((s or "").split()).casefold()


def _clean(s: str) -> str:
    s = " ".join(s.split())
    prev = None
    while prev != s:
        prev, s = s, TRIM_RE.sub("", s).strip()
    return s


def pattern_findings(pages: list[str]) -> list[Finding]:
    out = []
    for i, text in enumerate(pages, 1):
        for kind, rx in PATTERNS:
            for m in rx.finditer(text):
                s = _clean(m.group(0))
                if kind == "phone / fax" and not 9 <= sum(c.isdigit() for c in s) <= 12:
                    continue
                if len(s) >= 3:
                    out.append(Finding(s, kind, "pattern", {i}))
        for m in REF_RE.finditer(text):
            out.append(Finding(_clean(m.group(1)), "reference number", "pattern", {i}))
        for line in text.splitlines():
            if is_address_line(line):
                out.append(Finding(_clean(line), "address", "pattern", {i}))
    return out


def name_findings(pages: list[str], names: list[str]) -> list[Finding]:
    out = []
    from validate import DocText
    for n in names:
        n = " ".join(str(n).split())
        if _short(n):
            hits = {i for i, t in enumerate(pages, 1) if DocText(t).find(n) == "exact"}
        else:
            hits = {i for i, t in enumerate(pages, 1) if _norm(n) in _norm(t)}
        if n and hits:
            out.append(Finding(n, "names list", "names list", hits))
    return out


LLM_TASK = (
    "Below is one page of a client's requirement document. The document will be shared outside the client, "
    "so everything that identifies the client or a person must be removed first.\n"
    "List every piece of text on this page that identifies them: names of organisations (companies, "
    "ministries, departments, agencies, schools, hospitals, councils), names of people, a job title next to a "
    "name, addresses, phone and fax numbers, email addresses, websites, tender / quotation / file reference "
    "numbers, and project or site names.\n"
    "Do NOT list product names, equipment brands, technical requirements, specification values, or generic "
    "words such as 'the client' or 'the department'.\n"
    "Copy each item exactly as it appears on the page, one item per entry. If there is nothing, return an "
    "empty list."
)
LLM_SCHEMA = {"type": "object", "properties": {"items": {"type": "array", "items": {
    "type": "object", "properties": {"text": {"type": "string"}, "kind": {"type": "string"}},
    "required": ["text", "kind"], "additionalProperties": False}}},
    "required": ["items"], "additionalProperties": False}


def llm_findings(cfg, profile: str, pcfg: dict, pdf: Path, pages: list[str], refresh: bool
                 ) -> tuple[list[Finding], list[str]]:
    """(findings, notes). One call per page. Suggestions not found verbatim on the page are dropped."""
    from validate import parse_ai_json
    caller = Caller(cfg, profile, pcfg, "redact", refresh=refresh)
    out, notes = [], []
    for i, text in enumerate(pages, 1):
        if not text.strip():
            continue
        try:
            rep, _, _ = caller.get(pdf, f"{LLM_TASK}\n\nPAGE {i}", LLM_SCHEMA,
                                   Doc(pdf=pdf, text=text, tag=f"redact_p{i}"), True, f"[{pdf.stem} p{i}]")
            items = parse_ai_json(rep.raw).get("items") or []
        except Exception as e:
            notes.append(f"page {i}: local model failed ({e}) – only patterns and the names list were used")
            continue
        for it in items:
            s = _clean(str((it or {}).get("text", "")))
            if len(s) < 3:
                continue
            if _norm(s) not in _norm(text):
                notes.append(f"page {i}: ignored a local-model suggestion that isn't in the page text: {s[:60]!r}")
                continue
            out.append(Finding(s, f"AI: {str(it.get('kind', '')).strip()[:30]}", "local AI", {i}))
    return out, notes


def merge(findings: list[Finding], keep: list[str]) -> tuple[list[Finding], list[Finding]]:
    """(to redact, kept). Same text (any case) = one finding. A finding made only of words from one
    keep term (Products models / brands, DEFAULT_KEEP, [redact] keep) is kept, so the Reference model
    and regulator names survive."""
    from validate import tokens
    keep_sets = [set(tokens(k)) for k in list(keep) + DEFAULT_KEEP if str(k).strip()]
    by = {}
    for f in findings:
        k = _norm(f.text)
        if k in by:
            by[k].pages |= f.pages
            if f.source not in by[k].source:
                by[k].source += f" + {f.source}"
        else:
            by[k] = Finding(f.text, f.kind, f.source, set(f.pages))
    red, kept = [], []
    for k, f in by.items():
        ft = set(tokens(f.text))
        (kept if ft and any(ft <= ks for ks in keep_sets) else red).append(f)
    # longest first, so a short finding inside a longer one doesn't split its box
    red.sort(key=lambda f: -len(f.text))
    return red, kept


# ---------------------------------------------------------------- PyMuPDF part
def _rects(page, text: str):
    if _short(text):  # whole words only: "KC" must not box the "kc" in "backcover"
        import pymupdf
        want = text.strip().casefold()
        return [pymupdf.Rect(w[:4]) for w in page.get_text("words")
                if want in [p.casefold() for p in re.split(r"[^\w]+", w[4]) if p]]
    rects = list(page.search_for(text))
    if not rects and "\n" not in text:
        # a finding that wraps onto the next line: search its two halves
        words = text.split()
        if len(words) >= 4:
            h = len(words) // 2
            rects = list(page.search_for(" ".join(words[:h]))) + list(page.search_for(" ".join(words[h:])))
    return rects


def locate(doc, findings: list[Finding]) -> dict[int, list]:
    """{page index: [rects]} – each finding is searched on every page (a name found by a pattern on
    page 1 is removed everywhere)."""
    boxes = {}
    for f in findings:
        for pno, page in enumerate(doc):
            rs = _rects(page, f.text)
            if rs:
                f.pages.add(pno + 1)
                f.boxes += len(rs)
                boxes.setdefault(pno, []).extend(rs)
    return boxes


def image_rects(page) -> list:
    out = []
    for img in page.get_images(full=True):
        try:
            out += list(page.get_image_rects(img[0]))
        except Exception:
            pass
    return out


def write_preview(pymupdf, src: Path, boxes: dict, drop_images: bool, out: Path):
    """The ORIGINAL with every box outlined – red = text to remove, blue = image to remove."""
    with pymupdf.open(str(src)) as doc:
        for pno, page in enumerate(doc):
            for r in boxes.get(pno, []):
                page.draw_rect(r, color=(1, 0, 0), width=1.2)
            if drop_images:
                for r in image_rects(page):
                    page.draw_rect(r, color=(0, 0, 1), width=1.2)
        doc.save(str(out))


def redact_pdf(pymupdf, src: Path, findings: list[Finding], drop_images: bool, out: Path):
    with pymupdf.open(str(src)) as doc:
        boxes = locate(doc, [Finding(f.text, f.kind, f.source) for f in findings])
        for pno, page in enumerate(doc):
            for r in boxes.get(pno, []):
                page.add_redact_annot(r, fill=(0, 0, 0))
            if drop_images:
                for r in image_rects(page):
                    page.add_redact_annot(r, fill=(1, 1, 1))
            page.apply_redactions(images=pymupdf.PDF_REDACT_IMAGE_REMOVE if drop_images
                                  else pymupdf.PDF_REDACT_IMAGE_PIXELS)
            for link in list(page.get_links()):
                page.delete_link(link)
            for annot in list(page.annots() or []):
                page.delete_annot(annot)
            for w in list(page.widgets() or []):
                try:
                    page.delete_widget(w)
                except Exception:
                    pass
        doc.set_toc([])
        for name in list(doc.embfile_names()):
            doc.embfile_del(name)
        doc.del_xml_metadata()
        doc.set_metadata({"author": "", "title": "", "subject": "", "creator": "", "producer": "compliance-filler",
                          "keywords": f"{MARK} {dt.date.today().isoformat()}", "creationDate": "", "modDate": ""})
        doc.save(str(out), garbage=4, deflate=True, clean=True)


def check_output(pymupdf, out: Path, findings: list[Finding], drop_images: bool) -> list[str]:
    """Problems with the redacted file – any one of them means it is not used."""
    from extract import NoTextLayer, pdf_texts, pdf_to_text
    from validate import DocText
    problems = []
    texts = pdf_texts(out)
    flat = [_norm(t) for t in texts]
    doc_t = DocText(texts)
    for f in findings:
        left = doc_t.find(f.text) == "exact" if _short(f.text) else \
            (any(_norm(f.text) in t for t in flat) or doc_t.find(f.text) == "exact")
        if left:
            problems.append(f"still in the text: {f.text!r} ({f.kind}) – redact it by hand")
    with pymupdf.open(str(out)) as doc:
        meta = {k: v for k, v in (doc.metadata or {}).items()
                if v and k not in ("producer", "keywords", "format", "encryption")}
        if meta:
            problems.append(f"metadata not empty: {meta}")
        if drop_images and any(page.get_images() for page in doc):
            problems.append("images are still in the file")
    try:
        pdf_to_text(out)
    except NoTextLayer:
        problems.append("the output has no text layer left – too much was removed")
    return problems


# ---------------------------------------------------------------- command
def _keep_list(cfg, cat, extra: list[str] | None = None) -> list[str]:
    keep = list(cfg.get("redact", {}).get("keep", [])) + list(extra or [])
    if extra is not None and not Path(cat["workbook"]).exists():  # new-category: no workbook yet
        return keep
    try:
        import openpyxl
        from workbook import Table
        wb = openpyxl.load_workbook(cat["workbook"])
        t = Table(wb, "tblProducts")
        keep += [str(v) for v in t.values("Model") if v] + [str(v) for v in t.values("Brand") if v]
        wb.close()
    except Exception as e:
        say(f"NOTE: couldn't read Products from {cat['workbook'].name} ({e}) – product names aren't protected.")
    return keep


def cmd_redact(args, cfg):
    try:
        import pymupdf
    except ImportError:
        raise UserError("`run.py redact` needs PyMuPDF:  pip install pymupdf")
    rcfg = cfg.get("redact", {})
    cat = resolve_category(cfg, args.category)
    incoming = Path(args.input) if args.input else cat["client_docs"] / rcfg.get("incoming", "incoming")
    out_dir = cat["client_docs"]
    review = incoming / "review"
    if not incoming.exists():
        incoming.mkdir(parents=True, exist_ok=True)
        raise UserError(f"Created {incoming} – put the client's original PDFs there and run again.")
    pdfs = sorted(p for p in incoming.glob("*.pdf") if p.is_file())
    if not pdfs:
        raise UserError(f"No PDFs found in {incoming}")
    wanted = {n.casefold().removesuffix(".pdf") for n in (args.names or [])}
    if wanted:  # 19 Nov: the window redacts the one PDF a new project was started with
        missing = wanted - {p.stem.casefold() for p in pdfs}
        if missing:
            raise UserError(f"Not found in {incoming}: {', '.join(sorted(missing))}")
        pdfs = [p for p in pdfs if p.stem.casefold() in wanted]
    drop_images = bool(rcfg.get("drop_images", True))
    names = list(rcfg.get("names", []))
    keep = _keep_list(cfg, cat)

    llm = local_llm(cfg, args.llm, args.profile, args.model)

    say(f"Category: {cat['name']}   names list: {len(names)}   kept product names: {len(keep)}   "
          f"images: {'removed' if drop_images else 'kept'}   local AI: {llm[0] + ' (' + str(llm[1].get('model')) + ')' if llm else 'off (--llm)'}")
    say(f"{len(pdfs)} PDF(s) in {incoming}\n")
    return {"redacted": redact_pdfs(cfg, pymupdf, pdfs, out_dir, review, keep, llm, args.refresh)}


def local_llm(cfg, use: bool, profile: str | None, model: str | None = None):
    """(profile, settings) of the LOCAL model for --llm, or None. Refuses a cloud profile (any provider that
    isn't local – also one added later). model: another installed local model (--model, 6b)."""
    if not use:
        return None
    lprof, lcfg = resolve_profile(cfg, profile or cfg.get("redact", {}).get("llm_profile", "local"), model)
    if lcfg.get("provider") in CLOUD_PROVIDERS or lcfg.get("provider") not in ("ollama", "mock"):
        raise UserError(f"Profile {lprof!r} is a cloud profile. The unredacted document must never go to the cloud – "
                 "use a local profile for --llm.")
    return lprof, lcfg


def redact_pdfs(cfg, pymupdf, pdfs: list[Path], out_dir: Path, review: Path, keep: list[str], llm, refresh: bool
                ) -> list[Path]:
    """Find → preview → ask y/N → redact → re-check, for each PDF. Returns the redacted copies written.
    Used by `redact` and by `new-category` (the client spec is redacted before the Library draft)."""
    rcfg = cfg.get("redact", {})
    drop_images = bool(rcfg.get("drop_images", True))
    names = list(rcfg.get("names", []))
    review.mkdir(parents=True, exist_ok=True)
    written = []

    for n_done, pdf in enumerate(pdfs):
        if cancelled():
            say(f"STOPPED by the user – {len(pdfs) - n_done} PDF(s) not redacted, from {pdf.stem}.\n")
            break
        progress(n_done, len(pdfs), pdf.stem)
        tag = f"[{pdf.stem}]"
        with pymupdf.open(str(pdf)) as doc:
            pages = [page.get_text("text") for page in doc]
            n_images = sum(len(page.get_images()) for page in doc)
            meta = {k: v for k, v in (doc.metadata or {}).items() if v and k not in ("format", "encryption")}
        found = pattern_findings(pages) + name_findings(pages, names)
        notes = []
        if llm:
            lf, notes = llm_findings(cfg, llm[0], llm[1], pdf, pages, refresh)
            found += lf
        red, kept = merge(found, keep)
        with pymupdf.open(str(pdf)) as doc:
            boxes = locate(doc, red)

        stamp = dt.datetime.now().strftime("%Y%m%d-%H%M%S")
        report = review / f"{pdf.stem}_{stamp}_findings.csv"
        with open(report, "w", newline="", encoding="utf-8-sig") as f:
            w = csv.writer(f)
            w.writerow(["Action", "Kind", "Text", "Found by", "Pages", "Boxes"])
            for x in red:
                w.writerow(["REMOVE" if x.boxes else "NOT LOCATED – redact by hand", x.kind, x.text, x.source,
                            ",".join(map(str, sorted(x.pages))), x.boxes])
            for x in kept:
                w.writerow(["kept (product name)", x.kind, x.text, x.source, ",".join(map(str, sorted(x.pages))), 0])
        preview = review / f"{pdf.stem}_{stamp}_PREVIEW.pdf"
        write_preview(pymupdf, pdf, boxes, drop_images, preview)
        output_file("preview", preview)

        say(f"{tag} {len(red)} item(s) to remove, {sum(not x.boxes for x in red)} not located, "
              f"{len(kept)} kept as product names, {n_images if drop_images else 0} image(s) to remove"
              f"{', metadata: ' + ', '.join(meta) if meta else ''}")
        for x in red:
            say(f"    {'REMOVE' if x.boxes else 'NOT LOCATED'}  {x.kind:22} {x.text[:70]}")
        for n in notes:
            say("    note:", n)
        say(f"    findings: {report}\n    preview:  {preview}  (the original with boxes – keep it on this laptop)")

        hits = [x.text for x in red if _norm(x.text) and _norm(x.text) in _norm(pdf.stem.replace("_", " "))]
        if hits:
            say(f"    WARNING: the file name contains {', '.join(repr(h) for h in hits)}. The AI never sees the "
                  "file name, but the client copy and its log are named after it – consider renaming the PDF.")
        # Always ask: the preview is the only check that nothing the requirements need was removed (D19).
        if not confirm(f"{tag} Open the preview. Is everything that identifies the client boxed, and nothing "
                       f"the requirements need? Write the redacted copy? [y/N]"):  # no answer = No
            say(f"{tag} skipped – add missed names to [redact] names in config.toml, or `keep` for "
                  "wrongly boxed words, then run again.\n")
            continue

        out = out_dir / pdf.name
        tmp = out_dir / f"{pdf.stem}.redacting.tmp"
        redact_pdf(pymupdf, pdf, red, drop_images, tmp)
        problems = check_output(pymupdf, tmp, red, drop_images)
        if problems:
            failed = review / f"{pdf.stem}_{stamp}_FAILED.pdf"
            os.replace(tmp, failed)
            say(f"{tag} NOT written to {out_dir}:")
            for p in problems:
                say("    -", p)
            say(f"    (the attempt is in {failed} – it is NOT safe to send)\n")
            continue
        replaced = out.exists()
        os.replace(tmp, out)
        written.append(output_file("redacted", out))
        say(f"{tag} redacted copy {'replaced' if replaced else 'written'}: {out}\n"
              f"    Check it once in a PDF viewer (try selecting text under a box), then run `run.py client`.\n")
    return written
