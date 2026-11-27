"""Small Tk building blocks: the log pane, a sortable table (tick boxes, cell editing – one editor box at a
time, 18 Nov), coloured tags, panels, a text dialog.
"""
import tkinter as tk
from tkinter import font as tkfont
from tkinter import messagebox, ttk

from gui import model

# Colours of the preview (plain Windows look)
BG, PANEL, SIDE, LINE = "#f3f3f3", "#ffffff", "#e9e9e9", "#d0d0d0"
APP_NAME = "Compliance Agent"  # the title of every message box
BLUE, MUTED, TEXT = "#0b5cad", "#5c5c5c", "#1f1f1f"
FAIL_FG = "#a3221b"
CHANGED_BG = "#fff1b8"  # rows changed but not saved yet (19 Nov)
SCALE = 1.0  # set by the window from the display's DPI (Windows scaling 125 %, 150 % …)


def px(n: float) -> int:
    """A size in pixels at 100 % scaling → pixels on this display."""
    return int(round(n * SCALE))
TAG_COLOURS = {model.GOOD: ("#e3f2e6", "#1d6431"), model.WARN: ("#fff0d6", "#7a4300"),
               model.FAIL: ("#fde7e5", "#a3221b"), model.PLAIN: ("#ececec", "#333333")}


def tag(parent, text: str, kind: str = model.PLAIN) -> tk.Label:
    bg, fg = TAG_COLOURS.get(kind, TAG_COLOURS[model.PLAIN])
    return tk.Label(parent, text=text, bg=bg, fg=fg, font=("Segoe UI", 9, "bold"), padx=8, pady=1)


def heading(parent, text: str, size: int = 12, bg: str = PANEL) -> tk.Label:
    return tk.Label(parent, text=text, bg=bg, fg=TEXT, font=("Segoe UI", size, "bold"), anchor="w")


def muted(parent, text: str, bg: str = PANEL, wrap: int = 0) -> tk.Label:
    return tk.Label(parent, text=text, bg=bg, fg=MUTED, font=("Segoe UI", 9), anchor="w", justify="left",
                    wraplength=px(wrap))


class Screen(tk.Frame):
    """Base of every screen (refactor, 26 Nov): the grey page, `self.app`, and the window's own Yes/No and
    messages. messagebox is looked up at call time, so the tests' stand-ins for it still apply."""

    def __init__(self, parent, app):
        super().__init__(parent, bg=BG)
        self.app = app

    def ask(self, question: str, **kw) -> bool:
        """Yes/No; kw as messagebox takes them (icon="warning", default="no")."""
        return messagebox.askyesno(APP_NAME, question, parent=self, **kw)

    def warn(self, text: str, **kw):
        messagebox.showwarning(APP_NAME, text, parent=self, **kw)

    def open_master(self):
        """The category's master in Excel (Products, Review → Library)."""
        from common import resolve_category
        try:
            self.app.open_path(resolve_category(self.app.cfg, self.app.category)["workbook"])
        except Exception as e:  # noqa: BLE001 – no category yet
            self.app.info(str(e))

    def need(self, row, text: str = "Select a row first."):
        """The row, or None after telling the person to select one."""
        if not row:
            self.app.info(text)
        return row


class Panel(tk.Frame):
    """White box with a thin border, like the preview's panels."""

    def __init__(self, parent, **kw):
        super().__init__(parent, bg=PANEL, highlightbackground=LINE, highlightthickness=1, padx=14, pady=12, **kw)


class ScrollPage(tk.Frame):
    """A page that scrolls up and down when the window is too short for it (26 Nov, user: the Advanced page's
    lower panels were squeezed and cut off when the run log was dragged taller). Put the content in `.body`: it
    fills the visible height when there is room, and keeps its natural height – with a scrollbar – when there
    isn't. The mouse wheel scrolls the page, except over a table or text box (they scroll themselves)."""

    def __init__(self, parent, bg=BG):
        super().__init__(parent, bg=bg)
        self.canvas = tk.Canvas(self, bg=bg, highlightthickness=0, bd=0)
        vsb = ttk.Scrollbar(self, orient="vertical", command=self.canvas.yview)
        self.canvas.configure(yscrollcommand=vsb.set)
        vsb.pack(side="right", fill="y")
        self.canvas.pack(side="left", fill="both", expand=True)
        self.body = tk.Frame(self.canvas, bg=bg)
        self._win = self.canvas.create_window(0, 0, window=self.body, anchor="nw")
        self.body.bind("<Configure>", lambda e: self._fit())
        self.canvas.bind("<Configure>", lambda e: self._fit())

    def _fit(self):
        w, h = self.canvas.winfo_width(), self.canvas.winfo_height()
        full = max(h, self.body.winfo_reqheight())
        self.canvas.itemconfigure(self._win, width=w, height=full)
        self.canvas.configure(scrollregion=(0, 0, w, full))


