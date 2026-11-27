"""Step 4 – Rank (GUI plan stage 6, 19 Nov).

The current project's copy: Top N (2–10) and Rank order (Settings B33, D52) → *Rank n selected products* runs
`rank --models` with the products ticked on step 2 (D50). Before ranking, the copy is refreshed from the master
when the master changed after the copy was made (project.refresh_copy – spec decisions, new imports; D51) or a
ticked product isn't in the copy yet. The table (click a heading to sort): rank, ★ = in Compliance row 3, model,
score, status (D43), Mandatory misses, NOT STATED. *Why?* shows the selected product's misses and not-stated
items; *Copy not-stated list* puts them on the clipboard (for the vendor). An already-ranked project shows its
last ranking (readers.rank_results) without running anything.
"""
import tkinter as tk
from pathlib import Path
from tkinter import ttk

from gui import model
from gui.widgets import BG, CHANGED_BG, PANEL, Panel, Screen, Table, heading, muted

TOPS = [str(n) for n in range(2, 11)]


class RankScreen(Screen):
    title = "Rank"

    def __init__(self, parent, app):
        super().__init__(parent, app)
        self.results: dict | None = None
        self.copy = None             # the copy the screen shows
        self.copy_order = ""         # its Settings B33
        self.models: list[str] = []  # the master's products
        self.copy_has: list[str] = []
        self.master_newer = False
        self.info: dict = {}

        top = tk.Frame(self, bg=BG)
        top.pack(fill="x", pady=(0, 4))
        self.head = heading(top, "Rank", 16, bg=BG)
        self.head.pack(side="left")
        self.sub = muted(self, "", bg=BG, wrap=900)
        self.sub.pack(fill="x", pady=(0, 8))

        ctl = Panel(self)
        ctl.pack(fill="x", pady=(0, 8))
        row = tk.Frame(ctl, bg=PANEL)
        row.pack(fill="x")
        tk.Label(row, text="Top", bg=PANEL).pack(side="left")
        self.top_var = tk.StringVar(value="5")
        ttk.Combobox(row, textvariable=self.top_var, values=TOPS, state="readonly", width=4).pack(side="left", padx=(6, 4))
        muted(row, "into Compliance row 3 and the client report").pack(side="left", padx=(0, 18))
        tk.Label(row, text="Rank order", bg=PANEL).pack(side="left")
        self.order_var = tk.StringVar(value="Mandatory first")
        box = ttk.Combobox(row, textvariable=self.order_var, values=["Mandatory first", "Score first"], state="readonly",
                           width=16)
        box.pack(side="left", padx=(6, 6))
        box.bind("<<ComboboxSelected>>", lambda e: self._order_changed())
        self.order_flag = tk.Label(row, text="", bg=PANEL, fg="#5c4a00")
        self.order_flag.pack(side="left")
        self.rank_btn = ttk.Button(row, text=model.rank_button_text(0), command=self.rank)
        self.rank_btn.pack(side="right")
        self.order_text = muted(ctl, "", wrap=900)
        self.order_text.pack(anchor="w", pady=(4, 0))
        self.refresh_var = tk.BooleanVar(value=False)
        self.refresh_chk = ttk.Checkbutton(ctl, text="Refresh the copy from the master first (new or corrected product "
                                                     "data; your requirements, picks, overrides and settings are kept)",
                                           variable=self.refresh_var)
        self.notes = muted(ctl, "", wrap=900)
        self.notes.pack(anchor="w", pady=(4, 0))

        bottom = tk.Frame(self, bg=BG)
        bottom.pack(side="bottom", fill="x", pady=(8, 0))
        self.csv_btn = ttk.Button(bottom, text="Open full ranking (CSV)", command=lambda: self._open("csv"))
        self.csv_btn.pack(side="right")
        self.report_btn = ttk.Button(bottom, text="Open client report", command=lambda: self._open("report"))
        self.report_btn.pack(side="right", padx=(0, 6))
        self.excel_btn = ttk.Button(bottom, text="Open in Excel", command=lambda: self._open("copy"))
        self.excel_btn.pack(side="right", padx=(0, 6))
        self.count = muted(bottom, "", bg=BG)
        self.count.pack(side="left")

        body = tk.Frame(self, bg=BG)
        body.pack(fill="both", expand=True)
        body.columnconfigure(0, weight=5, uniform="b")
        body.columnconfigure(1, weight=2, uniform="b")
        body.rowconfigure(0, weight=1)
        left, right = Panel(body), Panel(body)
        left.grid(row=0, column=0, sticky="nsew", padx=(0, 8))
        right.grid(row=0, column=1, sticky="nsew")
        self.table = Table(left, [("rank", "#", 30, "e"), ("star", "★", 26, "center"), ("model", "Model", 130, "w"),
                                  ("score", "Score", 56, "e"), ("bar", "", 60, "w"), ("status", "Status", 250, "w"),
                                  ("mand", "Mand. misses", 80, "center"), ("ns", "Not stated", 70, "center")],
                           height=14, stretch="model", sort_by=model.RANK_SORT_BY,
                           tags={model.GOOD: "#1d6431", model.WARN: "#7a4300", model.FAIL: "#a3221b"},
                           on_select=self._selected)
        self.table.pack(fill="both", expand=True)
        heading(right, "Why?").pack(anchor="w", pady=(0, 6))
        self.copy_btn = ttk.Button(right, text="Copy not-stated list", command=self.copy_not_stated)
        self.copy_btn.pack(side="bottom", anchor="e", pady=(6, 0))
        why_box = tk.Frame(right, bg=PANEL)
        why_box.pack(fill="both", expand=True)
        scroll = ttk.Scrollbar(why_box, orient="vertical")
        self.why = tk.Text(why_box, wrap="word", height=14, font=("Segoe UI", 9), relief="flat", bg=PANEL,
                           borderwidth=0, state="disabled", yscrollcommand=scroll.set)
        scroll.configure(command=self.why.yview)
        scroll.pack(side="right", fill="y")
        self.why.pack(side="left", fill="both", expand=True)
        self._set_why(None)

    # ---------------------------------------------------------------- screen protocol
    def refresh(self):
        p = self.app.project
        if not p:
            self.copy, self.results = None, None
            self._show()
            return
        cfg, cat, copy = self.app.cfg, p.get("category_name") or self.app.category, p["copy"]

        def load(_ui):
            from project import master_changed, read_project
            from readers import copy_models, products, rank_results
            res = rank_results(cfg, copy)
            return {"results": res, "master_newer": master_changed(cfg, copy, cat), "copy_has": copy_models(copy),
                    "models": [x["model"] for x in products(cfg, cat)["products"]], "info": read_project(Path(copy).parent)}
        self.app.read(load, self._loaded)

    def _loaded(self, v):
        p = self.app.project
        if not p or Path(p["copy"]) != Path(v["results"]["copy"]):
            return
        new_copy = self.copy != p["copy"]
        self.copy, self.results = p["copy"], v["results"]
        self.master_newer, self.copy_has, self.models, self.info = v["master_newer"], v["copy_has"], v["models"], v["info"]
        self.copy_order = self.results["order"]
        if new_copy:  # a project just opened: start from what its copy says
            self.order_var.set(self.copy_order)
            chosen = len(self.results["chosen"])
            self.top_var.set(str(min(10, max(2, chosen))) if chosen else "5")
            self.refresh_var.set(self.master_newer)
        elif self.master_newer:
            self.refresh_var.set(True)
        self._show()

    # ---------------------------------------------------------------- what's shown
    def ticked(self) -> list[str]:
        return self.app.selected_models(self.models)

    def missing(self) -> list[str]:
        have = {m.casefold() for m in self.copy_has}
        return [m for m in self.ticked() if m.casefold() not in have]

    def _show(self):
        p = self.app.project
        on = bool(p and self.results is not None)
        self.rank_btn.configure(state="normal" if on else "disabled")
        for w in (self.excel_btn,):
            w.configure(state="normal" if on else "disabled")
        self.report_btn.configure(state="normal" if on and self.results.get("report") else "disabled")
        self.csv_btn.configure(state="normal" if on and self.results.get("csv") else "disabled")
        if not on:
            self.head.configure(text="Rank")
            self.sub.configure(text="No project is open. Open one on the Projects screen, or start a New project (step 1).")
            self.notes.configure(text="")
            self.table.set_rows([])
            self.count.configure(text="")
            self._set_why(None)
            self.refresh_chk.pack_forget()
            return
        self.head.configure(text=f"Rank – {p.get('project') or p['document']}")
        ticked = self.ticked()
        self.rank_btn.configure(text=model.rank_button_text(len(ticked)))
        r = self.results
        when = model.fmt_time(r.get("ranked_at")) if r.get("ranked_at") else ""
        self.sub.configure(text=f"{p['document']} · {p['category']}" + (f" · last ranked {when}" if when else ""))
        stale = model.requirements_stale(self.info, r.get("ranked_at"))
        self.notes.configure(text="\n".join(model.rank_notes(r, self.master_newer, stale, len(ticked), len(self.models),
                                                             self.missing())))
        if self.master_newer or self.missing():
            self.refresh_chk.pack(anchor="w", pady=(4, 0), before=self.notes)
        else:
            self.refresh_chk.pack_forget()
        self._order_changed()
        rows = [model.rank_row(d) for d in r["ranked"]]
        self.table.set_rows(rows, row_tag=lambda x: x["kind"])
        n_top = sum(1 for d in r["ranked"] if d.get("slot"))
        self.count.configure(text=f"{len(rows)} product(s) ranked · ★ {n_top} in Compliance row 3 and the client report"
                             if rows else "")
        self._set_why(None)

    def _order_changed(self):
        from rank_cmd import ORDER_TEXT
        order = self.order_var.get()
        self.order_text.configure(text=f"{order}: {ORDER_TEXT.get(order, '')}.")
        changed = bool(self.copy) and order != self.copy_order
        self.order_flag.configure(text=" changed – applied when you rank " if changed else "",
                                  bg=CHANGED_BG if changed else PANEL)

    def _selected(self, row):
        self._set_why(row["_d"] if row else None)

    def _set_why(self, d):
        self.selected = d
        self.why.configure(state="normal")
        self.why.delete("1.0", "end")
        self.why.insert("1.0", model.why_text(d))
        self.why.configure(state="disabled")
        self.copy_btn.configure(state="normal" if d and d.get("ns_items") else "disabled")

    def copy_not_stated(self):
        p = self.app.project or {}
        text = model.not_stated_list(self.selected, p.get("project") or "")
        if not text:
            return
        self.clipboard_clear()
        self.clipboard_append(text)
        self.app.log(f"Not-stated list of {self.selected['model']} copied ({len(self.selected['ns_items'])} item(s)) – "
                     "paste it into your message to the vendor.", style="note")

    # ---------------------------------------------------------------- ranking
    def rank(self):
        p = self.app.project
        if not p or self.results is None:
            return
        ticked = self.ticked()
        if not ticked:
            self.app.info("No product is ticked on step 2 Products – tick the products to compare first.")
            return
        cfg, cat, copy = self.app.cfg, p.get("category_name") or self.app.category, p["copy"]
        top, order = int(self.top_var.get()), self.order_var.get()
        refresh = bool(self.refresh_var.get()) or bool(self.missing())
        models = ticked if len(ticked) < len(self.models) else None

        def fn(ui):
            import api
            from project import refresh_copy, set_rank_order
            target = copy
            if refresh:
                target = refresh_copy(cfg, copy, cat)
                ui.message(f"Copy refreshed from the master: {Path(target).name} (the earlier copy stays in the folder).")
            set_rank_order(target, order)
            res = api.run("rank", ui=ui, cfg=cfg, category=cat, workbook=str(target), top=top, models=models)
            return target, res
        self.app.run_task(f"Rank {len(ticked)} product(s)", fn, self._ranked)

    def _ranked(self, value):
        target, res = value
        v = res.value or {}
        self.app.log(f"Ranked {len(v.get('ranked', []))} product(s); the top {v.get('top')} are in Compliance row 3 and "
                     "the client report.", style="note")
        target = Path(target)

        def find(_ui):
            from readers import list_projects
            return next((x for x in list_projects(self.app.cfg) if Path(x["copy"]) == target), None)

        def opened(px):
            if px:
                cur = self.app.project or {}
                labels = {px["category"]: cur.get("category", px["category"])}
                self.app.set_project(model.project_row(px, labels), quiet=True)
            self.copy = None  # read the copy again (order, top, refresh tick)
            self.refresh()
        self.app.read(find, opened)

    def _open(self, what: str):
        if what == "copy":
            self.app.open_path(self.copy)
        elif self.results:
            self.app.open_path(self.results.get(what))
