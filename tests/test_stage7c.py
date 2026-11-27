"""24 Nov: GUI stage 7c – Advanced tab and horizontal scrollbars.

  usage_summary / cached_products, duration_text, the mock profile in the AI model list on request, the tables'
  horizontal scrollbar (shown only when needed), the Advanced screen in the stand-in Tk (lists, cost table, compare /
  eval / golden runs, the tests in a separate process, the mock toggle).

  python tests\\test_stage7c.py
"""
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from helpers import Checks, make_category  # noqa: E402

import api  # noqa: E402
from gui import model  # noqa: E402


class QuietUI:
    def __init__(self):
        self.msgs = []
    def message(self, text, end="\n"): self.msgs.append(str(text))
    def confirm(self, q): return True
    def progress(self, *a): pass
    def file(self, *a): pass
    def cancelled(self): return False


USAGE = """time,task,profile,model,file,input_tokens,cached_tokens,output_tokens,web_calls,seconds,cost_usd
2026-10-30T10:00:00,specs,openai,gpt-6-luna,A.pdf,1,0,1,0,30,0.01
2026-11-11T10:00:00,specs,openai,gpt-6-luna,B.pdf,1,0,1,0,40,0.02
2026-11-12T10:00:00,client,openai,gpt-6-luna,C.pdf,1,0,1,0,20,0.005
2026-11-20T10:00:00,specs,local,qwen3:8b,B.pdf,1,0,1,0,600,
"""


def part_model(ok, cfg, d: Path):
    from readers import cached_products, usage_summary
    (d / "outputs" / "logs").mkdir(parents=True, exist_ok=True)
    (d / "outputs" / "logs" / "usage.csv").write_text(USAGE, encoding="utf-8")
    u = usage_summary(cfg)
    ok("usage summary: per month and model, newest first", [(r["month"], r["model"], r["calls"]) for r in u["rows"]]
       == [("2026-11", "openai / gpt-6-luna", 2), ("2026-11", "local / qwen3:8b", 1), ("2026-10", "openai / gpt-6-luna", 1)]
       and abs(u["total"] - 0.035) < 1e-9 and u["rows"][0]["seconds"] == 60, u)
    ok("cached products = the category's products with a saved reply", cached_products(cfg)
       == ["TEST Alpha 100", "TEST Beta 200"], cached_products(cfg))
    ok("duration text", (model.duration_text(12.4), model.duration_text(95), model.duration_text(3725))
       == ("12 s", "1 min 35 s", "1 h 2 min"))
    from models_cmd import ai_models
    ch = model.ai_model_choices(ai_models(cfg, include_mock=True, check_local=False))
    ok("the mock profile is listed when asked for, marked as test", any(c.get("test") and c["profile"] == "mock"
                                                                        and "no AI" in c["label"] for c in ch), ch)
    ok("… and not by default", not model.ai_model_choices(ai_models(cfg, check_local=False)))


def part_screen(ok, cfg, d: Path):
    import importlib
    import test_gui_logic as tg
    tg.fake_tkinter()
    for m in [k for k in sys.modules if k.startswith("gui.") and k != "gui.model"]:
        sys.modules.pop(m, None)
    w = importlib.import_module("gui.widgets")
    t = w.Table(None, [("a", "A", 300, "w"), ("b", "B", 300, "w")])
    t._xset("0.0", "1.0")
    ok("table: no horizontal scrollbar while everything fits", t._xshown is False)
    t._xset("0.0", "0.6")
    ok("table: horizontal scrollbar when the columns are wider", t._xshown is True)
    gm = importlib.import_module("gui.main")
    gm.STATE_FILE, gm.ERROR_LOG = d / "state.json", d / "gui_errors.log"
    app = gm.App(cfg)
    tg.CLOCK.run(30)
    app.show("advanced")
    tg.CLOCK.run(40)
    adv = app.screens["advanced"]
    ok("Advanced: the screen, not the placeholder", type(adv).__name__ == "AdvancedScreen")
    ok("Advanced: products with saved replies", list(adv.cmp_box.cget("values")) == ["TEST Alpha 100", "TEST Beta 200"]
       and adv.cmp_product.get() == "TEST Alpha 100")
    ok("Advanced: cost table", len(adv.cost_table.rows) == 3 and "US$0.0350" in adv.cost_note.cget("text"),
       adv.cost_note.cget("text"))
    calls = []
    app.run_command = lambda command, label, on_done=None, **o: calls.append((command, o)) or True
    adv.compare()
    adv.ev_product.set("TEST Beta 200")
    adv.eval_init()
    adv.eval_run()
    ok("Advanced: compare / golden / score run the commands", [c[0] for c in calls] == ["compare", "eval", "eval"]
       and calls[0][1]["model"] == "TEST Alpha 100" and "with_models" not in calls[0][1]
       and calls[1][1]["init"] == "TEST Beta 200" and "init" not in calls[2][1], calls)
    ok("Advanced: the saved replies are named", [r["model"] for r in adv.reply_table.rows] == ["mock – ?"],
       adv.reply_table.rows)  # 26 Nov: in the saved-replies table
    ok("Advanced: the outputs open by themselves", {"compare", "eval", "golden"} <= set(app.AUTO_OPEN))
    tasks = []
    app.run_task = lambda label, fn, done=None: tasks.append((label, fn, done)) or True
    adv.run_tests()
    import gui.screens.advanced as av

    class FakeProc:
        def __init__(self, cmd, **k):
            self.cmd, self.stdout = cmd, iter(["test_a.py … ok\n", "1 test files, 0 failed\n"])
        def wait(self): return 0
        def terminate(self): pass
    real = av.subprocess.Popen
    av.subprocess.Popen = FakeProc
    ui = QuietUI()
    code = tasks[-1][1](ui)
    av.subprocess.Popen = real
    ok("Advanced: tests run as run.py test in a separate process, output to the log", code == 0
       and ui.msgs == ["test_a.py … ok", "1 test files, 0 failed"], ui.msgs)
    adv.show_mock.set(True)
    adv.toggle_mock()
    tg.CLOCK.run(30)
    ok("Advanced: the mock toggle adds the test profile to the AI model list, remembered",
       app.state["show_mock"] is True and any("no AI" in v for v in app.ai_box.cget("values")), app.ai_box.cget("values"))
    ok("no unexpected window errors", not gm.ERROR_LOG.exists(), gm.ERROR_LOG.read_text(encoding="utf-8")
       if gm.ERROR_LOG.exists() else "")


def main() -> int:
    ok = Checks()
    with tempfile.TemporaryDirectory() as td:
        d = Path(td)
        p = make_category(d, reviewed=True)
        cfg = api.config(p["config"])
        api.run("specs", ui=QuietUI(), cfg=cfg)
        part_model(ok, cfg, d)
        try:
            import tkinter  # noqa: F401
            print("note real Tk available – the screen is checked on the laptop")
        except ImportError:
            part_screen(ok, cfg, d)
    return ok.done()


if __name__ == "__main__":
    sys.exit(main())
