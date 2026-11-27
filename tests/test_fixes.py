"""Unit tests for the 9 Nov review fixes (REVIEW_2026-11-05.md) and the 10 Nov COVERS check / review-noise
fixes. Self-contained: no real category files.

  python tests\\test_fixes.py
"""
import json
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from helpers import (ALPHA_PDF, BETA_PDF, BETA_REPLY, ALPHA_REPLY, Checks, TEST_LIBRARY, make_category,  # noqa: E402
                     make_pdf)
from ui import UserError  # noqa: E402

from extract import blank_pages, pdf_texts  # noqa: E402
from prompts import Attribute  # noqa: E402
from validate import (DocText, match_product, number_in, parse_span, plain_number_text, span_text,  # noqa: E402
                      validate, validate_client)


def library():
    return [Attribute(*row[:7], keywords=row[7], exclude=row[8], mapping=row[9]) for row in TEST_LIBRARY]


def covers_and_noise(ok) -> None:
    """10 Nov: COVERS check type, numbers written as ratios / bounds, joined quotes, nits, the hint."""
    ok("5000:1 → 5000", plain_number_text("5,000:1") == "5000")
    ok("<0.5 → 0.5", plain_number_text("<0.5") == "0.5")
    ok("＞50,000 → 50000", plain_number_text("＞50,000") == "50000")
    ok("text left alone", plain_number_text("1.07B") == "1.07B")
    ok("span 100-240V", parse_span("100-240V") == (100, 240))
    ok("span 0℃～40℃", parse_span("0℃～40℃") == (0, 40))
    ok("span −20 to 60", parse_span("−20 to 60") == (-20, 60))
    ok("span 50/60 Hz", parse_span("50/60 Hz") == (50, 60))
    ok("span with 4 numbers refused", parse_span("100~240V 50/60Hz") is None)
    ok("span text", span_text(100, 240) == "100 to 240" and span_text(50, 50) == "50")
    ok("nine counts as 9", number_in(9, "Cast up to nine screens"))

    lib = [Attribute("TS-P01", "P Power", "Input voltage", "V", "COVERS", "Important", "Range.", "voltage; power supply"),
           Attribute("TS-P02", "P Power", "Contrast", "ratio", "MIN", "Important", "Ratio.", "contrast"),
           Attribute("TS-P03", "P Power", "Brightness", "cd/m²", "MIN", "Important", "Brightness.", "brightness"),
           Attribute("TS-P04", "P Power", "USB 3.0 ports", "count", "MIN", "Important", "Count.", "usb"),
           Attribute("TS-P05", "P Power", "Android CPU", "", "MANUAL", "Important", "CPU.", "cpu"),
           Attribute("TS-P06", "P Power", "Windows CPU", "", "MANUAL", "Important", "CPU.", "cpu; intel core"),
           Attribute("TS-P07", "P Power", "Touch life", "hours", "MIN", "Important", "Hours.", "touch life*")]
    text = ("Power supply AC 100-240V 50/60Hz. Contrast ratio 5,000:1 (typ.). Brightness 400 nits. "
            "USB-C 1 x USB 3.0 port and more text here. USB-A 3 x USB 3.0. CPU Quad Cortex-A55. "
            "Touch lifetime is long. Touch life 30000 hours")
    reply = {"rows": [
        {"id": "TS-P01", "value": "100-240", "source": "p1", "quote": "Power supply AC 100-240V"},
        {"id": "TS-P02", "value": "5000:1", "source": "p1", "quote": "Contrast ratio 5,000:1 (typ.)"},
        {"id": "TS-P03", "value": "400", "source": "p1; nits converted 1:1 to cd/m²", "quote": "Brightness 400 nits"},
        {"id": "TS-P04", "value": "4", "source": "p1", "quote": "USB-C 1 x USB 3.0; USB-A 3 x USB 3.0"},
        {"id": "TS-P05", "value": "Quad Cortex-A55", "source": "p1", "quote": "CPU Quad Cortex-A55"},
        {"id": "TS-P06", "value": "Not stated", "source": "", "quote": ""},
        {"id": "TS-P07", "value": "Not stated", "source": "", "quote": ""}]}
    res = validate("TEST Gamma", reply, lib, doc=DocText(text))
    by = {r.id: r for r in res.rows}
    ok("COVERS stored as '100 to 240', Auto", by["TS-P01"].value == "100 to 240" and by["TS-P01"].review == "Auto",
       (by["TS-P01"].value, by["TS-P01"].reasons))
    ok("ratio stored as 5000, Auto", by["TS-P02"].value == 5000 and by["TS-P02"].review == "Auto", by["TS-P02"].reasons)
    ok("nits → cd/m² is not a conversion", by["TS-P03"].review == "Auto", by["TS-P03"].reasons)
    ok("quote joined with ';' is found part by part", "quote not found in the PDF text" not in by["TS-P04"].reasons,
       by["TS-P04"].reasons)
    ok("hint dropped when its word is in another stated row's quote", by["TS-P06"].review == "Auto", by["TS-P06"].reasons)
    ok("hint kept when its word isn't accounted for", any(x.startswith("Not stated, but") for x in by["TS-P07"].reasons),
       by["TS-P07"].reasons)
    bad = validate("TEST Gamma", {"rows": [{"id": "TS-P01", "value": "90-264", "source": "p1",
                                            "quote": "Power supply AC 100-240V"}]}, lib[:1], doc=DocText(text))
    ok("COVERS limits not in the quote → Pending", bad.rows[0].review == "Pending" and
       "number not in the quote" in bad.rows[0].reasons, bad.rows[0].reasons)
    two = validate("TEST Gamma", {"rows": [{"id": "TS-P01", "value": "100-240V 50/60Hz", "source": "p1",
                                            "quote": "Power supply AC 100-240V 50/60Hz"}]}, lib[:1], doc=DocText(text))
    ok("COVERS with 4 numbers → Pending", any("expected a range" in x for x in two.rows[0].reasons), two.rows[0].reasons)

    # 11 Nov: formatting a range, "interpreted", "typ." and "N/A" → 0 are not review reasons when the
    # numbers are in the quote; a quote without words ("20W x 2") isn't keyword-checked
    lib2 = lib + [Attribute("TS-P08", "P Power", "Speaker count", "count", "MIN", "Important", "Count.", "speaker*"),
                  Attribute("TS-P09", "P Power", "Mic count", "count", "MIN", "Important", "Count.", "microphone*"),
                  Attribute("TS-P10", "P Power", "Touch accuracy", "mm", "MAX", "Important", "Accuracy.", "accuracy")]
    text2 = text + " SPEAKERS 20W x 2. Microphone N/A. Touch Accuracy 90%(±1mm)."
    r2 = validate("TEST Gamma", {"rows": [
        {"id": "TS-P01", "value": "100 to 240", "source": "p1; converted from the stated range", "quote": "Power supply AC 100-240V"},
        {"id": "TS-P03", "value": "400", "source": "p1; typical brightness", "quote": "Brightness 400 nits"},
        {"id": "TS-P10", "value": "1", "source": "p1; interpreted from ±1mm", "quote": "Touch Accuracy 90%(±1mm)"},
        {"id": "TS-P08", "value": "2", "source": "p1", "quote": "20W x 2"},
        {"id": "TS-P09", "value": "0", "source": "p1", "quote": "Microphone N/A"},
        {"id": "TS-P02", "value": "5000", "source": "p1; estimated", "quote": "Contrast ratio 5,000:1 (typ.)"}]},
        lib2, doc=DocText(text2))
    b2 = {r.id: r for r in r2.rows}
    ok("COVERS 'converted' (formatting only) → Auto", b2["TS-P01"].review == "Auto", b2["TS-P01"].reasons)
    ok("'typical' with the number in the quote → Auto", b2["TS-P03"].review == "Auto", b2["TS-P03"].reasons)
    ok("'interpreted' with the number in the quote → Auto", b2["TS-P10"].review == "Auto", b2["TS-P10"].reasons)
    ok("quote without words isn't keyword-checked", b2["TS-P08"].review == "Auto", b2["TS-P08"].reasons)
    ok("0 supported by 'N/A'", b2["TS-P09"].review == "Auto", b2["TS-P09"].reasons)
    ok("'estimated' still Pending", b2["TS-P02"].review == "Pending", b2["TS-P02"].reasons)

    from common import run_folder
    d = run_folder({"_dir": "/x", "folders": {"logs": "logs"}}, "specs", "20261111-092419_specs_openai_dry")
    ok("run folder logs/specs/2026-11/<run>", d.parts[-4:] == ("logs", "specs", "2026-11", "20261111-092419_specs_openai_dry"), d)

    spec = "The display shall support an input voltage of 100 to 240 VAC."
    def client(v, v2):
        return validate_client({"rows": [{"id": "TS-P01", "value": v, "value2": v2, "priority": "Mandatory",
                                          "client_wording": "input voltage of 100 to 240 VAC", "confidence": "High",
                                          "note": ""}]}, lib, DocText(spec), []).rows[0]
    c = client("100", "240")
    ok("client COVERS: two limits, no flag", c.value == 100 and c.value2 == 240 and not c.flags, c.flags)
    ok("client COVERS: Value 2 below value flagged", any("below" in f for f in client("240", "100").flags))
    ok("client COVERS: one value is fine", not client("100", "").flags, client("100", "").flags)


