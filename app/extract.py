"""PDF → text, with page markers so the model can cite page numbers in Source.

Uses PyMuPDF (best layout for datasheet tables). Falls back to pypdf if PyMuPDF isn't installed.
"""
from pathlib import Path

try:
    import pymupdf  # pip install pymupdf
except ImportError:  # pragma: no cover
    pymupdf = None

MIN_CHARS_PER_PAGE = 40  # below this on average the PDF is probably scanned / image-only


class NoTextLayer(Exception):
    pass


def _pages(path: Path) -> list[str]:
    if pymupdf is not None:
        with pymupdf.open(path) as doc:
            return [page.get_text("text", sort=True).strip() for page in doc]
    try:
        from pypdf import PdfReader
    except ImportError:
        raise ImportError("Install PyMuPDF:  pip install pymupdf")
    return [(p.extract_text() or "").strip() for p in PdfReader(path).pages]


def pdf_to_text(path: Path) -> str:
    pages = _pages(path)
    n, total = len(pages), sum(len(t) for t in pages)
    if n == 0 or total / n < MIN_CHARS_PER_PAGE:
        raise NoTextLayer(
            f"{path.name}: almost no text could be extracted ({total} characters over {n} page(s)). "
            "It is probably a scanned or image-only PDF. Export it again from the original document "
            "so the text stays selectable."
        )
    return "\n\n".join(f"--- Page {i} ---\n{t}" for i, t in enumerate(pages, start=1))


def blank_pages(path: Path) -> list[int]:
    """Pages (1-based) with almost no text – probably scanned. pdf_to_text() only rejects a PDF when the
    AVERAGE is too low, so a few scanned annex pages inside a text PDF pass silently (review finding 8)."""
    return [i for i, t in enumerate(_pages(path), start=1) if len(t) < MIN_CHARS_PER_PAGE]


def pdf_texts(path: Path) -> list[str]:
    """Every text extraction available, for the quote check only (not sent to the model).

    Extractors put two-column layouts and wrapped table cells in different orders, so a real quote
    can be split up in one extraction and intact in another. The quote check accepts a quote found
    in any of them: PyMuPDF sorted, PyMuPDF in file order, and pypdf. An invented quote isn't in
    any of them, so this doesn't let made-up values through.
    """
    texts = []
    if pymupdf is not None:
        for sort in (True, False):
            try:
                with pymupdf.open(path) as doc:
                    texts.append("\n".join(page.get_text("text", sort=sort) for page in doc))
            except Exception:  # an extractor failing shouldn't stop the run
                pass
    try:
        from pypdf import PdfReader
        texts.append("\n".join((p.extract_text() or "") for p in PdfReader(path).pages))
    except Exception:
        pass
    out = []
    for t in texts:
        if t.strip() and t not in out:
            out.append(t)
    return out


def estimate_tokens(text: str) -> int:
    """Rough estimate (about 4 characters per token for English)."""
    return len(text) // 4
