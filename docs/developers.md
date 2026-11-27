# For developers

How the code is laid out, how to test it, and how to run the commands from Python. Decisions and history:
`docs\dev-notes\HANDOFF_Current.md` and `docs\dev-notes\CHANGELOG.md`.

## Code layout

| File | What it does |
|---|---|
| `run.py` | Entry point for the terminal commands |
| `Compliance Agent.pyw` | Starts the window (no console) |
| `app\cli.py` / `app\api.py` | Command-line options / the same commands called from Python |
| `app\ui.py` | Messages, y/N questions, progress, `UserError` |
| `app\specs_cmd.py` | `specs` (reading datasheets), `compare` |
| `app\client_cmd.py` | `client` (mapping requirements) |
| `app\rank_cmd.py`, `app\report_cmd.py` | `rank`, the client report |
| `app\category_cmd.py`, `app\library_cmd.py` | `new-category`, `library` |
| `app\redact.py` | `redact` |
| `app\evaluate.py`, `app\verify.py` | `eval`, the `--verify` pass |
| `app\models_cmd.py`, `app\providers.py` | Model list; OpenAI / Ollama / mock calls |
| `app\prompts.py`, `app\extract.py`, `app\validate.py` | Prompts from the workbook; PDF → text; the review rules |
| `app\workbook.py` | Safe Excel writes (keeps dropdowns and formats), history copies |
| `app\readers.py`, `app\apply.py`, `app\project.py`, `app\cleanup.py` | What the window reads and writes; projects; the bin |
| `app\replies.py` | A product's saved AI replies: list, use one for the master, delete one |
| `app\common.py` | Config, folders, categories, cache, usage log |
| `app\gui\` | The window: `main.py` (window, top bar, menus), `runner.py` (background runs), `model\` (what the screens show, without Tk – one file per area: `common`, `projects`, `ai`, `products`, `review`, `new_project`, `rank`; used as `model.X`), `widgets.py` (shared widgets, the `Screen` base class, wheel / touchpad scrolling), `helpdocs.py` (Help pages), `screens\` (one module per screen; Review's three tabs in `review_specs.py`, `review_client.py`, `review_library.py`) |

## Tests

```powershell
python run.py test              # all test files, one line each; exit code 1 if any failed
python tests\test_stage7e.py    # one file
```

The tests build their own PDFs, Library and AI replies (`tests\helpers.py`, `tests\mock\`). The window's tests run
without opening a window (a stand-in for tkinter). The redaction tests need PyMuPDF; the Excel recalculation checks
need LibreOffice and are skipped without it. `--profile mock` reads `tests\mock\<PDF name>.json` as the AI's reply.

## Settings (`config.toml`)

| Section | What |
|---|---|
| `[categories.<name>]` | Each category's workbook and folders (added by `new-category`) |
| `[profiles.<name>]` | AI providers: `openai` (cloud), `local` (Ollama), `mock` (tests). `pdf_mode`, `max_file_mb`, `num_ctx` (Ollama's context – too small silently cuts the input), `compact` (short `specs` replies – default on for Ollama, off for cloud; 26 Nov), prices |
| `[client]` | `cloud_ok` – allow client documents to go to a cloud profile (redacted) |
| `[redact]` | `names` always removed, `keep` never removed, the local model for `--llm` |
| `[verify]`, `[eval]` | The verifier profile; the golden-files folder |
| `[folders]` | Where inputs, outputs, logs and cache live |

The prompts' rule lines live in the workbook's Prompts sheet – change them in the template, then in each master.

## Publishing to the repository

The working folder holds client data and is never the repository. To update the repository copy:

```powershell
powershell -ExecutionPolicy Bypass -File tools\publish_repo.ps1
```

(into `Documents\repos\Product-Compliance-Spreadsheet-Maker`; `-Dest "<folder>"` for another one)

It runs `tools\sync_repo.py --check` (API keys, local paths, e-mail / IC / phone numbers, the client names in your
`config.toml`, your client documents' names, your own name, author names saved inside Excel files) and stops if
anything is found, then robocopies only the files
`sync_repo.py --list` names. A new file to publish goes on the allow-list in `tools\sync_repo.py` first. Nothing in
the repository folder is deleted; files there that aren't on the list are shown. Commit and push from there.

## Running the commands from Python

```python
import api
cfg = api.config()                                     # config.toml in the project folder
res = api.run("specs", ui=my_ui, cfg=cfg, dry_run=True)
res.file("review")                                     # a file the run wrote
api.run("rank", ui=my_ui, cfg=cfg, top=5).value["ranked"]
```

- Options are the command-line options with `-` as `_` (`--dry-run` → `dry_run`, `--in` → `input`).
- `ui` is any object with `message`, `confirm`, `progress`, `file` and optionally `cancelled()` (see `app\ui.py`).
  The commands never print or ask directly.
- A problem the person can fix (workbook open in Excel, Library not reviewed) raises `ui.UserError`.
- Read helpers for the screens (`api.products`, `api.pending_specs`, `api.library_flags`, `api.list_projects`,
  `api.check_rows` …) and write helpers (`api.apply_spec_decisions`, `api.apply_check_fixes`,
  `api.apply_library_marks` …) are imported in `app\api.py` (its docstring shows the main ones). Write helpers check every item first and save
  nothing if one is wrong.
