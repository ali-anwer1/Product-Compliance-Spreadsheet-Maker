"""Review → Client requirements (split out of review.py, 26 Nov): CHECK rows of the open project's client copy →
Requirement / Up to / Priority / Other ID, or Done as it is → apply_check_fixes."""
import tkinter as tk
from tkinter import ttk

from gui import model
from gui.widgets import PANEL, SaveBar, Table, muted, table_pane


class ClientTab:
    """The Client requirements tab – a part of ReviewScreen (its self is the screen)."""

    def _build_client(self, f):
        bar = tk.Frame(f, bg=PANEL)
        bar.pack(fill="x", pady=(0, 6))
        self.client_title = tk.Label(bar, text="", bg=PANEL, font=("Segoe UI", 9, "bold"), anchor="w")
        self.client_title.pack(side="left")
        ttk.Button(bar, text="Open the copy in Excel", command=self._open_copy).pack(side="right")
        self.client_note = muted(f, "", wrap=900)
        self.client_note.pack(fill="x", pady=(0, 6))
        acts = tk.Frame(f, bg=PANEL)
        acts.pack(fill="x", pady=(0, 4))
        ttk.Button(acts, text="Edit…", command=lambda: self.edit_check(self.check_table.selected())).pack(side="left")
        ttk.Button(acts, text="Untick all", command=lambda: self.tick_checks(False)).pack(side="right")
        ttk.Button(acts, text="Tick all Done", command=lambda: self.tick_checks(True)).pack(side="right", padx=(0, 6))
        self.check_bar = SaveBar(f, "Save to the client copy", self.save_checks, lambda: self._discard_tab("client"))
        self.check_bar.pack(side="bottom", fill="x", pady=(6, 0))
        top, self.check_detail = table_pane(f)  # table above, the selected row's details below
        # 23 Nov: fewer columns – the client's wording and "map to another attribute" are in the text below / form
        self.check_table = Table(top, [("attr", "Attribute", 230, "w"), ("rule", "Rule", 80, "w"),
                                       ("value", "Requirement ✎", 110, "w"), ("value2", "Up to ✎", 80, "w"),
                                       ("unit", "Unit", 60, "w"), ("priority", "Priority ✎", 90, "w"),
                                       ("flags", "Flagged because", 220, "w")],
                                 height=10, stretch="flags", on_toggle=self._check_toggled, tick_label="Done",
                                 editors={"value": None, "value2": None, "priority": model.PRIORITIES},
                                 on_edit=self._check_edited, on_select=self._check_selected,
                                 on_edit_row=self.edit_check, header_tips=model.CHECK_TIPS)
        self.check_table.pack(fill="both", expand=True)

    def show_checks(self):
        project = self.app.project
        if not project:
            self.client_title.configure(text="No project open")
            self.client_note.configure(text="Open a project on the Projects screen (select it → Open) to check its "
                                            "client requirements here.")
            self.check_table.set_rows([])
            self.check_detail.configure(text="")
            self.check_bar.set(0, " ")
            self._tab_labels()
            return
        copy = self.checks.get("copy")
        self.client_title.configure(text=f"Project: {project['document']}" + (f"   ·   copy: {copy.name}" if copy else ""))
        notes = []
        if self.checks.get("error"):
            notes.append(self.checks["error"])
        if self.checks.get("reference_note"):
            notes.append(f"Reference model: {self.checks['reference_note']} – fix it in the copy (Client Input B7 / D7).")
        if copy and not self.checks["rows"]:
            notes.append("No requirement is marked CHECK in this copy – nothing to review here.")
        elif copy:
            notes.append("Requirements the AI wasn't sure about (marked CHECK). Double-click a row (or Edit…) to "
                         "correct it, or tick Done if it is right as it is. Save clears the CHECK mark of the Done rows.")
        self.client_note.configure(text="\n".join(notes))
        rows = self._check_rows_for_table()
        self.check_table.set_rows(rows, row_tag=lambda r: model.CHANGED if model.check_changed(
            r["_row"], self.check_edits.get(r["id"])) else None)
        self.check_detail.configure(text=model.check_detail(None))
        self._check_counts()

    def _check_rows_for_table(self):
        return [model.check_table_row(r, self.check_edits.get(r["id"]), self.choices) for r in self.checks["rows"]]

    def _check_selected(self, row):
        r = row and row["_row"]
        self.check_detail.configure(text=model.check_detail(r, r and self.check_edits.get(r["id"]), self.choices,
                                                            self.examples))

    def _check_counts(self):
        n = len(self.checks["rows"])
        d = sum(1 for e in self.check_edits.values() if e.get("done"))
        self.check_bar.set(d, (f"{d} of {n} row(s) Done – not saved yet" if d else f"0 of {n} row(s) Done") if n else " ")
        self._tab_labels()

    def edit_check(self, row):
        """The Edit form of one CHECK row (23 Nov)."""
        if not self.need(row):
            return
        r = row["_row"]
        title, note, fields = model.check_form(r, self.check_edits.get(r["id"]), self.choices, self.examples)

        def ok(out):
            model.check_form_result(r, out, self.check_edits, self.choices)
            new = model.check_table_row(r, self.check_edits.get(r["id"]), self.choices)
            row.update({k: v for k, v in new.items() if k != "id"})
            self.check_table.update_row(row)
            self._check_selected(row)
            self._check_counts()
        self._form(title, note, fields, ok)

    def _check_toggled(self, row):
        model.set_check_edit(self.check_edits, row["_row"], "done", row["_tick"])
        self.check_table.update_row(row)
        self._check_counts()

    def tick_checks(self, on: bool):
        """Tick all / Untick all (19 Nov). Unticking keeps typed corrections, but they won't be saved."""
        for row in self.check_table.rows:
            model.set_check_edit(self.check_edits, row["_row"], "done", on)
            row["_tick"] = on
        self.check_table.refresh_ticks()
        self.check_table.refresh_all()
        self._check_counts()

    def _check_edited(self, row, key, value):
        if key == "new_id":  # a Library label → its ID ("(keep this attribute)" → the row's own)
            value = model.other_id_from_label(value, self.choices)
        model.set_check_edit(self.check_edits, row["_row"], key, value)
        new = model.check_table_row(row["_row"], self.check_edits.get(row["id"]), self.choices)
        row.update({k: v for k, v in new.items() if k != "id"})
        self.check_table.update_row(row)
        self._check_selected(row)
        self._check_counts()

    def save_checks(self):
        fixes = model.check_fixes(self.checks["rows"], self.check_edits)
        copy = self.checks.get("copy")
        if not fixes or not copy:
            return

        def fn(_ui):
            from apply import apply_check_fixes
            return apply_check_fixes(copy, fixes)
        self.app.run_task(f"Save {len(fixes)} client requirement fix(es)", fn, self._checks_saved)

    def _checks_saved(self, r):
        self.app.log(f"Saved {r['changed']} row(s) in {r['copy'].name}; {r['remaining']} CHECK row(s) left. "
                     "Rank again (step 4) so the ranking and the client report use them.",
                     style="note")
        self.check_edits.clear()
        self.refresh()

    def _open_copy(self):
        copy = self.checks.get("copy")
        if copy:
            self.app.open_path(copy)
        else:
            self.app.info("No project open – open one on the Projects screen first.")
