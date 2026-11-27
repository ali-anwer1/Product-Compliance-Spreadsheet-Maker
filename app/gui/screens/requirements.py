"""Step 1 when a project is open (19 Nov fixes 1–2): the project's requirements.

Read from the copy's Client Input (readers.requirements). A typed project (project.json source = typed) can be
edited: *Edit requirements* reopens the typed table filled with the rows; *Save changes* writes them back to the
same copy (project.update_typed_copy – in place, all-or-nothing, refused while Excel has it open). A project
mapped from a PDF is read-only here – its corrections go through Review → Client requirements.
*Export requirements…* writes a values-only .xlsx where you choose; *Export redacted PDF…* (PDF projects) copies
the redacted PDF that was sent to the AI model, with a record beside it. *New project…* starts another one.
"""
import datetime as dt
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk  # noqa: F401 – the tests patch screen.messagebox

from gui import model
from gui.typed_table import TypedTable
from gui.widgets import BG, FAIL_FG, PANEL, Panel, Screen, Table, heading, muted


class RequirementsScreen(Screen):
    title = "Project & requirements"

    def __init__(self, parent, app):
        super().__init__(parent, app)
        self.req: dict | None = None
        self.editing = False
        self.edit_start: list[dict] = []  # the typed rows when editing began (to see whether anything changed)
        self.loaded_cat = None

        top = tk.Frame(self, bg=BG)
        top.pack(fill="x", pady=(0, 4))
        self.head = heading(top, "Project & requirements", 16, bg=BG)
        self.head.pack(side="left")
        ttk.Button(top, text="New project…", command=self.app.new_project).pack(side="right")
        self.export_btn = ttk.Button(top, text="Export requirements…", command=self.export)
        self.export_btn.pack(side="right", padx=(0, 6))
        # 6b C: the redacted PDF that went to the AI model + a record (PDF projects only)
        self.redacted_btn = ttk.Button(top, text="Export redacted PDF…",
                                       command=lambda: self.app.export_redacted(self.app.project))
        self.redacted_btn.pack(side="right", padx=(0, 6))
        self.excel_btn = ttk.Button(top, text="Open in Excel", command=self._open_copy)
        self.excel_btn.pack(side="right", padx=(0, 6))
        self.sub = muted(self, "", bg=BG, wrap=900)
        self.sub.pack(fill="x", pady=(0, 8))

        self.panel = Panel(self)
        self.panel.pack(fill="both", expand=True)
        bar = tk.Frame(self.panel, bg=PANEL)
        bar.pack(fill="x", pady=(0, 6))
        self.note = muted(bar, "", wrap=700)
        self.note.pack(side="left")
        self.edit_btn = ttk.Button(bar, text="Edit requirements", command=self.start_edit)
        self.edit_btn.pack(side="right")
        self.save_btn = ttk.Button(bar, text="Save changes", command=self.save)
        self.cancel_btn = ttk.Button(bar, text="Cancel editing", command=self.cancel_edit)

        self.view = tk.Frame(self.panel, bg=PANEL)
        self.view.pack(fill="both", expand=True)
        self.detail = muted(self.view, "", wrap=900)
        self.detail.pack(side="bottom", fill="x", pady=(6, 0))
        self.table = Table(self.view, [("rid", "ID", 80, "w"), ("attribute", "Attribute", 220, "w"),
                                       ("rule", "Rule", 80, "w"), ("value", "Requirement", 95, "w"),
                                       ("value2", "Up to", 70, "w"), ("unit", "Unit", 60, "w"),
                                       ("priority", "Priority", 130, "w"), ("check", "Check", 60, "w"),
                                       ("wording", "Client wording", 320, "w")],
                           height=12, stretch="wording", tags={"check": FAIL_FG},
                           on_select=self._selected)
        self.table.pack(fill="both", expand=True)
        self.edit_frame = tk.Frame(self.panel, bg=PANEL)
        self.tt = TypedTable(self.edit_frame, self.app, on_change=self._edit_changed, height=12, wrap=900)
        self.tt.pack(fill="both", expand=True)

    # ---------------------------------------------------------------- screen protocol
    def refresh(self):
        p = self.app.project
        if not p:
            self.req = None
            self._show()
            return
        if self.editing and self.req and Path(self.req["copy"]) == Path(p["copy"]):
            return  # keep the rows being edited
        if self.editing:
            self._stop_edit()
        cfg, cat, copy = self.app.cfg, p.get("category_name") or self.app.category, p["copy"]

        def load(_ui):
            from project import library_choices
            from readers import products, rank_results, requirements
            req = requirements(copy)
            try:
                ranked_at = rank_results(cfg, copy)["ranked_at"]
            except Exception:
                ranked_at = None
            choices, examples = [], {}
            if req["source"] == "typed":
                choices = library_choices(cfg, cat)
                try:
                    examples = model.value_examples(products(cfg, cat))
                except Exception:
                    examples = {}
            return req, ranked_at, choices, examples
        self.app.read(load, self._loaded)

    def _loaded(self, value):
        req, ranked_at, choices, examples = value
        p = self.app.project
        if not p or Path(p["copy"]) != Path(req["copy"]):
            return  # another project was opened meanwhile
        self.req, self.ranked_at = req, ranked_at
        if choices:
            self.tt.set_choices(choices, examples)
        self._show()

    def _show(self):
        req = self.req
        for w in (self.export_btn, self.excel_btn):
            w.configure(state="normal" if req else "disabled")
        self.redacted_btn.configure(state="normal" if req and req.get("source") != "typed" else "disabled")
        if not req:
            self.head.configure(text="Project & requirements")
            self.sub.configure(text="No project is open. Open one on the Projects screen, or start a New project.")
            self.note.configure(text="")
            self.edit_btn.pack_forget()
            self.table.set_rows([])
            self.detail.configure(text="")
            return
        self.head.configure(text=req["project"] or req["document"])
        self.sub.configure(text=model.requirements_heading(req))
        typed = req["source"] == "typed"
        notes = []
        if model.requirements_stale(req["info"], getattr(self, "ranked_at", None)):
            notes.append("Changed after the last ranking – rank again (step 4).")
        notes.append("Typed by hand – Edit requirements to add, change or remove rows (saved into the same copy)."
                     if typed else "Mapped from the client's PDF – read-only here. Correct a requirement on Review → "
                                   "Client requirements (rows marked CHECK).")
        self.note.configure(text=" ".join(notes))
        if typed and not self.editing:
            self.edit_btn.pack(side="right")
        elif not typed:
            self.edit_btn.pack_forget()
        rows = [model.requirement_row(r) for r in req["rows"]]
        self.table.set_rows(rows, row_tag=lambda r: "check" if r["check"] else None)
        self.detail.configure(text="Select a requirement to see the client's wording and the note in full.")

    def _selected(self, row):
        if not row:
            return
        r = row["_row"]
        lines = [f"{r['id']} {r['attribute']}" + (f" ({r['unit']})" if r["unit"] else "") + f" – {r['rule']}",
                 f"Wording: {r['wording'] or '(none)'}"]
        if r["note"]:
            lines.append(f"Note: {r['note']}")
        if r["flags"]:
            lines.append("To check: " + "; ".join(r["flags"]))
        self.detail.configure(text="\n".join(lines))

    # ---------------------------------------------------------------- editing a typed project
    def start_edit(self):
        if not self.req or self.req["source"] != "typed":
            return
        rows = model.typed_rows_from_requirements(self.req["rows"], self.tt.choices)
        self.tt.set_rows(rows)
        self.edit_start = [dict(r) for r in self.tt.typed]
        self.editing = True
        self.view.pack_forget()
        self.edit_frame.pack(fill="both", expand=True)
        self.edit_btn.pack_forget()
        self.save_btn.pack(side="right")
        self.save_btn.configure(state="disabled")
        self.cancel_btn.pack(side="right", padx=(0, 6))
        self.note.configure(text="Editing – double-click a row for a form (or click a ✎ cell). Save changes writes these rows into "
                                 "the project's copy; the ranking and the client report are then out of date until you "
                                 "rank again.")

    def has_unsaved(self) -> bool:
        return self.editing and self._rows_key(self.tt.typed) != self._rows_key(self.edit_start)

    @staticmethod
    def _rows_key(rows):
        return [(r.get("attr", ""), str(r.get("value", "")), str(r.get("value2", "")), r.get("priority", ""))
                for r in rows]

    def _edit_changed(self):
        if self.editing:
            self.save_btn.configure(state="normal" if self.has_unsaved() else "disabled")

    def cancel_edit(self):
        if self.has_unsaved() and not self.ask("Discard the changes to the requirements?"):
            return
        self._stop_edit()
        self._show()

    def _stop_edit(self):
        self.editing = False
        self.edit_frame.pack_forget()
        self.save_btn.pack_forget()
        self.cancel_btn.pack_forget()
        self.view.pack(fill="both", expand=True)

    def save(self):
        if not self.req:
            return
        rows = self.tt.api_rows()
        cfg, copy = self.app.cfg, self.req["copy"]

        def fn(_ui):
            from project import update_typed_copy
            return update_typed_copy(cfg, copy, rows)
        self.app.run_task("Save the requirements", fn, self._saved)

    def _saved(self, res):
        if not res["saved"]:
            self.app.log("Nothing changed in the requirements.", style="note")
        else:
            parts = [f"{len(res[k])} {w}" for k, w in (("added", "added"), ("changed", "changed"), ("removed", "removed"))
                     if res[k]]
            self.app.log(f"Requirements saved ({', '.join(parts) or 'order changed'}) in {Path(res['copy']).name}. "
                         "Rank again (step 4) for an up-to-date ranking and client report.", style="note")
        self._stop_edit()
        self.note.configure(text="Saved – reading the copy again…")
        self.refresh()

    # ---------------------------------------------------------------- export / open
    def export(self):
        if not self.req:
            return
        name = self.req["project"] or self.req["document"]
        safe = "".join(ch if ch not in '<>:"/\\|?*' else "_" for ch in name).strip() or "project"
        path = filedialog.asksaveasfilename(parent=self, title="Export requirements", defaultextension=".xlsx",
                                            filetypes=[("Excel workbook", "*.xlsx")],
                                            initialfile=f"{safe} - requirements {dt.date.today():%Y-%m-%d}.xlsx")
        if not path:
            return
        copy = self.req["copy"]

        def fn(_ui):
            from project import export_requirements
            return export_requirements(copy, path)

        def done(out):
            self.app.log(f"Requirements exported: {out}", style="note")
            self.app.file("requirements", out)
        self.app.run_task("Export the requirements", fn, done)

    def _open_copy(self):
        if self.req:
            self.app.open_path(self.req["copy"])
