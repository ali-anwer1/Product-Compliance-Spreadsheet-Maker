"""A step that isn't built yet: what it will do and which build stage brings it."""
import tkinter as tk

from gui import model
from gui.widgets import BG, Panel, heading, muted


class PlaceholderScreen(tk.Frame):
    def __init__(self, parent, app, key: str):
        super().__init__(parent, bg=BG)
        self.title, body = model.placeholder_text(key)
        heading(self, self.title, 16, bg=BG).pack(anchor="w", pady=(0, 12))
        p = Panel(self)
        p.pack(fill="x")
        muted(p, body, wrap=760).pack(anchor="w")

    def refresh(self):
        pass
