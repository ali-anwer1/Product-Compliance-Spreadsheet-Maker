"""26 Nov: a product's saved AI replies – listed, one used for the master, one deleted; Open master in Excel.

  replies.saved_replies / use_reply (dry run counts; OK kept where the value is the same; Notes rewritten; a
  history copy; refused while open in Excel; other products untouched) / delete_reply (to the bin, master
  untouched), the Advanced screen's reply table and buttons and the Products screen's Open master in the
  stand-in Tk.

  python tests\\test_replies.py
"""
import hashlib
import json
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from helpers import Checks, make_category, spec_reply  # noqa: E402

import api  # noqa: E402
from gui import model  # noqa: E402
from test_stage7c import QuietUI  # noqa: E402

ALPHA = "TEST Alpha 100"
OTHER = spec_reply(ALPHA, "TEST", [
    ("TS-A01", "10.1", "Display: 10.1 inch"),             # same value → an OK row stays OK
    ("TS-A02", "1.3", "Weight: 1.2 kg"),                  # changed (and the quote lacks it) → Pending
    ("TS-B01", "Yes", "Wi-Fi 6 (802.11ax)"),
    ("TS-C01", "-20", "Operating temperature: -20 °C to 60 °C"),
    ("TS-D01", "Android 14", "Android 14"),
    ("TS-E01", "10,000", "Battery: 10,000 mAh"),
])


def md5(p: Path) -> str:
    return hashlib.md5(p.read_bytes()).hexdigest()


def rows_of(master: Path, product: str) -> dict:
    from workbook import SpecDB
    db = SpecDB(master)
    return {str(i): (v, r) for m, i, v, r in zip(db.specs.values("Model"), db.specs.values("ID"),
                                                db.specs.values("Value"), db.specs.values("Review"))
            if m == product}


def set_ok(master: Path, product: str, ids: set[str]):
    from workbook import SpecDB, save_master
    db = SpecDB(master)
    t = db.specs
    for r in range(t.hdr_row + 1, t.max_row + 1):
        if t.ws.cell(r, t.col["Model"]).value == product and t.ws.cell(r, t.col["ID"]).value in ids:
            t.ws.cell(r, t.col["Review"]).value = "OK"
    save_master(db.wb, master, "test")


def add_other_reply(cfg) -> Path:
    from common import folder
    f = folder(cfg, "cache") / "mock" / "specs" / f"{ALPHA}__000000000000__other001.json"
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(json.dumps({"profile": "mock", "model": "other-1", "pdf": f"{ALPHA}.pdf", "web": False,
                             "created": "2026-11-26T09:00:00", "raw": OTHER}), encoding="utf-8")
    return f


def part_backend(ok, cfg, p):
    import replies
    from ui import UserError
    master = p["master"]
    got = replies.saved_replies(cfg, "test", ALPHA)
    ok("one saved reply after the import, marked as the master's", len(got) == 1 and got[0]["key"] == "mock/?"
       and got[0]["in_master"] and got[0]["files"], got)
    add_other_reply(cfg)
    set_ok(master, ALPHA, {"TS-A01", "TS-A02"})
    beta_before = rows_of(master, "TEST Beta 200")
    got = {r["key"]: r for r in replies.saved_replies(cfg, "test", ALPHA)}
    ok("two models listed; the new one not in the master", set(got) == {"mock/?", "mock/other-1"}
       and not got["mock/other-1"]["in_master"] and got["mock/other-1"]["created"].startswith("2026-11-26"), got)

    before = md5(master)
    pre = replies.use_reply(cfg, "test", ALPHA, "mock/other-1", dry_run=True)
    ok("dry run: counts, master unchanged", pre["rows"] == 6 and pre["changed"] == 1 and pre["kept_ok"] == 1
       and pre["lost_ok"] == 1 and pre["pending"] >= 1 and md5(master) == before, pre)
    q = model.use_reply_question(ALPHA, "mock – other-1", pre)
    ok("question: values, OK kept / lost, Pending, history, no AI call", "1 row(s) you set to OK keep OK" in q
       and "1 OK row(s) get a new value" in q and "Pending" in q and "history" in q and "No AI call" in q, q)

    lock = master.parent / f"~${master.name}"
    lock.write_text("x")
    try:
        replies.use_reply(cfg, "test", ALPHA, "mock/other-1")
        ok("refused while the master is open in Excel", False)
    except UserError as e:
        ok("refused while the master is open in Excel", "Excel" in str(e) or "Close" in str(e), e)
    lock.unlink()
    ok("…and nothing written", md5(master) == before)

    res = replies.use_reply(cfg, "test", ALPHA, "mock/other-1")
    after = rows_of(master, ALPHA)
    ok("a history copy first", res["history"] and res["history"].exists())
    ok("the new values are in the master", len(after) == 6 and str(after["TS-A02"][0]) in ("1.3", "1.3000")
       and after["TS-A02"][1] == "Pending", after.get("TS-A02"))
    ok("same value: OK kept", after["TS-A01"][1] == "OK", after.get("TS-A01"))
    ok("the other product untouched", rows_of(master, "TEST Beta 200") == beta_before)
    got = {r["key"]: r for r in replies.saved_replies(cfg, "test", ALPHA)}
    ok("Notes now name the reply used", got["mock/other-1"]["in_master"] and not got["mock/?"]["in_master"], got)
    from workbook import SpecDB
    db = SpecDB(master)
    ok("one Products row for the product still", [m for m in db.products.values("Model") if m == ALPHA] == [ALPHA])

    before = md5(master)
    n = len(got["mock/?"]["files"])
    q = model.delete_reply_question(ALPHA, "mock – ?", n, False, "BIN")
    ok("delete question: files, bin, master not touched", "move to the bin" in q and "not touched" in q, q)
    res = replies.delete_reply(cfg, "test", ALPHA, "mock/?")
    left = replies.saved_replies(cfg, "test", ALPHA)
    ok("deleted reply moved to the bin, the other stays", res["bin"] and len(res["moved"]) == n
       and [r["key"] for r in left] == ["mock/other-1"] and (res["bin"] / "deleted.json").exists(), res)
    ok("deleting a reply leaves the master as it is", md5(master) == before)
    for what, fn in (("a reply that isn't there", lambda: replies.delete_reply(cfg, "test", ALPHA, "mock/?")),
                     ("a product not in the master", lambda: replies.use_reply(cfg, "test", "TEST Nope", "mock/?"))):
        try:
            fn()
            ok(f"refused: {what}", False)
        except UserError:
            ok(f"refused: {what}", True)
    rows = model.reply_rows([{"profile": "mock", "model": "other-1", "label": "Test – other-1"}], left)
    ok("table rows: label, saved date, ✓ in master", rows == [{"id": "mock/other-1", "model": "Test – other-1",
                                                             "saved": "2026-11-26 09:00", "master": "✓"}], rows)
    ok("api exports the helpers", api.use_reply is replies.use_reply and api.saved_replies is replies.saved_replies)


