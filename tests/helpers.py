"""Test helpers: everything a test needs is generated here – no real category, datasheet or client file.

make_pdf()       writes a small text PDF (Helvetica, WinAnsi) that pypdf and PyMuPDF can read.
make_category()  builds a throw-away project folder: config.toml, a master copied from the template
                 with a 6-attribute TEST Library, datasheet / client folders and a mock/ folder.
"""
import json
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent  # the project folder
sys.path.insert(0, str(HERE / "app"))       # the modules live in app\

TEMPLATE = HERE / "masters" / "template" / "Compliance_Master_Template.xlsx"


class Checks:
    """Tiny assertion collector so each test file prints ok / FAIL lines and a failure count."""

    def __init__(self):
        self.failures = 0

    def __call__(self, name: str, cond: bool, got=None):
        if cond:
            print(f"ok   {name}")
        else:
            self.failures += 1
            print(f"FAIL {name}" + (f": got {got!r}" if got is not None else ""))

    def done(self) -> int:
        print(f"\n{self.failures} failure(s)")
        return 1 if self.failures else 0


def _esc(s: str) -> bytes:
    b = s.encode("cp1252", errors="replace")
    return b.replace(b"\\", b"\\\\").replace(b"(", b"\\(").replace(b")", b"\\)")


def make_pdf(path: Path, pages: list[list[str]], title: str = "") -> Path:
    """pages = list of pages, each a list of text lines. An empty page list item = a blank page."""
    objs = []  # index 0 → object 1

    def add(body: bytes) -> int:
        objs.append(body)
        return len(objs)

    font = add(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>")
    pages_id = len(objs) + 1 + 2 * len(pages)  # placeholder id, fixed below
    kids = []
    for lines in pages:
        stream = b"BT /F1 11 Tf 14 TL 50 790 Td " + b" ".join(b"(" + _esc(l) + b") Tj T*" for l in lines) + b" ET"
        content = add(b"<< /Length %d >>\nstream\n" % len(stream) + stream + b"\nendstream")
        kids.append(add(b"<< /Type /Page /Parent PAGES 0 R /MediaBox [0 0 595 842] "
                        b"/Resources << /Font << /F1 %d 0 R >> >> /Contents %d 0 R >>" % (font, content)))
    pages_id = add(b"<< /Type /Pages /Kids [" + b" ".join(b"%d 0 R" % k for k in kids) +
                   b"] /Count %d >>" % len(kids))
    objs = [o.replace(b"PAGES", str(pages_id).encode()) for o in objs]
    info = add(b"<< /Title (" + _esc(title) + b") >>") if title else None
    catalog = add(b"<< /Type /Catalog /Pages %d 0 R >>" % pages_id)

    out = bytearray(b"%PDF-1.4\n")
    offsets = []
    for i, body in enumerate(objs, start=1):
        offsets.append(len(out))
        out += b"%d 0 obj\n" % i + body + b"\nendobj\n"
    xref = len(out)
    out += b"xref\n0 %d\n0000000000 65535 f \n" % (len(objs) + 1)
    out += b"".join(b"%010d 00000 n \n" % o for o in offsets)
    out += b"trailer\n<< /Size %d /Root %d 0 R" % (len(objs) + 1, catalog)
    if info:
        out += b" /Info %d 0 R" % info
    out += b" >>\nstartxref\n%d\n%%%%EOF\n" % xref
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(bytes(out))
    return path


# A small Library: one attribute per check type the tests need.
TEST_LIBRARY = [
    # ID, Section, Attribute, Unit, Check, Priority, What to look for, Keywords, Exclude, Mapping
    ("TS-A01", "A Display", "Screen size", "inch", "MIN", "Important", "Diagonal in inches.", "screen; display", "", ""),
    ("TS-A02", "A Display", "Weight", "kg", "MAX", "Important", "Device weight without accessories.", "weight; weighs", "box; package*", ""),
    ("TS-B01", "B Connectivity", "Wi-Fi", "", "YESNO", "Important", "Built-in Wi-Fi.", "wi fi; wifi; wlan", "", ""),
    ("TS-C01", "C Rugged", "Operating temperature (lowest)", "°C", "MAX", "Optional", "Lowest operating temperature.", "operating temp*", "storage", ""),
    ("TS-D01", "D Platform", "Operating system", "", "CONTAINS", "Important", "e.g. Android, Windows.", "android; windows; os", "", ""),
    ("TS-E01", "E Power", "Battery capacity", "mAh", "MIN", "Optional", "Battery in mAh.", "battery", "", ""),
]

ALPHA_PDF = [["TEST Alpha 100 datasheet", "Display: 10.1 inch touch screen", "Weight: 1.2 kg",
              "Wi-Fi 6 (802.11ax)", "Operating temperature: -20 °C to 60 °C", "Android 14",
              "Battery: 10,000 mAh"]]
BETA_PDF = [["TEST Beta 200 datasheet", "Display: 8 inch", "Weight: 0.9 kg", "Android 13",
             "Long-life battery for a full shift"]]
CLIENT_PDF = [["Requirement specification (TEST)",
               "Screen size: minimum 10 inch",
               "Weight: maximum 1.5 kg",
               "Wi-Fi is required",
               "Operating temperature: -10 °C or lower",
               "Operating system: Android",
               "Aras kebisingan tidak melebihi 50 dB",
               "Replaces our existing TEST Alpha 10"]]


def spec_reply(model, brand, rows, configuration=""):
    return json.dumps({"model": model, "brand": brand, "configuration": configuration,
                       "rows": [{"id": i, "value": v, "source": "p.1", "quote": q, "options": ""} for i, v, q in rows]})


ALPHA_REPLY = spec_reply("TEST Alpha 100", "TEST", [
    ("TS-A01", "10.1", "Display: 10.1 inch"),
    ("TS-A02", "1.2", "Weight: 1.2 kg"),
    ("TS-B01", "Yes", "Wi-Fi 6 (802.11ax)"),
    ("TS-C01", "-20", "Operating temperature: -20 °C to 60 °C"),
    ("TS-D01", "Android 14", "Android 14"),
    ("TS-E01", "10,000", "Battery: 10,000 mAh"),       # thousands separator (finding 10)
])
BETA_REPLY = spec_reply("TEST Beta 200", "TEST", [
    ("TS-A01", "8", "Display: 8 inch"),
    ("TS-A02", "0.9", "Weight: 0.9 kg"),
    ("TS-A02", "1.1", "Weight: 0.9 kg"),                # duplicate ID (finding 9)
    ("TS-B01", "Not stated", ""),
    ("TS-C01", "20", "Operating temperature 20 °C"),    # invented quote, wrong sign
    ("TS-D01", "Android 13", "Android 13"),
    ("TS-E01", "Not stated", ""),                       # datasheet mentions battery (finding 11)
])
CLIENT_REPLY = json.dumps({"reference_model": "TEST Alpha 10", "no_requirements": False, "rows": [
    {"id": "TS-A01", "value": "10", "value2": "", "priority": "Mandatory", "client_wording": "Screen size: minimum 10 inch",
     "confidence": "High", "note": ""},
    {"id": "TS-A02", "value": "1.5", "value2": "", "priority": "Mandatory", "client_wording": "Weight: maximum 1.5 kg",
     "confidence": "High", "note": ""},
    {"id": "TS-B01", "value": "Yes", "value2": "", "priority": "Mandatory", "client_wording": "Wi-Fi is required",
     "confidence": "High", "note": ""},
    {"id": "TS-C01", "value": "-10", "value2": "", "priority": "Important",
     "client_wording": "Operating temperature: -10 °C or lower", "confidence": "High", "note": ""},
    {"id": "TS-D01", "value": "Android", "value2": "", "priority": "Important",
     "client_wording": "Operating system: Android", "confidence": "High", "note": ""},
]})


def make_category(tmp: Path, reviewed: bool = True) -> dict:
    """A complete throw-away project in tmp. Returns paths."""
    from workbook import load_workbook
    master = tmp / "TEST_Compliance_Master.xlsx"
    shutil.copy(TEMPLATE, master)
    wb = load_workbook(master)
    lib = wb["Library"]
    lib["B1"] = "TEST category"
    lib["E1"] = "Yes" if reviewed else "No"
    for r, row in enumerate(TEST_LIBRARY, start=4):
        for c, v in enumerate(row, start=1):
            lib.cell(r, c).value = v
    wb.save(master)

    (tmp / "masters" / "template").mkdir(parents=True, exist_ok=True)
    shutil.copy(TEMPLATE, tmp / "masters" / "template" / TEMPLATE.name)
    ds, cd, mock = tmp / "inputs" / "datasheets" / "test", tmp / "inputs" / "client_docs" / "test", tmp / "tests" / "mock"
    for d in (ds, cd, mock):
        d.mkdir(parents=True, exist_ok=True)
    make_pdf(ds / "TEST Alpha 100.pdf", ALPHA_PDF)
    make_pdf(ds / "TEST Beta 200.pdf", BETA_PDF)
    make_pdf(cd / "TEST Client Spec.pdf", CLIENT_PDF)
    (mock / "TEST Alpha 100.json").write_text(ALPHA_REPLY, encoding="utf-8")
    (mock / "TEST Beta 200.json").write_text(BETA_REPLY, encoding="utf-8")
    (mock / "TEST Client Spec.json").write_text(CLIENT_REPLY, encoding="utf-8")
    cfg = tmp / "config.toml"
    cfg.write_text(f'''default_profile = "mock"
default_category = "test"
[template]
path = "masters/template/{TEMPLATE.name}"
[categories.test]
workbook = "{master.name}"
datasheets = "inputs/datasheets/test"
client_docs = "inputs/client_docs/test"
[client]
cloud_ok = true
output_dir = "outputs/clients"
[folders]
inputs = "inputs"
masters = "masters"
logs = "outputs/logs"
cache = "cache"
[profiles.mock]
provider = "mock"
dir = "tests/mock"
pdf_mode = "text"
''', encoding="utf-8")
    return {"dir": tmp, "config": cfg, "master": master, "datasheets": ds, "client_docs": cd, "mock": mock}


def run_cli(cfg: Path, *args: str, answer: str | None = None) -> tuple[int, str]:
    """Runs run.py in a subprocess. Input is closed (every y/N prompt reads as No) unless answer is
    given, e.g. answer="y\n". Returns (exit code, combined output)."""
    import subprocess
    io = {"stdin": subprocess.DEVNULL} if answer is None else {"input": answer}
    p = subprocess.run([sys.executable, "-B", str(HERE / "run.py"), "--config", str(cfg), *args],
                       capture_output=True, text=True, encoding="utf-8", errors="replace", **io)
    return p.returncode, p.stdout + p.stderr


def recalc(xlsx: Path) -> Path | None:
    """LibreOffice recalculation (cloud workspace only). Returns the recalculated copy, or None."""
    import subprocess
    soffice = shutil.which("soffice") or shutil.which("libreoffice")
    if not soffice:
        return None
    out = xlsx.parent / "recalc"
    out.mkdir(exist_ok=True)
    subprocess.run([soffice, "--headless", "--calc", "--convert-to", "xlsx", "--outdir", str(out), str(xlsx)],
                   capture_output=True, timeout=180)
    f = out / xlsx.name
    return f if f.exists() else None
