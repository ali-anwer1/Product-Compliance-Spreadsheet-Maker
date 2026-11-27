"""24 Nov (late): deleting to the bin, the compare workbook, the Help pages.

  cleanup.delete_project / delete_products / clean_outputs (everything to outputs\\_deleted\\, deleted.json, the
  master's rows taken out with a history copy, the rows below moved up), helpdocs.render_all (headings with
  anchors, lists, tables, links between pages, images), the window's Delete buttons and Help menu in the
  stand-in Tk.

  python tests\\test_stage7e.py
"""
import json
import os
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from helpers import Checks, make_category  # noqa: E402

import api  # noqa: E402
from gui import model  # noqa: E402
from test_stage7c import QuietUI  # noqa: E402


def part_project(ok, cfg, p):
    import cleanup
    from readers import list_projects
    copy = api.run("client", ui=QuietUI(), cfg=cfg).file("workbook")
    ok("a project to delete", copy and len(list_projects(cfg)) == 1)
    files = cleanup.project_files(cfg, "test", "TEST Client Spec")
    ok("project files: its folder, the client PDF and the saved AI reply", Path(copy).parent in files
       and p["client_docs"] / "TEST Client Spec.pdf" in files and any("client" in f.parts for f in files
                                                                      if f.suffix == ".json"), files)
    lock = Path(copy).parent / f"~${Path(copy).name}"
    lock.write_text("x")
    try:
        cleanup.delete_project(cfg, "test", "TEST Client Spec")
        ok("refused while the copy is open in Excel", False)
    except Exception as e:  # noqa: BLE001
        ok("refused while the copy is open in Excel", "Close it in Excel" in str(e), e)
    lock.unlink()
    res = cleanup.delete_project(cfg, "test", "TEST Client Spec")
    info = json.loads((res["bin"] / "deleted.json").read_text(encoding="utf-8"))
    ok("project moved to the bin, gone from the list", not list_projects(cfg) and not Path(copy).exists()
       and res["bin"].parent == cleanup.bin_root(cfg) and len(info["moved"]) == len(files))
    ok("the bin mirrors the project folder (restore = move back)", (res["bin"] / "inputs" / "client_docs" / "test" /
                                                                    "TEST Client Spec.pdf").exists())
    ok("the master is not touched", p["master"].exists())


def part_products(ok, cfg, p):
    import cleanup
    from workbook import SpecDB
    db = SpecDB(p["master"])
    before = len([v for v in db.specs.values("Model") if v])
    alpha = len([v for v in db.specs.values("Model") if v == "TEST Alpha 100"])
    files = cleanup.product_files(cfg, "test", "TEST Alpha 100")
    ok("product files: the datasheet and its saved replies", any(f.suffix == ".pdf" for f in files)
       and any(f.suffix == ".json" for f in files), files)
    res = cleanup.delete_products(cfg, "test", ["TEST Alpha 100"])
    db = SpecDB(p["master"])
    models = [v for v in db.specs.values("Model") if v]
    ok("product rows out of the master", res["spec_rows"] == alpha and res["product_rows"] == 1
       and "TEST Alpha 100" not in models and len(models) == before - alpha
       and "test alpha 100" not in {str(v).lower() for v in db.products.values("Model") if v}, res)
    ok("the other product's rows moved up, intact", models and all(m == "TEST Beta 200" for m in models)
       and db.specs.ws.cell(db.specs.hdr_row + 1, db.specs.col["Model"]).value == "TEST Beta 200")
    ok("a history copy of the master first", res["history"] and res["history"].exists())
    ok("datasheet and replies in the bin", res["bin"] and not any(f.exists() for f in files)
       and len(res["moved"]) == len(files))
    r = api.run("specs", ui=QuietUI(), cfg=cfg, dry_run=True)
    ok("the master still reads after the delete", r is not None)


def part_outputs(ok, cfg):
    import cleanup
    from common import folder
    logs = folder(cfg, "logs")
    old = logs / "specs" / "2026-01" / "20260101-000000_specs_mock"
    old.mkdir(parents=True, exist_ok=True)
    (old / "a.csv").write_text("x")
    new = logs / "specs" / "2026-11" / "20261124-000000_specs_mock"
    new.mkdir(parents=True, exist_ok=True)
    (new / "b.csv").write_text("x")
    (logs / "usage.csv").write_text("time\n")
    t = time.time() - 40 * 86400
    for f in (old / "a.csv", old, logs / "usage.csv"):
        os.utime(f, (t, t))
    items = cleanup.old_outputs(cfg, 30)
    ok("old outputs: the old run folder only (usage.csv and new runs stay)", old in items and new not in items
       and logs / "usage.csv" not in items and not any(i.is_relative_to(new) for i in items), items)
    res = cleanup.clean_outputs(cfg, 30)
    ok("old outputs moved to the bin", not old.exists() and new.exists() and (logs / "usage.csv").exists()
       and res["bin"])


