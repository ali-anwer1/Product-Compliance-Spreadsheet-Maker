"""Products screen: choose the products to compare (filters, tick boxes), add datasheets, import them (stage 3)."""
import tkinter as tk
from tkinter import filedialog, messagebox, ttk  # noqa: F401 – the tests patch screen.messagebox

from gui import model
from gui.widgets import BG, PANEL, Panel, Screen, Table, heading, muted, px


class ProductsScreen(Screen):
    title = "Products"

    def __init__(self, parent, app):
        super().__init__(parent, app)
        self.data: dict = {"products": [], "attributes": []}
        self.files: dict = {"files": [], "new": [], "folder": None, "error": ""}
        self.rows: list[dict] = []
        self.brand_vars: dict[str, tk.BooleanVar] = {}
        self.attr_by_label: dict[str, str] = {}

        # ---- header
        top = tk.Frame(self, bg=BG)
        top.pack(fill="x", pady=(0, 12))
        heading(top, "Products to compare", 16, bg=BG).pack(side="left")
        self.import_btn = ttk.Button(top, text="Import new datasheets (0)", command=self.import_new)
        self.import_btn.pack(side="right")
        ttk.Button(top, text="Add datasheets…", command=self.add_datasheets).pack(side="right", padx=(0, 8))
        ttk.Button(top, text="Open datasheets folder", command=self.open_folder).pack(side="right", padx=(0, 8))
        ttk.Button(top, text="Open master in Excel", command=self.open_master).pack(side="right", padx=(0, 8))

        body = tk.Frame(self, bg=BG)
        body.pack(fill="both", expand=True)

        # ---- filters (left)
        f = Panel(body, width=px(260))
        f.pack(side="left", fill="y", padx=(0, 16))
        f.pack_propagate(False)
        heading(f, "Filters").pack(anchor="w", pady=(0, 8))
        tk.Label(f, text="Search model", bg=PANEL).pack(anchor="w")
        self.search = tk.StringVar()
        ttk.Entry(f, textvariable=self.search).pack(fill="x", pady=(2, 10))
        tk.Label(f, text="Brand", bg=PANEL, font=("Segoe UI", 9, "bold")).pack(anchor="w")
        self.brand_box = tk.Frame(f, bg=PANEL)
        self.brand_box.pack(fill="x", pady=(2, 10))
        tk.Label(f, text="By attribute (from the Library)", bg=PANEL, font=("Segoe UI", 9, "bold")).pack(anchor="w")
        self.attr = tk.StringVar(value=model.NO_ATTRIBUTE)
        self.attr_box = ttk.Combobox(f, textvariable=self.attr, state="readonly", values=[model.NO_ATTRIBUTE])
        self.attr_box.pack(fill="x", pady=(2, 4))
        row = tk.Frame(f, bg=PANEL)
        row.pack(fill="x")
        self.op = tk.StringVar(value=model.OPS[0])
        ttk.Combobox(row, textvariable=self.op, values=model.OPS, state="readonly", width=9).pack(side="left")
        self.wanted = tk.StringVar()
        ttk.Entry(row, textvariable=self.wanted, width=12).pack(side="left", padx=(6, 0), fill="x", expand=True)
        self.reviewed_only = tk.BooleanVar(value=False)
        ttk.Checkbutton(f, text="Only products with every spec\nrow reviewed", variable=self.reviewed_only
                        ).pack(anchor="w", pady=(12, 4))
        ttk.Button(f, text="Clear filters", command=self.clear_filters).pack(anchor="w", pady=(4, 8))
        self.filter_note = muted(f, "", wrap=230)
        self.filter_note.pack(anchor="w")
        self.files_note = muted(f, "", wrap=230)
        self.files_note.pack(anchor="w", pady=(8, 0))
        for var in (self.search, self.attr, self.op, self.wanted, self.reviewed_only):
            var.trace_add("write", lambda *_: self.show())

        # ---- products (right)
        p = Panel(body)
        p.pack(side="left", fill="both", expand=True)
        bar = tk.Frame(p, bg=PANEL)
        bar.pack(fill="x", pady=(0, 8))
        self.sel_label = tk.Label(bar, text="", bg=PANEL, font=("Segoe UI", 9, "bold"))
        self.sel_label.pack(side="left")
        ttk.Button(bar, text="Select none", command=lambda: self.tick_shown(False)).pack(side="right")
        ttk.Button(bar, text="Select all", command=lambda: self.tick_shown(True)).pack(side="right", padx=(0, 6))
        bottom = tk.Frame(p, bg=PANEL)
        bottom.pack(side="bottom", fill="x", pady=(8, 0))
        # buttons packed first so they keep their full width; the hint wraps in what is left (24 Nov: the
        # Delete button was squeezed in a narrower window)
        ttk.Button(bottom, text="Continue to review", command=lambda: self.app.show("review")).pack(side="right")
        ttk.Button(bottom, text="Delete selected…", command=self.delete_selected).pack(side="right", padx=(0, 16))
        muted(bottom, "Tick the products to compare (click ☐ or press Space). Double-click a product to open its "
                      "datasheet; select rows (Ctrl / Shift-click) to delete them.", wrap=430).pack(side="left",
                                                                                                  fill="x", expand=True)
        # the filtered attribute's value right after Brand, and the long Configuration last (it takes the spare
        # width and is the one cut off in a narrow window)
        self.table = Table(p, [("model", "Model", 190, "w"), ("brand", "Brand", 80, "w"),
                               ("attr_value", "—", 110, "w"), ("to_review", "To review", 75, "e"),
                               ("added", "Added", 90, "w"), ("configuration", "Configuration", 200, "w")],
                           height=12, stretch="configuration", sort_by={"added": "added_sort"},
                           on_toggle=self.toggled, on_open=self.open_datasheet, tags={"review": "#7a4300"},
                           tick_label="Compare", selectmode="extended",
                           header_tips={"model": "The product (its datasheet's file name). Double-click to open the "
                                                 "datasheet.",
                                        "to_review": "Spec values of this product still to check (Review → "
                                                     "Product specs). A product with any left shows UNREVIEWED "
                                                     "SPECS in the ranking.",
                                        "added": "When its datasheet was imported.",
                                        "configuration": "The configuration its values come from, for products "
                                                         "sold in several versions."})
        self.table.pack(fill="both", expand=True)

    def delete_selected(self):
        """Products out of the master + their datasheet and saved replies to the bin (24 Nov, user)."""
        from cleanup import bin_root, product_files
        rows = self.table.selected_all()
        if not rows:
            self.app.info("Select the product(s) to delete in the table (Ctrl / Shift-click for several) – "
                          "selecting is not the same as ticking Compare.")
            return
        models = [r["model"] for r in rows]
        files = [f for m in models for f in product_files(self.app.cfg, self.app.category, m)]
        if not self.ask(model.delete_products_question(models, files, self.app.cfg["_dir"], bin_root(self.app.cfg)),
                        icon="warning"):
            return
        cfg, cat = self.app.cfg, self.app.category

        def fn(_ui):
            from cleanup import delete_products
            return delete_products(cfg, cat, models)

        def done(res):
            self.app.log(f"Deleted {len(models)} product(s): {res['product_rows']} Products row(s), "
                         f"{res['spec_rows']} Product Specs row(s) removed from the master"
                         + (f" (before: {res['history'].name})" if res["history"] else "")
                         + (f"; {len(res['moved'])} file(s) moved to {res['bin']}" if res["bin"] else ""),
                         style="note")
            self.app.refresh_status()
            self.refresh()
        self.app.run_task(f"Delete {len(models)} product(s)", fn, done)

    # ---- data
    def refresh(self):
        cfg, cat = self.app.cfg, self.app.category
        if not cat:
            return

        def load(_ui):
            from readers import datasheet_files, products
            data = products(cfg, cat)
            return data, datasheet_files(cfg, cat, [p["model"] for p in data["products"]])

        self.sel_label.configure(text="Reading the master…")
        self.app.read(load, self._loaded)

    def _loaded(self, value):
        self.data, self.files = value
        self.rows = model.product_rows(self.data, self.app.unticked())
        brands = sorted({r["brand"] for r in self.rows if r["brand"]}, key=str.casefold)
        if list(self.brand_vars) != brands:
            for w in self.brand_box.winfo_children():
                w.destroy()
            old = {b: v.get() for b, v in self.brand_vars.items()}
            self.brand_vars = {}
            for b in brands:
                v = tk.BooleanVar(value=old.get(b, True))
                v.trace_add("write", lambda *_: self.show())
                ttk.Checkbutton(self.brand_box, text=b, variable=v).pack(anchor="w")
                self.brand_vars[b] = v
        self.attr_by_label = {model.attribute_label(a): a["id"] for a in self.data["attributes"]}
        self.attr_box.configure(values=[model.NO_ATTRIBUTE] + list(self.attr_by_label))
        n_new = len(self.files["new"])
        self.import_btn.configure(text=f"Import new datasheets ({n_new})")
        if self.files["error"]:
            self.files_note.configure(text=self.files["error"], fg="#a3221b")
        elif n_new:
            names = ", ".join(f["model"] for f in self.files["new"][:4]) + (" …" if n_new > 4 else "")
            self.files_note.configure(text=f"{n_new} datasheet(s) in the folder not imported yet: {names}", fg="#7a4300")
        else:
            self.files_note.configure(text="Every datasheet in the folder is imported.", fg="#5c5c5c")
        self.show()

    def show(self):
        attr_id = self.attr_by_label.get(self.attr.get(), "")
        brands = {b for b, v in self.brand_vars.items() if v.get()} if self.brand_vars else None
        shown, note = model.filter_products(self.rows, self.search.get(), brands, attr_id, self.op.get(),
                                            self.wanted.get(), self.reviewed_only.get())
        for r in self.rows:
            r["attr_value"] = model.fmt_value(r["values"].get(attr_id)) if attr_id else ""
        self.table.set_heading("attr_value", self.attr.get().split("  ", 1)[-1][:22] if attr_id else "—")
        self.table.set_rows(shown, row_tag=lambda r: "review" if r["to_review"] else None)
        self.filter_note.configure(text=note)
        self.sel_label.configure(text=model.selection_text(self.rows, shown) if self.rows else
                                 "No products in this category yet – add datasheets and import them.")

    def clear_filters(self):
        self.search.set("")
        self.attr.set(model.NO_ATTRIBUTE)
        self.wanted.set("")
        self.reviewed_only.set(False)
        for v in self.brand_vars.values():
            v.set(True)

    # ---- ticks
    def toggled(self, _row):
        self._save_ticks()

    def tick_shown(self, on: bool):
        for r in self.table.rows:
            r["_tick"] = on
        self.table.refresh_ticks()
        self._save_ticks()

    def _save_ticks(self):
        self.app.set_unticked([r["model"] for r in self.rows if not r["_tick"]])
        self.sel_label.configure(text=model.selection_text(self.rows, self.table.rows))

    # ---- datasheets
    def open_folder(self):
        folder = self.files.get("folder")
        if folder and not folder.exists():
            folder.mkdir(parents=True, exist_ok=True)
        self.app.open_path(folder)

    def open_datasheet(self, row):
        from readers import datasheet_path
        p = datasheet_path(self.app.cfg, row["model"], self.app.category)
        if p:
            self.app.open_path(p)
        else:
            self.app.info(f"No datasheet named “{row['model']}.pdf” was found in the category's folders.")

    def add_datasheets(self):
        paths = filedialog.askopenfilenames(parent=self, title="Add datasheets (one PDF per model)",
                                            filetypes=[("PDF datasheets", "*.pdf")])
        if not paths:
            return
        from apply import add_datasheets
        r = add_datasheets(self.app.cfg, list(paths), self.app.category)
        lines = []
        if r["added"]:
            lines.append(f"Copied {len(r['added'])} datasheet(s) into {r['folder']}.")
            for p in r["added"]:
                self.app.log(f"Added datasheet: {p.name}")
        for name, why in r["skipped"]:
            lines.append(f"Skipped {name}: {why}.")
            self.app.log(f"Skipped {name}: {why}.", style="error")
        if r["added"]:
            lines.append("\nThe file name is used as the model name – rename a file before importing if it isn't. "
                         "Then click “Import new datasheets”.")
        self.app.info("\n".join(lines))
        self.refresh()

    def import_new(self):
        new = self.files.get("new", [])
        if self.files.get("error"):
            self.app.info(self.files["error"])
            return
        if not new:
            self.app.info("No new datasheets to import. Use “Add datasheets…” (or put the PDFs in the category's "
                          "datasheets folder) first.")
            return
        from readers import average_cost
        prof, ai = self.app.task_ai("product")  # 24 Nov: its own model if Settings → AI model per task sets one
        pcfg = self.app.cfg.get("profiles", {}).get(prof, {})
        local = str(pcfg.get("provider", "")).casefold() in ("ollama", "local")
        c = self.app.task_choice("product")
        q = model.import_question(len(new), c["label"] if c else self.app.profile_var.get(), local,
                                  average_cost(self.app.cfg, prof, model=ai))
        if not self.ask(q):
            return
        self.app.run_command("specs", f"Import {len(new)} datasheet(s)", self._imported,
                             category=self.app.category, profile=prof, model=ai)

    def _imported(self, result):
        v = result.value or {}
        n, pending = len(v.get("imported", [])), v.get("pending", 0)
        msg = f"Imported {n} product(s); {pending} spec row(s) need checking."
        if v.get("stopped"):
            msg += " Stopped before the end – the rest can be imported later."
        if pending:
            msg += " Review them in step 3 (comes in stage 4) or in the master's Product Specs (Excel)."
        self.app.log(msg, style="note")
        failed = v.get("failed") or []
        if failed:  # 17 Nov: a failure was one log line among the SKIPPED ones – easy to miss
            text = model.failure_text(failed, v.get("halted"))
            self.app.log(text, style="error")
            if model.key_problem(v.get("halted")):  # 18 Nov: offer the fix straight away
                if self.ask(text + "\n\nSet a new API key now?"):
                    self.app.open_key_dialog()
            else:
                self.warn(text)
