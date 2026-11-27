"""Settings → Set API key… (18 Nov, with GUI stage 4).

The key goes into Windows Credential Manager (credentials.py) – never into the project folder – and is used
from the next run on, before the environment variable. After saving, one free request asks OpenAI whether
the key works for the profile's model.
"""
import tkinter as tk
from tkinter import messagebox, ttk

import credentials
from gui.widgets import APP_NAME, PANEL, heading, modal, muted


def cloud_keys(cfg: dict) -> dict:
    """{api_key_env name: profile name of the first cloud profile using it}."""
    out = {}
    for name, p in cfg.get("profiles", {}).items():
        if str(p.get("provider", "")).casefold() == "openai":
            out.setdefault(p.get("api_key_env", "OPENAI_API_KEY"), name)
    return out


def key_status(cfg: dict, env_name: str) -> str:
    import os
    saved = credentials.get(env_name)
    env = os.environ.get(env_name)
    if saved:
        s = f"Saved in Windows Credential Manager ({credentials.masked(saved)}) – this one is used."
        if env:
            s += f"\nThe environment variable {env_name} is also set ({credentials.masked(env)}) – it is ignored."
        return s
    if env:
        return f"No key saved here. The environment variable {env_name} is used ({credentials.masked(env)})."
    return "No key set yet."


class ApiKeyDialog(tk.Toplevel):
    def __init__(self, app):
        super().__init__(app)
        self.app = app
        self.title("Set API key")
        self.transient(app)
        self.configure(bg=PANEL, padx=16, pady=14)
        self.keys = cloud_keys(app.cfg)
        heading(self, "OpenAI API key").pack(anchor="w")
        muted(self, "Paste the key from platform.openai.com → API keys. It is kept in Windows Credential Manager, "
                    "encrypted with your Windows login – not in the project folder, the logs or config.toml – and "
                    "is used from the next run on. Tip: give the key a monthly spending limit and access to this "
                    "project only.", wrap=520).pack(anchor="w", pady=(4, 10))
        self.name = tk.StringVar(value=next(iter(self.keys), "OPENAI_API_KEY"))
        if len(self.keys) > 1:
            row = tk.Frame(self, bg=PANEL)
            row.pack(fill="x", pady=(0, 6))
            tk.Label(row, text="For", bg=PANEL).pack(side="left")
            box = ttk.Combobox(row, textvariable=self.name, values=list(self.keys), state="readonly", width=28)
            box.pack(side="left", padx=6)
            box.bind("<<ComboboxSelected>>", lambda e: self._show_status())
        self.status = muted(self, "", wrap=520)
        self.status.pack(anchor="w", pady=(0, 8))
        self.key = tk.StringVar()
        self.entry = ttk.Entry(self, textvariable=self.key, show="•", width=60)
        self.entry.pack(fill="x")
        self.reveal = tk.BooleanVar(value=False)
        ttk.Checkbutton(self, text="Show the key", variable=self.reveal,
                        command=lambda: self.entry.configure(show="" if self.reveal.get() else "•")).pack(anchor="w", pady=4)
        btns = tk.Frame(self, bg=PANEL)
        btns.pack(fill="x", pady=(10, 0))
        ttk.Button(btns, text="Close", command=self.destroy).pack(side="right")
        self.remove_btn = ttk.Button(btns, text="Remove saved key", command=self.remove)
        self.remove_btn.pack(side="right", padx=(0, 8))
        self.save_btn = ttk.Button(btns, text="Save and check", command=self.save)
        self.save_btn.pack(side="right", padx=(0, 8))
        if not credentials.available():
            self.entry.configure(state="disabled")
            self.save_btn.configure(state="disabled")
            self.remove_btn.configure(state="disabled")
        self.bind("<Return>", lambda e: self.save())
        self.bind("<Escape>", lambda e: self.destroy())
        self._show_status()
        self.entry.focus_set()
        modal(self)

    def _show_status(self):
        text = key_status(self.app.cfg, self.name.get())
        if not credentials.available():
            text += "\nSaving a key here needs Windows."
        self.status.configure(text=text)

    def save(self):
        name = self.name.get()
        try:
            credentials.save(name, self.key.get())
        except credentials.CredentialError as e:
            messagebox.showwarning(APP_NAME, str(e), parent=self)
            return
        self.key.set("")
        self._show_status()
        self.app.log(f"API key saved for {name} (Windows Credential Manager) – checking it with OpenAI …", style="note")
        self.app.check_api_key(self.keys.get(name))

    def remove(self):
        name = self.name.get()
        if not credentials.get(name):
            messagebox.showinfo(APP_NAME, "No key is saved here.", parent=self)
            return
        if not messagebox.askyesno(APP_NAME, f"Remove the saved key for {name}? Runs then use the environment "
                                             "variable, if it is set.", parent=self):
            return
        try:
            credentials.remove(name)
        except credentials.CredentialError as e:
            messagebox.showwarning(APP_NAME, str(e), parent=self)
            return
        self.app.log(f"Saved API key for {name} removed.", style="note")
        self._show_status()


