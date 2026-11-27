"""26 Nov: what every screen shares – mouse wheel / touchpad scrolling and the Screen base class.

  widgets._on_wheel: a mouse notch (±120) and a touchpad's small steps (added up) scroll tables and text boxes;
  a table at its end hands the scroll on to the page around it; the widget under the pointer counts, not the
  focused one (a clicked drop-down); scrolling over a drop-down moves the page, never its value; an open
  drop-down's list (known to Tk only by name) scrolls. widgets.Screen: one
  title for message boxes (APP_NAME), ask / warn / need; every screen is a Screen.

  python tests\\test_window_common.py
"""
import importlib
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from helpers import Checks  # noqa: E402


class FakeScrollable:
    """Stands in for a Treeview / Text / Canvas: where it is (0–1) and what it was told to scroll."""

    def __init__(self, cls, first=0.0, last=0.5, master=None):
        self.cls, self.first, self.last, self.master, self.scrolled = cls, first, last, master, []

    def winfo_class(self):
        return self.cls

    def yview(self):
        return (self.first, self.last)

    xview = yview

    def yview_scroll(self, n, what):
        self.scrolled.append(n)

    xview_scroll = yview_scroll


class Event:
    def __init__(self, widget, delta):
        self.widget, self.delta, self.x_root, self.y_root = widget, delta, 0, 0


class FakeTk:
    """Tk's command line for widgets known only by name, and `winfo containing`."""

    def __init__(self, under="", known=None):
        self.under, self.known, self.calls = under, known or {}, []

    def call(self, *a):
        self.calls.append(a)
        if a[:2] == ("winfo", "containing"):
            return self.under
        if a[:2] == ("winfo", "class"):
            return "Listbox"
        if a[1:] == ("yview",):
            return "0.0 0.4"
        return ""

    def splitlist(self, s):
        return s.split()


def part_wheel(ok, w):
    t = FakeScrollable("Treeview")
    ok("mouse: one notch down = one row", w._on_wheel(Event(t, -120)) == "break" and t.scrolled == [1], t.scrolled)
    t = FakeScrollable("Treeview")
    for _ in range(4):
        w._on_wheel(Event(t, -12))
    ok("touchpad: small steps are kept, not dropped", t.scrolled == [])
    for _ in range(6):
        w._on_wheel(Event(t, -12))
    ok("touchpad: ten steps of 12 = one row", t.scrolled == [1], t.scrolled)
    t = FakeScrollable("Text", first=0.2)
    w._on_wheel(Event(t, 120))
    ok("text box: up one notch = 4 lines, as Tk's own", t.scrolled == [-4], t.scrolled)
    t = FakeScrollable("Treeview")
    w._on_wheel(Event(t, -120), True)
    ok("sideways (Shift + wheel / swipe) scrolls a table sideways", t.scrolled == [1], t.scrolled)

    page = w.ScrollPage.__new__(w.ScrollPage)
    page.canvas = FakeScrollable("Canvas", 0.0, 0.6)
    inner = FakeScrollable("Treeview", 0.5, 1.0, master=page)
    w._on_wheel(Event(inner, -120))
    ok("a table at its end hands the scroll to the page", inner.scrolled == [] and page.canvas.scrolled == [1],
       (inner.scrolled, page.canvas.scrolled))
    label = FakeScrollable("Label", master=page)
    w._on_wheel(Event(label, -120))
    ok("over a label on the page: the page scrolls", page.canvas.scrolled == [1, 1], page.canvas.scrolled)
    page.canvas.last = 1.0
    w._on_wheel(Event(label, -120))
    ok("a page that fits doesn't move", page.canvas.scrolled == [1, 1])
    box = FakeScrollable("TCombobox", master=page)
    page.canvas.last = 0.6
    ok("over a drop-down: the page scrolls, the drop-down's own wheel is stopped",
       w._on_wheel(Event(box, -120)) == "break" and page.canvas.scrolled == [1, 1, 1], page.canvas.scrolled)
    # the wheel handed to a focused (clicked) drop-down while the pointer is over a label on the page
    box.tk = FakeTk(under=".page.label")
    box.nametowidget = lambda name: {".page.label": label}[name]
    w._on_wheel(Event(box, -120))
    ok("focus on a drop-down, pointer over the page: the page scrolls", page.canvas.scrolled == [1, 1, 1, 1],
       page.canvas.scrolled)
    # an open drop-down's list: Python has no object for it, Tk has its name
    w._root = type("R", (), {"tk": FakeTk()})()
    box.tk = FakeTk(under=".box.popdown.f.l")
    box.nametowidget = lambda name: {}[name]
    w._on_wheel(Event(box, -120))
    ok("an open drop-down's list scrolls (by name)", ((".box.popdown.f.l", "yview", "scroll", 4, "units")
                                                   in w._root.tk.calls), w._root.tk.calls)


def part_screen(ok, w):
    import tkinter.messagebox as mb
    asked = []
    real_ask, real_warn = mb.askyesno, mb.showwarning
    mb.askyesno = lambda *a, **k: asked.append((a, k)) or True
    mb.showwarning = lambda *a, **k: asked.append((a, k))
    try:
        s = w.Screen.__new__(w.Screen)
        infos = []
        s.app = type("A", (), {"info": lambda self, t: infos.append(t)})()
        ok("ask: Yes/No with the window's title, the screen as parent, extra options passed on",
           s.ask("Q?", icon="warning") is True and asked[-1][0] == (w.APP_NAME, "Q?")
           and asked[-1][1].get("icon") == "warning" and asked[-1][1].get("parent") is s, asked[-1:])
        s.warn("W")
        ok("warn: a warning with the window's title", asked[-1][0] == (w.APP_NAME, "W"))
        ok("need: a row passes", s.need({"id": 1}) == {"id": 1} and not infos)
        ok("need: no row → a note, None", s.need(None, "Pick one.") is None and infos == ["Pick one."], infos)
    finally:
        mb.askyesno, mb.showwarning = real_ask, real_warn
    names = []
    for m in ("advanced", "new_category", "new_project", "products", "rank", "requirements", "review", "start"):
        mod = importlib.import_module(f"gui.screens.{m}")
        names += [c for n, c in vars(mod).items() if n.endswith("Screen") and isinstance(c, type)
                  and c.__module__ == mod.__name__]
    ok("every screen is a Screen", len(names) == 8 and all(issubclass(c, w.Screen) for c in names), names)
    ok("one title for message boxes", w.APP_NAME == "Compliance Agent")


def main() -> int:
    ok = Checks()
    try:
        import tkinter  # noqa: F401
    except ImportError:
        import test_gui_logic as tg
        tg.fake_tkinter()
    w = importlib.import_module("gui.widgets")
    part_wheel(ok, w)
    part_screen(ok, w)
    return ok.done()


if __name__ == "__main__":
    sys.exit(main())
