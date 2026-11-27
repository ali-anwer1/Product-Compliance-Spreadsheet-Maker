"""`run.py rank` – rank every product in Products against one client's requirements (11 Nov).

  python run.py rank                       # newest client copy, top 5 into Compliance row 3
  python run.py rank "<PDF name>" --top 8  # that client's newest copy, top 8 (2–10)
  python run.py rank --workbook <copy>     # a given client copy
  python run.py rank --models "A; B; C"    # rank only these products (the GUI's ticked products; 16 Nov)

No model call. The script scores every product with the same rules as the Compliance sheet (result per
row, Settings scores × priority weights, the Mandatory gate) – reproduced here because openpyxl can't
calculate formulas; tests\\test_end_to_end.py checks the two agree after a LibreOffice recalculation.
Order: fewest Mandatory FAILS first, then score, then fewest NOT STATED. The top N go into Compliance row 3
and onto the Ranking sheet (with their Mandatory failed items and NOT STATED items, to follow up); the full
list into outputs\\logs\\rank\\. Overrides already typed for a product move with it; those of a product that drops out of
the top N are listed. The client copy is updated in place (close it in Excel first).
"""
import re
from pathlib import Path

from openpyxl.styles import Alignment
from openpyxl.utils import get_column_letter

from ui import UserError, output_file, say
from common import now_stamp, resolve_category, run_folder, write_csv
from workbook import (PRODUCT_SLOTS, Table, ensure_not_open, library_reviewed, load_workbook,
                      save_copy)

TOP_MIN, TOP_MAX, TOP_DEFAULT = 2, 10, 5
LIB_FIRST, LIB_LAST, COMP_FIRST = 4, 153, 15      # Library rows 4–153 = Compliance rows 15–164
NEW_IDS = [f"NEW-{i:02d}" for i in range(1, 21)]  # Compliance rows 166–185
CI_FIRST, CI_LAST = 9, 208
RANK_SHEET, RANK_FIRST = "Ranking", 5
# 17 Nov (user): the order is a per-copy setting – Settings B33 "Rank order": Mandatory first (default, D39) or
# Score first. Summary's sort key (P5:P14) reads the same cell.
ORDER_CELL = ("Settings", "B33")
MANDATORY_FIRST, SCORE_FIRST = "Mandatory first", "Score first"
ORDER_TEXT = {MANDATORY_FIRST: "fewest Mandatory requirements missed first, then the higher score, then fewer values "
                               "not stated",
              SCORE_FIRST: "the higher score first, then fewest Mandatory requirements missed, then fewer values not "
                           "stated"}
RANK_HEADS = ["Rank", "Model", "Brand", "Score", "Status", "Mandatory FAILS", "Mandatory failed items",
              "Mandatory NOT STATED / CLARIFY", "All FAILS", "All NOT STATED", "To review", "Spec rows not reviewed",
              "In Compliance", "Not stated items (follow up)", "Failed items"]
_NUM_RE = re.compile(r"^[+-]?(\d+(\.\d*)?|\.\d+)([eE][+-]?\d+)?$")


# ---------------------------------------------------------------- Excel semantics
def _blank(v) -> bool:
    return v is None or (isinstance(v, str) and v == "")


def is_num(v) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def excel_value(v):
    """IFERROR(VALUE(x), x): a number stays a number, numeric text becomes a number, other text stays."""
    if _blank(v):
        return ""
    if is_num(v):
        return float(v)
    if isinstance(v, bool):
        return "TRUE" if v else "FALSE"
    s = str(v)
    t = s.strip().replace(",", "") if re.fullmatch(r"\s*[+-]?\d{1,3}(,\d{3})+(\.\d+)?\s*", s) else s.strip()
    pct = t.endswith("%")
    t = t[:-1].strip() if pct else t
    if _NUM_RE.match(t):
        n = float(t)
        return n / 100 if pct else n
    return s


def _text(v) -> str:
    if is_num(v):
        return str(int(v)) if float(v).is_integer() else repr(float(v))
    return "" if v is None else str(v)


def upper(v) -> str:
    return _text(v).upper()