class FixDialog(tk.Toplevel):
    """Library tab → Edit fix… (19 Nov): every field of the Library row in a form – the current value beside
    the new one, Check and Priority as drop-downs, the script's suggestion filled in and marked. No arrows or
    syntax to type. .result = the fix text for column M ('' = no change), or None (Cancel)."""

    def __init__(self, parent, row: dict, fix: str | None):
        from gui import model
        from prompts import LIBRARY_CHECKS, LIBRARY_PRIORITIES
        from gui.widgets import CHANGED_BG
        super().__init__(parent)
        self.row, self.result = row, None
        self.title(f"Fix for {row['id']} {row['attribute']}")
        self.transient(parent)
        self.configure(bg=PANEL, padx=16, pady=14)
        heading(self, f"{row['id']}  {row['attribute']}").pack(anchor="w")
        if row.get("flags"):
            muted(self, "Flagged: " + " | ".join(row["flags"]), wrap=640).pack(anchor="w", pady=(2, 0))
        muted(self, model.FIX_EXAMPLE, wrap=640).pack(anchor="w", pady=(6, 10))
        values, suggested, problems = model.fix_fields(row, fix)
        current = model.fix_current(row)
        grid = tk.Frame(self, bg=PANEL)
        grid.pack(fill="x")
        for c, text in enumerate(("Field", "Now", "New value")):
            tk.Label(grid, text=text, bg=PANEL, font=("Segoe UI", 9, "bold")).grid(row=0, column=c, sticky="w", padx=(0, 10))
        self.vars = {}
        for i, (key, label) in enumerate(model.FIX_FIELDS, start=1):
            tk.Label(grid, text=label, bg=PANEL).grid(row=i, column=0, sticky="w", padx=(0, 10), pady=2)
            now = current.get(key) or "(empty)"
            tk.Label(grid, text=model.one_line(now, 40), bg=PANEL, fg="#5c5c5c").grid(row=i, column=1, sticky="w",
                                                                                        padx=(0, 10))
            var = tk.StringVar(value=values.get(key, ""))
            if key in ("check", "priority"):
                choices = list(LIBRARY_CHECKS if key == "check" else LIBRARY_PRIORITIES)
                if var.get() and var.get() not in choices:
                    choices.append(var.get())
                w = ttk.Combobox(grid, textvariable=var, values=choices, state="readonly", width=20)
            else:
                w = ttk.Entry(grid, textvariable=var, width=60 if key in ("look_for", "keywords", "exclude", "mapping") else 30)
            w.grid(row=i, column=2, sticky="we", pady=2)
            if key in suggested:
                tk.Label(grid, text="suggested", bg=CHANGED_BG, padx=4).grid(row=i, column=3, sticky="w", padx=(6, 0))
            self.vars[key] = var
        grid.columnconfigure(2, weight=1)
        if problems:
            muted(self, "The old fix had lines the form can't read (left out): " + "; ".join(problems), wrap=640
                  ).pack(anchor="w", pady=(8, 0))
        btns = tk.Frame(self, bg=PANEL)
        btns.pack(fill="x", pady=(12, 0))
        ttk.Button(btns, text="Cancel", command=self.destroy).pack(side="right")
        ttk.Button(btns, text="OK", command=self._ok).pack(side="right", padx=(0, 8))
        ttk.Button(btns, text="Undo all changes", command=self._reset).pack(side="left")
        self.bind("<Escape>", lambda e: self.destroy())
        modal(self)

    def _reset(self):
        from gui import model
        for key, val in model.fix_current(self.row).items():
            self.vars[key].set(val)

    def _ok(self):
        from gui import model
        self.result = model.fix_text(self.row, {k: v.get() for k, v in self.vars.items()})
        self.destroy()