def main() -> int:
    ok = Checks()
    lib = library()

    # ---- finding 14: minus sign
    ok("-20 needs the minus sign", not number_in(-20, "Operating temperature 20 °C to 60 °C"))
    ok("-20 found with '-'", number_in(-20, "Operating: -20 °C to 60 °C"))
    ok("-20 found with U+2212", number_in(-20, "−20 °C"))
    ok("-10 found with 'minus'", number_in(-10, "minus 10 degrees"))
    ok("positive value in a hyphen range still found", number_in(60, "-20 to 60"))
    ok("hyphen range is not a negative number", not number_in(-20, "10-20 kg"))

    with tempfile.TemporaryDirectory() as td:
        td = Path(td)
        alpha = make_pdf(td / "TEST Alpha 100.pdf", ALPHA_PDF)
        beta = make_pdf(td / "TEST Beta 200.pdf", BETA_PDF)
        ra = validate("TEST Alpha 100", json.loads(ALPHA_REPLY), lib, doc=DocText(pdf_texts(alpha)))
        rb = validate("TEST Beta 200", json.loads(BETA_REPLY), lib, doc=DocText(pdf_texts(beta)))
        a = {r.id: r for r in ra.rows}
        b = {r.id: r for r in rb.rows}

        # ---- finding 10: thousands separator
        ok("10,000 stored as the number 10000", a["TS-E01"].value == 10000, a["TS-E01"].value)
        ok("10,000 row is Auto", a["TS-E01"].review == "Auto", (a["TS-E01"].review, a["TS-E01"].reasons))
        ok("negative quote with sign → -20 Auto", a["TS-C01"].review == "Auto", a["TS-C01"].reasons)
        ok("every Alpha row Auto", all(r.review == "Auto" for r in ra.rows), [(r.id, r.reasons) for r in ra.rows if r.review != "Auto"])

        # ---- finding 9: duplicate IDs reported
        ok("duplicate ID → Pending", b["TS-A02"].review == "Pending")
        ok("duplicate ID reason lists the other value", any("1.1" in x for x in b["TS-A02"].reasons), b["TS-A02"].reasons)
        ok("duplicate ID in dropped", any("TS-A02" in d for d in rb.dropped), rb.dropped)

        # ---- finding 11: Not stated but the datasheet mentions it
        ok("Not stated + keyword in PDF → Pending", b["TS-E01"].review == "Pending", b["TS-E01"].reasons)
        ok("Not stated + keyword absent → Auto", b["TS-B01"].review == "Auto", b["TS-B01"].reasons)

        # ---- finding 14 again, through validate: invented quote / wrong sign → Pending
        ok("'20' with invented quote → Pending", b["TS-C01"].review == "Pending")

        # ---- finding 8: blank pages
        scan = make_pdf(td / "scan.pdf", [["Page one has text on it, enough to pass the average test",
                                           "and a second line with more words in it to be sure"], [], []])
        ok("blank pages listed", blank_pages(scan) == [2, 3], blank_pages(scan))
        ok("text-only PDF has no blank pages", blank_pages(alpha) == [], blank_pages(alpha))

    # ---- finding 3: close match is not written to B7
    prods = ["TEST Alpha 100", "Zebra ET65"]
    ok("ET60 is only a close match to ET65", match_product("Zebra ET60", prods)[1] == "close")
    res = validate_client({"reference_model": "TEST Alpha 10", "rows": [
        {"id": "TS-A01", "value": "10", "value2": "", "priority": "Mandatory",
         "client_wording": "Screen size: minimum 10 inch", "confidence": "High", "note": ""}]},
        lib, DocText("Screen size: minimum 10 inch. Replaces our existing TEST Alpha 10"), prods)
    ok("close match → B7 empty", res.reference_model == "", res.reference_model)
    ok("close match → 'did you mean'", any("did you mean" in f for f in res.reference_flags), res.reference_flags)
    res = validate_client({"reference_model": "TEST Alpha 100", "rows": []}, lib,
                          DocText("our existing TEST Alpha 100"), prods)
    ok("exact match → B7 set", res.reference_model == "TEST Alpha 100", res.reference_model)

    # ---- finding 2: redaction no longer removes Malay requirement lines
    from redact import is_address_line, pattern_findings
    for line in ["Aras kebisingan tidak melebihi 50 dB", "Tingkat perlindungan sekurang-kurangnya IP67",
                 "Boleh digunakan di dalam bangunan dan luar bangunan, suhu 0-45°C", "Bateri 10000 mAh"]:
        ok(f"requirement kept: {line[:30]}…", not is_address_line(line))
    for line in ["Aras 5, Blok C, 50480 Kuala Lumpur", "No. 3, Jalan Duta", "Wisma Putra, Presint 2"]:
        ok(f"address found: {line}", is_address_line(line))
    ok("no address finding on a requirement page",
       not [f for f in pattern_findings(["Aras kebisingan tidak melebihi 50 dB"]) if f.kind == "address"])

    # ---- finding 1: the real file name never reaches the provider
    from providers import SENT_NAME, Doc, _user_text
    t = _user_text("PROMPT", Doc(pdf=Path("JKR Sebut Harga 12-2026.pdf"), text="body"))
    ok("text mode: file name not in the prompt", "JKR" not in t and "Sebut" not in t, t[:80])
    ok("file mode sends a neutral name", SENT_NAME == "document.pdf")
    src = (Path(__file__).resolve().parent.parent / "app" / "providers.py").read_text(encoding="utf-8")
    ok("providers.py never sends doc.pdf.name", "doc.pdf.name" not in src)

    # ---- findings 6 / 18: cache
    from common import Caller, cache_load, cache_save
    from providers import Reply
    with tempfile.TemporaryDirectory() as td:
        td = Path(td)
        f = td / "x.json"
        cache_save(f, Reply(raw="{}", warnings=["response status was incomplete"]), {})
        ok("cached warning comes back", any("incomplete" in w for w in cache_load(f).warnings))
        f.write_text('{"raw": "half', encoding="utf-8")
        ok("corrupt cache file → None", cache_load(f) is None)
        ok("corrupt cache file quarantined", (td / "x.bad.json").exists() and not f.exists())

        class Cut:  # provider whose reply is cut off
            def call(self, *a, **k):
                return Reply(raw='{"rows": []}', incomplete=True, warnings=["cut off"])
        cfg = {"_dir": str(td), "folders": {"cache": "cache", "logs": "logs"}}
        pdf = make_pdf(td / "d.pdf", [["some text in a pdf file for the cache test"]])
        c = Caller(cfg, "p", {"model": "m"}, "specs", refresh=False)
        c.provider = Cut()
        from providers import Doc as D
        rep, from_cache, cf = c.get(pdf, "prompt", {}, D(pdf=pdf, text="t"), True, "[t]")
        ok("incomplete reply not cached", not cf.exists())
        ok("incomplete reply says so", any("NOT cached" in w for w in rep.warnings), rep.warnings)
        c2 = Caller(cfg, "p", {"model": "m"}, "specs", refresh=False, cache_only=True)
        try:
            c2.get(pdf, "prompt", {}, D(pdf=pdf, text="t"), True, "[t]")
            ok("cache-only raises when not cached", False)
        except Exception as e:
            ok("cache-only raises when not cached", "cache-only" in str(e), str(e))

    # ---- categories: clear errors instead of silent fallbacks
    from common import resolve_category
    for cfg, name, expect in [({}, None, "No device category"), ({}, "tablet", "isn't set up"),
                              ({"categories": {"a": {}}}, None, "Choose a category"),
                              ({"categories": {"a": {}}}, "b", "is not in config.toml")]:
        try:
            resolve_category(cfg, name)
            ok(f"resolve_category({name!r}) stops", False)
        except UserError as e:
            ok(f"resolve_category({name!r}) stops: {expect}", expect in str(e), str(e))

    # ---- finding 4: which client PDFs a run picks
    from client_cmd import _pick

    class A:
        names, all, dry_run = [], False, False
    with tempfile.TemporaryDirectory() as td:
        td = Path(td)
        pdfs = [make_pdf(td / f"{n}.pdf", [["x"]]) for n in ("Spec One", "Spec Two")]
        out = td / "out"
        out.mkdir()
        (out / "Spec One").mkdir()
        (out / "Spec One" / "Spec One_20261109-100000.xlsx").write_bytes(b"")
        ok("skips PDFs that have a client copy", [p.stem for p in _pick(pdfs, A(), out, td)] == ["Spec Two"])
        (td / "Spec Two_20261109-100000.xlsx").write_bytes(b"")   # 10 Nov flat layout (out_dir's parent)
        try:
            _pick(pdfs, A(), out, td)
            flat = False
        except UserError as e:
            flat = "Nothing new" in str(e)
        ok("finds a client copy in the old flat layout too", flat)
        a = A(); a.names = ["spec one"]
        ok("a named PDF is picked again", [p.stem for p in _pick(pdfs, a, out, td)] == ["Spec One"])
        a = A(); a.all = True
        ok("--all picks every PDF", len(_pick(pdfs, a, out, td)) == 2)
        a = A(); a.names = ["Nope"]
        try:
            _pick(pdfs, a, out, td)
            ok("unknown name stops", False)
        except UserError as e:
            ok("unknown name stops", "Not found" in str(e))

    covers_and_noise(ok)
    # ---- rank order (12 Nov, option A): fewest Mandatory FAILS, then score, then fewest NOT STATED
    from rank_cmd import ClientCopy
    cc = ClientCopy.__new__(ClientCopy)
    cc.models, cc.reviewed, cc.order = ["P1", "P2", "P3", "P4"], True, "Mandatory first"
    stub = {"P1": (4, 0.64, 30), "P2": (1, 0.63, 39), "P3": (1, 0.62, 40), "P4": (0, 0.40, 50)}
    cc.requirement_rows = lambda: []
    cc.score = lambda m, reqs: {"model": m, "mand_fails": stub[m][0], "score": stub[m][1], "not_stated": stub[m][2],
                                "unreviewed": 0, "review": 0, "mand_ns": 0}
    ranked = cc.rank()
    order = [d["model"] for d in ranked]
    ok("rank: fewest Mandatory FAILS first, then score", order == ["P4", "P2", "P3", "P1"], order)
    cc.order = "Score first"  # 17 Nov: Settings B33
    order = [d["model"] for d in cc.rank()]
    ok("rank, Score first: score, then fewest Mandatory FAILS", order == ["P1", "P2", "P3", "P4"], order)
    stub["P3"] = (0, 0.63, 45)
    order = [d["model"] for d in cc.rank()]
    ok("rank, Score first: equal score → fewer Mandatory FAILS first", order == ["P1", "P3", "P2", "P4"], order)
    stub["P3"] = (1, 0.62, 40)
    cc.order = "Mandatory first"
    from rank_cmd import read_order
    import openpyxl as _ox
    _wb = _ox.Workbook(); _wb.active.title = "Settings"
    ok("read_order: empty / old copy = Mandatory first", read_order(_wb) == "Mandatory first")
    _wb["Settings"]["B33"] = " score FIRST "
    ok("read_order: Score first (any case)", read_order(_wb) == "Score first")
    st = {d["model"]: d["status"] for d in ranked}
    ok("status: P4 fully compliant, others partial", st["P4"] == "FULLY COMPLIANT"
       and st["P2"] == "PARTIAL – MISSES 1 MANDATORY", st)
    stub["P4"] = (1, 0.40, 50)
    st = {d["model"]: d["status"] for d in cc.rank()}
    ok("status: fewest misses = BEST AVAILABLE", st["P2"] == st["P4"] == "BEST AVAILABLE – MISSES 1 MANDATORY"
       and st["P1"] == "PARTIAL – MISSES 4 MANDATORY", st)
    from rank_cmd import status
    base = {"unreviewed": 0, "mand_fails": 0, "review": 0, "mand_ns": 0}
    ok("status wording", [status(dict(base, **k), True, f) for k, f in
                          [({}, None), ({"mand_ns": 3}, None), ({"review": 2}, None), ({"mand_fails": 2}, None),
                           ({"unreviewed": 5}, None)]] ==
       ["FULLY COMPLIANT", "COMPLIANT – 3 TO CONFIRM", "REVIEW 2 ROWS", "PARTIAL – MISSES 2 MANDATORY",
        "UNREVIEWED SPECS (5)"])
    # ---- 13 Nov: numbers written the way documents write them
    from validate import normalise_number, lowest_listed_option, value_supported
    cases = [("3840 × 2160", "pixels", "Display resolution", 2160), ("3840x2160", "", "", 2160),
             ("4K UHD", "pixels", "Display resolution", 2160), ("3000:1", "ratio", "", 3000),
             ("≤ 9.5 ms", "ms", "", 9.5), ("≥ 50,000 hours", "hours", "", 50000), ("450 cd/m²", "nits", "", 450),
             ("1920 × 1080", "MP", "Camera resolution", 2.1), ("16.7 billion", "", "", None), ("75 inches", "cm", "", None),
             ("2 × 20 W", "W", "", None), ("Android 13", "", "", None)]
    got = [(t, normalise_number(t, u, n)[0]) for t, u, n, _ in cases]
    ok("normalise_number", got == [(t, e) for t, _, _, e in cases], got)
    ok("lowest listed option", [lowest_listed_option(w) for w in
                                ["RAM: 8 GB / 16 GB", "Touch Points: 20 / 40 touch points",
                                 "Net / Gross Weight: 73 kg + 5 kg / 91 kg + 5 kg", "Panel Size: 75 inches"]]
       == [8, 20, None, None])
    ok("2 × 20 W supports 40", value_supported(40, "Built-in Speaker: 2 × 20 W"))
    from validate import uncovered_lines
    ok("table headings are not requirements", uncovered_lines(
        "No Specification Category Minimum Technical Requirement\nG. CONTENT / MEDIA SUPPORT\nB9 Driver Free driver", [])
       == [(1, "B9 Driver Free driver")])
    return ok.done()


if __name__ == "__main__":
    sys.exit(main())
