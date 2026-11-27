"""Start screen ("Projects"): new project, the categories, previous projects (GUI plan section 8)."""
import tkinter as tk
from tkinter import ttk

from gui import model
from gui.widgets import BG, FAIL_FG, Panel, Screen, Table, heading, muted


class StartScreen(Screen):
    title = "Projects"

    def __init__(self, parent, app):
        super().__init__(parent, app)
        self.projects: list[dict] = []
        self.columnconfigure(0, weight=1, uniform="top")
        self.columnconfigure(1, weight=1, uniform="top")
        self.rowconfigure(2, weight=1)

        heading(self, "Welcome", 16, bg=BG).grid(row=0, column=0, columnspan=2, sticky="w", pady=(0, 12))

        # ---- new project
        new = Panel(self)
        new.grid(row=1, column=0, sticky="nsew", padx=(0, 8), pady=(0, 16))
        heading(new, "Start a new compliance project").pack(anchor="w")
        muted(new, "One project = one client request: its requirements, the products you compare, and the "
                   "result.", wrap=430).pack(anchor="w", pady=(6, 10))
        row = tk.Frame(new, bg=new["bg"])
        row.pack(anchor="w")
        ttk.Button(row, text="New project…", command=self.app.new_project).pack(side="left")
        muted(row, "  the client's PDF (redacted on this laptop, then mapped) or requirements you type",
              bg=new["bg"]).pack(side="left")

        # ---- categories
        cats = Panel(self)
        cats.grid(row=1, column=1, sticky="nsew", padx=(8, 0), pady=(0, 16))
        heading(cats, "Product categories").pack(anchor="w", pady=(0, 6))
        self.cat_table = Table(cats, [("category", "Category", 100, "w"), ("library", "Library", 120, "w"),
                                      ("products", "Products", 60, "e"), ("to_review", "Rows to review", 95, "e")],
                               height=3, on_open=self.open_library, tags={model.FAIL: FAIL_FG})
        self.cat_table.pack(fill="x")
        btns = tk.Frame(cats, bg=cats["bg"])
        btns.pack(anchor="w", pady=(8, 0))
        ttk.Button(btns, text="Open master in Excel", command=lambda: self.open_library(self.cat_table.selected())
                   ).pack(side="left")
        ttk.Button(btns, text="New category…", command=lambda: self.app.show("new_category")
                   ).pack(side="left", padx=(8, 0))

        # ---- previous projects
        prev = Panel(self)
        prev.grid(row=2, column=0, columnspan=2, sticky="nsew")
        top = tk.Frame(prev, bg=prev["bg"])
        top.pack(fill="x", pady=(0, 8))
        heading(top, "Open a previous project").pack(side="left")
        self.search = tk.StringVar()
        self.search.trace_add("write", lambda *_: self.show_projects())
        ttk.Entry(top, textvariable=self.search, width=34).pack(side="right")
        muted(top, "Search  ", bg=prev["bg"]).pack(side="right")
        # buttons and note packed first (from the bottom), so a small window shrinks the table, not them
        btns = tk.Frame(prev, bg=prev["bg"])
        btns.pack(side="bottom", anchor="w", pady=(8, 0))
        self.empty_note = muted(prev, "", bg=prev["bg"])
        self.empty_note.pack(side="bottom", anchor="w", pady=(4, 0))
        self.proj_table = Table(prev, [("document", "Project (client document)", 300, "w"),
                                       ("project", "Project / tender (B3)", 150, "w"),
                                       ("category", "Category", 100, "w"),
                                       ("last_change", "Last change", 130, "w"),
                                       ("stage", "Where it stands", 330, "w")],
                                height=4, sort_by={"last_change": "modified"}, on_open=self.open_project,
                                tags={model.WARN: "#7a4300", model.GOOD: "#1d6431", model.FAIL: FAIL_FG})
        self.proj_table.pack(fill="both", expand=True)
        ttk.Button(btns, text="Open", command=lambda: self.open_project(self.proj_table.selected())).pack(side="left")
        ttk.Button(btns, text="Open in Excel", command=self.open_copy).pack(side="left", padx=(8, 0))
        ttk.Button(btns, text="Open client report", command=self.open_report).pack(side="left", padx=(8, 0))
        ttk.Button(btns, text="Open folder", command=self.open_folder).pack(side="left", padx=(8, 0))
        ttk.Button(btns, text="Export redacted PDF…",
                   command=lambda: self.app.export_redacted(self._need(self.proj_table.selected()))
                   ).pack(side="left", padx=(8, 0))
        ttk.Button(btns, text="Refresh", command=self.refresh).pack(side="left", padx=(24, 0))
        ttk.Button(btns, text="Delete…", command=self.delete_project).pack(side="right")

    # ---- data
    def refresh(self):
        cfg = self.app.cfg

        def load(_ui):
            from readers import category_status, list_projects
            sts = [category_status(cfg, name) for name in cfg.get("categories", {})]
            return sts, list_projects(cfg)

        self.empty_note.configure(text="Reading the workbooks…")
        self.app.read(load, self._loaded)

    def _loaded(self, value):
        sts, projects = value
        rows = [model.category_row(s) for s in sts]
        self.cat_table.set_rows(rows, row_tag=lambda r: model.FAIL if r["library_kind"] == model.FAIL else None)
        labels = {s["category"]: s["label"] for s in sts}
        self.projects = [model.project_row(p, labels) for p in projects]
        self.show_projects()
        if rows and not self.cat_table.selected():
            self.cat_table.tree.selection_set(rows[0]["id"])

    def show_projects(self):
        rows = model.filter_rows(self.projects, self.search.get())
        self.proj_table.set_rows(rows, row_tag=lambda r: r["stage_kind"] if r["stage_kind"] != model.PLAIN else None)
        if not self.projects:
            self.empty_note.configure(text="No projects yet. Each client document you map becomes a project here "
                                           "(outputs\\clients\\<category>\\<document>).")
        elif not rows:
            self.empty_note.configure(text=f"No project matches “{self.search.get()}”.")
        else:
            self.empty_note.configure(text=f"{len(rows)} of {len(self.projects)} project(s). Double-click or Open "
                                           "to make one the current project.")

    # ---- actions
    def _need(self, row, what="a project"):
        return self.need(row, f"Select {what} in the table first.")

    def open_library(self, row):
        if self._need(row, "a category"):
            if not row["exists"]:
                self.app.info(f"The master for {row['category']} wasn't found:\n{row['workbook']}")
                return
            self.app.open_path(row["workbook"])

    def open_project(self, row):
        if self._need(row):
            self.app.set_project(row)

    def open_copy(self):
        row = self._need(self.proj_table.selected())
        if row:
            self.app.open_path(row["copy"])

    def open_report(self):
        row = self._need(self.proj_table.selected())
        if row:
            if row["report"]:
                self.app.open_path(row["report"])
            else:
                self.app.info("No client report for the current copy yet – it is written by  rank  "
                              "(or  python run.py report).")

    def delete_project(self):
        """Move the project (its folder and the client's documents) to the bin – 24 Nov, user."""
        from cleanup import bin_root, project_files
        row = self._need(self.proj_table.selected())
        if not row:
            return
        files = project_files(self.app.cfg, row["category_name"], row["document"])
        if not self.ask(model.delete_project_question(row, files, self.app.cfg["_dir"], bin_root(self.app.cfg)),
                        icon="warning"):
            return
        cfg, cat, doc = self.app.cfg, row["category_name"], row["document"]

        def fn(_ui):
            from cleanup import delete_project
            return delete_project(cfg, cat, doc)

        def done(res):
            if self.app.project and self.app.project.get("folder") == row.get("folder"):
                self.app.clear_project()
            self.app.log(f"{doc}: {len(res['moved'])} item(s) moved to {res['bin']}", style="note")
            self.refresh()
        self.app.run_task(f"Delete project {doc}", fn, done)

    def open_folder(self):
        row = self._need(self.proj_table.selected())
        if row:
            self.app.open_path(row["folder"])