# ---- mouse wheel and laptop touchpads (26 Nov, user: the touchpad scrolled nothing, e.g. the AI cost table)
# A mouse wheel sends ±120 per notch; a touchpad sends many small steps (e.g. ±10). Tk 8.6's own bindings divide by
# 120 and round, so a touchpad's steps came to nothing. Here the steps are added up per widget instead. A table or
# text box at its end hands the scroll on to the page around it (Advanced).
# 26 Nov (user): after clicking a drop-down, the wheel went on to it instead of the page – Tk on Windows can hand the
# wheel to the focused widget. So the widget under the pointer is looked up, and scrolling never changes a
# drop-down's value (it scrolls the page instead). An open drop-down list still scrolls.
WHEEL_UNITS = {"Treeview": 1, "Listbox": 4, "Text": 4, "Canvas": 1}  # units per notch – Tk's own amounts
_wheel_rest: dict = {}
_root = None  # the main window (install_wheel) – for widgets Python only knows by name (a drop-down's list)


def _call(w, *args):
    """A Tk command on a widget given as an object, or as a name (a drop-down's list has no Python object)."""
    return _root.tk.call(str(w), *args)


def _class(w) -> str:
    return w.winfo_class() if not isinstance(w, str) else str(_root.tk.call("winfo", "class", w))


def _can_scroll(widget, delta, horizontal=False) -> bool:
    if isinstance(widget, str):
        first, last = (float(x) for x in _root.tk.splitlist(_call(widget, "xview" if horizontal else "yview")))
    else:
        first, last = (widget.xview() if horizontal else widget.yview())
    return first > 0 if delta > 0 else last < 1


def _wheel_scroll(widget, delta, horizontal=False):
    key = (str(widget), horizontal)
    total = _wheel_rest.get(key, 0) - int(delta) * WHEEL_UNITS.get(_class(widget), 1)  # whole numbers: exact
    n = abs(total) // 120 * (1 if total > 0 else -1)
    _wheel_rest[key] = total - n * 120
    if n:
        if isinstance(widget, str):
            _call(widget, "xview" if horizontal else "yview", "scroll", n, "units")
        else:
            (widget.xview_scroll if horizontal else widget.yview_scroll)(n, "units")


def _page_of(w):
    while w is not None and not isinstance(w, ScrollPage):
        w = getattr(w, "master", None)
    return w


def _under_pointer(e):
    """The widget under the pointer – Tk may have handed the wheel to the focused one. A name (str) for widgets
    Python doesn't know."""
    try:
        name = e.widget.tk.call("winfo", "containing", "-displayof", e.widget, e.x_root, e.y_root) \
            if not isinstance(e.widget, str) else ""
    except (AttributeError, tk.TclError):
        name = ""
    if not name:
        return e.widget
    try:
        return e.widget.nametowidget(str(name))
    except (KeyError, AttributeError, tk.TclError):
        return str(name)


def _on_wheel(e, horizontal=False):
    w = _under_pointer(e)
    try:
        cls = _class(w)
        if cls in ("Treeview", "Listbox", "Text") and _can_scroll(w, e.delta, horizontal):
            _wheel_scroll(w, e.delta, horizontal)
            return "break"
        page = None if horizontal else _page_of(w if not isinstance(w, str) else None)
        if page is not None and _can_scroll(page.canvas, e.delta):
            _wheel_scroll(page.canvas, e.delta)
    except tk.TclError:
        return None
    return "break"


def install_wheel(root):
    """Once, on the main window: tables, lists, text boxes and scrolling pages take both a mouse wheel and a
    touchpad (Shift + wheel, or a sideways swipe, scrolls a table sideways); a drop-down's value never changes
    by scrolling over it."""
    global _root
    _root = root
    for cls in ("Treeview", "Listbox", "Text", "TCombobox"):
        root.bind_class(cls, "<MouseWheel>", _on_wheel)
        root.bind_class(cls, "<Shift-MouseWheel>", lambda e: _on_wheel(e, True))
    root.bind_all("<MouseWheel>", _on_wheel, add="+")