def _span(j):
    """The Compliance COVERS formula: a number, or "<lower> to <upper>"."""
    if is_num(j):
        return j, j
    s = _text(j)
    pos = s.find(" to ")
    if pos < 0:
        return None, None
    lo, hi = excel_value(s[:pos]), excel_value(s[pos + 4:pos + 44])
    return (lo if is_num(lo) else None), (hi if is_num(hi) else None)


def result(check: str, j, f, g, source: str) -> str:
    """Compliance column K (without the override, which is applied by the caller)."""
    if _blank(f):
        return "—"
    if _blank(j) or upper(j) == "NOT STATED":
        return "NOT STATED"
    if check == "MIN":
        if is_num(j) and is_num(f):
            return "EXCEEDS" if j > f else ("MEETS" if j == f else "FAILS")
        return "REVIEW"
    if check == "MAX":
        if is_num(j) and is_num(f):
            return "EXCEEDS" if j < f else ("MEETS" if j == f else "FAILS")
        return "REVIEW"
    if check == "COVERS":
        lo, hi = _span(j)
        if lo is not None and hi is not None and is_num(f):
            top = g if is_num(g) else f
            if lo <= f and hi >= top:
                return "MEETS" if (lo == f and hi == top) else "EXCEEDS"
            return "FAILS"
        return "REVIEW"
    if check == "RANGE":
        if is_num(j) and is_num(f) and is_num(g):
            return "MEETS" if f <= j <= g else "FAILS"
        return "REVIEW"
    if check == "YESNO":
        if upper(j) == upper(f):
            return "MEETS"
        if upper(f) == "YES" and upper(j) == "NO":
            return "FAILS"
        if upper(f) == "NO" and upper(j) == "YES":
            return "EXCEEDS" if source == "Reference" else "FAILS"
        return "REVIEW"
    if check == "CONTAINS":
        return "MEETS" if _text(f).casefold() in _text(j).casefold() else "REVIEW"
    return "REVIEW"


def status(res: dict, reviewed: bool, fewest: "int | None" = None) -> str:
    """Compliance row 12 (13 Nov wording). `fewest` = the fewest Mandatory FAILS among the products compared
    (None = only one product): a product missing that many is the BEST AVAILABLE, not just PARTIAL."""
    if not reviewed:
        return "LIBRARY NOT REVIEWED"
    if res["unreviewed"]:
        return f"UNREVIEWED SPECS ({res['unreviewed']})"
    if res["mand_fails"]:
        best = fewest is not None and res["mand_fails"] == fewest
        return f"{'BEST AVAILABLE' if best else 'PARTIAL'} – MISSES {res['mand_fails']} MANDATORY"
    if res["review"]:
        return f"REVIEW {res['review']} ROWS"
    if res["mand_ns"]:
        return f"COMPLIANT – {res['mand_ns']} TO CONFIRM"
    return "FULLY COMPLIANT"


def read_order(wb) -> str:
    """Settings B33; anything but "Score first" (also a copy made before 17 Nov, without the cell) = Mandatory first."""
    sheet, cell = ORDER_CELL
    v = str(wb[sheet][cell].value or "").strip().casefold() if sheet in wb.sheetnames else ""
    return SCORE_FIRST if v == SCORE_FIRST.casefold() else MANDATORY_FIRST


def order_key(order: str):
    """Sort key for scored products (rank, Summary and the client report use the same order)."""
    def score(d):
        return -(d["score"] if d["score"] is not None else -1)
    if order == SCORE_FIRST:
        return lambda d: (score(d), d["mand_fails"], d["not_stated"], d["model"].casefold())
    return lambda d: (d["mand_fails"], score(d), d["not_stated"], d["model"].casefold())


def relative_status(group: list[dict], reviewed: bool):
    """Set each product's status against the others in `group` (the sheet compares the products in row 3)."""
    fewest = min(d["mand_fails"] for d in group) if len(group) > 1 else None
    for d in group:
        d["status"] = status(d, reviewed, fewest)


