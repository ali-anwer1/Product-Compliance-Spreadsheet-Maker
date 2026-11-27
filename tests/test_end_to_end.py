"""End to end with the mock provider, in a throw-away folder built from the master template:

  specs (2 datasheets, written into the master + a history copy) → client blocked while Library E1 = No →
  client → rank → checks on the saved workbooks → (if LibreOffice is installed) recalculation: no formula
  errors, Status / pending counts / banner behave as designed, rank's scores = the sheet's.

  python tests\\test_end_to_end.py
"""
import shutil
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from helpers import TEMPLATE, Checks, make_category, recalc, run_cli  # noqa: E402

import openpyxl  # noqa: E402
from workbook import format_differences, load_workbook, x14_dropdowns  # noqa: E402


def dv_count(path: Path) -> dict:
    wb = openpyxl.load_workbook(path)
    return {ws.title: len(ws.data_validations.dataValidation) for ws in wb}


def main() -> int:
    ok = Checks()
    ok("template exists", TEMPLATE.exists(), str(TEMPLATE))
    t = openpyxl.load_workbook(TEMPLATE)
    ok("template Library is empty", not any(t["Library"].cell(r, 1).value for r in range(4, 154)))
    ok("template Library E1 = No", t["Library"]["E1"].value == "No")
    ok("template has no products", not any(c.value for c in t["Products"]["A"][3:]))
    tmpl_dv = dv_count(TEMPLATE)

    with tempfile.TemporaryDirectory() as td:
        p = make_category(Path(td), reviewed=False)
        cfg = p["config"]

        # ---- specs
        code, out = run_cli(cfg, "specs")
        ok("specs runs with an unreviewed Library", code == 0, out[-600:])
        ok("specs shows the not-reviewed notice", "HAS NOT BEEN REVIEWED" in out)
        ok("specs: no format warning on a template copy", "format differs" not in out, out[:800])
        ok("specs wrote no copy to output", not list((p["dir"] / "outputs").glob("*.xlsx")))
        hist = sorted((p["master"].parent / "history").glob("*_before-specs.xlsx"))
        ok("specs kept a history copy of the master", len(hist) == 1, hist)
        spec_copy = p["master"]
        wb = openpyxl.load_workbook(spec_copy)
        rows = [(wb["Product Specs"].cell(r, 1).value, wb["Product Specs"].cell(r, 2).value, wb["Product Specs"].cell(r, 5).value)
                for r in range(4, 4 + 12)]
        ok("12 spec rows written", sum(1 for r in rows if r[0]) == 12, rows)
        ps = wb["Product Specs"]
        whys = [(ps.cell(r, 5).value, ps.cell(r, 8).value) for r in range(4, 16) if ps.cell(r, 1).value]
        ok("Why column: the reason on every Pending row, nothing on the others", ps["H3"].value == "Why it needs checking"
           and all(bool(w) == (rv == "Pending") for rv, w in whys) and any(rv == "Pending" for rv, _ in whys), whys)
        conf = {wb["Products"].cell(r, 1).value: wb["Products"].cell(r, 3).value for r in (4, 5)}
        ok("Products has both models", set(conf) == {"TEST Alpha 100", "TEST Beta 200"}, conf)
        ok("dropdowns kept after specs", dv_count(spec_copy) == tmpl_dv, (dv_count(spec_copy), tmpl_dv))
        ok("format unchanged after specs", format_differences(load_workbook(spec_copy), TEMPLATE) == [],
           format_differences(load_workbook(spec_copy), TEMPLATE))

        # ---- client is blocked while E1 = No
        code, out = run_cli(cfg, "client")
        ok("client refuses an unreviewed Library", code != 0 and "HAS NOT BEEN REVIEWED" in out, out[-400:])

        m = load_workbook(p["master"])
        m["Library"]["E1"] = "Yes"
        m["Client Input"]["B3"] = "OLD PROJECT"            # left over from an earlier client (finding 12)
        m["Compliance"]["J3"] = "TEST Beta 200"
        m["Compliance"]["L15"] = "MEETS"
        m.save(p["master"])

        code, out = run_cli(cfg, "client")
        ok("client runs once reviewed", code == 0, out[-800:])
        ok("client warns about the leftover override", "override" in out, out[-800:])
        review = "".join(f.read_text(encoding="utf-8-sig") for f in (p["dir"] / "outputs" / "logs" / "client").rglob("*client*_review.csv"))
        ok("client lists the unmapped Malay requirement for review", "Aras kebisingan" in review, review[-600:])
        ok("client: close reference match not written", "B7 left empty" in out, out[-800:])
        clients = sorted((p["dir"] / "outputs" / "clients").rglob("*.xlsx"))
        ok("one client copy", len(clients) == 1, clients)
        ok("client copy in clients\\<category>\\<PDF name>\\", bool(clients) and clients[0].parent.parent.name == "test",
           clients)
        code, out2 = run_cli(cfg, "client")
        ok("second run skips the PDF that has a copy", code != 0 and "Nothing new to map" in out2, out2[-300:])
        if not clients:
            return ok.done()
        c = openpyxl.load_workbook(clients[0])
        ci = c["Client Input"]
        ok("Client Input rows written", [ci.cell(r, 1).value for r in range(9, 14)] ==
           ["TS-A01", "TS-A02", "TS-B01", "TS-C01", "TS-D01"])
        ok("B3 cleared", ci["B3"].value is None, ci["B3"].value)
        ok("B7 empty (close match only)", ci["B7"].value is None, ci["B7"].value)
        ok("D7 has the CHECK note", str(ci["D7"].value or "").startswith("CHECK:"), ci["D7"].value)
        ok("product pickers cleared", all(c["Compliance"][f"{v}3"].value is None for v in ("J", "M", "AH", "AQ")))
        ok("override cleared", c["Compliance"]["L15"].value is None)
        ok("dropdowns kept after client", dv_count(clients[0]) == tmpl_dv, (dv_count(clients[0]), tmpl_dv))

        # ---- rank
        code, out = run_cli(cfg, "rank", "--top", "1")
        ok("rank --top 1 refused (2–10)", code != 0 and "between 2 and 10" in out, out[-300:])
        code, out = run_cli(cfg, "rank", "--top", "2")
        ok("rank runs", code == 0, out[-800:])
        rk = openpyxl.load_workbook(clients[0])
        ok("rank put both products in row 3", {rk["Compliance"]["J3"].value, rk["Compliance"]["M3"].value} ==
           {"TEST Alpha 100", "TEST Beta 200"}, (rk["Compliance"]["J3"].value, rk["Compliance"]["M3"].value))
        ok("rank: Alpha first (meets mandatory, all reviewed)", rk["Compliance"]["J3"].value == "TEST Alpha 100")
        ok("Ranking sheet filled", rk["Ranking"]["B5"].value == "TEST Alpha 100" and rk["Ranking"]["B6"].value,
           (rk["Ranking"]["B5"].value, rk["Ranking"]["B6"].value))
        ok("rank wrote its CSV", bool(list((p["dir"] / "outputs" / "logs" / "rank").rglob("*_ranking.csv"))))
        beta_row = 5 if rk["Ranking"]["B5"].value == "TEST Beta 200" else 6
        ok("Ranking: Mandatory failed items column", rk["Ranking"]["G4"].value == "Mandatory failed items"
           and (rk["Ranking"][f"F{beta_row}"].value == 0 or rk["Ranking"][f"G{beta_row}"].value),
           (rk["Ranking"][f"F{beta_row}"].value, rk["Ranking"][f"G{beta_row}"].value))
        ok("Ranking A3 names the full-list CSV", "_ranking.csv" in (rk["Ranking"]["A3"].value or ""))
        ok("template: Review dropdown has no Auto", any(dv.formula1 == '"Pending,OK"' for dv in
           openpyxl.load_workbook(TEMPLATE)["Product Specs"].data_validations.dataValidation))
        ok("template: Prompt 1 defaults to Important", any("use Important" in str(c.value) for row in
           openpyxl.load_workbook(TEMPLATE)["Prompts"].iter_rows() for c in row))
        # only the top N on the Ranking sheet: three products ranked, top 2 written
        from rank_cmd import ClientCopy
        cc = ClientCopy(clients[0])
        fake = [dict(d, rank=i) for i, d in enumerate(cc.rank() + [dict(cc.rank()[0], model="TEST Gamma")], 1)]
        cc.write(fake, 2, "x_ranking.csv")
        ok("Ranking sheet lists only the top N", cc.wb["Ranking"]["B6"].value and not cc.wb["Ranking"]["B7"].value,
           [cc.wb["Ranking"][f"B{r}"].value for r in (5, 6, 7)])
        ok("dropdowns kept after rank", dv_count(clients[0]) == tmpl_dv, (dv_count(clients[0]), tmpl_dv))
        # ---- client report (13 Nov): values only, three sheets, next to the copy, not taken for a client copy
        reports = sorted(clients[0].parent.glob("*_report_*.xlsx"))
        ok("rank wrote the client report", len(reports) == 1 and "Client report" in out, (reports, out[-300:]))
        if reports:
            rep = openpyxl.load_workbook(reports[0])
            ok("report: only Summary, Compliance, How it was evaluated",
               rep.sheetnames == ["Summary", "Compliance", "How it was evaluated"], rep.sheetnames)
            ok("report: no formulas", not any(isinstance(x.value, str) and x.value.startswith("=")
                                              for ws in rep for row in ws.iter_rows() for x in row))
            txt = " ".join(str(x.value) for ws in rep for row in ws.iter_rows() for x in row if x.value is not None)
            ok("report: both products, statuses, rules", "TEST Alpha 100" in txt and "TEST Beta 200" in txt
               and "FULLY COMPLIANT" in txt and "weight" in txt, txt[:300])
            ok("report: no Library keywords or sources", "Review" not in rep.sheetnames and "options:" not in txt)
        from client_cmd import client_copies
        ok("a report is not taken for a client copy", all("_report_" not in x.name for x in
                                                           client_copies(clients[0].parent.parent, clients[0].parent.name)))
        code, out = run_cli(cfg, "report")
        ok("run.py report writes a new one", code == 0 and len(list(clients[0].parent.glob("*_report_*.xlsx"))) >= 1,
           out[-300:])
        r0 = recalc(clients[0])
        if r0 is not None:
            from rank_cmd import ClientCopy
            mine = {d["model"]: d for d in ClientCopy(clients[0]).rank()}
            xv = openpyxl.load_workbook(r0, data_only=True)["Compliance"]
            for col in ("J", "M"):
                d = mine[xv[f"{col}3"].value]
                x = {k: xv[f"{col}{r}"].value for k, r in (("score", 5), ("mand_fails", 6), ("mand_ns", 7),
                                                           ("fails", 8), ("not_stated", 9), ("review", 10), ("status", 12))}
                same = all((abs((x[k] or 0) - (d[k] or 0)) < 1e-9) if k == "score" else x[k] == d[k] for k in x)
                ok(f"rank's numbers = the sheet's ({d['model']})", same, (x, {k: d[k] for k in x}))

        # ---- recalculation scenarios (LibreOffice)
        w = load_workbook(clients[0])
        w["Compliance"]["J3"] = "TEST Alpha 100"
        w["Compliance"]["M3"] = "TEST Beta 200"
        scen = p["dir"] / "scenario.xlsx"
        w.save(scen)
        r1 = recalc(scen)
        if r1 is None:
            print("note LibreOffice not installed – recalculation checks skipped (run them in the cloud workspace)")
            return ok.done()
        v = openpyxl.load_workbook(r1, data_only=True)
        errs = [(ws.title, x.coordinate, x.value) for ws in v for row in ws.iter_rows() for x in row
                if isinstance(x.value, str) and x.value.startswith("#") and x.value[1:4].isupper()]
        ok("no formula errors", not errs, errs[:5])
        sb = v["Specs by product"]
        hdr = {sb.cell(4, c).value: c for c in range(4, 8)}
        ok("Specs by product: products across, values from Product Specs", "TEST Alpha 100" in hdr
           and sb.cell(5, 1).value == "TS-A01" and sb.cell(5, hdr["TEST Alpha 100"]).value not in (None, ""),
           (list(hdr), sb.cell(5, 1).value))
        co = v["Compliance"]
        ok("Alpha: all specs reviewed → normal Status", co["J13"].value == 0 and "UNREVIEWED" not in str(co["J12"].value),
           (co["J12"].value, co["J13"].value))
        ok("Alpha fully compliant", co["J12"].value == "FULLY COMPLIANT", co["J12"].value)
        ok("Beta: Pending specs → UNREVIEWED SPECS", str(co["M12"].value).startswith("UNREVIEWED SPECS"),
           (co["M12"].value, co["M13"].value))
        ok("no banner when reviewed", not co["A2"].value, co["A2"].value)
        res = {co.cell(r, 1).value: co.cell(r, 11).value for r in range(15, 21)}
        ok("Alpha results", res.get("TS-A01") == "EXCEEDS" and res.get("TS-A02") == "EXCEEDS"
           and res.get("TS-B01") == "MEETS" and res.get("TS-C01") == "EXCEEDS" and res.get("TS-D01") == "MEETS", res)

        # blank Review counts as not reviewed (finding 23); CLARIFY on Mandatory blocks MEETS (finding 27)
        w = load_workbook(scen)
        sp = w["Product Specs"]
        for r in range(4, 200):
            if sp.cell(r, 1).value == "TEST Alpha 100" and sp.cell(r, 2).value == "TS-E01":
                sp.cell(r, 5).value = None
        w.save(scen)
        v = openpyxl.load_workbook(recalc(scen), data_only=True)
        ok("blank Review counts as not reviewed", v["Compliance"]["J13"].value == 1, v["Compliance"]["J13"].value)
        ok("Products 'Not reviewed' counts it too", v["Products"]["H4"].value == 1, v["Products"]["H4"].value)

        w = load_workbook(scen)
        sp = w["Product Specs"]
        for r in range(4, 200):
            if sp.cell(r, 1).value == "TEST Alpha 100" and sp.cell(r, 2).value == "TS-E01":
                sp.cell(r, 5).value = "OK"
        w["Compliance"]["L17"] = "CLARIFY"   # TS-B01 Wi-Fi, Mandatory
        w.save(scen)
        v = openpyxl.load_workbook(recalc(scen), data_only=True)
        ok("CLARIFY on Mandatory → only COMPLIANT – 1 TO CONFIRM", v["Compliance"]["J12"].value == "COMPLIANT – 1 TO CONFIRM",
           v["Compliance"]["J12"].value)

        w = load_workbook(scen)
        w["Library"]["E1"] = "No"
        w.save(scen)
        v = openpyxl.load_workbook(recalc(scen), data_only=True)
        ok("E1 = No → Status LIBRARY NOT REVIEWED", v["Compliance"]["J12"].value == "LIBRARY NOT REVIEWED",
           v["Compliance"]["J12"].value)
        ok("E1 = No → Compliance banner", "LIBRARY NOT REVIEWED" in str(v["Compliance"]["A2"].value))
        ok("E1 = No → Summary banner", "LIBRARY NOT REVIEWED" in str(v["Summary"]["A2"].value))
        ok("E1 = No → Client Input banner", "LIBRARY NOT REVIEWED" in str(v["Client Input"]["D1"].value))
        ok("Summary Status follows", v["Summary"]["E5"].value == "LIBRARY NOT REVIEWED", v["Summary"]["E5"].value)

        # ---- Rank order setting (17 Nov, Settings B33): Alpha forced to 2 Mandatory FAILS but the higher score,
        # Beta 1 Mandatory FAIL and a lower score → the two orders differ; rank and Summary must agree in both
        from rank_cmd import ClientCopy
        from workbook import save_copy
        ok("template: Rank order defaults to Mandatory first", load_workbook(TEMPLATE)["Settings"]["B33"].value
           == "Mandatory first")
        for order, first in (("Mandatory first", "TEST Beta 200"), ("Score first", "TEST Alpha 100")):
            w = load_workbook(clients[0])
            w["Library"]["E1"] = "Yes"
            w["Settings"]["B33"] = order
            for c in ("J3", "M3"):
                w["Compliance"][c] = None
            w["Compliance"]["J3"], w["Compliance"]["M3"] = "TEST Alpha 100", "TEST Beta 200"
            w["Compliance"]["L16"] = w["Compliance"]["L17"] = "FAILS"  # Alpha: TS-A02, TS-B01 (Mandatory)
            w.save(scen)
            cc = ClientCopy(scen)
            ranked = cc.rank()
            ok(f"{order}: rank puts {first} first", ranked[0]["model"] == first and cc.order == order,
               [(d["model"], d["mand_fails"], round(d["score"], 3)) for d in ranked])
            cc.write(ranked, 2, "x_ranking.csv")
            save_copy(cc.wb, scen)
            ok(f"{order}: Ranking A3 names the order", order in (cc.wb["Ranking"]["A3"].value or ""))
            ok(f"{order}: filter buttons on the Ranking sheet", (cc.wb["Ranking"].auto_filter.ref or "").startswith("A4:O"))
            v = openpyxl.load_workbook(recalc(scen), data_only=True)
            sm = {v["Summary"][f"B{r}"].value: v["Summary"][f"A{r}"].value for r in (5, 6)}
            ok(f"{order}: Summary rank = rank's", sm == {d["model"]: d["rank"] for d in ranked}, sm)
            from report_cmd import build
            rep_wb = openpyxl.load_workbook(build(cc, p["dir"] / f"rep_{order[:5]}.xlsx"))
            names = [c.value for row in rep_wb["Summary"].iter_rows() for c in row if c.value in ("TEST Alpha 100", "TEST Beta 200")]
            ok(f"{order}: client report in the same order", names[:1] == [first], names)
    return ok.done()


if __name__ == "__main__":
    sys.exit(main())