class LogPane(tk.Frame):
    """Read-only, scrolling run log (monospace)."""

    def __init__(self, parent, height: int = 6):
        super().__init__(parent, bg=PANEL)
        self.text = tk.Text(self, height=height, wrap="word", font=("Consolas", 9), bg=PANEL, fg="#333333",
                            relief="flat", borderwidth=0, padx=10, pady=6, state="disabled")
        sb = ttk.Scrollbar(self, orient="vertical", command=self.text.yview)
        self.text.configure(yscrollcommand=sb.set)
        self.text.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")
        self.text.tag_configure("error", foreground="#a3221b")
        self.text.tag_configure("note", foreground=BLUE)

    def add(self, text: str, end: str = "\n", style: str | None = None):
        at_bottom = self.text.yview()[1] >= 0.999
        self.text.configure(state="normal")
        self.text.insert("end", text + end, (style,) if style else ())
        lines = int(self.text.index("end-1c").split(".")[0])
        if lines > 5000:  # keep the widget fast on long runs
            self.text.delete("1.0", f"{lines - 4000}.0")
        self.text.configure(state="disabled")
        if at_bottom:
            self.text.see("end")

    def clear(self):
        self.text.configure(state="normal")
        self.text.delete("1.0", "end")
        self.text.configure(state="disabled")


TICK = "_tick"
TICKS = {True: "☑", False: "☐"}


class Tooltip:
    """Shows `text` in a small box while the mouse is over the widget (e.g. the full project name)."""

    def __init__(self, widget, text: str = ""):
        self.widget, self.text, self.tip = widget, text, None
        widget.bind("<Enter>", self.show, add="+")
        widget.bind("<Leave>", self.hide, add="+")

    def show(self, _event=None):
        if not self.text or self.tip:
            return
        x = self.widget.winfo_rootx()
        y = self.widget.winfo_rooty() + self.widget.winfo_height() + 2
        self.tip = tk.Toplevel(self.widget)
        self.tip.wm_overrideredirect(True)
        tk.Label(self.tip, text=self.text, bg="#ffffe1", fg=TEXT, relief="solid", borderwidth=1, padx=6, pady=3,
                 font=("Segoe UI", 9), justify="left", wraplength=px(600)).pack()
        self.tip.update_idletasks()
        sw = self.widget.winfo_screenwidth()
        x = min(x, sw - self.tip.winfo_reqwidth() - 8)
        self.tip.wm_geometry(f"+{max(0, x)}+{y}")

    def hide(self, _event=None):
        if self.tip:
            self.tip.destroy()
            self.tip = None


