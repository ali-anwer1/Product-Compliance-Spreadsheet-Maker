"""new-category and brand subfolders, with the mock provider, in a throw-away folder:

  new-category with no files → folders created, nothing else → files added → --dry-run writes nothing →
  real run: master from the template, IDs assigned by the script, Library checks flag the planted
  mistakes, config block + default_category, E1 = No → second run refused →
  specs reads brand subfolders → brand-folder offer: N leaves files, y moves them →
  compare finds a datasheet in a subfolder → same model name in two folders stops the run.

  python tests\\test_new_category.py
"""
import json
import shutil
import sys
import tempfile
import tomllib
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from helpers import TEMPLATE, Checks, make_pdf, run_cli, spec_reply  # noqa: E402

import openpyxl  # noqa: E402
from workbook import format_differences, load_workbook  # noqa: E402

CONFIG = f'''default_profile = "mock"
# default_category = "<name>"   # set once a category is added below

[template]
path = "masters/template/{TEMPLATE.name}"

# [categories.<name>] example block (commented)

[client]
cloud_ok = true
output_dir = "outputs/clients"

[folders]
inputs  = "inputs"
masters = "masters"
logs    = "outputs/logs"
cache   = "cache"

[profiles.mock]
provider = "mock"
dir      = "tests/mock"
pdf_mode = "text"
'''

SPEC = [["Technical specification", "Screen size: minimum 75 inch", "A2 Contrast ratio 3000:1", "Wi-Fi 6 or higher",
         "Operating system: Android 13 or later", "Anti-glare glass with 7H hardness required",
         "Speakers: at least 2 x 15 W"]]
SB75 = [["ALPHA SB75 interactive display", "Screen size: 75 inch", "Brightness: 400 cd/m2", "Weight: 45 kg",
         "Wi-Fi 6 (802.11ax)", "Bluetooth 5.2", "Speakers: 2 x 16 W", "Android 13", "Warranty: 3 years"]]
SB65 = [["ALPHA SB65", "Screen size: 65 inch", "Weight: 35 kg"]]
X75 = [["BETA X75 panel", "Screen size: 75 inch", "Brightness 350 nits", "Weight 48 kg", "Touch: 40 points",
        "Windows 11"]]
SB55 = [["ALPHA SB55 interactive display", "Screen size: 55 inch", "Weight: 25 kg"]]


def row(section, attr, unit, check, prio, kw, evidence, origin, mapping=""):
    return {"section": section, "attribute": attr, "unit": unit, "check": check, "priority": prio,
            "look_for": f"{attr} as stated.", "keywords": kw, "exclude": "", "mapping": mapping,
            "evidence": evidence, "evidence_from": origin}


LIBRARY_REPLY = {"notes": "", "rows": [
    row("Display", "Screen size", "inch", "MIN", "Important", "screen; size; inch*", "Screen size: minimum 75 inch", "client"),
    row("Physical", "Weight", "kg", "MIN", "Optional", "weight", "Weight: 45 kg", "datasheet"),            # wrong direction
    row("Connectivity", "Wi-Fi version", "", "MIN", "Important", "wi fi; wifi", "Wi-Fi 6 or higher", "client",
        mapping="Wi-Fi 6=6; Wi-Fi 6E=6.5"),                                                                # no unit
    row("Display", "Brightness", "cd/m2", "MAX", "Important", "brightness; nits", "Brightness: 400 cd/m2", "datasheet"),  # wrong direction
    row("Connectivity", "Bluetooth version", "version", "MIN", "Optional", "bluetooth", "Bluetooth 5.2", "datasheet"),   # ranked, no mapping
    row("Touch", "Touch points", "count", "MIN", "Important", "touch", "Touch points: 50", "datasheet"),  # invented evidence
    row("Platform", "Operating system", "version", "CONTAINS", "Important", "android; windows",
        "Operating system: Android 13 or later", "client"),                                               # unit on CONTAINS
    row("C Audio", "Speaker output", "W", "MIN", "Optional", "audio", "Speakers: at least 2 x 15 W", "client"),  # kw miss own evidence
    row("Warranty", "Warranty", "years", "MIN", "Mandatory", "warranty; year*", "", "typical"),           # Mandatory → Important
    row("Display", "Contrast ratio", "ratio", "MIN", "Important", "contrast ratio; contrast; ×", "3000:1", "client"),  # value-only evidence (table)
]}
EXPECTED_IDS = {"Screen size": "SB-A01", "Brightness": "SB-A02", "Weight": "SB-B01", "Wi-Fi version": "SB-C01",
                "Bluetooth version": "SB-C02", "Touch points": "SB-D01", "Operating system": "SB-E01",
                "Speaker output": "SB-F01", "Warranty": "SB-G01", "Contrast ratio": "SB-A03"}


