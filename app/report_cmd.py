"""`run.py report` – the file to send to the client (13 Nov).

  python run.py report                        # the newest client copy
  python run.py report "<PDF name>"           # that client's newest copy
  python run.py report --workbook <copy>

A separate workbook with values only – no formulas, no Library, Product Specs, Prompts, Settings, model
names, quotes or notes – holding what the client needs: Summary (rank, score, status, what each product
misses and what is still to be confirmed), Compliance (each requirement against each product, with the
result) and "How it was evaluated" (the rules, scores and weights). It is built from the same scoring as
`rank` (which tests\\test_end_to_end.py checks against the recalculated Compliance sheet), for the
products in Compliance row 3 – the ones `rank` put there or you picked – with your overrides.
`rank` writes it too. Saved beside the client copy as  <PDF name>_report_<time>.xlsx.
"""
import datetime as dt
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter as L

from rank_cmd import ORDER_TEXT, ClientCopy, _text, is_num, order_key, relative_status, pick_client_copy
from ui import UserError, output_file, say
from common import now_stamp, resolve_category
from workbook import PRODUCT_SLOTS, ensure_not_open

FILLS = {"MEETS": "C6EFCE", "EXCEEDS": "A9D08E", "FAILS": "FFC7CE", "NOT STATED": "FFEB9C", "CLARIFY": "FFEB9C",
         "REVIEW": "D9D9D9", "N/A": "F2F2F2"}
STATUS_FILL = [("FULLY COMPLIANT", "A9D08E"), ("COMPLIANT", "C6EFCE"), ("BEST AVAILABLE", "FFEB9C"),
               ("PARTIAL", "FFC7CE")]
HEAD = PatternFill("solid", fgColor="1F4E78")
THIN = Side(style="thin", color="BFBFBF")
BOX = Border(left=THIN, right=THIN, top=THIN, bottom=THIN)
SYMBOL = {"MIN": "≥", "MAX": "≤"}


def _fill(hex_):
    return PatternFill("solid", fgColor=hex_)


def requirement_text(check: str, f, g, unit: str) -> str:
    """What the client asked for, in one cell: ≥ 2160 lines, ≤ 320 W, 100 – 240 V, Yes."""
    if unit.lower() in ("pixel", "pixels") and is_num(f) and f >= 240:  # 13 Nov: resolutions are vertical lines
        unit = "lines (vertical)"
    u = f" {unit}" if unit and unit.lower() not in ("none", "yes/no") else ""
    fv, gv = _num(f), _num(g)
    if check in SYMBOL and is_num(f):
        return f"{SYMBOL[check]} {fv}{u}"
    if check in ("RANGE", "COVERS") and is_num(f) and is_num(g):
        return f"{fv} – {gv}{u}" if check == "RANGE" else f"covers {fv} – {gv}{u}"
    if check == "COVERS" and is_num(f):
        return f"includes {fv}{u}"
    return f"{fv}{u}" if fv else ""


def _num(v) -> str:
    if is_num(v):
        return str(int(v)) if float(v).is_integer() else f"{float(v):g}"
    return _text(v)


def _head(ws, row: int, labels: list[str], widths: list[int]):
    for c, (lab, w) in enumerate(zip(labels, widths), start=1):
        cell = ws.cell(row, c, lab)
        cell.font, cell.fill, cell.border = Font(bold=True, color="FFFFFF"), HEAD, BOX
        cell.alignment = Alignment(wrap_text=True, vertical="center")
        ws.column_dimensions[L(c)].width = w


def chosen_products(cc: ClientCopy) -> list[str]:
    co = cc.wb["Compliance"]
    names = [_text(co[f"{v}3"].value) for v, _, _ in PRODUCT_SLOTS]
    return [n for n in names if n]