def part_screens(ok, cfg, d: Path, p):
    import importlib
    import test_gui_logic as tg
    tg.fake_tkinter()
    for m in [k for k in sys.modules if k.startswith("gui.") and k != "gui.model"]:
        sys.modules.pop(m, None)
    gm = importlib.import_module("gui.main")
    gm.STATE_FILE, gm.ERROR_LOG = d / "state_r.json", d / "gui_errors_r.log"
    app = gm.App(cfg)
    tg.CLOCK.run(30)
    opened = []
    app.open_path = lambda x: opened.append(Path(x))
    app.show("products")
    tg.CLOCK.run(40)
    app.screens["products"].open_master()
    ok("Products → Open master in Excel opens the category's master", opened and opened[-1] == p["master"], opened)
    add_other_reply(cfg)
    app.show("advanced")
    tg.CLOCK.run(40)
    adv = app.screens["advanced"]
    adv.cmp_product.set(ALPHA)
    adv.load_models()
    tg.CLOCK.run(40)
    ok("Advanced: the saved replies in the table", {r["id"] for r in adv.reply_table.rows} == {"mock/?", "mock/other-1"},
       adv.reply_table.rows)
    tasks = []
    app.run_task = lambda label, fn, done=None: tasks.append((label, fn, done)) or True
    infos = []
    app.info = infos.append
    adv.use_reply()
    ok("use: nothing selected → a note, no run", infos and not tasks, infos)
    adv.reply_table.tree.selection_set("mock/other-1")
    import tkinter.messagebox as mb
    asked = []
    real, mb.askyesno = mb.askyesno, (lambda *a, **k: asked.append(a[1]) or True)
    try:
        adv.use_reply()
        ok("use: the check runs first (dry run)", tasks and tasks[-1][0].startswith("Check the"), tasks)
        label, fn, done = tasks[-1]
        done(fn(None))
        ok("use: asks with the counts, then runs", asked and "keep OK" in asked[-1]
           and tasks[-1][0].startswith("Use "), asked[-1:])
        adv.reply_table.tree.selection_set("mock/?")
        adv.delete_reply()
        ok("delete: asks (bin), then runs", "move to the bin" in asked[-1] and tasks[-1][0].startswith("Delete the"),
           asked[-1:])
    finally:
        mb.askyesno = real
    ok("no unexpected window errors", not gm.ERROR_LOG.exists(), gm.ERROR_LOG.read_text(encoding="utf-8")
       if gm.ERROR_LOG.exists() else "")


def main() -> int:
    ok = Checks()
    with tempfile.TemporaryDirectory() as td:
        d = Path(td)
        (d / "a").mkdir()
        (d / "b").mkdir()
        p = make_category(d / "a", reviewed=True)
        cfg = api.config(p["config"])
        api.run("specs", ui=QuietUI(), cfg=cfg)
        part_backend(ok, cfg, p)
        p2 = make_category(d / "b", reviewed=True)
        cfg2 = api.config(p2["config"])
        api.run("specs", ui=QuietUI(), cfg=cfg2)
        try:
            import tkinter  # noqa: F401
            print("note real Tk available – the screens are checked on the laptop")
        except ImportError:
            part_screens(ok, cfg2, d, p2)
    return ok.done()


if __name__ == "__main__":
    sys.exit(main())