def lib_rows(path: Path) -> dict:
    ws = openpyxl.load_workbook(path)["Library"]
    return {ws.cell(r, 3).value: {"id": ws.cell(r, 1).value, "section": ws.cell(r, 2).value,
                                  "check": ws.cell(r, 5).value, "prio": ws.cell(r, 6).value,
                                  "flags": ws.cell(r, 11).value or "", "evidence": ws.cell(r, 12).value or "",
                                  "keywords": ws.cell(r, 8).value or "", "unit": ws.cell(r, 4).value,
                                  "fix": ws.cell(r, 13).value or "", "apply": ws.cell(r, 14).value, "row": r}
            for r in range(4, 154) if ws.cell(r, 1).value}


def main() -> int:
    ok = Checks()
    with tempfile.TemporaryDirectory() as td:
        d = Path(td)
        (d / "masters" / "template").mkdir(parents=True)
        shutil.copy(TEMPLATE, d / "masters" / "template" / TEMPLATE.name)
        cfg = d / "config.toml"
        cfg.write_text(CONFIG, encoding="utf-8")
        before = cfg.read_bytes()

        # ---- no files yet: folders created, nothing else
        code, out = run_cli(cfg, "new-category", "smartboard", "--prefix", "SB")
        ok("no files: exits cleanly", code == 0, out[-500:])
        ok("no files: folders created", all((d / f).is_dir() for f in (
            "inputs/datasheets/smartboard", "inputs/client_docs/smartboard/incoming", "inputs/reference/smartboard")))
        ok("no files: says where to put them", "EMPTY" in out and "incoming" in out, out[-500:])
        ok("no files: config unchanged", cfg.read_bytes() == before)
        ok("no files: no workbook", not list(d.glob("*.xlsx")))

        # ---- files in place (brand folder + loose files; the spec already redacted)
        ds = d / "inputs" / "datasheets" / "smartboard"
        make_pdf(ds / "Alpha" / "ALPHA SB75.pdf", SB75)
        make_pdf(ds / "Alpha" / "ALPHA SB65.pdf", SB65)
        make_pdf(ds / "BETA X75.pdf", X75)
        make_pdf(ds / "ALPHA SB55.pdf", SB55)
        make_pdf(d / "inputs" / "client_docs" / "smartboard" / "Smartboard Spec.pdf", SPEC)
        mock = d / "tests" / "mock"
        mock.mkdir(parents=True)
        (mock / "smartboard.library.json").write_text(json.dumps(LIBRARY_REPLY), encoding="utf-8")

        code, out = run_cli(cfg, "new-category", "smartboard", "--prefix", "SB", "--dry-run")
        ok("dry run: exits cleanly", code == 0, out[-800:])
        ok("dry run: no workbook", not (d / "masters" / "Smartboard_Compliance_Master.xlsx").exists())
        ok("dry run: config unchanged", cfg.read_bytes() == before)
        ok("dry run: review report written", bool(list((d / "outputs" / "logs" / "new-category").rglob("*_library_review.csv"))))
        ok("dry run: one datasheet per brand (biggest Alpha, Beta)",
           "ALPHA SB75, BETA X75" in out and "SB65" not in out.split("Step 2")[1].split("\n")[0], out[-1200:])
        sent = (d / "outputs" / "logs" / "new-category" / "smartboard.txt").read_text(encoding="utf-8")
        ok("the model never sees the client file name", "Smartboard Spec" not in sent and "CLIENT SPECIFICATION 1" in sent)

        code, out = run_cli(cfg, "new-category", "smartboard", "--prefix", "SB")
        master = d / "masters" / "Smartboard_Compliance_Master.xlsx"
        ok("run: exits cleanly", code == 0, out[-1200:])
        ok("run: used the cached draft", "[from cache]" in out, out[-1200:])
        ok("run: master written", master.exists())
        if not master.exists():
            return ok.done()
        wb = openpyxl.load_workbook(master)
        ok("Library B1 = label", wb["Library"]["B1"].value == "Smartboard")
        ok("Library E1 stays No", wb["Library"]["E1"].value == "No")
        rows = lib_rows(master)
        ok("IDs assigned by the script, grouped by section", {k: v["id"] for k, v in rows.items()} == EXPECTED_IDS,
           {k: v["id"] for k, v in rows.items()})
        ok("section letter + name, model's letter stripped", rows["Speaker output"]["section"] == "F Audio",
           rows["Speaker output"]["section"])
        ok("flag: MIN weight", "lower-is-better" in rows["Weight"]["flags"], rows["Weight"]["flags"])
        ok("flag: MAX brightness", "higher-is-better" in rows["Brightness"]["flags"], rows["Brightness"]["flags"])
        ok("flag: numeric without unit", "without a unit" in rows["Wi-Fi version"]["flags"])
        ok("no ranked flag when a mapping is given", "no mapping" not in rows["Wi-Fi version"]["flags"])
        ok("flag: ranked without mapping", "no mapping" in rows["Bluetooth version"]["flags"])
        ok("flag: invented evidence", "not found in the documents" in rows["Touch points"]["flags"],
           rows["Touch points"]["flags"])
        ok("flag: unit on CONTAINS", "unit 'version'" in rows["Operating system"]["flags"])
        ok("flag: keywords miss own evidence", "own evidence" in rows["Speaker output"]["flags"])
        ok("Mandatory default → Important + flag", rows["Warranty"]["prio"] == "Important"
           and "Mandatory is set per client" in rows["Warranty"]["flags"])
        ok("clean row has no flag", rows["Screen size"]["flags"] == "", rows["Screen size"]["flags"])
        ok("evidence column filled", rows["Screen size"]["evidence"].startswith("client: Screen size"))
        ok("uncovered spec line reported", "Anti-glare glass" in out, out[-1500:])
        ok("value-only evidence: its table line counts as covered", "A2 Contrast ratio" not in out, out[-1500:])
        ok("value-only evidence: keywords checked against its table line", "own evidence" not in rows["Contrast ratio"]["flags"],
           rows["Contrast ratio"]["flags"])
        ok("suggested fix: too-short keyword removed", rows["Contrast ratio"]["fix"] == "Keywords → contrast ratio; contrast",
           rows["Contrast ratio"]["fix"])
        ok("suggested fix: direction flipped", rows["Weight"]["fix"] == "Check → MAX", rows["Weight"]["fix"])
        ok("suggested fix: unit removed from CONTAINS", rows["Operating system"]["fix"] == "Unit → (none)")
        ok("no suggested fix for a judgement call", rows["Touch points"]["fix"] == "", rows["Touch points"]["fix"])
        ok("master is in masters\\", master.parent.name == "masters")
        ok("format same as the template", format_differences(load_workbook(master), TEMPLATE) == [],
           format_differences(load_workbook(master), TEMPLATE))
        conf = tomllib.loads(cfg.read_text(encoding="utf-8"))
        ok("config: category block added", conf.get("categories", {}).get("smartboard", {}).get("workbook")
           == "masters/" + master.name, conf.get("categories"))
        ok("config: default_category set", conf.get("default_category") == "smartboard")
        ok("config: backup kept", any(p.read_bytes() == before for p in (d / "backups").rglob("config.toml")))

        code, out = run_cli(cfg, "new-category", "smartboard")
        ok("second run refused", code != 0 and "already set up" in out, out[-300:])

        # ---- run.py library: re-check, approve in bulk, apply
        lock = master.parent / ("~$" + master.name)
        lock.write_text("x")
        code, out = run_cli(cfg, "library")
        ok("library: refuses while the master is open", code != 0 and "open in Excel" in out, out[-300:])
        lock.unlink()
        code, out = run_cli(cfg, "library")
        hist = sorted((master.parent / "history").glob("*_before-library.xlsx"))
        ok("library: master updated, history copy kept", code == 0 and len(hist) == 1, out[-600:])
        ok("library: no copy in output", not list((d / "outputs").glob("*_library*.xlsx")))
        ok("library: a check changes no Library value", lib_rows(master)["Weight"]["check"] == "MIN")
        copies = [master]
        lib = lib_rows(master)
        ok("library: same suggestions as the draft", lib["Weight"]["fix"] == "Check → MAX", lib["Weight"]["fix"])
        code, out = run_cli(cfg, "library", "--apply")
        ok("library --apply with no Yes: nothing to apply", code != 0 and "nothing to apply" in out, out[-300:])
        wb = openpyxl.load_workbook(copies[0])
        ws = wb["Library"]
        ws.cell(lib["Weight"]["row"], 14).value = "Yes"
        ws.cell(lib["Contrast ratio"]["row"], 14).value = "Yes"
        ws.cell(lib["Screen size"]["row"], 13).value = "Keywords → screen size; panel size"   # hand-made fix
        ws.cell(lib["Screen size"]["row"], 14).value = "Yes"
        ws.cell(lib["Touch points"]["row"], 13).value = "Colour → red"                       # bad fix
        ws.cell(lib["Touch points"]["row"], 14).value = "Yes"
        ws.cell(lib["Bluetooth version"]["row"], 3).value = "Bluetooth version (edited by hand)"
        wb.save(copies[0])
        code, out = run_cli(cfg, "library")  # a check in between keeps the approvals (fix in M unchanged)
        ok("a check keeps approved rows (N = Yes) and their M", lib_rows(master)["Weight"]["apply"] == "Yes" and
           lib_rows(master)["Screen size"]["fix"] == "Keywords → screen size; panel size", lib_rows(master)["Screen size"])
        code, out = run_cli(cfg, "library", "--apply")
        ok("apply: master updated, history copy kept", code == 0 and
           len(list((master.parent / "history").glob("*_before-library-apply.xlsx"))) == 1, out[-800:])
        ok("apply: 3 applied, the bad one reported", "Applied 3 row(s)" in out and "NOT applied SB-D01" in out, out[-800:])
        lib = lib_rows(copies[-1])
        ok("apply: direction fixed and its flag gone", lib["Weight"]["check"] == "MAX" and "lower-is-better" not in lib["Weight"]["flags"])
        ok("apply: keyword removed", lib["Contrast ratio"]["keywords"] == "contrast ratio; contrast", lib["Contrast ratio"]["keywords"])
        ok("apply: hand-made fix applied", lib["Screen size"]["keywords"] == "screen size; panel size")
        ok("apply: Apply? cleared", lib["Weight"]["apply"] is None)
        ok("apply: other hand edits kept", "Bluetooth version (edited by hand)" in lib)
        ok("apply: evidence column kept", lib["Screen size"]["evidence"].startswith("client:"))
        ok("apply: E1 still No", openpyxl.load_workbook(copies[-1])["Library"]["E1"].value == "No")
        ok("apply: format same as the template", format_differences(load_workbook(copies[-1]), TEMPLATE) == [])

        # ---- --suggest-keywords (mock reply): only phrases found in a datasheet are kept
        (mock / "smartboard.keywords.json").write_text(json.dumps({"rows": [
            {"id": "SB-F01", "keywords": ["Speakers", "sound bar", "audio"], "note": ""},  # kept / invented / duplicate
            {"id": "SB-A03", "keywords": ["contrast"], "note": ""},                        # already a keyword
            {"id": "SB-XX9", "keywords": ["Weight"], "note": ""}]}), encoding="utf-8")       # unknown ID
        code, out = run_cli(cfg, "library", "--suggest-keywords")
        ok("suggest-keywords: runs", code == 0 and "Keyword suggestions:" in out, out[-800:])
        ok("suggest-keywords: 1 kept, 3 dropped", "1 phrase(s) kept, 3 dropped" in out, out[-500:])
        lib = lib_rows(master)
        ok("suggest-keywords: added to the Keywords fix", lib["Speaker output"]["fix"] == "Keywords → audio; Speakers",
           lib["Speaker output"]["fix"])
        ok("suggest-keywords: noted in K", "AI-suggested keywords, found in the datasheets: Speakers" in lib["Speaker output"]["flags"])
        ok("suggest-keywords: a row fixed by --apply gets no new fix", not lib["Contrast ratio"]["fix"], lib["Contrast ratio"]["fix"])
        sent = (d / "outputs" / "logs" / "library" / "smartboard.txt").read_text(encoding="utf-8")
        ok("suggest-keywords: no client evidence sent", "minimum 75 inch" not in sent and "Smartboard Spec" not in sent)

        # ---- E1 = Yes with flags left → warning
        wb = load_workbook(master)
        wb["Library"]["E1"] = "Yes"
        wb.save(master)
        code, out = run_cli(cfg, "library", "--workbook", str(master))
        ok("E1 = Yes with flagged rows → warning", "E1 is Yes (reviewed) but" in out, out[-500:])
        wb = load_workbook(master)
        wb["Library"]["E1"] = "No"   # (the checks below expect the not-reviewed notice)
        wb.save(master)

        # ---- Excel moves a cross-sheet conditional format into an x14 block; it must survive a copy
        import re as _re
        import zipfile as _zf
        x14 = d / "x14.xlsx"
        with _zf.ZipFile(master) as zin, _zf.ZipFile(x14, "w", _zf.ZIP_DEFLATED) as zout:
            for item in zin.infolist():
                data = zin.read(item.filename)
                if item.filename == "xl/worksheets/sheet2.xml":  # Summary
                    xml = data.decode("utf-8")
                    xml = _re.sub(r'<conditionalFormatting sqref="A2:P2">.*?</conditionalFormatting>', "", xml, flags=_re.S)
                    ext = ('<extLst><ext uri="{78C0D931-6437-407d-A8EE-F0AAD7539E65}" '
                           'xmlns:x14="http://schemas.microsoft.com/office/spreadsheetml/2009/9/main">'
                           '<x14:conditionalFormattings><x14:conditionalFormatting '
                           'xmlns:xm="http://schemas.microsoft.com/office/excel/2006/main">'
                           '<x14:cfRule type="expression" priority="1" stopIfTrue="1" id="{00000000-0000-0000-0000-000000000001}">'
                           '<xm:f>Library!$E$1&lt;&gt;"Yes"</xm:f><x14:dxf><font><b/><color rgb="FFFFFFFF"/></font>'
                           '<fill><patternFill><bgColor rgb="FFC00000"/></patternFill></fill></x14:dxf></x14:cfRule>'
                           '<xm:sqref>A2:P2</xm:sqref></x14:conditionalFormatting></x14:conditionalFormattings></ext></extLst>')
                    xml = xml.replace("</worksheet>", ext + "</worksheet>")
                    data = xml.encode("utf-8")
                zout.writestr(item, data)
        with _zf.ZipFile(x14) as z:
            sx = z.read("xl/worksheets/sheet2.xml").decode("utf-8")
        ok("x14 test file: banner only in the x14 block", '<conditionalFormatting sqref="A2:P2">' not in sx
           and "x14:conditionalFormatting" in sx)
        from workbook import save_copy
        saved = save_copy(load_workbook(x14), d / "x14_copy.xlsx")
        rules = [(str(rng.sqref), r) for rng in openpyxl.load_workbook(saved)["Summary"].conditional_formatting for r in rng.rules]
        hit = [r for sq, r in rules if sq == "A2:P2" and "Library!$E$1" in str(r.formula)]
        ok("x14 conditional format (Excel-saved banner) kept in the copy", bool(hit), rules)
        ok("x14 conditional format keeps its red fill", bool(hit) and hit[0].dxf.fill.bgColor.rgb == "FFC00000")

        # ---- specs: brand subfolders + the brand-folder offer
        for model, brand, rows_ in (("ALPHA SB75", "ALPHA", [("SB-A01", "75", "Screen size: 75 inch")]),
                                    ("ALPHA SB65", "ALPHA", [("SB-A01", "65", "Screen size: 65 inch")]),
                                    ("BETA X75", "Beta", [("SB-A01", "75", "Screen size: 75 inch")]),
                                    ("ALPHA SB55", "ALPHA", [("SB-A01", "55", "Screen size: 55 inch")])):
            (mock / f"{model}.json").write_text(spec_reply(model, brand, rows_), encoding="utf-8")
        code, out = run_cli(cfg, "specs", "--dry-run")
        ok("specs reads subfolders", code == 0 and "4 PDF(s)" in out and "FAILED" not in out, out[-1500:])
        ok("specs: Library not reviewed notice", "HAS NOT BEEN REVIEWED" in out)
        ok("offer: loose Beta file → new folder", "BETA X75.pdf" in out and "(new folder)" in out, out[-1000:])
        ok("offer: ALPHA → existing Alpha folder", "Alpha\\" in out.split("ALPHA SB55.pdf")[1].split("\n")[0], out[-1000:])
        ok("offer: no answer = left", "Left where they are" in out and (ds / "BETA X75.pdf").exists())

        code, out = run_cli(cfg, "specs", "--dry-run", answer="y\n")
        ok("offer: y moves files", code == 0 and (ds / "Beta" / "BETA X75.pdf").exists()
           and (ds / "Alpha" / "ALPHA SB55.pdf").exists() and not (ds / "BETA X75.pdf").exists(), out[-800:])
        ok("offer: nothing renamed", sorted(p.name for p in ds.rglob("*.pdf")) ==
           ["ALPHA SB55.pdf", "ALPHA SB65.pdf", "ALPHA SB75.pdf", "BETA X75.pdf"])
        code, out = run_cli(cfg, "specs", "--dry-run")
        ok("offer not shown once everything is in a brand folder", "Brand folders" not in out, out[-600:])

        code, out = run_cli(cfg, "compare", "ALPHA SB75")
        ok("compare finds a datasheet in a subfolder", code == 0 and "not found" not in out, out[-400:])

        shutil.copy(ds / "Alpha" / "ALPHA SB75.pdf", ds / "Beta" / "ALPHA SB75.pdf")
        code, out = run_cli(cfg, "specs", "--dry-run")
        ok("same model name in two folders stops the run", code != 0 and "more than one folder" in out, out[-400:])
    return ok.done()


if __name__ == "__main__":
    sys.exit(main())
