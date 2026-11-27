"""The Compliance Agent window: top bar, step list, screens and run log (GUI plan stage 2, 17 Nov).

Started by  Compliance Agent.pyw  (pythonw – no console). The window reads workbooks only through
api / readers and writes only through commands or apply functions (D50); slow work runs in a
background thread (runner.py) so the window never freezes.
"""
import datetime as dt
import os
import subprocess
import sys
import traceback
import tkinter as tk
from pathlib import Path
from tkinter import font as tkfont
from tkinter import messagebox, ttk

import api
from common import ROOT
from gui import model, widgets
from gui.runner import Runner
from gui.widgets import APP_NAME, BG, BLUE, LINE, MUTED, PANEL, SIDE, LogPane, Tooltip, px, tag

ICON = Path(__file__).with_name("icon.ico")
ERROR_LOG = ROOT / "outputs" / "logs" / "gui" / "gui_errors.log"
STATE_FILE = ROOT / "outputs" / "logs" / "gui" / "state.json"  # last category / AI model, un-ticked products


def write_error_log(details: str):
    try:
        ERROR_LOG.parent.mkdir(parents=True, exist_ok=True)
        with open(ERROR_LOG, "a", encoding="utf-8") as f:
            f.write(f"---- {dt.datetime.now():%Y-%m-%d %H:%M:%S}\n{details}\n")
    except OSError:
        pass