# ---------------------------------------------------------------- the client copy
class ClientCopy:
    def __init__(self, path: Path):
        self.path = path
        self.wb = load_workbook(path)
        wb = self.wb
        need = {"Compliance", "Client Input", "Library", "Settings", "Products", "Product Specs"}
        missing = need - set(wb.sheetnames)
        if missing:
            raise KeyError(f"{path.name} is missing sheet(s): {', '.join(sorted(missing))}")
        if RANK_SHEET not in wb.sheetnames:
            raise KeyError(f"{path.name} has no Ranking sheet – it was made from a master older than 11 Nov. "
                           "Run  python run.py client \"<PDF name>\"  again (free) to make a new copy.")
        self.reviewed = library_reviewed(wb)
        self.order = read_order(wb)
        st = wb["Settings"]
        self.scores = {str(st.cell(r, 1).value).casefold(): float(st.cell(r, 2).value or 0)
                       for r in range(5, 11) if st.cell(r, 1).value}
        self.weights = {str(st.cell(r, 1).value).casefold(): float(st.cell(r, 2).value or 0)
                        for r in range(18, 21) if st.cell(r, 1).value}
        lib = wb["Library"]
        self.library = []  # (compliance row, id, name, check, default priority)
        self.lib_info = {}  # id → (section, unit)
        for r in range(LIB_FIRST, LIB_LAST + 1):
            rid = lib.cell(r, 1).value
            if not _blank(rid):
                self.library.append((COMP_FIRST + r - LIB_FIRST, str(rid), _text(lib.cell(r, 3).value),
                                     _text(lib.cell(r, 5).value), _text(lib.cell(r, 6).value)))
                self.lib_info[str(rid)] = (_text(lib.cell(r, 2).value), _text(lib.cell(r, 4).value))
        ci = wb["Client Input"]
        self.client = {}  # id (casefolded) → (value, value2, priority); first row wins, like MATCH
        self.wording = {}  # id (casefolded) → the client's own words (column E)
        for r in range(CI_FIRST, CI_LAST + 1):
            rid = ci.cell(r, 1).value
            if not _blank(rid) and str(rid).casefold() not in self.client:
                self.client[str(rid).casefold()] = (ci.cell(r, 2).value, ci.cell(r, 3).value, ci.cell(r, 4).value)
                self.wording[str(rid).casefold()] = _text(ci.cell(r, 5).value)
        self.reference = _text(ci["B7"].value)
        self.meta = {k: _text(ci[c].value) for k, c in (("project", "B3"), ("document", "B4"), ("received", "B5"),
                                                         ("prepared_by", "B6"))}
        products = Table(wb, "tblProducts")
        self.models = [_text(m) for m in products.values("Model") if not _blank(m)]
        self.brand = {_text(m).casefold(): _text(b) for m, b in zip(products.values("Model"), products.values("Brand"))
                      if not _blank(m)}
        specs = Table(wb, "tblSpecs")
        self.spec, self.spec_reviews = {}, {}
        for m, i, v, rv in zip(specs.values("Model"), specs.values("ID"), specs.values("Value"), specs.values("Review")):
            if _blank(m):
                continue
            self.spec_reviews.setdefault(_text(m).casefold(), []).append(_text(rv))
            if not _blank(i):
                self.spec.setdefault(f"{_text(m)}|{_text(i)}".casefold(), v)
        co = wb["Compliance"]
        self.overrides = {}  # model (casefolded) → {compliance row: override}
        for v, _, o in PRODUCT_SLOTS:
            model = _text(co[f"{v}3"].value)
            if not model:
                continue
            found = {r: co[f"{o}{r}"].value for r in range(COMP_FIRST, 186) if not _blank(co[f"{o}{r}"].value)}
            if found:
                self.overrides.setdefault(model.casefold(), {}).update(found)

    def product_value(self, model: str, rid: str):
        v = self.spec.get(f"{model}|{rid}".casefold())
        return excel_value(v)

    def requirement_rows(self):
        """(compliance row, id, name, check, F client value, G value 2, H priority, AF source)."""
        out = []
        for row, rid, name, check, default_pri in self.library:
            c = self.client.get(rid.casefold())
            ag = excel_value(c[0]) if c else ""
            ae = ""
            if self.reference and check != "MANUAL":
                v = self.spec.get(f"{self.reference}|{rid}".casefold())
                if not _blank(v) and upper(v) != "NOT STATED":
                    ae = excel_value(v)
            f = ag if ag != "" else ae
            g = excel_value(c[1]) if c else ""
            pri = (_text(c[2]) if c and not _blank(c[2]) else default_pri) if f != "" else ""
            source = "Client" if ag != "" else ("Reference" if ae != "" else "")
            out.append((row, rid, name, check, f, g, pri, source))
        for k, nid in enumerate(NEW_IDS):
            c = self.client.get(nid.casefold())
            if c:
                pri = _text(c[2]) if not _blank(c[2]) else "Important"
                out.append((166 + k, nid, _text(c[0]), "NEW", "(see wording)", "", pri, "Client"))
        return out

    def score(self, model: str, reqs) -> dict:
        ov = self.overrides.get(model.casefold(), {})
        num = den = 0.0
        counted = 0
        res = {"model": model, "brand": self.brand.get(model.casefold(), ""), "mand_fails": 0, "mand_ns": 0,
               "fails": 0, "not_stated": 0, "review": 0, "exceeds": 0, "ns_items": [], "fail_items": [],
               "mand_fail_items": [], "rows": []}
        for row, rid, name, check, f, g, pri, source in reqs:
            overridden = not _blank(ov.get(row))
            if overridden:
                r = _text(ov[row])
            elif check == "NEW":
                r = "REVIEW"
            else:
                r = result(check, self.product_value(model, rid), f, g, source)
            if f != "":  # what the client report shows per requirement
                res["rows"].append({"row": row, "id": rid, "name": name, "check": check, "f": f, "g": g,
                                    "priority": pri, "value": self.spec.get(f"{model}|{rid}".casefold()),
                                    "result": r, "overridden": overridden})
            mandatory = pri.casefold() == "mandatory"
            w = self.weights.get(pri.casefold(), 0.0) if f != "" else 0.0
            if r.casefold() in self.scores:
                num += self.scores[r.casefold()] * w
                den += w
                counted += 1
            if r == "FAILS":
                res["fails"] += 1
                res["mand_fails"] += mandatory
                res["fail_items"].append(f"{rid} {name}" + (" (M)" if mandatory else ""))
                if mandatory:
                    res["mand_fail_items"].append(f"{rid} {name}")
            elif r in ("NOT STATED", "CLARIFY"):
                res["mand_ns"] += mandatory
            if r == "NOT STATED":
                res["not_stated"] += 1
                res["ns_items"].append(f"{rid} {name}" + (" (M)" if mandatory else ""))
            res["review"] += r == "REVIEW"
            res["exceeds"] += r == "EXCEEDS"
        res["score"] = (num / den) if den else None
        reviews = self.spec_reviews.get(model.casefold(), [])
        res["unreviewed"] = sum(1 for x in reviews if not (x.casefold() == "ok" or x.casefold().startswith("auto")))
        res["status"] = status(res, self.reviewed)
        return res

    def rank(self) -> list[dict]:
        reqs = self.requirement_rows()
        scored = [self.score(m, reqs) for m in self.models]
        relative_status(scored, self.reviewed)
        # Settings B33 (17 Nov): Mandatory first (default – 12 Nov, user: option A) or Score first
        scored.sort(key=order_key(self.order))
        for i, d in enumerate(scored, start=1):
            d["rank"] = i
        return scored

    def write(self, ranked: list[dict], top: int, csv_name: str = "") -> list[str]:
        """Compliance row 3 + overrides, and the Ranking sheet (the top N only). Returns the models whose overrides
        were dropped."""
        co = self.wb["Compliance"]
        chosen = ranked[:top]
        for v, _, o in PRODUCT_SLOTS:
            co[f"{v}3"].value = None
            for r in range(COMP_FIRST, 186):
                co[f"{o}{r}"].value = None
        for (v, _, o), d in zip(PRODUCT_SLOTS, chosen):
            co[f"{v}3"].value = d["model"]
            d["slot"] = f"P{PRODUCT_SLOTS.index((v, _, o)) + 1}"
            for r, val in self.overrides.get(d["model"].casefold(), {}).items():
                co[f"{o}{r}"].value = val
        kept = {d["model"].casefold() for d in chosen}
        dropped = [m for m in self.overrides if m not in kept]

        ws = self.wb[RANK_SHEET]
        for c, head in enumerate(RANK_HEADS, start=1):  # also brings a copy made before 12 Nov up to date
            ws.cell(4, c).value = head
        for r in range(RANK_FIRST, max(ws.max_row, RANK_FIRST) + 1):
            for c in range(1, 16):
                ws.cell(r, c).value = None
        ws["A3"] = (f"Top {len(chosen)} of {len(ranked)} product(s) ranked on {now_stamp()[:8]} – the ones in Compliance "
                    f"row 3. Order (Settings B33 – {self.order}): {ORDER_TEXT[self.order]}. "
                    f"Full list: {csv_name or 'the ranking CSV in outputs/logs/rank'}. NOT STATED counts "
                    f"{self.scores.get('not stated', 0):g} of a full score (Settings) – find those values and the "
                    "products may move up.")
        for i, d in enumerate(chosen):
            r = RANK_FIRST + i
            vals = [d["rank"], d["model"], d["brand"], d["score"], d["status"], d["mand_fails"],
                    "; ".join(d["mand_fail_items"]), d["mand_ns"], d["fails"], d["not_stated"], d["review"],
                    d["unreviewed"], d.get("slot", ""), "; ".join(d["ns_items"]), "; ".join(d["fail_items"])]
            for c, val in enumerate(vals, start=1):
                cell = ws.cell(r, c, val)
                if c == 4:
                    cell.number_format = "0.0%"
                if c in (7, 14, 15):
                    cell.alignment = Alignment(wrap_text=True, vertical="top")
                else:
                    cell.alignment = Alignment(vertical="top")
        # 17 Nov: filter / sort buttons on the header row (the sheet holds values, so sorting it is safe)
        ws.auto_filter.ref = f"A4:{get_column_letter(len(RANK_HEADS))}{RANK_FIRST + max(len(chosen), 1) - 1}"
        return dropped


