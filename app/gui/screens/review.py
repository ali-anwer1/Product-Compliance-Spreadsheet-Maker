"""Review screen (GUI plan stage 4, 18 Nov): what the script couldn't confirm, decided by a person.

Three tabs, each saved with its own button through apply.py (history copy / refused while open in Excel):
  Product specs        Pending rows of the master's Product Specs, grouped by why they need a person →
                       OK / Fix (new value) / Not stated → apply_spec_decisions
  Client requirements  CHECK rows of the open project's client copy → Requirement / Up to / Priority / Other ID,
                       or ✓ as it is → apply_check_fixes
  Library              the Library's flags and suggested fixes → ✓ Apply (fix editable) →
                       apply_library_marks + `library --apply`
Decisions stay in memory while you move between screens; closing the window or changing the category asks
first. The step list's "Library" opens this screen on the Library tab.

Each tab's code is in its own module (review_specs.py, review_client.py, review_library.py – 26 Nov); this one
builds the screen and holds what the tabs share: reading the workbooks, the tab labels, Discard, unsaved changes.
"""
import tkinter as tk
from tkinter import messagebox, ttk  # noqa: F401 – the tests patch screen.messagebox

from gui import model
from gui.screens.review_client import ClientTab
from gui.screens.review_library import LibraryTab
from gui.screens.review_specs import SpecsTab
from gui.widgets import BG, PANEL, EditRowDialog, Screen, heading

TAB_NAMES = ("specs", "client", "library")
TAB_LABELS = {"specs": "Product specs", "client": "Client requirements", "library": "Library"}


