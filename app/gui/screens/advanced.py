"""Advanced (GUI stage 7c, 24 Nov) – for checking how well the AI works and for troubleshooting. Normal work
doesn't need this page.

A. Compare AI models: one product's saved replies from every model side by side (`compare`). *Add a model* reads that
   one datasheet with a model that has no reply yet (`specs --dry-run --reread --only` – an AI call after a Yes/No,
   nothing written; 24 Nov, user), then compares. The saved replies table (26 Nov, user): *Use for the master…*
   puts one reply's values into the master (replies.use_reply – no AI call, asks first), *Delete reply…* moves one
   model's replies to the bin.
B. Accuracy: start a golden file for a product (`eval --init`), fill in the right values in Excel, then score every
   model's cached replies against it (`eval`) – no AI call. Help → How it works → Measuring the AI.
C. AI cost: outputs\\logs\\usage.csv summed per month and model.
D. Tools: run the tests (in a separate process – they replace parts of tkinter), show the test (mock) profile in the
   AI model list, open the logs folder / config.toml / the project folder.
"""
import os
import subprocess
import sys
import tkinter as tk
from tkinter import ttk

from gui import model
from gui.widgets import BG, PANEL, Panel, Screen, ScrollPage, Table, heading, muted


class AdvancedScreen(Screen):
    title = "Advanced"

    def __init__(self, parent, app):
        super().__init__(parent, app)
        page = ScrollPage(self)  # 26 Nov (user): scrolls instead of squeezing C and D when the window is short
        page.pack(fill="both", expand=True)
        top = tk.Frame(page.body, bg=BG)
        top.pack(fill="x", pady=(0, 10))
        heading(top, "Advanced", 16, bg=BG).pack(side="left")
        muted(top, "For checking how well the AI works, costs and troubleshooting – normal work doesn't need this "
                   "page. Only Compare can call the AI (it asks first).", bg=BG, wrap=760).pack(side="left", padx=(16, 0))
        cols = tk.Frame(page.body, bg=BG)
        cols.pack(fill="both", expand=True)
        cols.columnconfigure(0, weight=1, uniform="c")
        cols.columnconfigure(1, weight=1, uniform="c")
        cols.rowconfigure(1, weight=1)
        a, b, c, d = Panel(cols), Panel(cols), Panel(cols), Panel(cols)
        a.grid(row=0, column=0, sticky="nsew", padx=(0, 8), pady=(0, 8))
        b.grid(row=0, column=1, sticky="nsew", padx=(8, 0), pady=(0, 8))
        c.grid(row=1, column=0, sticky="nsew", padx=(0, 8))
        d.grid(row=1, column=1, sticky="nsew", padx=(8, 0))
        self._build_compare(a)
        self._build_eval(b)
        self._build_cost(c)
        self._build_tools(d)

    # ---------------------------------------------------------------- A. compare
    def _build_compare(self, f):
        heading(f, "A. Compare AI models").pack(anchor="w")
        muted(f, "One product's saved replies from every AI model side by side (an Excel workbook): which values "
                 "differ, which quotes weren't found. Add a model to read the datasheet with it first (you are asked).",
              wrap=470).pack(anchor="w", pady=(4, 8))
        row = tk.Frame(f, bg=PANEL)
        row.pack(fill="x")
        tk.Label(row, text="Product", bg=PANEL).pack(side="left")
        self.cmp_product = tk.StringVar()
        self.cmp_box = ttk.Combobox(row, textvariable=self.cmp_product, state="readonly", width=34)
        self.cmp_box.pack(side="left", padx=(8, 8))
        self.cmp_box.bind("<<ComboboxSelected>>", lambda e: self.load_models())
        ttk.Button(row, text="Compare", command=self.compare).pack(side="left")
        self.cmp_saved = muted(f, "", wrap=470)
        self.cmp_saved.pack(anchor="w", pady=(6, 0))
        # 26 Nov (user): the saved replies as a table – use one for the master, or delete one
        self.reply_table = Table(f, [("model", "AI model", 230, "w"), ("saved", "Saved", 120, "w"),
                                     ("master", "In master", 70, "center")], height=4, stretch="model",
                                 header_tips={"master": "✓ = the master's values for this product came from this "
                                                        "reply (Products → Notes)."})
        self.reply_table.pack(fill="x", pady=(4, 0))
        row = tk.Frame(f, bg=PANEL)
        row.pack(fill="x", pady=(4, 0))
        ttk.Button(row, text="Use for the master…", command=self.use_reply).pack(side="left")
        ttk.Button(row, text="Delete reply…", command=self.delete_reply).pack(side="left", padx=(8, 0))
        self.replies: list[dict] = []
        row = tk.Frame(f, bg=PANEL)
        row.pack(fill="x", pady=(6, 0))
        tk.Label(row, text="Add a model", bg=PANEL).pack(side="left")
        self.cmp_other = tk.StringVar()
        self.cmp_other_box = ttk.Combobox(row, textvariable=self.cmp_other, state="readonly", width=34)
        self.cmp_other_box.pack(side="left", padx=(8, 8))
        ttk.Button(row, text="Read and compare", command=self.read_and_compare).pack(side="left")
        self.cmp_others: list[dict] = []

    def load_models(self):
        """Which models have a saved reply for the chosen product; the others can be added."""
        cfg, cat, name = self.app.cfg, self.app.category, self.cmp_product.get()
        if not name:
            return self._show_models([])

        def fn(_ui):
            from replies import saved_replies
            return saved_replies(cfg, cat, name)
        self.app.read(fn, self._show_models)

    def _show_models(self, replies: list[dict]):
        self.replies = replies
        self.reply_table.set_rows(model.reply_rows(self.app.ai_choices, replies))
        saved_labels, self.cmp_others = model.compare_options(self.app.ai_choices, {r["key"] for r in replies})
        self.cmp_saved.configure(text=(f"Saved replies ({len(saved_labels)}) – select one to use it for the master "
                                       "or delete it:") if saved_labels else "No saved replies for this product.")
        labels = [c["label"] for c in self.cmp_others]
        self.cmp_other_box.configure(values=labels)
        if self.cmp_other.get() not in labels:
            self.cmp_other.set(labels[0] if labels else "")

    def compare(self, _res=None):
        name = self.cmp_product.get()
        if not name:
            self.app.info("Choose a product (only products with a saved AI reply are listed).")
            return
        self.app.run_command("compare", f"Compare AI models – {name}", lambda _r: self.load_models(),
                             category=self.app.category, model=name)

    def _chosen_reply(self) -> dict | None:
        row = self.reply_table.selected()
        return self.need(next((r for r in self.replies if row and r["key"] == row["id"]), None),
                         "Select a saved reply in the table first.")

    def use_reply(self):
        """The chosen reply's values replace the product's values in the master (no AI call; asks first)."""
        r, name, cfg, cat = self._chosen_reply(), self.cmp_product.get(), self.app.cfg, self.app.category
        if not r:
            return
        label = model.reply_rows(self.app.ai_choices, [r])[0]["model"]
        if r["in_master"]:
            self.app.info(f"The master's values for {name} already come from {label}.")
            return

        def preview(_ui):
            from replies import use_reply
            return use_reply(cfg, cat, name, r["key"], dry_run=True)

        def ask(p):
            if not self.ask(model.use_reply_question(name, label, p)):
                return

            def fn(_ui):
                from replies import use_reply
                return use_reply(cfg, cat, name, r["key"])

            def done(res):
                self.app.log(f"{name}: values from {label} are in the master ({res['pending']} Pending). "
                             f"Before: {res['history']}", style="note")
                self.load_models()
            self.app.run_task(f"Use {label} for {name}", fn, done)
        self.app.run_task(f"Check the {label} reply for {name}", preview, ask)

    def delete_reply(self):
        from cleanup import bin_root
        r, name, cfg, cat = self._chosen_reply(), self.cmp_product.get(), self.app.cfg, self.app.category
        if not r:
            return
        label = model.reply_rows(self.app.ai_choices, [r])[0]["model"]
        if not self.ask(model.delete_reply_question(
                name, label, len(r["files"]), r["in_master"], bin_root(cfg))):
            return

        def fn(_ui):
            from replies import delete_reply
            return delete_reply(cfg, cat, name, r["key"])

        def done(res):
            self.app.log(f"{name}: the reply from {label} moved to {res['bin']}", style="note")
            self.refresh()  # the product may have no reply left – the drop-down lists only products with one
        self.app.run_task(f"Delete the {label} reply for {name}", fn, done)

    def read_and_compare(self):
        """Read the product's datasheet with one more model (an AI call, nothing written), then compare them all."""
        from readers import average_cost
        name = self.cmp_product.get()
        c = next((x for x in self.cmp_others if x["label"] == self.cmp_other.get()), None)
        if not name or not c:
            self.app.info("Choose a product and the model to add.")
            return
        avg = average_cost(self.app.cfg, c["profile"], model=c["model"])
        if not self.ask(model.compare_question(name, [c], [avg])):
            return
        self.app.run_command("specs", f"Read {name} with {c['label']}", self.compare, category=self.app.category,
                             profile=c["profile"], model=c["model"] if c["model"] != c.get("configured") else None,
                             dry_run=True, reread=True, only=name)

    # ---------------------------------------------------------------- B. eval
    def _build_eval(self, f):
        heading(f, "B. Accuracy against checked values").pack(anchor="w")
        muted(f, "1. Start a golden file for a product – it opens in Excel: type the right value of every attribute "
                 "(look it up in the datasheet yourself), Y in Checked, save as CSV UTF-8. 2. Score every model's "
                 "saved replies against it. 3–4 products per category are enough to start. Help → How it works → Measuring the AI.",
              wrap=470).pack(anchor="w", pady=(4, 8))
        row = tk.Frame(f, bg=PANEL)
        row.pack(fill="x")
        tk.Label(row, text="Product", bg=PANEL).pack(side="left")
        self.ev_product = tk.StringVar()
        self.ev_box = ttk.Combobox(row, textvariable=self.ev_product, state="readonly", width=34)
        self.ev_box.pack(side="left", padx=(8, 8))
        ttk.Button(row, text="Start golden file", command=self.eval_init).pack(side="left")
        ttk.Button(f, text="Score every model", command=self.eval_run).pack(anchor="w", pady=(8, 0))

    def eval_init(self):
        name = self.ev_product.get()
        if not name:
            self.app.info("Choose a product first.")
            return
        self.app.run_command("eval", f"Golden file – {name}", None, category=self.app.category, init=name)

    def eval_run(self):
        self.app.run_command("eval", "Score every model", None, category=self.app.category)

    # ---------------------------------------------------------------- C. cost
    def _build_cost(self, f):
        top = tk.Frame(f, bg=PANEL)
        top.pack(fill="x")
        heading(top, "C. AI cost").pack(side="left")
        ttk.Button(top, text="Open usage.csv", command=self.open_usage).pack(side="right")
        self.cost_note = muted(f, "", wrap=470)
        self.cost_note.pack(anchor="w", pady=(4, 6))
        self.cost_table = Table(f, [("month", "Month", 80, "w"), ("model", "AI model", 220, "w"),
                                    ("calls", "Calls", 60, "e"), ("cost", "US$", 80, "e"), ("time", "Time", 80, "e")],
                                height=8, stretch="model",
                                header_tips={"calls": "Calls to the AI (a saved reply that was reused isn't a call).",
                                             "cost": "From the prices in config.toml – check them against the "
                                                     "provider's price list.",
                                             "time": "Waiting time for the AI, summed."})
        self.cost_table.pack(fill="both", expand=True)

    def open_usage(self):
        from common import folder
        self.app.open_path(folder(self.app.cfg, "logs") / "usage.csv")

    # ---------------------------------------------------------------- D. tools
    def _build_tools(self, f):
        heading(f, "D. Tools").pack(anchor="w")
        row = tk.Frame(f, bg=PANEL)
        row.pack(fill="x", pady=(6, 0))
        ttk.Button(row, text="Run the tests", command=self.run_tests).pack(side="left")
        muted(row, "  2–3 minutes, no AI calls; results in the run log.").pack(side="left")
        self.show_mock = tk.BooleanVar(value=bool(self.app.state.get("show_mock")))
        ttk.Checkbutton(f, text="Show the test profile (mock – replies from tests\\mock, no AI) in the AI model list",
                        variable=self.show_mock, command=self.toggle_mock).pack(anchor="w", pady=(10, 0))
        row = tk.Frame(f, bg=PANEL)
        row.pack(fill="x", pady=(10, 0))
        for text, fn in (("Open logs folder", self.open_logs), ("Open config.toml", self.open_config),
                         ("Open project folder", self.open_root)):
            ttk.Button(row, text=text, command=fn).pack(side="left", padx=(0, 6))
        tk.Label(f, text="Run logs, compare and eval files:", bg=PANEL).pack(anchor="w", pady=(10, 0))
        row = tk.Frame(f, bg=PANEL)  # its own row – one long row was cut off in a narrow window
        row.pack(fill="x", pady=(2, 0))
        tk.Label(row, text="older than", bg=PANEL).pack(side="left")
        self.clean_days = tk.StringVar(value="30")
        ttk.Combobox(row, textvariable=self.clean_days, values=["7", "14", "30", "60", "90"], width=4,
                     state="readonly").pack(side="left", padx=(6, 4))
        tk.Label(row, text="days:", bg=PANEL).pack(side="left")
        ttk.Button(row, text="Move to the bin…", command=self.clean_outputs).pack(side="left", padx=(6, 6))
        ttk.Button(row, text="Open the bin", command=self.open_bin).pack(side="left")
        muted(f, "config.toml holds the AI profiles, prices, folders and categories – edit it with care, then restart "
                 "the window (Help → For developers → Settings).", wrap=470).pack(anchor="w", pady=(8, 0))

    def clean_outputs(self):
        from cleanup import bin_root, old_outputs
        days = int(self.clean_days.get() or 30)
        items = old_outputs(self.app.cfg, days)
        if not items:
            self.app.info(f"Nothing in the logs folder is older than {days} days.")
            return
        if not self.ask(model.clean_question(items, days, self.app.cfg["_dir"], bin_root(self.app.cfg))):
            return
        cfg = self.app.cfg

        def fn(_ui):
            from cleanup import clean_outputs
            return clean_outputs(cfg, days)
        self.app.run_task("Clean up old outputs", fn,
                          lambda r: self.app.log(f"{len(r['moved'])} item(s) moved to {r['bin']}", style="note"))

    def open_bin(self):
        from cleanup import bin_root
        b = bin_root(self.app.cfg)
        b.mkdir(parents=True, exist_ok=True)
        self.app.open_path(b)

    def toggle_mock(self):
        self.app.state["show_mock"] = bool(self.show_mock.get())
        self.app.save_state()
        self.app.refresh_models()

    def open_logs(self):
        from common import folder
        self.app.open_path(folder(self.app.cfg, "logs"))

    def open_config(self):
        self.app.open_path(self.app.cfg.get("_path") or self.app.cfg["_dir"] / "config.toml")

    def open_root(self):
        self.app.open_path(self.app.cfg["_dir"])

    def run_tests(self):
        """`run.py test` in its own process (the tests swap parts of tkinter – never inside the window)."""
        root = self.app.cfg["_dir"]
        exe = sys.executable
        if exe.lower().endswith("pythonw.exe"):  # same venv, the console interpreter
            alt = exe[:-len("pythonw.exe")] + "python.exe"
            exe = alt if os.path.exists(alt) else exe

        def fn(ui):
            flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
            env = dict(os.environ, PYTHONIOENCODING="utf-8")
            p = subprocess.Popen([exe, str(root / "run.py"), "test"], cwd=str(root), stdout=subprocess.PIPE,
                                 stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace",
                                 creationflags=flags, env=env)
            for line in p.stdout:
                ui.message(line.rstrip())
                if getattr(ui, "cancelled", lambda: False)():
                    p.terminate()
                    ui.message("Stopped.")
                    break
            return p.wait()

        def done(code):
            self.app.log("Tests: all passed." if code == 0 else f"Tests: some failed (exit code {code}) – see above.",
                         style="note" if code == 0 else "error")
        self.app.run_task("Run the tests", fn, done)

    # ---------------------------------------------------------------- refresh
    def refresh(self):
        cfg, cat = self.app.cfg, self.app.category

        def load(_ui):
            from readers import cached_products, usage_summary
            try:
                prods = cached_products(cfg, cat)
            except Exception:  # noqa: BLE001 – shown as an empty list
                prods = []
            return {"products": prods, "usage": usage_summary(cfg)}
        self.app.read(load, self._loaded)

    def _loaded(self, out):
        prods = out["products"]
        for box, var in ((self.cmp_box, self.cmp_product), (self.ev_box, self.ev_product)):
            box.configure(values=prods)
            if var.get() not in prods:
                var.set(prods[0] if prods else "")
        self.load_models()
        u = out["usage"]
        self.cost_table.set_rows([{"id": f"{r['month']}|{r['model']}", "month": r["month"], "model": r["model"],
                                   "calls": r["calls"], "cost": f"{r['cost']:.4f}",
                                   "time": model.duration_text(r["seconds"])} for r in u["rows"]])
        self.cost_note.configure(text=(f"Total so far: US${u['total']:.4f} over {sum(r['calls'] for r in u['rows'])} "
                                       "AI call(s)." if u["rows"] else "No AI calls logged yet."))