class Table(tk.Frame):
    """ttk.Treeview with columns, a scrollbar, click-to-sort headers and row callbacks.

    columns: [(key, heading, width, anchor)]; rows: dicts with an "id" key plus the column keys.
    sort_by maps a column to the field to sort on (e.g. a formatted date → the datetime)."""

    def __init__(self, parent, columns, height: int = 6, sort_by: dict | None = None, on_select=None,
                 on_open=None, tags: dict | None = None, stretch: str | None = None, on_toggle=None,
                 editors: dict | None = None, on_edit=None, selectmode: str = "browse", filter_keys=(),
                 tick_label: str = "✓", header_tips: dict | None = None, on_edit_row=None):
        """stretch: the one column that takes the extra width when the window grows (the others keep theirs –
        less work per resize step). on_toggle(row): adds a tick-box column (click it, or press Space).
        editors {column: ["choice", …] (a drop-down) or None (typed text)}: clicking such a cell opens one editor
        box over it; Enter / choosing / leaving the box calls on_edit(row, column, value), Esc cancels.
        selectmode "extended": Shift / Ctrl-click select several rows (selected_all()).
        filter_keys: drop-down columns you can type in to narrow the list (19 Nov); only a label from the list is
        taken. Every drop-down opens as wide as its longest label.
        tick_label: the tick column's heading – say what a tick does ("Done", "Apply", "Compare"; 23 Nov).
        header_tips {column: text}: shown while the mouse is over that heading (23 Nov).
        on_edit_row(row): double-click opens the row's Edit form (23 Nov) – cell editing stays as a shortcut."""
        super().__init__(parent, bg=PANEL)
        self.on_toggle = on_toggle
        self.editors, self.on_edit, self.editor = editors or {}, on_edit, None
        self.filter_keys = set(filter_keys)
        self.on_edit_row = on_edit_row
        if on_toggle:
            columns = [(TICK, tick_label, max(34, 9 * len(tick_label) + 14), "center")] + list(columns)
        self.columns, self.sort_by, self.on_select, self.on_open = columns, sort_by or {}, on_select, on_open
        self.rows: list[dict] = []
        self.sorted_on: tuple[str, bool] | None = None
        keys = [c[0] for c in columns]
        stretch = stretch or keys[-1]
        self.tree = ttk.Treeview(self, columns=keys, show="headings", height=height, selectmode=selectmode)
        for key, head, width, anchor in columns:
            self.tree.heading(key, text=head, anchor=anchor, command=lambda k=key: self.sort(k))
            # 24 Nov: columns keep their width (minwidth) – a narrow window scrolls sideways instead of squeezing them
            self.tree.column(key, width=px(width), minwidth=px(width) if key != stretch else px(min(width, 120)),
                             anchor=anchor, stretch=key == stretch)
        for name, colour in (tags or {}).items():
            self.tree.tag_configure(name, foreground=colour)
        self.tree.tag_configure("changed", background=CHANGED_BG)
        sb = ttk.Scrollbar(self, orient="vertical", command=self.tree.yview)
        self.xsb = ttk.Scrollbar(self, orient="horizontal", command=self._xview)  # 24 Nov (user)
        self.tree.configure(yscrollcommand=sb.set, xscrollcommand=self._xset)
        self.xsb.pack(side="bottom", fill="x")
        self.tree.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")
        self._xshown = True
        self.tree.bind("<<TreeviewSelect>>", lambda e: self.on_select and self.on_select(self.selected()))
        self.tree.bind("<Double-1>", self._double)
        self.tree.bind("<Return>", lambda e: self.on_open and self.selected() and self.on_open(self.selected()))
        if on_toggle or self.editors:
            self.tree.bind("<Button-1>", self._click, add="+")
        if on_toggle:
            self.tree.bind("<space>", lambda e: self._toggle(self.selected()))
        self.header_tips = dict(header_tips or {})
        if on_toggle and TICK not in self.header_tips:
            self.header_tips[TICK] = f"Tick = {tick_label}. Click the box, or select rows and press Space."
        self._htip = None
        if self.header_tips:
            self.tree.bind("<Motion>", self._heading_tip, add="+")
            self.tree.bind("<Leave>", lambda e: self._hide_htip(), add="+")
        for ev in ("<MouseWheel>", "<Configure>"):  # an editor box would stay behind when the rows move
            self.tree.bind(ev, lambda e: self.end_edit(), add="+")
        sb.configure(command=lambda *a: (self.end_edit(), self.tree.yview(*a)))

    def _cell(self, event):
        """(row, column key) under the mouse, or (None, None)."""
        if self.tree.identify_region(event.x, event.y) != "cell":
            return None, None
        col = self.tree.identify_column(event.x)
        try:
            key = self.columns[int(str(col).lstrip("#")) - 1][0]
        except (ValueError, IndexError):
            return None, None
        iid = self.tree.identify_row(event.y)
        return next((r for r in self.rows if str(r["id"]) == iid), None), key

    def _click(self, event):
        row, key = self._cell(event)
        if row is None:
            return
        if key == TICK and self.on_toggle:
            self._toggle(row)
        elif key in self.editors:
            if self.on_edit_row:  # wait out a double-click (→ the form) before opening the box over the cell
                self._cancel_pending()
                self._pending = self.after(330, lambda: self.begin_edit(row, key))
            else:
                self.after_idle(lambda: self.begin_edit(row, key))

    def _cancel_pending(self):
        p = getattr(self, "_pending", None)
        self._pending = None
        if p:
            try:
                self.after_cancel(p)
            except (tk.TclError, ValueError):
                pass

    def _double(self, event):
        row, key = self._cell(event)
        if key == TICK:
            return
        if self.on_edit_row and row is not None:  # 23 Nov: the Edit form, wherever the row is double-clicked
            self._cancel_pending()
            self.end_edit()
            self.after_idle(lambda: self.on_edit_row(row))
            return
        if key in self.editors:
            return
        if self.on_open and self.selected():
            self.on_open(self.selected())

    def _xview(self, *args):
        self.end_edit()  # an editor box would stay where the cell was
        self.tree.xview(*args)

    def _xset(self, first, last):
        """Horizontal scrollbar: shown only while the columns are wider than the table."""
        self.xsb.set(first, last)
        need = not (float(first) <= 0.0 and float(last) >= 1.0)
        if need != self._xshown:
            self._xshown = need
            if need:
                self.xsb.pack(side="bottom", fill="x", before=self.tree)
            else:
                self.xsb.pack_forget()

    # ---- heading tips (23 Nov)
    def _heading_tip(self, event):
        try:
            if self.tree.identify_region(event.x, event.y) != "heading":
                self._hide_htip()
                return
            key = self.columns[int(str(self.tree.identify_column(event.x)).lstrip("#")) - 1][0]
        except (ValueError, IndexError, tk.TclError):
            return
        text = self.header_tips.get(key, "")
        if self._htip and self._htip[0] == key:
            return
        self._hide_htip()
        if not text:
            return
        tip = tk.Toplevel(self.tree)
        tip.wm_overrideredirect(True)
        tk.Label(tip, text=text, bg="#ffffe1", fg=TEXT, relief="solid", borderwidth=1, padx=6, pady=3,
                 font=("Segoe UI", 9), justify="left", wraplength=px(420)).pack()
        tip.wm_geometry(f"+{self.tree.winfo_rootx() + event.x + 12}+{self.tree.winfo_rooty() + event.y + 18}")
        self._htip = (key, tip)

    def _hide_htip(self):
        if self._htip:
            try:
                self._htip[1].destroy()
            except tk.TclError:
                pass
            self._htip = None

    # ---- one editor box over a cell
    def begin_edit(self, row: dict, key: str):
        self.end_edit()
        iid = str(row["id"])
        if not self.tree.exists(iid):
            return
        self.tree.see(iid)
        box = self.tree.bbox(iid, key)
        try:
            x, y, w, h = box  # "" when the cell isn't on screen (yet)
        except (TypeError, ValueError):
            return
        choices = self.editors[key]
        current = "" if row.get(key) is None else str(row.get(key))
        if choices is not None:
            typed = key in self.filter_keys
            e = ttk.Combobox(self.tree, values=list(choices), state="normal" if typed else "readonly",
                             style=self._wide_style(choices, max(w, px(90))))
            e.set(current)
            e.bind("<<ComboboxSelected>>", lambda _e: self._commit())
            if typed:
                e.select_range(0, "end")
                e.bind("<KeyRelease>", lambda ev: self._narrow(ev, e, list(choices)))
                e.bind("<Return>", lambda _e: self._commit() or "break")
        else:
            e = ttk.Entry(self.tree)
            e.insert(0, current)
            e.select_range(0, "end")
            e.bind("<Return>", lambda _e: self._commit())
            e.bind("<FocusOut>", lambda _e: self._commit())
        e.bind("<Escape>", lambda _e: self.end_edit())
        e.place(x=x, y=y, width=max(w, px(90)), height=h)
        e.focus_set()
        self.editor = (e, row, key)

    def _wide_style(self, choices, cell_width: int) -> str:
        """A combobox style whose list opens as wide as the longest label (ttk's postoffset adds width)."""
        try:
            f = tkfont.nametofont("TkDefaultFont")
            need = max((f.measure(str(c)) for c in choices), default=0) + px(36)
            style = ttk.Style(self)
            style.configure("Wide.TCombobox", postoffset=(0, 0, max(0, int(need) - int(cell_width)), 0))
            return "Wide.TCombobox"
        except (tk.TclError, TypeError, ValueError):
            return "TCombobox"

    def _narrow(self, event, e, choices):
        """Typing in a drop-down cell: the list keeps only the labels with every typed word."""
        if event.keysym in ("Up", "Down", "Return", "Escape", "Tab", "Left", "Right", "Home", "End", "Shift_L",
                            "Shift_R", "Control_L", "Control_R"):
            return
        left = model.filter_choices(choices, e.get())
        e.configure(values=left or choices)

    def _commit(self):
        if not self.editor:
            return
        e, row, key = self.editor
        value = e.get()
        if key in self.filter_keys:
            value = model.pick_choice(list(self.editors[key]), value)
            if value is None:  # not one label of the list: stay in the box, show what's left
                try:
                    self.bell()
                    e.event_generate("<Down>")
                except tk.TclError:
                    pass
                return
        self.end_edit()
        if self.on_edit and value != ("" if row.get(key) is None else str(row.get(key))):
            self.on_edit(row, key, value)

    def end_edit(self):
        if self.editor:
            e = self.editor[0]
            self.editor = None
            try:
                e.destroy()
            except tk.TclError:
                pass

    def update_row(self, row: dict):
        """Show one row's new values (and its colour tag) without rebuilding the table."""
        iid = str(row["id"])
        if self.tree.exists(iid):
            self.tree.item(iid, values=self._values(row))
            if getattr(self, "row_tag", None):
                t = self.row_tag(row)
                self.tree.item(iid, tags=(t,) if t else ())

    def refresh_all(self):
        for r in self.rows:
            self.update_row(r)

    def _toggle(self, row):
        if row is None:
            return
        row[TICK] = not row.get(TICK)
        self.tree.set(str(row["id"]), TICK, TICKS[row[TICK]])
        self.on_toggle(row)

    def refresh_ticks(self):
        """Show the rows' current tick state (after Select all / none) without rebuilding the table."""
        for r in self.rows:
            if self.tree.exists(str(r["id"])):
                self.tree.set(str(r["id"]), TICK, TICKS[bool(r.get(TICK))])

    def set_rows(self, rows: list[dict], row_tag=None):
        """row_tag(row) → a tag name configured in `tags` (colour), or None."""
        keep = self.selected()
        self.rows, self.row_tag = list(rows), row_tag
        if self.sorted_on:
            self.rows = model.sort_rows(self.rows, self.sorted_on[0], self.sorted_on[1], self.sort_by)
        self._fill(keep["id"] if keep else None)

    def _values(self, r: dict) -> list:
        return [TICKS[bool(r.get(TICK))] if c[0] == TICK else ("" if r.get(c[0]) is None else r.get(c[0]))
                for c in self.columns]

    def _fill(self, select_id=None):
        self.end_edit()
        self.tree.delete(*self.tree.get_children())
        for r in self.rows:
            vals = self._values(r)
            t = self.row_tag(r) if getattr(self, "row_tag", None) else None
            self.tree.insert("", "end", iid=str(r["id"]), values=vals, tags=(t,) if t else ())
        if select_id is not None and self.tree.exists(str(select_id)):
            self.tree.selection_set(str(select_id))
            self.tree.see(str(select_id))

    def set_heading(self, key: str, text: str):
        self.columns = [(k, text if k == key else h, w, a) for k, h, w, a in self.columns]
        self.tree.heading(key, text=text)

    def sort(self, key: str):
        desc = bool(self.sorted_on and self.sorted_on[0] == key and not self.sorted_on[1])
        self.sorted_on = (key, desc)
        self.rows = model.sort_rows(self.rows, key, desc, self.sort_by)
        for k, head, _, anchor in self.columns:
            arrow = (" ▼" if desc else " ▲") if k == key else ""
            self.tree.heading(k, text=head + arrow)
        keep = self.selected()
        self._fill(keep["id"] if keep else None)

    def selected(self) -> dict | None:
        sel = self.tree.selection()
        if not sel:
            return None
        return next((r for r in self.rows if str(r["id"]) == sel[0]), None)

    def selected_all(self) -> list[dict]:
        sel = set(self.tree.selection() or ())
        return [r for r in self.rows if str(r["id"]) in sel]

    def select_ids(self, ids):
        ids = [str(i) for i in ids if self.tree.exists(str(i))]
        if ids:
            self.tree.selection_set(ids)


