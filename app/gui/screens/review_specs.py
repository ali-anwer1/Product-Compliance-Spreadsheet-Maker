"""Review → Product specs (split out of review.py, 26 Nov): Pending rows of the master's Product Specs, grouped by
why they need a person → OK / Fix (new value) / Not stated → apply_spec_decisions."""
import tkinter as tk
from tkinter import ttk

from gui import model
from gui.widgets import PANEL, SaveBar, Table, muted, table_pane


class SpecsTab:
    """The Product specs tab – a part of ReviewScreen (its self is the screen)."""

    def _build_specs(self, f):
        bar = tk.Frame(f, bg=PANEL)
        bar.pack(fill="x", pady=(0, 6))
        muted(bar, "Values the AI read from datasheets that the script couldn't confirm. Pick a group, then decide "
                   "each row – double-click it (or Edit…) for a form: OK, Fix with the right value, or Not stated.",
              wrap=640).pack(side="left")
        self.model_var = tk.StringVar(value=model.ALL_MODELS)
        self.model_box = ttk.Combobox(bar, textvariable=self.model_var, state="readonly", width=24,
                                      values=[model.ALL_MODELS])
        self.model_box.pack(side="right")
        tk.Label(bar, text="Product", bg=PANEL).pack(side="right", padx=(0, 6))
        self.model_var.trace_add("write", lambda *_: self.show_specs())

        self.group_table = Table(f, [("group", "Why it needs checking", 420, "w"), ("count", "Rows", 60, "e"),
                                     ("decided", "Decided", 70, "e")], height=4, stretch="group",
                                 on_select=self._group_chosen)
        self.group_table.pack(fill="x")

        acts = tk.Frame(f, bg=PANEL)
        acts.pack(fill="x", pady=(8, 4))
        tk.Label(acts, text="Selected rows:", bg=PANEL).pack(side="left")
        for text, d in (("OK", "OK"), ("Not stated", "Not stated"), ("Undecided", "")):
            ttk.Button(acts, text=text, command=lambda d=d: self.mark_specs(d, selected=True)).pack(side="left", padx=(6, 0))
        ttk.Button(acts, text="Edit…", command=lambda: self.edit_spec(self.spec_table.selected())
                   ).pack(side="left", padx=(16, 0))
        ttk.Button(acts, text="Open datasheet", command=lambda: self.spec_table.selected() and
                   self._open_datasheet(self.spec_table.selected())).pack(side="left", padx=(6, 0))
        ttk.Button(acts, text="Clear all shown", command=lambda: self.mark_specs("", selected=False)).pack(side="right")
        ttk.Button(acts, text="Mark all shown Not stated",
                   command=lambda: self.mark_specs("Not stated", selected=False)).pack(side="right", padx=(0, 6))
        ttk.Button(acts, text="Mark all shown OK", command=lambda: self.mark_specs("OK", selected=False)
                   ).pack(side="right", padx=(0, 6))

        self.spec_bar = SaveBar(f, "Save decisions to the master", self.save_specs,
                                lambda: self._discard_tab("specs"))
        self.spec_bar.pack(side="bottom", fill="x", pady=(6, 0))
        top, self.spec_detail = table_pane(f)  # table above, the selected row's details below
        self.spec_table = Table(top, [("model", "Model", 170, "w"), ("attribute", "Attribute", 240, "w"),
                                      ("value", "Value read", 150, "w"), ("decision", "Decision ✎", 110, "w"),
                                      ("new_value", "New value ✎", 130, "w")],
                                height=9, stretch="attribute", selectmode="extended",
                                editors={"decision": model.DECISIONS, "new_value": None}, on_edit=self._spec_edited,
                                on_select=lambda r: self.spec_detail.configure(text=model.spec_detail(r and r["_row"])),
                                on_open=self._open_datasheet, on_edit_row=self.edit_spec,
                                header_tips=model.SPEC_TIPS)
        self.spec_table.pack(fill="both", expand=True)

    def _group_chosen(self, row):
        if row:
            self.group = row["id"]
            self._fill_spec_rows()

    def show_specs(self):
        groups = model.spec_groups(self.specs, self.model_var.get())
        self._groups = groups
        rows = model.spec_group_rows(groups, self.spec_dec)
        if self.group not in {g["id"] for g in rows}:
            self.group = model.ALL_GROUPS
        self.group_table.set_rows(rows)
        self.group_table.select_ids([self.group])
        self._fill_spec_rows()

    def _shown_specs(self) -> list[dict]:
        groups = getattr(self, "_groups", [])
        if self.group == model.ALL_GROUPS:
            return [r for g in groups for r in g["rows"]]
        return next((g["rows"] for g in groups if g["id"] == self.group), [])

    def _fill_spec_rows(self):
        rows = [model.spec_table_row(r, self.spec_dec.get(model.spec_key(r))) for r in self._shown_specs()]
        self.spec_table.set_rows(rows, row_tag=lambda r: model.CHANGED if model.spec_changed(r) else None)
        self.spec_detail.configure(text=model.spec_detail(None))
        self._spec_counts()

    def _spec_counts(self):
        n = len({model.spec_key(r) for r in self.specs})
        d = sum(1 for k in {model.spec_key(r) for r in self.specs} if k in self.spec_dec)
        self.spec_bar.set(d, (model.decided_text(d, n) + (" – not saved yet" if d else "")) if n else
                          "No spec rows to check – every imported value is reviewed.")
        self._tab_labels()
        for g in self.group_table.rows:
            rows = self.specs if g["id"] == model.ALL_GROUPS else \
                next((x["rows"] for x in getattr(self, "_groups", []) if x["id"] == g["id"]), [])
            g["decided"] = sum(1 for r in rows if model.spec_key(r) in self.spec_dec)
            self.group_table.update_row(g)

    def _spec_edited(self, row, key, value):
        r = row["_row"]
        if key == "decision":
            cur = self.spec_dec.get(model.spec_key(r), {})
            model.set_spec_decision(self.spec_dec, r, value, cur.get("value") if value == "Fix" else None)
        else:
            model.set_spec_decision(self.spec_dec, r, "Fix" if value.strip() else "", value)
        self._redraw_spec_rows()

    def edit_spec(self, row):
        """The Edit form of one spec row (23 Nov)."""
        if not self.need(row):
            return
        r = row["_row"]
        title, note, fields = model.spec_form(r, self.spec_dec.get(model.spec_key(r)))

        def ok(out):
            model.spec_form_result(r, out, self.spec_dec)
            self._redraw_spec_rows()
        self._form(title, note, fields, ok)

    def mark_specs(self, decision: str, selected: bool):
        rows = self.spec_table.selected_all() if selected else self.spec_table.rows
        if not rows:
            self.app.info("Select one or more rows first (Shift- or Ctrl-click for several)." if selected else
                          "No rows shown.")
            return
        for row in rows:
            model.set_spec_decision(self.spec_dec, row["_row"], decision)
        self._redraw_spec_rows()

    def _redraw_spec_rows(self):
        for row in self.spec_table.rows:
            d = self.spec_dec.get(model.spec_key(row["_row"]), {})
            row["decision"], row["new_value"] = d.get("decision", ""), d.get("value", "")
            self.spec_table.update_row(row)
        self._spec_counts()

    def save_specs(self):
        decisions, problems = model.spec_decisions(self.specs, self.spec_dec)
        if problems:
            self.warn("Fix these first – nothing was saved:\n\n" + "\n".join(problems[:12])
                      + (f"\n… and {len(problems) - 12} more" if len(problems) > 12 else ""))
            return
        if not decisions:
            return
        cfg, cat = self.app.cfg, self.app.category

        def fn(_ui):
            from apply import apply_spec_decisions
            return apply_spec_decisions(cfg, decisions, cat)
        self.app.run_task(f"Save {len(decisions)} spec decision(s)", fn, self._specs_saved)

    def _specs_saved(self, r):
        self.app.log(f"Saved {r['changed']} decision(s) to {r['workbook'].name}"
                     + (f" (copy of the master before: {r['history'].name})" if r.get("history") else "") + ".", style="note")
        if r.get("note"):
            self.app.log(r["note"], style="note")
        self.spec_dec.clear()
        self.refresh()

    def _open_datasheet(self, row):
        from readers import datasheet_path
        p = datasheet_path(self.app.cfg, row["_row"]["model"] if "_row" in row else row["model"], self.app.category)
        if p:
            self.app.open_path(p)
        else:
            self.app.info(f"No datasheet named “{row['model']}.pdf” was found in the category's folders.")