class App(tk.Tk):
    def __init__(self, cfg: dict):
        super().__init__()
        self.cfg = cfg
        widgets.SCALE = max(1.0, self.winfo_fpixels("1i") / 96.0)  # Windows display scaling (125 %, 150 % …)
        self.title(APP_NAME)
        # 1280 × 800 at 100 % scaling, but never bigger than the screen (a laptop at 150 % is only ~1280 × 800)
        sw, sh = self.winfo_screenwidth(), self.winfo_screenheight()
        w, h = min(px(1280), int(sw * 0.94)), min(px(800), int(sh * 0.86))
        self.geometry(f"{w}x{h}+{(sw - w) // 2}+{max(0, (sh - h) // 3)}")
        self.minsize(min(px(1000), w), min(px(600), h))
        self.configure(bg=BG)
        try:
            self.iconbitmap(default=str(ICON))
        except tk.TclError:
            pass
        self._style()
        widgets.install_wheel(self)  # 26 Nov: touchpads scroll too
        self._menu()
        self.state = model.load_state(STATE_FILE)
        self.bold = tkfont.nametofont("TkDefaultFont").copy()
        self.bold.configure(weight="bold")
        self.project: dict | None = None
        self.making_new = False  # step 1 shows New project even though a project is open (19 Nov)
        self.current: str | None = None
        self.shown: str | None = None  # the screen on show (step 1 = "requirements" while a project is open)
        self.screens: dict = {}
        self._reads: list = []
        self.runner = Runner(self.after, self)   # commands (one at a time, Stop, dialogs)
        self.reader = Runner(self.after, self)   # quiet background reads (status tags, tables)
        self.report_callback_exception = self._callback_error
        self.protocol("WM_DELETE_WINDOW", self._close)
        self._build()
        self.show("start")
        self.refresh_status()
        self._ai_tip()
        self.refresh_models()  # the installed local models, in the background
        self.log("Ready. Excel files must be closed while a step writes to them.")

    # ------------------------------------------------------------ layout
    def _style(self):
        style = ttk.Style(self)
        if "vista" in style.theme_names():
            style.theme_use("vista")
        base = tkfont.nametofont("TkDefaultFont")
        style.configure("Treeview", rowheight=int(base.metrics("linespace") * 1.6))
        style.configure("Treeview.Heading", font=(base.actual("family"), base.actual("size"), "bold"))

    def _menu(self):
        bar = tk.Menu(self)
        settings = tk.Menu(bar, tearoff=0)
        settings.add_command(label="Set API key…", command=self.open_key_dialog)
        settings.add_command(label="AI model per task…", command=self.open_task_models)
        settings.add_separator()
        settings.add_command(label="Open the project folder", command=lambda: self.open_path(ROOT))
        bar.add_cascade(label="Settings", menu=settings)
        from gui.helpdocs import PAGES
        helpm = tk.Menu(bar, tearoff=0)
        for i, (md, title) in enumerate(PAGES):
            helpm.add_command(label=title, command=lambda md=md: self.open_help(md))
            if i == 0:
                helpm.add_separator()
        bar.add_cascade(label="Help", menu=helpm)
        self.configure(menu=bar)

    def open_help(self, md: str = "README.md"):
        """Help menu (24 Nov): the README / docs page as a formatted page in the browser."""
        from common import folder
        from gui.helpdocs import render_all
        try:
            pages = render_all(ROOT, folder(self.cfg, "logs") / "gui" / "help")
        except OSError as e:
            self.info(f"The help pages couldn't be written: {e}")
            return
        if md not in pages:
            self.info(f"{md} wasn't found in the project folder.")
            return
        self.open_path(pages[md])

    def _build(self):
        # top bar
        bar = tk.Frame(self, bg="#fafafa", highlightbackground=LINE, highlightthickness=1, padx=16, pady=8)
        bar.pack(side="top", fill="x")
        cats = api.categories(self.cfg)
        tk.Label(bar, text="Category", bg="#fafafa").pack(side="left")
        start_cat = next((c for c in (self.state.get("category"), self.cfg.get("default_category")) if c in cats),
                         cats[0] if cats else "")
        self.cat_var = tk.StringVar(value=start_cat)
        self._last_cat = start_cat
        box = ttk.Combobox(bar, textvariable=self.cat_var, values=cats + [model.NEW_CATEGORY], state="readonly",
                           width=16)
        self.cat_box = box
        box.pack(side="left", padx=(6, 18))
        box.bind("<<ComboboxSelected>>", lambda e: self._category_chosen())
        # AI model (6b): every installed local model + the cloud profiles; the local list is read in the background
        from models_cmd import ai_models
        self.ai_choices = model.ai_model_choices(ai_models(self.cfg, include_mock=bool(self.state.get("show_mock")),
                                                           check_local=False))
        start = model.pick_ai_choice(self.ai_choices, self.state.get("profile"), self.state.get("model"),
                                     self.cfg.get("default_profile"))
        tk.Label(bar, text="AI model", bg="#fafafa").pack(side="left")
        self.profile_var = tk.StringVar(value=start["label"] if start else "")
        self.ai_box = ttk.Combobox(bar, textvariable=self.profile_var, values=[c["label"] for c in self.ai_choices],
                                   state="readonly", width=44)
        self.ai_box.pack(side="left", padx=(6, 2))
        self.ai_box.bind("<<ComboboxSelected>>", lambda e: self.save_state())
        self.ai_tip = Tooltip(self.ai_box)
        refresh = ttk.Button(bar, text="↻", width=3, command=self.refresh_models)
        refresh.pack(side="left", padx=(0, 18))
        Tooltip(refresh, "List the installed local (Ollama) models again")
        # the project name (shortened in the middle; full name on hover and in the title bar) – packed before the
        # tags so a narrow window squeezes the tags, not the project
        self.project_label = tk.Label(bar, text="No project open", bg="#fafafa", fg=MUTED)
        self.project_label.pack(side="right")
        self.project_tip = Tooltip(self.project_label)
        self.tags = tk.Frame(bar, bg="#fafafa")
        self.tags.pack(side="left")

        # screens above, run log below – one vertical split the person can drag (23 Nov)
        self.split = ttk.PanedWindow(self, orient="vertical")
        self.split.pack(fill="both", expand=True)
        upper = tk.Frame(self.split, bg=BG)
        bottom = tk.Frame(self.split, bg=PANEL, highlightbackground=LINE, highlightthickness=1)
        ctl = tk.Frame(bottom, bg=PANEL, padx=10, pady=4)
        ctl.pack(fill="x")
        self.state_label = tk.Label(ctl, text="Ready", bg=PANEL, fg=MUTED, width=46, anchor="w")
        self.state_label.pack(side="left")
        self.pbar = ttk.Progressbar(ctl, length=px(260), mode="determinate", maximum=100)
        self.pbar.pack(side="left", padx=8)
        self.stop_btn = ttk.Button(ctl, text="Stop", command=self._stop, state="disabled")
        self.stop_btn.pack(side="left")
        self.files_btn = ttk.Menubutton(ctl, text="Files from the last run", state="disabled")
        self.files_menu = tk.Menu(self.files_btn, tearoff=0)
        self.files_btn["menu"] = self.files_menu
        self.files_btn.pack(side="right")
        ttk.Button(ctl, text="Clear log", command=lambda: self.logpane.clear()).pack(side="right", padx=8)
        self.logpane = LogPane(bottom, height=5)
        self.logpane.pack(fill="both", expand=True)

        # step list + screens
        body = tk.Frame(upper, bg=BG)
        body.pack(fill="both", expand=True)
        self.split.add(upper, weight=5)
        self.split.add(bottom, weight=1)
        side = tk.Frame(body, bg=SIDE, width=px(200), highlightbackground=LINE, highlightthickness=1)
        side.pack(side="left", fill="y")
        side.pack_propagate(False)
        self.nav: dict[str, tk.Label] = {}
        upper = [s for s in model.STEPS if s[0] not in model.LOWER_STEPS]
        lower = [s for s in model.STEPS if s[0] in model.LOWER_STEPS]
        tk.Frame(side, bg=SIDE, height=10).pack(side="top")
        for key, label, _ in upper:
            self._nav_item(side, key, label, "top")
        for key, label, _ in reversed(lower):  # packed from the bottom up
            self._nav_item(side, key, label, "bottom")
        self.main_area = tk.Frame(body, bg=BG, padx=24, pady=20)
        self.main_area.pack(side="left", fill="both", expand=True)

    def _nav_item(self, parent, key, label, side):
        item = tk.Label(parent, text=label, bg=SIDE, fg="#333333", anchor="w", padx=16, pady=9, cursor="hand2")
        item.pack(side=side, fill="x")
        item.bind("<Button-1>", lambda e, k=key: self.show(k))
        self.nav[key] = item

    # ------------------------------------------------------------ screens
    SCREEN_OF = {"library": "review"}  # the step list's Library = the Review screen's Library tab

    def screen(self):
        """The screen on show (None before the first)."""
        return self.screens.get(self.shown) if self.shown else None

    def _target(self, key: str) -> str:
        """Step 1 is the open project's requirements (19 Nov); New project when none is open or one is being made."""
        if key == "project" and self.project and not self.making_new:
            return "requirements"
        return self.SCREEN_OF.get(key, key)

    def new_project(self):
        self.making_new = True
        self.show("project")

    def show(self, key: str):
        from gui.screens.advanced import AdvancedScreen
        from gui.screens.new_category import NewCategoryScreen
        from gui.screens.new_project import NewProjectScreen
        from gui.screens.placeholder import PlaceholderScreen
        from gui.screens.products import ProductsScreen
        from gui.screens.rank import RankScreen
        from gui.screens.requirements import RequirementsScreen
        from gui.screens.review import ReviewScreen
        from gui.screens.start import StartScreen
        if key != "project":
            self.making_new = False
        target = self._target(key)
        old = self.screen()
        if old is not None:
            old.pack_forget()
        if target not in self.screens:
            built = {"start": StartScreen, "project": NewProjectScreen, "products": ProductsScreen,
                     "review": ReviewScreen, "requirements": RequirementsScreen, "rank": RankScreen,
                     "new_category": NewCategoryScreen, "advanced": AdvancedScreen}
            self.screens[target] = built[target](self.main_area, self) if target in built else \
                PlaceholderScreen(self.main_area, self, target)
        screen = self.screens[target]
        screen.pack(fill="both", expand=True)
        self.current, self.shown = key, target
        if target == "review":
            screen.select_tab("library" if key == "library" else "specs")
        for k, item in self.nav.items():
            on = k == key
            item.configure(bg=PANEL if on else SIDE, fg=BLUE if on else "#333333",
                           font=self.bold if on else "TkDefaultFont")
        self._set_title()
        screen.refresh()

    def _set_title(self):
        screen = self.screen()
        parts = [APP_NAME] + ([screen.title] if screen else []) + ([self.project["document"]] if self.project else [])
        self.title(" – ".join(parts))

    def _category_chosen(self):
        cat = self.cat_var.get()
        if cat == model.NEW_CATEGORY:
            self.cat_var.set(self._last_cat)
            self.show("new_category")
            return
        if cat == self._last_cat:
            return
        if not self.confirm_discard(f"Change the category to {cat}"):
            self.cat_var.set(self._last_cat)
            return
        self._last_cat = cat
        if self.project and self.project.get("category_name") != cat:
            self.log(f"Project {self.project['document']} closed – it belongs to another category.", style="note")
            self.clear_project()
        self.save_state()
        self.refresh_status()
        screen = self.screen()
        if screen:
            screen.refresh()

    def unsaved_review(self, only: str | None = None) -> str:
        """'Product specs: 3, Library: 1' – the Review screen's changes not saved yet ('' = none)."""
        review = self.screens.get("review")
        if not review:
            return ""
        counts = review.unsaved()
        if only:
            counts = {k: v for k, v in counts.items() if k == only}
        return model.unsaved_text(counts)

    def confirm_discard(self, action: str, only: str | None = None) -> bool:
        """Before something that drops the Review screen's unsaved changes: ask. True = go ahead."""
        text = self.unsaved_review(only)
        if not text:
            return True
        if not self.ask_yes_no(f"{action}? The Review screen has changes that aren't saved ({text}) – they would "
                               "be lost."):
            return False
        self.screens["review"].discard("client" if only == "Client requirements" else "all")
        return True

    # ---- remembered settings and product ticks
    def save_state(self):
        c = self.ai_choice
        self.state["category"], self.state["profile"] = self.category, self.profile
        self.state["model"] = c["model"] if c else ""
        self._ai_tip()
        model.save_state(STATE_FILE, self.state)

    def category_added(self, name: str):
        """After New category (stage 7): config.toml has the new block – read it again (in place, so every screen's
        reference stays valid), list the category and switch to it."""
        try:
            fresh = api.config(self.cfg.get("_path") or self.cfg["_dir"] / "config.toml")
        except Exception as e:  # noqa: BLE001 – shown, the window carries on with the old settings
            self.log(f"Could not read config.toml again ({e}) – restart the window to see the new category.",
                     style="error")
            return
        keep = {k: v for k, v in self.cfg.items() if k.startswith("_") and k not in fresh}
        self.cfg.clear()
        self.cfg.update(fresh)
        self.cfg.update(keep)
        cats = api.categories(self.cfg)
        self.cat_box.configure(values=cats + [model.NEW_CATEGORY])
        if self.project and self.project.get("category_name") != name:
            self.clear_project()
        self.cat_var.set(name)
        self._last_cat = name
        self.save_state()
        self.refresh_status()

    def offer_project(self, category: str):
        """After Mark Library reviewed (stage 7, user 23 Nov): client documents of the category with no project yet
        (the requirements given in New category) → offer to make the project now."""
        cfg = self.cfg

        def found(docs):
            if not docs:
                return
            widgets.ProjectOfferDialog(self, docs, self.state.get("prepared_by", ""),
                                       lambda d, n, p: self.project_from_document(category, d, n, p))
        self.read(lambda _ui: api.unmapped_documents(cfg, category), found)

    def project_from_document(self, category: str, doc: dict, name: str, prepared: str):
        """One `client` run on a document already in client_docs (redacted PDF or typed requirements), then
        project.json + B3 / B6 – as New project does – and step 2 Products."""
        cfg = self.cfg
        prof, ai = self.task_ai("client")
        if prepared and prepared != self.state.get("prepared_by", ""):
            self.state["prepared_by"] = prepared
            self.save_state()

        def fn(ui):
            from project import finish_project
            res = api.run("client", ui=ui, cfg=cfg, category=category, profile=prof, model=ai, names=[doc["name"]])
            copies = res.value.get("copies") or []
            if not copies:
                return None
            finish_project(copies[-1], name, prepared, category, doc["name"], doc["source"])
            return copies[-1]

        def done(copy):
            if not copy:
                self.log("No project was made – see the messages above.", style="error")
                return
            self.log(f"Project ready: {Path(copy).name}. Next: Products → Import the datasheets, then Review and "
                     "Rank.", style="note")

            def opened(p):
                if p:
                    self.set_project(model.project_row(p))
                self.show("products")
            self.read(lambda _ui: next((p for p in api.list_projects(cfg) if Path(p["copy"]) == Path(copy)), None),
                      opened)
        self.run_task(f"New project {name}", fn, done)

    # ---- AI model (6b)
    def refresh_models(self):
        """Ask Ollama which models are installed (background; a stopped Ollama answers at once)."""
        from models_cmd import ai_models
        cfg, mock = self.cfg, bool(self.state.get("show_mock"))
        self.read(lambda _ui: ai_models(cfg, include_mock=mock), self._models_loaded)

    def _models_loaded(self, entries):
        keep = self.ai_choice
        self.ai_choices = model.ai_model_choices(entries)
        self.ai_box.configure(values=[c["label"] for c in self.ai_choices])
        c = model.pick_ai_choice(self.ai_choices, keep and keep["profile"], keep and keep["model"],
                                 self.cfg.get("default_profile"))
        self.profile_var.set(c["label"] if c else "")
        self._ai_tip()
        errs = [e["error"] for e in entries if e.get("error")]
        if errs:
            self.log(f"Local models: {errs[0]} – only the configured local model is listed (↻ to try again).",
                     style="note")

    def _ai_tip(self):
        c = self.ai_choice
        tip = getattr(self, "ai_tip", None)
        if tip is not None:
            tip.text = (("Local model on this laptop – not validated: check its results with eval / compare before "
                         "trusting it (D10)." if c["local"] else "Cloud model – client documents go to it only "
                         "redacted.") if c else "")
            per = model.task_overrides_text(self.state.get("task_models"), getattr(self, "ai_choices", []))
            if per:
                tip.text += "\n\n" + per

    # ---- AI model per task (24 Nov)
    def open_task_models(self):
        def ok(result):
            self.state["task_models"] = {t: v for t, v in result.items() if v}
            self.save_state()
            text = model.task_overrides_text(self.state["task_models"], self.ai_choices)
            self.log(text.replace("\n", " · ") if text else "Every task uses the top bar's AI model.", style="note")
        widgets.TaskModelsDialog(self, self.ai_choices, self.state.get("task_models") or {}, ok)

    def task_choice(self, task: str) -> dict | None:
        return model.task_choice(task, self.state.get("task_models"), self.ai_choices, self.ai_choice)

    def task_ai(self, task: str) -> tuple[str, str | None]:
        """(profile, model or None) for a command of this task – its own model, else the top bar's."""
        c = self.task_choice(task)
        if not c:
            return self.profile, self.ai_model
        return c["profile"], (c["model"] if c["model"] != c["configured"] else None)

    def redaction_llm(self) -> dict:
        """Options for `redact` / `new-category`: the local model that also looks for names, if one is set."""
        c = self.task_choice("redaction")
        return {"llm": True, "profile": c["profile"], "model": c["model"]} if c else {}

    @property
    def ai_choice(self) -> dict | None:
        label = self.profile_var.get()
        return next((c for c in getattr(self, "ai_choices", []) if c["label"] == label), None)

    @property
    def ai_model(self) -> str | None:
        """The chosen model when it isn't the profile's configured one (passed to commands as model=), else None."""
        c = self.ai_choice
        return c["model"] if c and c["model"] != c["configured"] else None

    def _project_folder(self, category: str | None):
        """The open project's folder when it belongs to that category (its ticks live in its project.json)."""
        p = self.project
        if p and p.get("folder") and (p.get("category_name") or self.category) == (category or self.category):
            return p["folder"]
        return None

    def unticked(self, category: str | None = None) -> list[str]:
        """The products left out of Rank: the open project's own choice (stage 6, project.json), else the
        category's (state.json) – a project without a choice yet starts from the category's."""
        folder = self._project_folder(category)
        if folder:
            from project import unticked
            own = unticked(folder)
            if own is not None:
                return own
        return list(self.state["unticked"].get(category or self.category, []))

    def set_unticked(self, models: list[str], category: str | None = None):
        models = sorted(set(models), key=str.casefold)
        folder = self._project_folder(category)
        if folder:
            from project import set_unticked
            try:
                set_unticked(folder, models)
            except OSError as e:
                self.log(f"Couldn't save the ticks in the project's project.json: {e}", style="error")
        self.state["unticked"][category or self.category] = models  # also the start for the next new project
        self.save_state()

    def selected_models(self, all_models: list[str], category: str | None = None) -> list[str]:
        """The products ticked on the Products screen (Rank compares only these – stage 6)."""
        off = {m.casefold() for m in self.unticked(category)}
        return [m for m in all_models if m.casefold() not in off]

    @property
    def category(self) -> str:
        return self.cat_var.get()

    @property
    def profile(self) -> str:
        c = self.ai_choice
        return c["profile"] if c else self.cfg.get("default_profile", "")

    def refresh_status(self):
        cat = self.category
        if not cat:
            self._show_status(None)
            return
        self.read(lambda _ui: api.category_status(self.cfg, cat), self._show_status)

    def _show_status(self, st):
        for w in self.tags.winfo_children():
            w.destroy()
        for text, kind in model.status_tags(st):
            tag(self.tags, text, kind).pack(side="left", padx=4)

    def set_project(self, row: dict, quiet: bool = False):
        if self.project and self.project.get("copy") != row.get("copy") and \
                not self.confirm_discard(f"Open {row['document']}", only="Client requirements"):
            return
        req = self.screens.get("requirements")
        if req is not None and getattr(req, "has_unsaved", lambda: False)() and self.project and \
                self.project.get("folder") != row.get("folder"):
            if not self.ask_yes_no(f"Open {row['document']}? The requirements being edited on step 1 aren't saved "
                                   "– they would be lost."):
                return
            req._stop_edit()
        self.project = row
        self.project_label.configure(text="Project: " + model.middle_ellipsis(row["document"]), fg="#333333")
        self.project_tip.text = f"{row['document']}\n{row['category']} – {row['stage']}"
        self._set_title()
        if row.get("category_name") and row["category_name"] != self.category:
            self.cat_var.set(row["category_name"])
            self._last_cat = row["category_name"]
            self.save_state()
            self.refresh_status()
        if not quiet:
            self.log(f"Current project: {row['document']} ({row['category']}) – {row['stage']}.", style="note")

    def clear_project(self):
        self.project = None
        self.project_label.configure(text="No project open", fg=MUTED)
        self.project_tip.text = ""
        self._set_title()

    # ------------------------------------------------------------ running things
    def read(self, fn, on_done):
        """A quiet background read (no busy state, no Stop); reads queue up behind each other."""
        self._reads.append((fn, on_done))
        self._next_read()

    def _next_read(self):
        if self._reads and not self.reader.busy:
            fn, on_done = self._reads.pop(0)
            self.reader.start("Reading the workbooks", fn, on_done, can_retry=False, quiet=True)
        if self._reads:
            self.after(200, self._next_read)

    def run_task(self, label: str, fn, on_done=None) -> bool:
        """Run fn(ui) in the background like a command (busy state, Retry on a UserError, e.g. Excel has the file)."""
        if not self.runner.start(label, fn, on_done):
            self.info("Another step is still running – wait for it to finish, or press Stop.")
            return False
        return True

    def export_redacted(self, row: dict | None):
        """Export redacted PDF… (6b C, step 1 and Projects): the redacted PDF a project was mapped from + a record
        beside it, where the person chooses. Typed projects: nothing was sent – say so."""
        if not row:  # nothing selected (the Projects screen has said so already)
            return
        if model.is_typed(row):
            self.info(model.TYPED_NOTHING_SENT)
            return
        from tkinter import filedialog
        text = row.get("source") == "text"  # a new category's typed requirements: the text that was sent (stage 7)
        path = filedialog.asksaveasfilename(parent=self, title="Export what was sent", defaultextension=
                                            ".txt" if text else ".pdf",
                                            filetypes=[("Text", "*.txt")] if text else [("PDF", "*.pdf")],
                                            initialfile=model.redacted_export_name(row["document"], text=text))
        if not path:
            return
        cfg, folder, cat = self.cfg, row.get("copy") or row.get("folder"), row.get("category_name")

        def fn(_ui):
            return api.export_redacted(cfg, folder, path, category=cat)

        def done(r):
            self.log(f"Redacted PDF exported: {r['pdf']}" + (f"  (record: {r['record'].name})" if r["record"] else ""),
                     style="note")
            self.file("redacted PDF", r["pdf"])
            if r["record"]:
                self.file("record", r["record"])
        self.run_task("Export the redacted PDF", fn, done)

    def open_key_dialog(self):
        from gui.dialogs import ApiKeyDialog
        ApiKeyDialog(self)

    def check_api_key(self, profile: str | None):
        """One free request to OpenAI in the background; the answer goes to the log and a message box."""
        pcfg = self.cfg.get("profiles", {}).get(profile or "")
        if not pcfg:
            return

        def fn(_ui):
            from providers import ProviderError, check_key
            try:
                return True, check_key(pcfg)
            except ProviderError as e:
                return False, str(e)
            except ImportError:
                return False, "The openai package isn't installed in this Python."

        def done(res):
            good, text = res
            self.log(text, style="note" if good else "error")
            (self.info if good else self.warn)(text)
        self.read(fn, done)

    def run_command(self, command: str, label: str, on_done=None, **options) -> bool:
        """Run a command (api.run) in the background; its messages go to the log, its files to the Files menu."""
        return self.run_task(label, lambda ui: api.run(command, ui=ui, cfg=self.cfg, **options), on_done)

    def _stop(self):
        self.runner.stop()
        self.log("Stop requested – the PDF in progress finishes first, then the run stops.", style="note")
        self.stop_btn.configure(state="disabled")

    # ------------------------------------------------------------ the runner's view
    def log(self, text, end="\n", style=None):
        self.logpane.add(str(text), end, style)

    def progress(self, done, total, label=""):
        if total:
            self.progress_bar(100.0 * done / total)
        self.state_label.configure(text=model.progress_text(done, total, label)[:60])

    def progress_bar(self, value: float):
        self.pbar.configure(value=value)

    # 19 Nov: redaction asks "is everything boxed?" – the preview must be in front of you;
    # 24 Nov: the Advanced tab's results (compare / eval CSV, a new golden file to fill in) open by themselves too
    AUTO_OPEN = ("preview", "compare", "eval", "golden")

    def file(self, kind, path):
        p = Path(path)
        self.files_menu.add_command(label=f"{kind}: {p.name}", command=lambda: self.open_path(p))
        self.files_btn.configure(state="normal")
        if kind in self.AUTO_OPEN:
            self.log(f"Opening the {kind}: {p.name}", style="note")
            self.open_path(p)

    def busy(self, on: bool, label: str):
        if on:
            self.files_menu.delete(0, "end")
            self.files_btn.configure(state="disabled")
            self.progress_bar(0)
            self.stop_btn.configure(state="normal")
            self.state_label.configure(text=f"Running: {label}"[:60])
            self.log(f"▶ {label}", style="note")
        else:
            self.stop_btn.configure(state="disabled")
            self.state_label.configure(text="Ready")
            self.progress_bar(0)
            self.log(f"■ {label} – finished.", style="note")
            self.refresh_status()
            screen = self.screen()
            if screen:
                screen.refresh()

    def ask_yes_no(self, question: str) -> bool:
        return messagebox.askyesno(APP_NAME, question, parent=self)

    def user_error(self, message: str, can_retry: bool) -> bool:
        self.log(message, style="error")
        # Retry only helps when a file was in the way (open in Excel); a wrong value needs fixing first (23 Nov)
        if can_retry and any(w in message for w in ("open in Excel", "lock file", "Close it")):
            return messagebox.askretrycancel(APP_NAME, message, parent=self)
        self.warn(message)
        return False

    def error(self, summary: str, details: str):
        self.log(summary, style="error")
        self.log(details.rstrip(), style="error")
        write_error_log(f"{summary}\n{details}")
        messagebox.showerror(APP_NAME, f"{summary}\n\nThe details are in the log at the bottom of the window and "
                                       f"in {ERROR_LOG}.", parent=self)

    # ------------------------------------------------------------ helpers
    def info(self, message: str):
        messagebox.showinfo(APP_NAME, message, parent=self)

    def warn(self, message: str):
        messagebox.showwarning(APP_NAME, message, parent=self)

    def open_path(self, path):
        p = Path(path) if path else None
        if not p or not p.exists():
            self.info(f"Not found:\n{p}")
            return
        try:
            if hasattr(os, "startfile"):
                os.startfile(str(p))  # Windows: Excel for .xlsx, Explorer for a folder
            else:
                subprocess.Popen(["xdg-open", str(p)])
        except OSError as e:
            messagebox.showerror(APP_NAME, f"Couldn't open {p}:\n{e}", parent=self)

    def _callback_error(self, exc, val, tb):
        self.error("The window hit an unexpected error.", "".join(traceback.format_exception(exc, val, tb)))

    def _close(self):
        if self.runner.busy and not self.ask_yes_no(f"“{self.runner.label}” is still running. Close anyway? A file "
                                                    "being written may be left incomplete."):
            return
        if not self.confirm_discard("Close the window"):
            return
        req = self.screens.get("requirements")
        if req is not None and req.has_unsaved() and not self.ask_yes_no(
                "Close the window? The requirements being edited on step 1 aren't saved – they would be lost."):
            return
        self.save_state()
        self.destroy()


def _dpi_aware():
    if sys.platform == "win32":
        try:
            import ctypes
            ctypes.windll.shcore.SetProcessDpiAwareness(1)  # sharp text on a scaled display
        except Exception:
            pass


def main():
    _dpi_aware()
    try:
        cfg = api.config()
        app = App(cfg)
    except Exception as e:  # pythonw has no console: say it in a box and in the error log
        details = traceback.format_exc()
        write_error_log(f"Startup failed\n{details}")
        try:
            root = tk.Tk()
            root.withdraw()
            messagebox.showerror(APP_NAME, f"The window couldn't start:\n{e}\n\nDetails: {ERROR_LOG}")
            root.destroy()
        except Exception:
            pass
        return 1
    app.mainloop()
    return 0
