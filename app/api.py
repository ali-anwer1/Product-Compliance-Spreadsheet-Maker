"""Run the commands from Python – for a GUI or a script – instead of the command line.

    import api
    cfg = api.config()                       # config.toml in the project folder
    api.categories(cfg), api.profiles(cfg)   # for drop-downs
    result = api.run("specs", ui=my_ui, dry_run=True)
    result.value        # what the command returned (a dict – see each cmd_* function)
    result.files        # {"review": [Path], "workbook": [Path], …} – every file the run wrote
    result.file("review")

For the GUI's screens (they read and write the workbooks without running a command):

    api.products(cfg), api.pending_specs(cfg), api.library_flags(cfg)     # the category's master
    api.list_projects(cfg), api.newest_copy(cfg, "<PDF name>"), api.check_rows(copy)
    api.apply_spec_decisions(cfg, decisions), api.apply_check_fixes(copy, fixes)   # see apply.py

Options are the command-line options with "-" written as "_" (`--dry-run` → dry_run, `--in` → input,
the PDF names → names); anything not given takes the command line's default. A problem the person can
fix raises ui.UserError (show str(e)); `ui` is any object with message / confirm / progress / file
methods (see ui.ConsoleUI). Run one command at a time per workbook: each refuses a workbook open in Excel,
but two runs at once on the same master are not guarded.
"""
import argparse
import importlib
from dataclasses import dataclass, field
from pathlib import Path

import ui as ui_mod
from common import ROOT, load_config
from ui import UserError  # noqa: F401  (re-exported for callers)
# 16 Nov (GUI plan stage 1): read helpers and review decisions for the GUI – no command, no messages
from readers import (average_cost, category_status, check_rows, datasheet_files, datasheet_path,  # noqa: F401
                     library_flags, list_projects, newest_copy, pending_specs, products)
from apply import (add_datasheets, apply_check_fixes, apply_library_marks, apply_spec_decisions,  # noqa: F401
                   set_library_reviewed)
from category_cmd import check_names as new_category_names, stage_new_category  # noqa: F401
from project import (export_requirements, finish_project, library_choices, master_changed, refresh_copy,  # noqa: F401
                     set_rank_order, stage_client_pdf, typed_copy, update_typed_copy, export_redacted,
                     redacted_pdf, unmapped_documents)
from readers import copy_models, rank_results, requirements  # noqa: F401,E402
from replies import delete_reply, saved_replies, use_reply  # noqa: F401,E402  (26 Nov: a product's saved replies)

COMMANDS = {
    "new-category": ("category_cmd", "cmd_new_category"),
    "library": ("library_cmd", "cmd_library"),
    "specs": ("specs_cmd", "cmd_specs"),
    "compare": ("specs_cmd", "cmd_compare"),
    "client": ("client_cmd", "cmd_client"),
    "rank": ("rank_cmd", "cmd_rank"),
    "report": ("report_cmd", "cmd_report"),
    "redact": ("redact", "cmd_redact"),
    "eval": ("evaluate", "cmd_eval"),
    "models": ("models_cmd", "cmd_models"),
}


@dataclass
class RunResult:
    command: str
    value: object = None
    files: dict = field(default_factory=dict)

    def file(self, kind: str) -> Path | None:
        """The last file of that kind the run wrote (None if none)."""
        return (self.files.get(kind) or [None])[-1]


class _Recorder:
    """Passes everything to the caller's UI and keeps a list of the files written."""

    def __init__(self, inner):
        self.inner, self.files = inner, {}

    def message(self, text, end="\n"):
        self.inner.message(text, end=end)

    def confirm(self, question):
        return self.inner.confirm(question)

    def progress(self, done, total, label=""):
        self.inner.progress(done, total, label)

    def file(self, kind, path):
        self.files.setdefault(kind, []).append(Path(path))
        self.inner.file(kind, path)

    def cancelled(self):
        f = getattr(self.inner, "cancelled", None)
        return bool(f()) if callable(f) else False


def config(path: str | Path | None = None) -> dict:
    return load_config(Path(path) if path else ROOT / "config.toml")


def categories(cfg: dict) -> list[str]:
    return list(cfg.get("categories", {}))


def profiles(cfg: dict) -> list[str]:
    return list(cfg.get("profiles", {}))


def options(command: str, **given) -> argparse.Namespace:
    """The command's options: the command line's defaults, with `given` on top."""
    from cli import build_parser
    if command not in COMMANDS:
        raise ValueError(f"Unknown command {command!r}. Choices: {', '.join(COMMANDS)}")
    _, subparsers = build_parser()
    actions = [a for a in subparsers[command]._actions if a.dest != "help"]
    values = {a.dest: a.default for a in actions}
    unknown = sorted(set(given) - set(values))
    if unknown:
        raise TypeError(f"{command}: unknown option(s) {', '.join(unknown)}. Known: {', '.join(sorted(values))}")
    missing = [a.dest for a in actions if not a.option_strings and a.nargs is None and a.dest not in given]
    if missing:
        raise TypeError(f"{command}: {', '.join(missing)} is required")
    for a in actions:  # a list positional (client PDF names) given nothing = an empty list, as on the command line
        if not a.option_strings and a.nargs == "*" and values[a.dest] is None:
            values[a.dest] = []
    values.update(given)
    return argparse.Namespace(cmd=command, **values)


def dispatch(args: argparse.Namespace, cfg: dict):
    """Run a parsed command (used by the command line and by run())."""
    module, func = COMMANDS[args.cmd]
    return getattr(importlib.import_module(module), func)(args, cfg)


def run(command: str, *, ui=None, cfg: dict | None = None, **given) -> RunResult:
    """Run one command with these options; messages, questions and files go to `ui`."""
    args = options(command, **given)
    rec = _Recorder(ui or ui_mod.current())
    with ui_mod.use(rec):
        value = dispatch(args, cfg if cfg is not None else config())
    return RunResult(command, value, rec.files)
