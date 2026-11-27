"""Step 1 – New project (GUI plan stage 5, 19 Nov).

A. what is compared: the category in the top bar (a new category: Set up a new category first… → New category screen, stage 7);
   the project name (B3) and Prepared by (B6 – remembered).
B. the client's requirements, either
   - from the client's PDF: copied in (the original stays where it is) → `redact` that one PDF on this laptop
     (the preview opens by itself, Yes/No) → `client` with the top bar's AI model; a PDF `run.py redact` already
     redacted goes straight to `client`;
   - typed: Library attribute ▾ (type to narrow), Rule, Requirement, Up to, Priority ▾ (gui\\typed_table.py, 19 Nov)
     → a client copy without an AI call.
Map requirements and continue → the copy gets B3 / B6 and project.json, becomes the current project, and the
window moves to step 2 Products.
"""
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk  # noqa: F401 – the tests patch screen.messagebox

from gui import model
from gui.typed_table import TypedTable
from gui.widgets import BG, PANEL, Panel, Screen, heading, muted


class NewProjectScreen(Screen):
    title = "New project"

    def __init__(self, parent, app):
        super().__init__(parent, app)
        self.staged = None            # stage_client_pdf result for the chosen PDF
        self.loaded_cat = None
        self.cat_label = ""

        top = tk.Frame(self, bg=BG)
        top.pack(fill="x", pady=(0, 10))
        heading(top, "New project", 16, bg=BG).pack(side="left")
        self.current = muted(top, "", bg=BG)
        self.current.pack(side="left", padx=16)

        bottom = tk.Frame(self, bg=BG)
        bottom.pack(side="bottom", fill="x", pady=(10, 0))
        self.go_btn = ttk.Button(bottom, text="Map requirements and continue", command=self.create)
        self.go_btn.pack(side="right")
        ttk.Button(bottom, text="Cancel", command=self.cancel).pack(side="right", padx=(0, 8))
        self.go_note = muted(bottom, "", bg=BG, wrap=700)
        self.go_note.pack(side="left")
        cols = tk.Frame(self, bg=BG)
        cols.pack(fill="both", expand=True)
        cols.columnconfigure(0, weight=2, uniform="c")
        cols.columnconfigure(1, weight=3, uniform="c")
        cols.rowconfigure(0, weight=1)
        a, b = Panel(cols), Panel(cols)
        a.grid(row=0, column=0, sticky="nsew", padx=(0, 8))
        b.grid(row=0, column=1, sticky="nsew", padx=(8, 0))
        heading(a, "A. Project and category").pack(anchor="w", pady=(0, 8))
        heading(b, "B. The client's requirements").pack(anchor="w", pady=(0, 8))
        self._build_a(a)
        self._build_b(b)


    # ---------------------------------------------------------------- A
    def _build_a(self, f):
        self.cat_kind = tk.StringVar(value="existing")
        ttk.Radiobutton(f, text="Products from an existing category", variable=self.cat_kind, value="existing"
                        ).pack(anchor="w")
        self.cat_text = muted(f, "", wrap=380)
        self.cat_text.pack(anchor="w", padx=(22, 0), pady=(0, 8))
        row = tk.Frame(f, bg=PANEL)
        row.pack(anchor="w", pady=(0, 14))
        muted(row, "A new type of device?").pack(side="left")
        ttk.Button(row, text="Set up a new category first…", command=lambda: self.app.show("new_category")
                   ).pack(side="left", padx=(8, 0))
        grid = tk.Frame(f, bg=PANEL)
        grid.pack(fill="x")
        tk.Label(grid, text="Project name", bg=PANEL).grid(row=0, column=0, sticky="w", pady=3)
        self.name = tk.StringVar()
        ttk.Entry(grid, textvariable=self.name, width=40).grid(row=0, column=1, sticky="we", padx=(8, 0), pady=3)
        tk.Label(grid, text="Prepared by", bg=PANEL).grid(row=1, column=0, sticky="w", pady=3)
        self.prepared = tk.StringVar(value=self.app.state.get("prepared_by", ""))
        ttk.Entry(grid, textvariable=self.prepared, width=40).grid(row=1, column=1, sticky="we", padx=(8, 0), pady=3)
        grid.columnconfigure(1, weight=1)
        muted(f, "Written into the copy (Client Input B3 and B6) – no need to type them in Excel. The project name is "
                 "the tender or client project; with a PDF it starts as the PDF's name.", wrap=380).pack(anchor="w", pady=(6, 0))

    # ---------------------------------------------------------------- B
    def _build_b(self, f):
        self.source = tk.StringVar(value="pdf")
        self.source.trace_add("write", lambda *_: self._source_changed())
        ttk.Radiobutton(f, text="From the client's document (PDF)", variable=self.source, value="pdf").pack(anchor="w")
        row = tk.Frame(f, bg=PANEL)
        row.pack(fill="x", padx=(22, 0), pady=(2, 0))
        self.pdf_btn = ttk.Button(row, text="Choose PDF…", command=self.choose_pdf)
        self.pdf_btn.pack(side="left")
        self.pdf_text = muted(f, model.pdf_status(None), wrap=520)
        self.pdf_text.pack(anchor="w", padx=(22, 0), pady=(4, 12))

        ttk.Radiobutton(f, text="Type the requirements myself (no AI)", variable=self.source, value="typed").pack(anchor="w")
        self.typed_frame = tk.Frame(f, bg=PANEL)
        self.typed_frame.pack(fill="both", expand=True, padx=(22, 0), pady=(4, 0))
        self.tt = TypedTable(self.typed_frame, self.app, on_change=self._go_text)
        self.tt.pack(fill="both", expand=True)
        self._source_changed()

    # the typed table's parts (tests and older code use these names)
    table = property(lambda self: self.tt.table)
    hint = property(lambda self: self.tt.hint)
    choices = property(lambda self: self.tt.choices)
    typed = property(lambda self: self.tt.typed)

    def add_row(self):
        self.tt.add_row()

    def _edited(self, row, key, value):
        self.tt._edited(row, key, value)

    def _source_changed(self):
        typed = self.source.get() == "typed"
        self.tt.enable(typed)
        self.pdf_btn.configure(state="disabled" if typed else "normal")
        self._go_text()

    def _go_text(self):
        c = self.app.task_choice("client") if hasattr(self.app, "task_choice") else None
        prof = c["label"] if c else ""
        if self.source.get() == "typed":
            n = len(self.tt.api_rows())
            self.go_note.configure(text=f"{n} requirement(s) typed – the copy is made without an AI call.")
        elif self.staged:
            self.go_note.configure(text=("Redact on this laptop (you confirm the preview), then map with " if not
                                         self.staged["redacted"] else "Map with ") + f"{prof or 'the top bar AI model'}.")
        else:
            self.go_note.configure(text="Choose the client's PDF, or type the requirements.")

    # ---------------------------------------------------------------- PDF
    def choose_pdf(self):
        path = filedialog.askopenfilename(parent=self, title="The client's requirement PDF",
                                          filetypes=[("PDF", "*.pdf")])
        if not path:
            return
        cfg, cat = self.app.cfg, self.app.category

        def fn(_ui):
            from project import stage_client_pdf
            return stage_client_pdf(cfg, path, cat)
        self.app.run_task("Copy the client's PDF", fn, self._staged)

    def _staged(self, staged):
        self.staged = staged
        pcfg = self.app.cfg.get("profiles", {}).get(self.app.task_ai("client")[0], {})
        self.pdf_text.configure(text=model.pdf_status(staged, str(pcfg.get("provider", ""))))
        if not self.name.get().strip():
            self.name.set(staged["name"])
        self.app.log(f"{staged['name']}.pdf copied to {staged['path'].parent}" if staged["copied"] else
                     f"{staged['name']}.pdf is already in {staged['path'].parent}", style="note")
        self.source.set("pdf")
        self._go_text()

    # ---------------------------------------------------------------- create
    def create(self):
        name, prepared = self.name.get().strip(), self.prepared.get().strip()
        cfg, cat = self.app.cfg, self.app.category
        prof, ai = self.app.task_ai("client")  # 24 Nov: AI model per task
        red_llm = self.app.redaction_llm()
        if prepared != self.app.state.get("prepared_by", ""):
            self.app.state["prepared_by"] = prepared
            self.app.save_state()
        if self.source.get() == "typed":
            rows = self.tt.api_rows()
            if not name:
                self.app.info("Give the project a name (A).")
                return

            def fn(_ui):
                from project import finish_project, typed_copy
                copy = typed_copy(cfg, name, rows, cat)
                finish_project(copy, name, prepared, cat, copy.parent.name, "typed")
                return copy
            self.app.run_task(f"New project {name} (typed requirements)", fn, self._created)
            return
        if not self.staged:
            self.app.info("Choose the client's PDF first (B), or type the requirements.")
            return
        staged = dict(self.staged)
        name = name or staged["name"]
        from project import project_exists
        if project_exists(cfg, staged["name"], cat) and not self.ask(
                f"{staged['name']} has been mapped before. Map it again? A new copy is made; the earlier "
                "copies stay in the project's folder."):
            return

        def fn(ui):
            import api
            from project import finish_project
            if not staged["redacted"]:
                red = api.run("redact", ui=ui, cfg=cfg, category=cat, names=[staged["name"]], **red_llm)
                if not red.value.get("redacted"):
                    return None  # the person said No, or the check refused the output – the log says which
            res = api.run("client", ui=ui, cfg=cfg, category=cat, profile=prof, model=ai, names=[staged["name"]])
            copies = res.value.get("copies") or []
            if not copies:
                return None
            finish_project(copies[-1], name, prepared, cat, staged["name"], "pdf")
            return copies[-1]
        self.app.run_task(f"New project {name}", fn, self._created)

    def _created(self, copy):
        if not copy:
            self.app.log("No project was made – see the messages above.", style="error")
            return
        copy = Path(copy)
        self.app.log(f"Project ready: {copy.name}. Next: choose the products (step 2), review (step 3).", style="note")

        def find(_ui):
            from readers import list_projects
            return next((p for p in list_projects(self.app.cfg) if Path(p["copy"]) == copy), None)

        def opened(p):
            self.app.making_new = False
            if p:
                self.app.set_project(model.project_row(p, {self.app.category: self.cat_label}))
            self.reset()
            self.app.show("products")
        self.app.read(find, opened)

    def reset(self):
        self.staged = None
        self.tt.set_rows([])
        self.name.set("")
        self.pdf_text.configure(text=model.pdf_status(None))

    def cancel(self):
        if (self.staged or self.typed or self.name.get().strip()) and not self.ask("Discard this new project?"):
            return
        self.reset()
        self.app.making_new = False
        self.app.show("start")

    # ---------------------------------------------------------------- screen protocol
    def refresh(self):
        cfg, cat = self.app.cfg, self.app.category
        if not cat:
            return
        p = self.app.project
        self.current.configure(text=f"(current project: {p['document']} – it stays open until this one is made)" if p else "")
        if cat != self.loaded_cat and self.loaded_cat is not None:
            self.reset()
        self.loaded_cat = cat

        def load(_ui):
            from project import library_choices
            from readers import category_status, products
            try:
                examples = model.value_examples(products(cfg, cat))
            except Exception:  # examples are a help only
                examples = {}
            return library_choices(cfg, cat), category_status(cfg, cat), examples
        self.app.read(load, self._loaded)

    def _loaded(self, value):
        choices, st, examples = value
        self.tt.set_choices(choices, examples)
        self.cat_label = st.get("label", self.app.category)
        self.cat_text.configure(text=f"{st.get('label', self.app.category)} – {st.get('attributes', len(self.choices))} "
                                     f"attributes, {st.get('products', 0)} products. You choose the products in step 2.")
        self._go_text()