class ReviewScreen(SpecsTab, ClientTab, LibraryTab, Screen):
    title = "Review"

    def __init__(self, parent, app):
        super().__init__(parent, app)
        self.specs: list[dict] = []          # pending_specs() rows
        self.spec_dec: dict = {}             # (model, id) → {"decision", "value"}
        self.group = model.ALL_GROUPS
        self.checks: dict = {"copy": None, "rows": [], "reference_note": ""}
        self.check_edits: dict = {}          # id → {"value", "value2", "priority", "new_id", "done"}
        self.check_copy = None               # the copy the edits belong to
        self.choices: list[dict] = []        # project.library_choices – Other ID drop-down, Rule / Unit / hint
        self.examples: dict = {}             # model.value_examples – the hint's example
        self.choices_cat = None              # the category they were read for
        self.lib: dict = {"rows": [], "reviewed": False}
        self.lib_edits: dict = {}            # id → {"apply", "fix"}
        self.loaded_cat = None

        top = tk.Frame(self, bg=BG)
        top.pack(fill="x", pady=(0, 10))
        heading(top, "Review", 16, bg=BG).pack(side="left")
        ttk.Button(top, text="Reload", command=self.refresh).pack(side="right")
        self.book = ttk.Notebook(self)
        self.book.pack(fill="both", expand=True)
        self.tabs = {}
        for name in TAB_NAMES:
            f = tk.Frame(self.book, bg=PANEL, padx=12, pady=10)
            self.book.add(f, text=TAB_LABELS[name])
            self.tabs[name] = f
        self._build_specs(self.tabs["specs"])
        self._build_client(self.tabs["client"])
        self._build_library(self.tabs["library"])


    def _form(self, title, note, fields, ok):
        """A row's Edit form (Product specs, Client requirements). Here, so the tests' stand-in for
        EditRowDialog in this module applies."""
        EditRowDialog(self, title, note, fields, ok)

    # ================================================================= shared
    def _discard_tab(self, tab: str):
        """Discard changes (23 Nov): the tab's unsaved decisions / fixes go, after a Yes."""
        n = {"specs": len(self.spec_dec), "client": len(self.check_edits),
             "library": len(model.library_marks(self.lib["rows"], self.lib_edits))}[tab]
        if n and not self.ask(f"Discard the {n} change(s) not saved on this tab?"):
            return
        if tab == "specs":
            self.spec_dec.clear()
            self.show_specs()
        elif tab == "client":
            self.check_edits.clear()
            self.show_checks()
        else:
            self.lib_edits.clear()
            self.show_library()

    def select_tab(self, name: str):
        if name in self.tabs:
            self.book.select(self.tabs[name])

    def _tab_labels(self):
        n_specs = len({model.spec_key(r) for r in self.specs})
        n_check = len(self.checks["rows"]) if self.app.project else 0
        texts = {"specs": f"Product specs · {n_specs} to check", "client": f"Client requirements · {n_check} CHECK",
                 "library": f"Library · {len(self.lib['rows'])} flagged"}
        for name, text in texts.items():
            try:
                self.book.tab(self.tabs[name], text=text)
            except tk.TclError:
                pass

    def unsaved(self) -> dict:
        return {"Product specs": len(self.spec_dec),
                "Client requirements": sum(1 for e in self.check_edits.values() if e.get("done")),
                "Library": len(model.library_marks(self.lib["rows"], self.lib_edits))}

    def discard(self, what: str = "all"):
        if what in ("all", "category"):
            self.spec_dec.clear()
            self.lib_edits.clear()
        if what in ("all", "category", "client"):
            self.check_edits.clear()

    def refresh(self):
        cfg, cat, project = self.app.cfg, self.app.category, self.app.project
        if not cat:
            return
        if self.loaded_cat not in (None, cat):
            self.discard("category")
        self.loaded_cat = cat
        copy = project.get("copy") if project else None
        if copy != self.check_copy:
            self.check_edits.clear()
            self.check_copy = copy

        need_choices = self.choices_cat != cat

        def load(_ui):
            from readers import check_rows, library_flags, pending_specs
            out = {}
            if need_choices:  # the Library labels for Other ID and the products' values for the hint: once per category
                from project import library_choices
                from readers import products
                try:
                    out["choices"] = library_choices(cfg, cat)
                except Exception:
                    out["choices"] = []
                try:
                    out["examples"] = model.value_examples(products(cfg, cat))
                except Exception:
                    out["examples"] = {}
                out["choices_cat"] = cat
            for key, fn in (("specs", lambda: pending_specs(cfg, cat)), ("lib", lambda: library_flags(cfg, cat)),
                            ("checks", lambda: check_rows(copy) if copy else {"copy": None, "rows": []})):
                try:
                    out[key] = fn()
                except Exception as e:  # open with a lock, damaged … – say so in the tab
                    out[key] = {"rows": [], "error": f"Couldn't read it: {e}", "copy": copy}
            return out
        self.spec_bar.set(0, "Reading the workbooks…")
        self.app.read(load, self._loaded)

    def _loaded(self, out):
        if "choices_cat" in out:
            self.choices, self.examples, self.choices_cat = out["choices"], out["examples"], out["choices_cat"]
            self.check_table.editors["new_id"] = model.other_id_choices(self.choices)
        self.specs = out["specs"]["rows"]
        keys = {model.spec_key(r) for r in self.specs}
        for k in list(self.spec_dec):  # decided rows that are no longer Pending (saved, or fixed in Excel)
            if k not in keys:
                self.spec_dec.pop(k)
        models = sorted({r["model"] for r in self.specs}, key=str.casefold)
        self.model_box.configure(values=[model.ALL_MODELS] + models)
        if self.model_var.get() not in [model.ALL_MODELS] + models:
            self.model_var.set(model.ALL_MODELS)
        self.lib = out["lib"]
        ids = {r["id"] for r in self.lib["rows"]}
        for k in list(self.lib_edits):
            if k not in ids:
                self.lib_edits.pop(k)
        self.checks = out["checks"]
        ids = {r["id"] for r in self.checks["rows"]}
        for k in list(self.check_edits):
            if k not in ids:
                self.check_edits.pop(k)
        self.show_specs()
        if out["specs"].get("error"):
            self.spec_bar.set(0, out["specs"]["error"])
        self.show_checks()
        self.show_library()