def part_help(ok, td: Path):
    from gui.helpdocs import render_all, to_html, _Ctx
    root = td / "helpsite"
    (root / "docs" / "images").mkdir(parents=True)
    (root / "README.md").write_text(
        "# Title\n\nSee [how](docs/how-it-works.md#a-section) and **bold**, *it*, `code`.\n\n"
        "![Pic](docs/images/x.jpg)\n\n- one\n  wrapped\n- two\n  - nested\n\n1. first\n2. second\n\n"
        "| A | B |\n|---|---|\n| 1 | 2 |\n\n```\nrun.py x\n```\n", encoding="utf-8")
    (root / "docs" / "how-it-works.md").write_text("# How\n\n## A section!\n\ntext", encoding="utf-8")
    pages = render_all(root, td / "help_out")
    idx = pages["README.md"].read_text(encoding="utf-8")
    how = pages["docs/how-it-works.md"].read_text(encoding="utf-8")
    ok("help: a page per existing doc (missing ones skipped)", set(pages) == {"README.md", "docs/how-it-works.md"})
    ok("help: links between pages keep the anchor; the anchor exists", 'href="how-it-works.html#a-section"' in idx
       and 'id="a-section"' in how)
    ok("help: images point at the file", 'src="file://' in idx and "x.jpg" in idx)
    ok("help: bold, italic, code", "<b>bold</b>" in idx and "<i>it</i>" in idx and "<code>code</code>" in idx)
    ok("help: lists (wrapped line, nested), numbered, table, code block",
       "<li>one wrapped</li>" in idx and "<li>nested</li>" in idx and "<ol>" in idx and "<th>A</th>" in idx
       and "<td>2</td>" in idx and "<pre><code>run.py x</code></pre>" in idx, idx)
    ok("help: text is escaped", "&lt;b&gt;" in to_html("a <b> c", _Ctx(root / "README.md", root)))


def part_screens(ok, cfg, d: Path):
    import importlib
    import test_gui_logic as tg
    tg.fake_tkinter()
    for m in [k for k in sys.modules if k.startswith("gui.") and k != "gui.model"]:
        sys.modules.pop(m, None)
    gm = importlib.import_module("gui.main")
    gm.STATE_FILE, gm.ERROR_LOG = d / "state7e.json", d / "gui_errors7e.log"
    app = gm.App(cfg)
    tg.CLOCK.run(30)
    opened = []
    app.open_path = lambda p: opened.append(Path(p))
    real_root = gm.ROOT
    gm.ROOT = Path(cfg["_dir"])
    (gm.ROOT / "README.md").write_text("# Guide\n\ntext", encoding="utf-8")
    app.open_help("README.md")
    gm.ROOT = real_root
    ok("Help: the page is written and opened", opened and opened[-1].name == "index.html" and opened[-1].exists())
    tasks = []
    app.run_task = lambda label, fn, done=None: tasks.append((label, fn, done)) or True
    import tkinter.messagebox as mb
    asked = []
    real = mb.askyesno
    mb.askyesno = lambda *a, **k: asked.append(a[1]) or True
    try:
        api.run("client", ui=QuietUI(), cfg=cfg)
        app.show("start")
        tg.CLOCK.run(40)
        st = app.screens["start"]
        st.proj_table.tree.selection_set(st.proj_table.rows[0]["id"])
        st.delete_project()
        ok("Projects → Delete asks (what moves, the bin) and runs", asked and "move to the bin" in asked[-1]
           and tasks and tasks[-1][0].startswith("Delete project"), asked[-1:])
        app.show("products")
        tg.CLOCK.run(40)
        pr = app.screens["products"]
        pr.table.tree.selection_set(pr.table.rows[0]["id"])
        pr.delete_selected()
        ok("Products → Delete selected asks (master rows, history copy) and runs", "Product Specs" in asked[-1]
           and "history" in asked[-1] and tasks[-1][0].startswith("Delete 1 product"), asked[-1:])
    finally:
        mb.askyesno = real
    ok("no unexpected window errors", not gm.ERROR_LOG.exists(), gm.ERROR_LOG.read_text(encoding="utf-8")
       if gm.ERROR_LOG.exists() else "")


def main() -> int:
    ok = Checks()
    with tempfile.TemporaryDirectory() as td:
        d = Path(td)
        part_help(ok, d)
        (d / "a").mkdir()
        (d / "b").mkdir()
        p = make_category(d / "a", reviewed=True)
        cfg = api.config(p["config"])
        api.run("specs", ui=QuietUI(), cfg=cfg)
        part_project(ok, cfg, p)
        part_products(ok, cfg, p)
        part_outputs(ok, cfg)
        p2 = make_category(d / "b", reviewed=True)
        cfg2 = api.config(p2["config"])
        api.run("specs", ui=QuietUI(), cfg=cfg2)
        try:
            import tkinter  # noqa: F401
            print("note real Tk available – the screens are checked on the laptop")
        except ImportError:
            part_screens(ok, cfg2, d)
    return ok.done()


if __name__ == "__main__":
    sys.exit(main())
