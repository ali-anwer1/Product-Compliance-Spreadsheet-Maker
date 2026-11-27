"""24 Nov: AI model per task and Compare with chosen models.

  model.task_* (the top bar's choice stays the default; redaction only local), the window's task_ai /
  redaction_llm and the Settings dialog result, specs --dry-run --reread --only (another model's reply for an
  imported product, nothing written), compare --with, readers.cached_models, the Advanced compare tick boxes.

  python tests\\test_stage7d.py
"""
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from helpers import Checks, make_category  # noqa: E402

import api  # noqa: E402
from gui import model  # noqa: E402
from test_stage7c import QuietUI  # noqa: E402

CHOICES = [
    {"label": "openai – gpt-6-luna (cloud)", "profile": "openai", "model": "gpt-6-luna", "configured": "gpt-6-luna",
     "local": False},
    {"label": "local – qwen3.5:4b (not validated)", "profile": "local", "model": "qwen3.5:4b",
     "configured": "qwen3.5:4b", "local": True},
    {"label": "local – qwen3:8b (not validated)", "profile": "local", "model": "qwen3:8b",
     "configured": "qwen3.5:4b", "local": True},
]


def part_model(ok):
    top = CHOICES[0]
    ok("task: no override = the top bar's choice", model.task_choice("client", {}, CHOICES, top) is top)
    over = {"product": {"profile": "local", "model": "qwen3:8b"}, "redaction": {"profile": "local", "model": "qwen3.5:4b"}}
    ok("task: its own model when set", model.task_choice("product", over, CHOICES, top) is CHOICES[2])
    ok("task: an override no longer listed falls back to the top bar",
       model.task_choice("product", {"product": {"profile": "local", "model": "gone"}}, CHOICES, top) is top)
    ok("redaction: none by default (patterns + names list)", model.task_choice("redaction", {}, CHOICES, top) is None)
    ok("redaction: its local model", model.task_choice("redaction", over, CHOICES, top) is CHOICES[1])
    ok("redaction: never a cloud model", model.task_choice(
        "redaction", {"redaction": {"profile": "openai", "model": "gpt-6-luna"}}, CHOICES, top) is None)
    labels = model.task_labels("redaction", CHOICES)
    ok("redaction list: none + local models only", labels[0] == model.NO_REDACTION_AI and len(labels) == 3
       and not any("cloud" in x for x in labels), labels)
    ok("other lists: same as top bar + every model", model.task_labels("client", CHOICES)[0] == model.SAME_AS_TOP
       and len(model.task_labels("client", CHOICES)) == 4)
    ok("drop-down text", (model.task_label_for("product", over, CHOICES), model.task_label_for("client", over, CHOICES))
       == (CHOICES[2]["label"], model.SAME_AS_TOP))
    txt = model.task_overrides_text(over, CHOICES)
    ok("top bar tooltip lists the overrides", "Product data → local – qwen3:8b" in txt and "Redaction helper" in txt
       and "Client" not in txt and model.task_overrides_text({}, CHOICES) == "", txt)
    saved, others = model.compare_options(CHOICES + [{"label": "mock – test", "profile": "mock", "model": "",
                                                      "test": True}], {"openai/gpt-6-luna", "gone/x"})
    ok("compare options: saved replies named (an unlisted model too); the others can be added, never mock",
       saved == ["openai – gpt-6-luna (cloud)", "gone – x"] and others == CHOICES[1:], (saved, others))
    q = model.compare_question("X", [CHOICES[1]], [{"calls": 2, "seconds": 300, "cost": None}])
    ok("compare question: names the model, nothing written", "qwen3.5:4b" in q and "300 s" in q
       and "Nothing is written" in q, q)


def part_embedding(ok):
    from providers import is_embedding_model
    ok("embedding models recognised", all(is_embedding_model(n, f) for n, f in
       (("bge-m3:latest", "bert"), ("nomic-embed-text:latest", "nomic-bert"), ("embeddinggemma-2:latest", "gemma3")))
       and not any(is_embedding_model(n, f) for n, f in (("qwen3.5:4b", "qwen35"), ("gemma4:e4b", "gemma4"),
                                                         ("phi4-mini:latest", "phi3"))))
    entries = [{"profile": "local", "provider": "ollama", "where": "local", "configured": "qwen3.5:4b", "error": "",
                "checked": True, "models": [
                    {"name": "bge-m3:latest", "size": 1, "params": "", "quant": "", "embedding": True},
                    {"name": "qwen3.5:4b", "size": 1, "params": "", "quant": "", "embedding": False}]}]
    ok("the window doesn't offer embedding models", [c["model"] for c in model.ai_model_choices(entries)]
       == ["qwen3.5:4b"])


