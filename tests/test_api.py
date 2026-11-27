"""app\\api.py – the commands run from Python with a custom UI (what a GUI will do), mock provider:

  messages, progress and output files reach the UI; y/N questions go to the UI's confirm(); a problem the
  person can fix is a UserError, not an exit; options are checked; specs → client → rank give results.

  python tests\\test_api.py
"""
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from helpers import Checks, make_category  # noqa: E402

import api  # noqa: E402
from ui import UserError  # noqa: E402


class FakeUI:
    def __init__(self, answer=False):
        self.lines, self.questions, self.steps, self.files, self.answer = [], [], [], [], answer

    def message(self, text, end="\n"):
        self.lines.append(text)

    def confirm(self, question):
        self.questions.append(question)
        return self.answer

    def progress(self, done, total, label=""):
        self.steps.append((done, total, label))

    def file(self, kind, path):
        self.files.append((kind, Path(path)))


def main() -> int:
    ok = Checks()

    # ---- options
    a = api.options("rank")
    ok("rank defaults from the command line", a.top == 5 and a.names is None and a.cmd == "rank", vars(a))
    ok("client: no names = []", api.options("client").names == [])
    for bad, why in [(lambda: api.options("rank", topp=3), "unknown option"),
                     (lambda: api.options("new-category"), "is required"),
                     (lambda: api.options("nope"), "Unknown command")]:
        try:
            bad()
            ok(f"options refuses: {why}", False)
        except (TypeError, ValueError) as e:
            ok(f"options refuses: {why}", why in str(e), str(e))

    with tempfile.TemporaryDirectory() as td:
        p = make_category(Path(td), reviewed=True)
        cfg = api.config(p["config"])
        ok("categories / profiles", api.categories(cfg) == ["test"] and "mock" in api.profiles(cfg))

        # ---- specs: messages, progress, files, the brand-folder question
        u = FakeUI(answer=False)
        r = api.run("specs", ui=u, cfg=cfg)
        ok("specs: messages reached the UI", any("Review report" in t for t in u.lines), u.lines[-3:])
        ok("specs: progress 0..2 of 2", [s[:2] for s in u.steps] == [(0, 2), (1, 2), (2, 2)], u.steps)
        ok("specs: workbook + review files reported", r.file("workbook") == p["master"] and r.file("review")
           and r.file("review").exists(), r.files)
        ok("specs: returns what it imported", sorted(r.value["imported"]) == ["TEST Alpha 100", "TEST Beta 200"], r.value)
        ok("specs: y/N went to the UI (brand folders), answered No",
           any("Move them?" in q for q in u.questions) and (p["datasheets"] / "TEST Alpha 100.pdf").exists(), u.questions)

        # ---- a stop the person can fix = UserError, not SystemExit
        try:
            api.run("rank", ui=FakeUI(), cfg=cfg, top=1)
            ok("rank --top 1: UserError", False)
        except UserError as e:
            ok("rank --top 1: UserError", "between 2 and 10" in str(e), str(e))
        try:
            api.run("rank", ui=FakeUI(), cfg=cfg)
            ok("rank before client: UserError", False)
        except UserError as e:
            ok("rank before client: UserError", "No client copy" in str(e), str(e))

        # ---- client → rank
        u = FakeUI()
        r = api.run("client", ui=u, cfg=cfg)
        copy = r.file("workbook")
        ok("client: copy reported and returned", copy and copy.exists() and r.value["copies"] == [copy], r.files)
        r = api.run("rank", ui=FakeUI(), cfg=cfg, top=2)
        ok("rank: ranked list returned", [d["model"] for d in r.value["ranked"]][:1] == ["TEST Alpha 100"],
           [d["model"] for d in r.value["ranked"]])
        ok("rank: ranking CSV reported", r.file("ranking") and r.file("ranking").exists())
        ok("rank: the same client copy", r.file("workbook") == copy)

        # ---- the console UI is untouched by an api run
        import ui
        ok("console UI is the default again", isinstance(ui.current(), ui.ConsoleUI))
    return ok.done()


if __name__ == "__main__":
    sys.exit(main())
