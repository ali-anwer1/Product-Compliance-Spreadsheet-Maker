"""Redaction on a real (generated) PDF. Needs PyMuPDF, so it only runs in the Windows venv:

  python tests\\test_redact_pdf.py

Checks: client names / address / phone / e-mail are removed; Malay requirement lines that use
'aras', 'tingkat', 'bangunan' are kept (review finding 2); metadata is removed; the output carries
the redaction marker; the re-check finds nothing left. Then `new-category` with only the original
in incoming\\: N at the preview stops before any model call; y writes the redacted copy and drafts.
"""
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import json  # noqa: E402
import shutil  # noqa: E402
from helpers import TEMPLATE, Checks, make_pdf, run_cli  # noqa: E402

PAGE = [
    "Jabatan Contoh Negeri",
    "Aras 5, Blok C, Wisma Contoh, 50480 Kuala Lumpur",
    "Tel: 03-2691 1234   E-mel: pegawai@contoh.gov.my",
    "Spesifikasi papan pintar",
    "Saiz skrin sekurang-kurangnya 65 inci",
    "Aras kebisingan tidak melebihi 50 dB",
    "Tingkat perlindungan sekurang-kurangnya IP54",
    "Boleh digunakan di dalam bangunan, suhu 0-40 C",
]


def main() -> int:
    ok = Checks()
    try:
        import pymupdf
    except ImportError:
        print("skipped – PyMuPDF is not installed here (run this in the Windows venv)")
        return 0
    from redact import check_output, locate, merge, name_findings, pattern_findings, redact_pdf, redaction_mark

    with tempfile.TemporaryDirectory() as td:
        td = Path(td)
        src = make_pdf(td / "spec_01.pdf", [PAGE], title="Jabatan Contoh tender")
        with pymupdf.open(str(src)) as doc:
            pages = [p.get_text("text") for p in doc]
        found = pattern_findings(pages) + name_findings(pages, ["Jabatan Contoh"])
        red, kept = merge(found, [])
        texts = " | ".join(x.text for x in red)
        ok("organisation found", "Jabatan Contoh" in texts, texts)
        ok("address found", any("50480" in x.text for x in red), texts)
        ok("phone found", any("2691" in x.text for x in red), texts)
        ok("e-mail found", any("@" in x.text for x in red), texts)
        for line in PAGE[5:]:
            ok(f"requirement not marked: {line[:28]}…", not any(x.text == line for x in red))
        with pymupdf.open(str(src)) as doc:
            locate(doc, red)
        out = td / "out.pdf"
        redact_pdf(pymupdf, src, red, True, out)
        problems = check_output(pymupdf, out, red, True)
        ok("re-check finds nothing left", problems == [], problems)
        with pymupdf.open(str(out)) as doc:
            text = "\n".join(p.get_text("text") for p in doc)
            meta = doc.metadata or {}
        ok("client name gone from the text", "Contoh" not in text, text[:200])
        ok("e-mail gone", "@" not in text)
        for line in PAGE[4:]:
            ok(f"requirement still there: {line[:28]}…", " ".join(line.split()) in " ".join(text.split()))
        ok("title metadata removed", not meta.get("title"), meta)
        ok("redaction marker present", redaction_mark(out))

        # ---- new-category redacts the spec first (refactored redact_pdfs)
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        from test_new_category import CONFIG, LIBRARY_REPLY, SB75
        proj = td / "proj"
        (proj / "masters" / "template").mkdir(parents=True)
        shutil.copy(TEMPLATE, proj / "masters" / "template" / TEMPLATE.name)
        cfg = proj / "config.toml"
        cfg.write_text(CONFIG.replace("[client]", '[redact]\nnames = ["Jabatan Contoh"]\n\n[client]'),
                       encoding="utf-8")
        make_pdf(proj / "inputs" / "datasheets" / "smartboard" / "Alpha" / "ALPHA SB75.pdf", SB75)
        make_pdf(proj / "inputs" / "client_docs" / "smartboard" / "incoming" / "Spec.pdf", [PAGE])
        (proj / "tests" / "mock").mkdir(parents=True)
        (proj / "tests" / "mock" / "smartboard.library.json").write_text(json.dumps(LIBRARY_REPLY), encoding="utf-8")
        code, outp = run_cli(cfg, "new-category", "smartboard")
        ok("new-category: N at the preview stops", code != 0 and "No redacted client spec" in outp
           and not (proj / "outputs" / "logs" / "new-category").exists(), outp[-600:])
        code, outp = run_cli(cfg, "new-category", "smartboard", answer="y\n")
        red_copy = proj / "inputs" / "client_docs" / "smartboard" / "Spec.pdf"
        ok("new-category: y writes the redacted copy", red_copy.exists() and redaction_mark(red_copy), outp[-600:])
        sent = (proj / "outputs" / "logs" / "new-category" / "smartboard.txt").read_text(encoding="utf-8") \
            if (proj / "outputs" / "logs" / "new-category" / "smartboard.txt").exists() else ""
        ok("new-category: the model got the redacted text", "Saiz skrin" in sent and "Contoh" not in sent, sent[:300])
        ok("new-category: workbook written", code == 0 and (proj / "masters" / "Smartboard_Compliance_Master.xlsx").exists(),
           outp[-600:])

        # 19 Nov: redact one named PDF (the window's New project) – the other PDF in incoming\ is left alone
        inc = proj / "inputs" / "client_docs" / "smartboard" / "incoming"
        make_pdf(inc / "Other.pdf", [PAGE])
        code, outp = run_cli(cfg, "redact", "Other", answer="y\n")
        ok("redact <name>: only that PDF", code == 0 and "1 PDF(s)" in outp and "[Spec]" not in outp
           and redaction_mark(proj / "inputs" / "client_docs" / "smartboard" / "Other.pdf"), outp[-600:])
        code, outp = run_cli(cfg, "redact", "Missing")
        ok("redact <name>: an unknown name stops", code != 0 and "Not found" in outp, outp[-300:])
    return ok.done()


if __name__ == "__main__":
    sys.exit(main())