def part_backend(ok, cfg, p):
    from readers import cached_models
    from workbook import load_workbook
    before = cached_models(cfg, "TEST Alpha 100")
    ok("cached models of a product (no model id saved as ?)", before == {"mock/?"}, before)
    md5 = p["master"].read_bytes()
    r = api.run("specs", ui=QuietUI(), cfg=cfg, profile="mock2", dry_run=True, reread=True, only="TEST Alpha 100")
    after = cached_models(cfg, "TEST Alpha 100")
    ok("reread: an imported product read with another model, its reply saved", after == {"mock/?", "mock2/m2"},
       (after, r))
    ok("reread: the master is not changed", p["master"].read_bytes() == md5)
    ok("reread: only the named datasheet", cached_models(cfg, "TEST Beta 200") == {"mock/?"},
       cached_models(cfg, "TEST Beta 200"))
    try:
        api.run("specs", ui=QuietUI(), cfg=cfg, profile="mock2", reread=True)
        ok("reread without dry run is refused", False)
    except Exception as e:  # noqa: BLE001
        ok("reread without dry run is refused", "--dry-run" in str(e), e)
    ui = QuietUI()
    api.run("compare", ui=ui, cfg=cfg, model="TEST Alpha 100", with_models="mock2/m2")
    text = "\n".join(ui.msgs)
    ok("compare --with: only the chosen model", "mock2 m2" in text and "mock ?" not in text, text)
    ui = QuietUI()
    api.run("compare", ui=ui, cfg=cfg, model="TEST Alpha 100", with_models="mock/?; mock2/m2")
    text = "\n".join(ui.msgs)
    ok("compare --with two models: both in the comparison", "mock2 m2" in text and "mock ?" in text, text)
    wb = load_workbook(p["master"])
    ok("still one product row per model in the master", sum(1 for r in wb["Products"].iter_rows(min_row=2, values_only=True)
                                                            if r and r[0]) >= 2)


def part_screen(ok, cfg, d: Path):
    import importlib
    import test_gui_logic as tg
    tg.fake_tkinter()
    for m in [k for k in sys.modules if k.startswith("gui.") and k != "gui.model"]:
        sys.modules.pop(m, None)
    gm = importlib.import_module("gui.main")
    gm.STATE_FILE, gm.ERROR_LOG = d / "state7d.json", d / "gui_errors7d.log"
    app = gm.App(cfg)
    tg.CLOCK.run(30)
    app.ai_choices = CHOICES
    app.state["task_models"] = {"client": {"profile": "local", "model": "qwen3:8b"},
                                "redaction": {"profile": "local", "model": "qwen3.5:4b"}}
    ok("window: a task's own model (model only when not the configured one)", app.task_ai("client")
       == ("local", "qwen3:8b"))
    ok("window: redaction options", app.redaction_llm() == {"llm": True, "profile": "local", "model": "qwen3.5:4b"})
    w = importlib.import_module("gui.widgets")
    got = []
    dlg = w.TaskModelsDialog(app, CHOICES, app.state["task_models"], got.append)
    dlg.vars["product"].set(CHOICES[0]["label"])
    dlg.vars["client"].set(model.SAME_AS_TOP)
    dlg._ok()
    ok("dialog: result per task (same as top bar = none)", got and got[0]["product"] == {"profile": "openai",
       "model": "gpt-6-luna"} and got[0]["client"] is None and got[0]["redaction"] == {"profile": "local",
       "model": "qwen3.5:4b"}, got)
    app.show("advanced")
    tg.CLOCK.run(40)
    adv = app.screens["advanced"]
    calls = []
    app.run_command = lambda command, label, on_done=None, **o: calls.append((command, o)) or True
    adv._show_models([{"key": "openai/gpt-6-luna", "created": "2026-11-24T10:00:00", "in_master": False,
                       "files": []}])  # 26 Nov: saved replies are a table (test_replies.py)
    ok("compare: saved replies listed, the other models offered", [r["id"] for r in adv.reply_table.rows] ==
       ["openai/gpt-6-luna"]
       and list(adv.cmp_other_box.cget("values")) == [c["label"] for c in CHOICES[1:]])
    adv.cmp_other.set(CHOICES[2]["label"])
    import tkinter.messagebox as mb
    real, mb.askyesno = mb.askyesno, (lambda *a, **k: False)
    try:
        adv.read_and_compare()
        ok("add a model: No = no AI call", not calls, calls)
        mb.askyesno = lambda *a, **k: True
        adv.read_and_compare()
    finally:
        mb.askyesno = real
    ok("add a model: reads the datasheet (dry run, reread, only), then compares", calls and calls[0][0] ==
       "specs" and calls[0][1].get("dry_run") and calls[0][1].get("reread") and calls[0][1]["only"] ==
       adv.cmp_product.get() and calls[0][1]["model"] == "qwen3:8b", calls)
    ok("no unexpected window errors", not gm.ERROR_LOG.exists(), gm.ERROR_LOG.read_text(encoding="utf-8")
       if gm.ERROR_LOG.exists() else "")


def main() -> int:
    ok = Checks()
    part_model(ok)
    part_embedding(ok)
    with tempfile.TemporaryDirectory() as td:
        d = Path(td)
        p = make_category(d, reviewed=True)
        with open(p["config"], "a", encoding="utf-8") as f:
            f.write('[profiles.mock2]\nprovider = "mock"\ndir = "tests/mock"\npdf_mode = "text"\nmodel = "m2"\n')
        cfg = api.config(p["config"])
        api.run("specs", ui=QuietUI(), cfg=cfg)
        part_backend(ok, cfg, p)
        try:
            import tkinter  # noqa: F401
            print("note real Tk available – the screen is checked on the laptop")
        except ImportError:
            part_screen(ok, cfg, d)
    return ok.done()


if __name__ == "__main__":
    sys.exit(main())