# ---------------------------------------------------------------- command
def model_list(given) -> list[str]:
    """--models "A; B" (command line) or a list (api.run(..., models=[...])) → names, repeats removed."""
    if not given:
        return []
    items = given.split(";") if isinstance(given, str) else list(given)
    out, seen = [], set()
    for m in (str(x).strip() for x in items):
        if m and m.casefold() not in seen:
            seen.add(m.casefold())
            out.append(m)
    return out


def select_models(cc: "ClientCopy", wanted: list[str]) -> list[str]:
    """The client copy's own spelling of each wanted product; UserError naming any that isn't in Products."""
    known = {m.casefold(): m for m in cc.models}
    missing = [m for m in wanted if m.casefold() not in known]
    if missing:
        raise UserError(f"Not in this client copy's Products: {', '.join(missing)}. Import them with  python run.py specs, "
                        "then run  python run.py client \"<PDF name>\"  again (free) so the copy has them.")
    return [known[m.casefold()] for m in wanted]


def pick_client_copy(cfg, cat, args) -> Path:
    """--workbook, else the newest copy of the named PDF, else the newest client copy of the category."""
    from client_cmd import client_copies, client_dir, is_client_copy  # (client_cmd imports the model providers)
    if args.workbook:
        path = Path(args.workbook)
    else:
        out_dir = client_dir(cfg, cat)
        if args.names:
            name = args.names.removesuffix(".pdf")
            found = client_copies(out_dir, name)
            if not found:
                raise UserError(f"No client copy for {name!r} in {out_dir} – run  python run.py client \"{name}\"  first.")
        else:
            found = sorted((p for p in out_dir.rglob("*.xlsx") if is_client_copy(p)),
                           key=lambda p: p.stat().st_mtime) if out_dir.exists() else []
            if not found:
                raise UserError(f"No client copy in {out_dir} – run  python run.py client  first.")
        path = found[-1]
    if not path.exists():
        raise UserError(f"Workbook not found: {path}")
    return path


