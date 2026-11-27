"""Review → Library (split out of review.py, 26 Nov): the Library's flags and suggested fixes → Apply (fix
editable) → apply_library_marks + `library --apply`; No change needed; Mark Library reviewed."""
import tkinter as tk
from tkinter import ttk

from gui import model
from gui.widgets import PANEL, SaveBar, Table, muted, px, table_pane


class LibraryTab:
    """The Library tab – a part of ReviewScreen (its self is the screen)."""

    def _build_library(self, f):
        # stage 7: where the Library stands (E1) and the two steps of the full check – Excel, then Mark reviewed
        gate = tk.Frame(f, bg="#fff8e6", highlightbackground="#e6c98a", highlightthickness=1, padx=10, pady=6)
        gate.pack(fill="x", pady=(0, 8))
        self.gate = gate
        self.mark_btn = ttk.Button(gate, text="Mark Library reviewed…", command=self.mark_reviewed)
        self.mark_btn.pack(side="right")
        ttk.Button(gate, text="Open the Library in Excel", command=self.open_master).pack(side="right", padx=(0, 6))
        self.gate_text = tk.Label(gate, text="", bg="#fff8e6", anchor="w", justify="left", wraplength=px(640))
        self.gate_text.pack(side="left", fill="x", expand=True)
        muted(f, "Rows the last Library check found suspicious. Tick Apply to use the suggested fix, or double-click "
                 "a row (Edit fix…) to change its fields. If the row is right as it is, select it and press No change "
                 "needed – it is hidden until the flag changes. Apply writes the master (copy kept) – no AI call.",
              wrap=900).pack(fill="x", pady=(0, 4))
        bar = tk.Frame(f, bg=PANEL)
        bar.pack(fill="x", pady=(0, 6))
        ttk.Button(bar, text="Check the Library again", command=self.recheck_library).pack(side="right")
        ttk.Button(bar, text="Edit fix…", command=lambda: self.edit_fix(self.lib_table.selected())
                   ).pack(side="right", padx=(0, 6))
        # 19 Nov: a flag that stays true after its fix (a judgement call) can be kept as it is – hidden here, kept by
        # every Library check while the flag stays the same (Library N = Keep)
        ttk.Button(bar, text=f"{model.NO_CHANGE} / undo", command=self.keep_library).pack(side="right", padx=(0, 6))
        self.show_kept = tk.BooleanVar(value=False)
        ttk.Checkbutton(bar, text=f"Show rows marked {model.NO_CHANGE}", variable=self.show_kept,
                        command=self.show_library).pack(side="right", padx=(0, 10))
        self.lib_note = muted(f, "", wrap=900)
        self.lib_note.pack(fill="x", pady=(0, 6))
        ttk.Button(bar, text="Untick all", command=lambda: self.tick_library(False)).pack(side="left")
        ttk.Button(bar, text="Tick all with a fix", command=lambda: self.tick_library(True)
                   ).pack(side="left", padx=(6, 0))
        self.lib_bar = SaveBar(f, "Apply ticked fixes", self.save_library, lambda: self._discard_tab("library"))
        self.lib_bar.pack(side="bottom", fill="x", pady=(6, 0))
        top, self.lib_detail = table_pane(f)  # table above, the selected row's details below
        self.lib_table = Table(top, [("req", "Attribute", 230, "w"), ("flags", "Flagged because", 330, "w"),
                                     ("fix", "Suggested fix", 300, "w"), ("kept", model.NO_CHANGE, 120, "w")],
                               height=10, stretch="fix", on_toggle=self._lib_toggled, on_open=self.edit_fix,
                               tick_label="Apply", header_tips=model.LIB_TIPS,
                               on_select=lambda r: self.lib_detail.configure(
                                   text=model.library_detail(r and r["_row"], r and self.lib_edits.get(r["id"]))))
        self.lib_table.pack(fill="both", expand=True)

    def show_library(self):
        shown = model.library_shown(self.lib["rows"], self.lib_edits, bool(self.show_kept.get()))
        rows = [model.library_table_row(r, self.lib_edits.get(r["id"])) for r in shown]
        self.lib_table.set_rows(rows, row_tag=lambda r: model.CHANGED if model.library_changed(
            r["_row"], self.lib_edits.get(r["id"])) else None)
        notes = []
        if self.lib.get("error"):
            notes.append(self.lib["error"])
        elif not rows:
            notes.append("No Library row is flagged.")
        n_kept = len(self.lib["rows"]) - len(model.library_shown(self.lib["rows"], self.lib_edits, False))
        if n_kept and not self.show_kept.get():
            notes.append(f"{n_kept} row(s) marked {model.NO_CHANGE} are hidden – tick Show rows marked "
                         f"{model.NO_CHANGE} to see or undo them.")
        reviewed = bool(self.lib.get("reviewed"))
        flagged = sum(1 for r in self.lib["rows"] if r["flags"] and not r["keep"])
        self.gate_text.configure(text=model.library_review_text(reviewed, flagged, n_kept),
                                 bg="#e3f2e6" if reviewed else "#fff8e6")
        self.gate.configure(bg="#e3f2e6" if reviewed else "#fff8e6",
                            highlightbackground="#9cc9a6" if reviewed else "#e6c98a")
        self.mark_btn.configure(text="Library reviewed ✓" if reviewed else "Mark Library reviewed…",
                                state="disabled" if reviewed or self.lib.get("error") else "normal")
        self.lib_note.configure(text="\n".join(notes))
        self.lib_detail.configure(text=model.library_detail(None))
        self._lib_counts()

    def mark_reviewed(self):
        """Library E1 = Yes (D22) – the person says every row was checked, not only the flagged ones."""
        if model.library_marks(self.lib["rows"], self.lib_edits):
            self.app.info("Apply or clear the Library changes not saved yet first.")
            return
        flagged = sum(1 for r in self.lib["rows"] if r["flags"] and not r["keep"])
        q = ("Mark the Library reviewed?\n\nThis says a person has checked EVERY Library row – check type (at least / "
             "at most …), unit, priority and keywords – not only the flagged ones. Every result in this category "
             "depends on it." + (f"\n\n{flagged} row(s) are still flagged (not kept). Continue only if you have "
                                 "looked at them." if flagged else ""))
        if not self.ask(q):
            return
        cfg, cat = self.app.cfg, self.app.category

        def fn(_ui):
            import api
            return api.set_library_reviewed(cfg, True, cat)

        def done(r):
            if r and r.get("changed"):
                self.app.log("Library marked reviewed (Library E1 = Yes; copy kept in masters\\history). Client "
                             "documents can be mapped now.", style="note")
                self.app.offer_project(cat)  # the requirements given in New category → a project (stage 7)
            self.app.refresh_status()
            self.refresh()
        self.app.run_task("Mark the Library reviewed", fn, done)

    def _lib_counts(self):
        rows = self.lib_table.rows
        ticked = sum(1 for r in rows if r["_tick"])
        changed = len(model.library_marks(self.lib["rows"], self.lib_edits))
        self.lib_bar.set(changed, (f"{ticked} of {len(rows)} fix(es) ticked Apply" +
                                   (f" · {changed} change(s) not saved yet" if changed else "")) if rows else " ",
                         can_save=bool(ticked or changed))
        self._tab_labels()

    def keep_library(self):
        """Keep as is for the selected rows (or undo it, for rows already kept)."""
        sel = self.lib_table.selected_all()
        if not sel:
            self.app.info("Select the Library rows to keep as they are first (Shift / Ctrl-click for several).")
            return
        for row in sel:
            r = row["_row"]
            kept = bool(self.lib_edits.get(r["id"], {}).get("keep", r.get("keep", False)))
            model.set_library_keep(self.lib_edits, r, not kept)
        self.show_library()
        self.app.log(f"{len(sel)} row(s) marked – saved to the master with Apply ticked fixes.", style="note")

    def _lib_toggled(self, row):
        self.lib_edits.setdefault(row["id"], {})["apply"] = row["_tick"]
        if row["_tick"]:
            self.lib_edits[row["id"]]["keep"] = False
        self.lib_table.update_row(row)
        self._lib_counts()

    def tick_library(self, on: bool):
        """Tick all with a fix / Untick all (19 Nov). A row without a fix can't be applied, so it stays unticked."""
        skipped = 0
        for row in self.lib_table.rows:
            e = self.lib_edits.get(row["id"], {})
            has_fix = bool(str(e.get("fix", row["_row"]["fix"]) or "").strip())
            if on and not has_fix:
                skipped += on and not row["_tick"]
                continue
            self.lib_edits.setdefault(row["id"], {})["apply"] = on
            if on:
                self.lib_edits[row["id"]]["keep"] = False
            row["_tick"] = on
        self.lib_table.refresh_ticks()
        self.lib_table.refresh_all()
        self._lib_counts()
        if skipped:
            self.app.log(f"{skipped} row(s) have no fix yet – double-click one (or Edit fix…) to write one.", style="note")

    def edit_fix(self, row):
        if not self.need(row, "Select a Library row first."):
            return
        from gui.dialogs import FixDialog
        r = row["_row"]
        e = self.lib_edits.setdefault(row["id"], {})
        d = FixDialog(self, r, e.get("fix", r["fix"]))
        self.wait_window(d)
        if d.result is None:
            if not e:
                self.lib_edits.pop(row["id"], None)
            return
        e["fix"] = d.result
        e["apply"] = bool(d.result.strip())  # a fix written = meant to be applied; no change left = nothing to apply
        row["_tick"] = e["apply"]
        new = model.library_table_row(r, e)
        row.update({k: v for k, v in new.items() if k != "id"})
        self.lib_table.update_row(row)
        self.lib_detail.configure(text=model.library_detail(r, e))
        self._lib_counts()

    def save_library(self):
        marks = model.library_marks(self.lib["rows"], self.lib_edits)
        ticked = sum(1 for r in self.lib_table.rows if r["_tick"])
        if not marks and not ticked:
            return
        cfg, cat = self.app.cfg, self.app.category

        def fn(ui):
            import api
            from apply import apply_library_marks
            marked = apply_library_marks(cfg, marks, cat)
            applied = api.run("library", ui=ui, cfg=cfg, category=cat, apply=True) if ticked else None
            return marked, applied
        self.app.run_task(f"Apply {ticked} Library fix(es)" if ticked else "Save Library changes", fn, self._library_saved)

    def _library_saved(self, value):
        marked, applied = value
        if applied is not None:
            v = applied.value or {}
            kept = len(v.get("kept") or [])
            self.app.log(f"Library: {v.get('applied', 0)} fix(es) applied; {v.get('flagged', 0)} row(s) still flagged"
                         + (f" ({kept} kept as they are)." if kept else "."), style="note")
            text = model.still_flagged_text(v)
            if text:
                self.app.log(text, style="note")
                self.after(200, lambda: self.app.info(text))
        else:
            self.app.log(f"Library: {marked['changed']} row(s) saved (nothing ticked to apply).", style="note")
        self.lib_edits.clear()
        self.refresh()

    def recheck_library(self):
        if model.library_marks(self.lib["rows"], self.lib_edits) and not self.ask(
                "The Library tab has changes that aren't saved – a new check replaces the suggested fixes. "
                "Check again anyway?"):
            return
        self.lib_edits.clear()
        self.app.run_command("library", "Check the Library", lambda _r: self.refresh(), category=self.app.category)