def modal(win):
    """Centre the dialog over the main window, bring it to the front, and keep clicks in it until it closes
    (a grab before the window is shown fails in Tk – wait first)."""
    try:
        top = win.master.winfo_toplevel()
        win.update_idletasks()
        w, h = win.winfo_reqwidth(), win.winfo_reqheight()
        x = top.winfo_rootx() + max(0, (top.winfo_width() - w) // 2)
        y = top.winfo_rooty() + max(0, (top.winfo_height() - h) // 3)
        win.geometry(f"+{x}+{y}")
        win.lift()
        win.focus_force()
        win.wait_visibility()
        win.grab_set()
    except (tk.TclError, TypeError, ValueError):
        pass


class ProjectOfferDialog(tk.Toplevel):
    """Stage 7 (user, 23 Nov): once a new category's Library is reviewed, offer a project from the client
    requirements given when it was set up. Not blocking: on_create(document, name, prepared_by) is called by
    *Create project*; *Not now* just closes."""

    def __init__(self, parent, docs: list[dict], prepared_by: str, on_create):
        super().__init__(parent)
        self.title("Create a project from these requirements?")
        self.transient(parent)
        self.configure(bg=PANEL, padx=16, pady=14)
        self.docs, self.on_create = docs, on_create
        heading(self, "The Library is reviewed – create a project?").pack(anchor="w")
        muted(self, "The client requirements you gave for this category can become a project now: one AI call (the "
                    "top bar's model) maps them to the Library, as New project does. You can also do it later from "
                    "New project.", wrap=520).pack(anchor="w", pady=(4, 10))
        g = tk.Frame(self, bg=PANEL)
        g.pack(fill="x")
        g.columnconfigure(1, weight=1)
        self.doc = tk.StringVar(value=docs[0]["name"] if docs else "")
        self.name = tk.StringVar(value=project_name_for(self.doc.get()))
        self.prepared = tk.StringVar(value=prepared_by or "")
        tk.Label(g, text="Requirements", bg=PANEL).grid(row=0, column=0, sticky="w", pady=3)
        box = ttk.Combobox(g, textvariable=self.doc, values=[d["name"] for d in docs], state="readonly", width=48)
        box.grid(row=0, column=1, sticky="we", padx=(8, 0), pady=3)
        box.bind("<<ComboboxSelected>>", lambda e: self.name.set(project_name_for(self.doc.get())))
        tk.Label(g, text="Project name", bg=PANEL).grid(row=1, column=0, sticky="w", pady=3)
        ttk.Entry(g, textvariable=self.name, width=50).grid(row=1, column=1, sticky="we", padx=(8, 0), pady=3)
        tk.Label(g, text="Prepared by", bg=PANEL).grid(row=2, column=0, sticky="w", pady=3)
        ttk.Entry(g, textvariable=self.prepared, width=50).grid(row=2, column=1, sticky="we", padx=(8, 0), pady=3)
        btns = tk.Frame(self, bg=PANEL)
        btns.pack(fill="x", pady=(12, 0))
        ttk.Button(btns, text="Not now", command=self.destroy).pack(side="right")
        ttk.Button(btns, text="Create project", command=self._create).pack(side="right", padx=(0, 8))
        self.bind("<Escape>", lambda e: self.destroy())
        modal(self)

    def _create(self):
        doc = next((d for d in self.docs if d["name"] == self.doc.get()), None)
        if doc:
            self.on_create(doc, self.name.get().strip() or project_name_for(doc["name"]), self.prepared.get().strip())
        self.destroy()


def project_name_for(document: str) -> str:
    """"Document camera - typed requirements" → "Document camera"; a PDF's name stays."""
    suffix = " - typed requirements"
    return document[: -len(suffix)] if document.endswith(suffix) else document


class SaveBar(tk.Frame):
    """One bar per tab (23 Nov): "n changes not saved" (yellow while there are any) · Discard · Save.
    set(n, text) – text replaces the count line (e.g. "3 of 9 rows ticked Done")."""

    def __init__(self, parent, save_text: str, on_save, on_discard, bg: str = PANEL):
        super().__init__(parent, bg=bg)
        self.label = tk.Label(self, text="", bg=bg, fg=MUTED, anchor="w", padx=8, pady=3)
        self.label.pack(side="left", fill="x", expand=True)
        self.save_btn = ttk.Button(self, text=save_text, command=on_save, state="disabled")
        self.save_btn.pack(side="right")
        self.discard_btn = ttk.Button(self, text="Discard changes", command=on_discard, state="disabled")
        self.discard_btn.pack(side="right", padx=(0, 6))
        self.bg = bg

    def set(self, n: int, text: str = "", can_save: bool | None = None):
        line = text or (f"{n} change(s) not saved" if n else "No changes")
        self.label.configure(text=line + ("  – yellow rows" if n else ""), bg=CHANGED_BG if n else self.bg,
                             fg="#5c4a00" if n else MUTED)
        self.save_btn.configure(state="normal" if (n if can_save is None else can_save) else "disabled")
        self.discard_btn.configure(state="normal" if n else "disabled")


def vpane(parent):
    """A vertical split the person can drag (23 Nov: "cannot resize … certain things")."""
    return ttk.PanedWindow(parent, orient="vertical")


def table_pane(parent):
    """A table above, the selected row's details below, the line between them to drag (Review's tabs).
    Returns (the frame for the table, the details label)."""
    pane = vpane(parent)
    pane.pack(fill="both", expand=True)
    top, low = tk.Frame(pane, bg=PANEL), tk.Frame(pane, bg=PANEL)
    detail = muted(low, "", wrap=900)
    detail.configure(height=4, anchor="nw")  # room for the details – drag the line above for more
    detail.pack(fill="both", expand=True, pady=(6, 0))
    pane.add(top, weight=4)
    pane.add(low, weight=1)
    return top, detail


class EditRowDialog(tk.Toplevel):
    """The Edit form for one table row (23 Nov): what the row is and what to type at the top (note), then one
    labelled field per editable value – a drop-down, a drop-down you can type in to narrow it (filter), a text box,
    or read-only – each with a hint. OK calls on_ok({key: value} of the fields that changed); nothing is saved
    to a file until the tab's Save. Not blocking.

    fields: [{"key", "label", "value", "choices" (list → drop-down) , "filter" (bool), "readonly" (bool), "hint"}]"""

    def __init__(self, parent, title: str, note: str, fields: list[dict], on_ok, ok_text: str = "OK"):
        super().__init__(parent)
        self.title(title)
        self.transient(parent)
        self.configure(bg=PANEL, padx=16, pady=14)
        self.fields, self.on_ok, self.vars = fields, on_ok, {}
        if note:
            tk.Label(self, text=note, bg="#f7f9fc", fg=TEXT, anchor="w", justify="left", wraplength=px(560),
                     padx=10, pady=8, highlightbackground=LINE, highlightthickness=1).pack(fill="x", pady=(0, 10))
        g = tk.Frame(self, bg=PANEL)
        g.pack(fill="x")
        g.columnconfigure(1, weight=1)
        first = None
        for i, f in enumerate(fields):
            tk.Label(g, text=f["label"], bg=PANEL, font=("Segoe UI", 9, "bold")).grid(row=2 * i, column=0, sticky="nw",
                                                                                     pady=(6, 0))
            var = tk.StringVar(value="" if f.get("value") is None else str(f.get("value")))
            self.vars[f["key"]] = var
            if f.get("readonly"):
                w = tk.Label(g, textvariable=var, bg=PANEL, anchor="w")
            elif f.get("choices") is not None:
                typed = bool(f.get("filter"))
                w = ttk.Combobox(g, textvariable=var, values=list(f["choices"]), width=56,
                                 state="normal" if typed else "readonly")
                if typed:
                    w.bind("<KeyRelease>", lambda ev, w=w, c=list(f["choices"]): self._narrow(ev, w, c))
            else:
                w = ttk.Entry(g, textvariable=var, width=58)
            w.grid(row=2 * i, column=1, sticky="we", padx=(10, 0), pady=(6, 0))
            if first is None and not f.get("readonly"):
                first = w
            if f.get("hint"):
                muted(g, f["hint"], wrap=470).grid(row=2 * i + 1, column=1, sticky="w", padx=(10, 0))
        self.msg = tk.Label(self, text="", bg=PANEL, fg=FAIL_FG, anchor="w", justify="left", wraplength=px(560))
        self.msg.pack(fill="x", pady=(8, 0))
        btns = tk.Frame(self, bg=PANEL)
        btns.pack(fill="x", pady=(8, 0))
        ttk.Button(btns, text="Cancel", command=self.destroy).pack(side="right")
        ttk.Button(btns, text=ok_text, command=self._ok).pack(side="right", padx=(0, 8))
        muted(btns, "Not saved yet – the tab's Save button writes it.").pack(side="left")
        self.bind("<Escape>", lambda e: self.destroy())
        if first is not None:
            try:
                first.focus_set()
            except tk.TclError:
                pass
        modal(self)

    def _narrow(self, event, w, choices):
        if event.keysym in ("Up", "Down", "Return", "Escape", "Tab"):
            return
        w.configure(values=model.filter_choices(choices, w.get()) or choices)

    def values(self) -> dict:
        return {k: v.get() for k, v in self.vars.items()}

    def _ok(self):
        out, bad = {}, []
        for f in self.fields:
            if f.get("readonly"):
                continue
            v = self.vars[f["key"]].get().strip()
            if f.get("filter") and v:
                picked = model.pick_choice(list(f["choices"]), v)
                if picked is None:
                    bad.append(f"{f['label']}: pick one entry of the list (type a few letters to narrow it).")
                    continue
                v = picked
            if v != ("" if f.get("value") is None else str(f.get("value")).strip()):
                out[f["key"]] = v
        if bad:
            self.msg.configure(text="\n".join(bad))
            return
        self.destroy()
        self.on_ok(out)


class TaskModelsDialog(tk.Toplevel):
    """Settings → AI model per task… (24 Nov, user): one drop-down per task; "Same as the top bar" keeps the
    top bar's choice (the simple default). on_ok({task: {"profile", "model"} or None})."""

    def __init__(self, parent, choices: list[dict], overrides: dict, on_ok):
        super().__init__(parent)
        self.title("AI model per task")
        self.transient(parent)
        self.configure(bg=PANEL, padx=16, pady=14)
        self.choices, self.on_ok, self.vars = choices, on_ok, {}
        heading(self, "AI model per task").pack(anchor="w")
        muted(self, "Leave a task on \"Same as the top bar\" unless it needs another model – e.g. a cloud model for "
                    "client requirements and a local one for datasheets. Local models are not validated.",
              wrap=560).pack(anchor="w", pady=(4, 10))
        g = tk.Frame(self, bg=PANEL)
        g.pack(fill="x")
        g.columnconfigure(1, weight=1)
        for i, (task, name, what) in enumerate(model.TASKS):
            tk.Label(g, text=name, bg=PANEL, font=("Segoe UI", 9, "bold")).grid(row=2 * i, column=0, sticky="w",
                                                                               pady=(6, 0))
            var = tk.StringVar(value=model.task_label_for(task, overrides, choices))
            self.vars[task] = var
            ttk.Combobox(g, textvariable=var, values=model.task_labels(task, choices), state="readonly",
                         width=52).grid(row=2 * i, column=1, sticky="we", padx=(10, 0), pady=(6, 0))
            muted(g, what, wrap=430).grid(row=2 * i + 1, column=1, sticky="w", padx=(10, 0))
        btns = tk.Frame(self, bg=PANEL)
        btns.pack(fill="x", pady=(12, 0))
        ttk.Button(btns, text="Cancel", command=self.destroy).pack(side="right")
        ttk.Button(btns, text="OK", command=self._ok).pack(side="right", padx=(0, 8))
        self.bind("<Escape>", lambda e: self.destroy())
        modal(self)

    def result(self) -> dict:
        out = {}
        for task, var in self.vars.items():
            c = next((c for c in self.choices if c["label"] == var.get()), None)
            out[task] = {"profile": c["profile"], "model": c["model"]} if c else None
        return out

    def _ok(self):
        r = self.result()
        self.destroy()
        self.on_ok(r)