def build(cc: ClientCopy, out: Path, products: list[str] | None = None) -> Path:
    reqs = cc.requirement_rows()
    products = products or chosen_products(cc)
    if not products:
        raise UserError("No products in Compliance row 3 – run  python run.py rank  first (or pick them there).")
    scored = [cc.score(m, reqs) for m in products]
    relative_status(scored, cc.reviewed)
    order = sorted(scored, key=order_key(cc.order))  # Settings B33 (17 Nov)
    weights, scores = cc.weights, cc.scores
    asked = [r for r in reqs if r[4] != ""]  # Library rows the client gave a requirement for
    meta = cc.meta
    title = meta.get("project") or meta.get("document") or cc.path.stem
    wb = Workbook()

    # ---- Summary
    ws = wb.active
    ws.title = "Summary"
    ws["A1"] = f"Product compliance – {title}"
    ws["A1"].font = Font(bold=True, size=15)
    info = [("Client document", meta.get("document")), ("Prepared by", meta.get("prepared_by")),
            ("Date", dt.date.today().isoformat()), ("Products compared", len(order)),
            ("Requirements", f"{len(asked)} ({sum(1 for r in asked if r[6].casefold() == 'mandatory')} mandatory)")]
    for i, (k, v) in enumerate(info, start=3):
        ws.cell(i, 1, k).font = Font(bold=True)
        ws.cell(i, 2, v if v not in (None, "") else "–")
    top = 3 + len(info) + 1
    _head(ws, top, ["Rank", "Model", "Brand", "Score", "Status", "Mandatory requirements missed",
                    "To confirm with the supplier (not stated in the datasheet)"], [6, 26, 12, 9, 34, 60, 70])
    for i, d in enumerate(order, start=1):
        r = top + i
        missed = "; ".join(d["mand_fail_items"]) if d["mand_fail_items"] else "None"
        vals = [i, d["model"], d["brand"], d["score"], d["status"], f"{d['mand_fails']}: {missed}" if d["mand_fails"]
                else "None", "; ".join(x.replace(" (M)", " (mandatory)") for x in d["ns_items"]) or "None"]
        for c, v in enumerate(vals, start=1):
            cell = ws.cell(r, c, v)
            cell.border, cell.alignment = BOX, Alignment(wrap_text=True, vertical="top")
        ws.cell(r, 4).number_format = "0.0%"
        for key, hx in STATUS_FILL:
            if d["status"].startswith(key):
                ws.cell(r, 5).fill = _fill(hx)
                break
    note = top + len(order) + 2
    ws.cell(note, 1, "Status, score and the rules behind them: see the sheet \"How it was evaluated\". "
                     "Per-requirement results: sheet \"Compliance\".").font = Font(italic=True, color="595959")
    ws.freeze_panes = f"A{top + 1}"

    # ---- Compliance
    wc = wb.create_sheet("Compliance")
    labels = ["ID", "Section", "Requirement", "Priority", "Client requirement", "Required"]
    widths = [9, 18, 30, 11, 46, 16]
    for d in order:
        labels += [f"{d['model']}\nvalue", "result"]
        widths += [18, 11]
    _head(wc, 1, labels, widths)
    wc.row_dimensions[1].height = 42
    by_model = {d["model"]: {x["row"]: x for x in d["rows"]} for d in order}
    rows = [x for x in order[0]["rows"]]
    any_override = False
    for i, x in enumerate(rows, start=2):
        section, unit = cc.lib_info.get(x["id"], ("", ""))
        wording = cc.wording.get(x["id"].casefold(), "")
        req = "(see client requirement)" if x["check"] in ("NEW", "MANUAL") else requirement_text(x["check"], x["f"], x["g"], unit)
        base = [x["id"], section, x["name"], x["priority"], wording, req]
        for c, v in enumerate(base, start=1):
            cell = wc.cell(i, c, v)
            cell.border, cell.alignment = BOX, Alignment(wrap_text=True, vertical="top")
        for k, d in enumerate(order):
            y = by_model[d["model"]].get(x["row"])
            v = "" if y is None else (y["value"] if not (y["value"] is None or y["value"] == "") else "Not stated")
            res = "" if y is None else y["result"] + (" *" if y["overridden"] else "")
            any_override |= bool(y and y["overridden"])
            vc, rc = wc.cell(i, 7 + 2 * k, _num(v) if is_num(v) else v), wc.cell(i, 8 + 2 * k, res)
            for cell in (vc, rc):
                cell.border, cell.alignment = BOX, Alignment(wrap_text=True, vertical="top")
            if y and y["result"] in FILLS:
                rc.fill = _fill(FILLS[y["result"]])
    end = len(rows) + 3
    if any_override:
        wc.cell(end, 1, "* result set by a reviewer after checking (e.g. a MANUAL comparison).").font = Font(italic=True)
    wc.freeze_panes = "G2"
    wc.auto_filter.ref = f"A1:{L(len(labels))}{len(rows) + 1}"

    # ---- How it was evaluated
    we = wb.create_sheet("How it was evaluated")
    we.column_dimensions["A"].width, we.column_dimensions["B"].width = 26, 100
    lines = [
        ("How it was evaluated", None),
        ("Requirements", "Taken from the client's document, one row per requirement, each with a priority "
                         "(Mandatory, Important or Optional) as the document gives it."),
        ("Product values", "From the manufacturers' datasheets. A value the datasheet does not give is shown as "
                           "\"Not stated\" – it is never assumed. Configurable products are compared at the best "
                           "configuration offered."),
        ("Results", None),
        ("MEETS", "The product meets the requirement exactly."),
        ("EXCEEDS", "The product is better than required (higher for a minimum, lower for a maximum, a wider range)."),
        ("FAILS", "The product does not meet the requirement."),
        ("NOT STATED", "The datasheet does not give this value – to confirm with the supplier."),
        ("CLARIFY", "A reviewer needs more information from the supplier."),
        ("REVIEW", "Could not be compared automatically (e.g. a model or text requirement) and has not been decided yet."),
        ("N/A", "Not applicable to this product."),
        ("Score", None),
    ]
    for res_name in ("MEETS", "EXCEEDS", "NOT STATED", "CLARIFY", "FAILS", "N/A"):
        if res_name.casefold() in scores:
            lines.append((f"  {res_name}", f"counts {scores[res_name.casefold()]:g} of a full point"))
    for pri in ("Mandatory", "Important", "Optional"):
        if pri.casefold() in weights:
            lines.append((f"  {pri}", f"weight {weights[pri.casefold()]:g}"))
    lines += [
        ("  Score =", "the sum of (result points × priority weight) over every compared requirement, divided by the "
                      "sum of the weights. REVIEW rows are not counted until decided."),
        ("Status", None),
        ("FULLY COMPLIANT", "Meets every Mandatory requirement, and every one is stated in the datasheet."),
        ("COMPLIANT – n TO CONFIRM", "Meets every Mandatory requirement the datasheet states; n are not stated and need "
                                    "the supplier's confirmation."),
        ("BEST AVAILABLE – MISSES n", "Misses n Mandatory requirements, and none of the products compared misses fewer."),
        ("PARTIAL – MISSES n", "Misses n Mandatory requirements; another product compared misses fewer."),
        ("REVIEW n ROWS", "n results still need a decision before the status is final."),
        ("Ranking", ORDER_TEXT[cc.order][0].upper() + ORDER_TEXT[cc.order][1:] + "."),
        ("Prepared", f"{dt.date.today().isoformat()} from the client copy {cc.path.name}."),
    ]
    for i, (a, b) in enumerate(lines, start=1):
        ca = we.cell(i, 1, a)
        if b is None:
            ca.font = Font(bold=True, size=13 if i == 1 else 12)
        else:
            ca.font = Font(bold=not a.startswith("  "))
            cb = we.cell(i, 2, b)
            cb.alignment = Alignment(wrap_text=True, vertical="top")
        if a.strip() in FILLS:
            ca.fill = _fill(FILLS[a.strip()])
        for key, hx in STATUS_FILL:
            if a.startswith(key):
                ca.fill = _fill(hx)
    out.parent.mkdir(parents=True, exist_ok=True)
    wb.save(out)
    return out


def report_path(copy: Path) -> Path:
    stem = copy.parent.name or copy.stem
    return copy.parent / f"{stem}_report_{now_stamp()}.xlsx"


def write_report(cc: ClientCopy) -> Path:
    out = build(cc, report_path(cc.path))
    output_file("report", out)
    return out


def cmd_report(args, cfg):
    cat = resolve_category(cfg, args.category)
    path = pick_client_copy(cfg, cat, args)
    ensure_not_open(path)
    try:
        cc = ClientCopy(path)
    except KeyError as e:
        raise UserError(str(e).strip("'\""))
    out = write_report(cc)
    say(f"Client report: {out}\n  values only – Summary, Compliance, How it was evaluated – for the products in "
        f"Compliance row 3 of {path.name}. No Library, specs, prompts or notes.")
    return {"report": out}