def cmd_rank(args, cfg):
    top = args.top
    if not TOP_MIN <= top <= TOP_MAX:
        raise UserError(f"--top must be between {TOP_MIN} and {TOP_MAX} (Compliance has {TOP_MAX} product slots).")
    cat = resolve_category(cfg, args.category)
    path = pick_client_copy(cfg, cat, args)
    ensure_not_open(path)
    try:
        cc = ClientCopy(path)
    except KeyError as e:
        raise UserError(str(e).strip("'\""))
    if not cc.client:
        raise UserError(f"{path.name} has no client requirements (Client Input is empty) – rank works on a client copy "
                 "made by  python run.py client.")
    if not cc.models:
        raise UserError(f"{path.name} has no products. Import datasheets with  python run.py specs, then run "
                 "python run.py client \"<PDF name>\"  again (free) so the client copy has them.")
    wanted = model_list(args.models)
    if wanted:  # 16 Nov: only the products ticked in the GUI – statuses are relative to these
        cc.models = select_models(cc, wanted)
    ranked = cc.rank()
    tag = f"{now_stamp()}_rank_{cat['name']}"
    csv_path = run_folder(cfg, "rank", tag) / f"{tag}_ranking.csv"
    dropped = cc.write(ranked, top, csv_path.name)
    save_copy(cc.wb, path)

    write_csv(csv_path, ["Rank", "Model", "Brand", "Score", "Status", "Mandatory FAILS", "Mandatory failed items",
                         "Mandatory NOT STATED / CLARIFY", "All FAILS", "All NOT STATED", "To review",
                         "Spec rows not reviewed", "In Compliance", "Not stated items", "Failed items"],
              [[d["rank"], d["model"], d["brand"], "" if d["score"] is None else round(d["score"], 4), d["status"],
                d["mand_fails"], "; ".join(d["mand_fail_items"]), d["mand_ns"], d["fails"], d["not_stated"],
                d["review"], d["unreviewed"],
                d.get("slot", ""), "; ".join(d["ns_items"]), "; ".join(d["fail_items"])] for d in ranked])

    output_file("workbook", path)
    output_file("ranking", csv_path)
    from report_cmd import build, report_path
    report = output_file("report", build(cc, report_path(path), [d["model"] for d in ranked[:top]]))
    say(f"Client copy: {path}\n{len(ranked)} product(s) ranked against {len(cc.client)} client requirement(s)"
        + (f" – only the {len(wanted)} chosen (--models)" if wanted else "") + ".\n")
    say(f"{'#':>3}  {'Model':28} {'Score':>6}  {'Status':36} {'M-fail':>6} {'NotSt':>5} {'Review':>6}")
    for d in ranked:
        mark = "  ←" if d.get("slot") else ""
        sc = "" if d["score"] is None else f"{d['score']:.1%}"
        say(f"{d['rank']:>3}  {d['model'][:28]:28} {sc:>6}  {d['status'][:36]:36} {d['mand_fails']:>6} "
              f"{d['not_stated']:>5} {d['review']:>6}{mark}")
    say(f"\nOrder: {cc.order} (Settings B33) – {ORDER_TEXT[cc.order]}.")
    say(f"Top {min(top, len(ranked))} put in Compliance row 3 (←) and on the Ranking sheet. Full list: {csv_path}")
    say(f"Client report (to send – values only, no Library / specs / prompts): {report}\n"
        "  After changing picks or overrides in Excel: save, close, then  python run.py report")
    if dropped:
        say("NOTE: overrides typed for these products were removed with them (not in the top "
              f"{top}): {', '.join(dropped)}")
    if any(d["unreviewed"] for d in ranked[:top]):
        say("Some of the chosen products still have spec rows to review (Product Specs → Pending) – their "
              "results can change.")
    return {"workbook": path, "ranking": csv_path, "report": report, "ranked": ranked, "top": top,
            "models": cc.models if wanted else None, "order": cc.order}
