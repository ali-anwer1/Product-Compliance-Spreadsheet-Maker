"""Compliance Agent – the desktop window. Double-click this file, or use the desktop shortcut
(tools\\make_shortcut.ps1). Runs with the project's .venv (pythonw.exe – no console window)."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "app"))

from gui.main import main  # noqa: E402

sys.exit(main())
