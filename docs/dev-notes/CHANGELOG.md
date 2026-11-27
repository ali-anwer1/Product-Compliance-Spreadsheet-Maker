# compliance-filler – changelog

What changed, when, and **why**. Newest first. Each entry lists the files touched and the backup
folder (under `backups\`) holding the versions it replaced.

`HANDOFF_Current.md` holds the current state and `docs\how-it-works.md` describes how things work. This file
records how the project got here, so a decision can be understood (or reopened) later without
digging through old chats. Decision numbers (D1–D15) match `HANDOFF_Current.md` section 2;
D16 onward were added here. Finding numbers refer to `docs\dev-notes\REVIEW_2026-11-05.md`.

---

## 2026-11-27 – local models: the time split; six more ideas tried; GitHub preparation

Backups: `backups\2026-11-27_local-speed\` (`providers.py`, `common.py`, `specs_cmd.py`, `prompts.py`, `extract.py`,
`validate.py`, `config.toml`, `test_compact.py`), `backups\2026-11-27_github-prep\` (`common.py`, `docs\setup.md`).
User: try every idea, judge by Compare, revert what doesn't clearly help, write the findings up, then prepare GitHub.
Every reply and Compare workbook from the tests: `_archive\2026-11-27_local-speed\<idea>\`.

| Change | Result | Files |
|---|---|---|
| **Kept: Ollama's time split** – load / read the prompt / write the reply, with tokens per second, in the run log, the saved reply (`timing`) and Compare's new last column *Time split (Ollama)* | Writing is 80–85 % of the time (qwen 13 tokens/s, gemma4:e4b 20); reading 25–45 s at ~240 tokens/s; loading 10–20 s only after Ollama unloaded the model | `providers.py`, `common.py`, `specs_cmd.py`, `tests\test_compact.py` (+6 checks) |
| Reverted: quote before value, Not stated rows as their own JSON shape (anyOf) | Ollama took the schema, but qwen still wrote page + quote on Not stated rows (the found-row shape allows "Not stated" as a value). Promethean better (28 same, 0 missed, 7 extra vs 24 / 4 / 20), Hisense worse (36 / 2 / 26 vs 39 / 2 / 13), 589 s vs 570 s for both | – |
| Reverted: short quotes (rule C5, 3–8 words) | 265 / 275 s (−3 % / −8 %), but 7 / 16 quotes not found and 23 / 31 extras | – |
| Reverted: repeated lines sent once (`extract.drop_repeats`) | Promethean input 9,494 → 8,528 tokens only (the 54 % was measured with pypdf in the cloud workspace; the laptop extracts with PyMuPDF, which gives different text), 307 s vs 298 s | – |
| Not built: skip attributes whose keywords aren't in the text | Measured on the saved replies: 17 / 29 attributes skipped, but 4 of Promethean's 35 cloud values lost (worded unlike the keywords); at most ~8 % shorter reply | – |
| Tried (no code): gemma4:e4b with slim rows on Promethean | 223 s vs qwen's 298 s; 23 same, 3 missed, 2 extra, 5 unchecked (qwen 24 / 4 / 20 / 9). With Hisense (195 s, 38 / 3 / 23 / 4): ~25 % faster, same accuracy | – |
| Tried (no code, US$0.006): the cloud model given the extracted text instead of the PDF (`[profiles.openai_text]`, removed again) | Agrees with the PDF reply on 42 of 44 (Hisense) and 34 of 35 (Promethean) values, finds 2 / 10 more – the reference is steady but not complete | – |
| Not tested: `OLLAMA_FLASH_ATTENTION` / `OLLAMA_KV_CACHE_TYPE`, and two halves in parallel (`OLLAMA_NUM_PARALLEL`) | Need Windows environment variables and an Ollama restart (the user's) – procedure in `docs\local-models.md` | – |
| **Golden-file drafts** for both test products: Expected = the cloud value; Note = "all four AI replies agree" or CHECK with the other replies' values (Hisense 35 rows to check, Promethean 47); Checked left empty for the user | A real truth for *Score every model* | `inputs\golden\smartboard\*.csv` |
| **New page `docs\local-models.md`**: results, how to measure, what could still make it faster (ranked); in the Help menu and README | User: a document for reference | `docs\local-models.md`, `gui\helpdocs.py`, `README.md` |

**GitHub preparation (section 4 item 10 – files only; no repository created, nothing committed):**

| Change | Why | Files |
|---|---|---|
| `.gitignore` – data folders, `config.toml`, masters except the template, Office lock files, developer notes | second guard after the allow-list | `.gitignore` |
| `config.example.toml` – the working config without categories (a commented example block stays), `[redact] names` empty, no test profile | what a fresh clone starts from | `config.example.toml` |
| **First start copies `config.example.toml` to `config.toml`** when there is none; a clear message when neither exists (was a FileNotFoundError) | a coworker's first start just works | `common.py` |
| `tools\sync_repo.py` – copies only an allow-list into a separate repository folder (refuses the working folder or a folder inside it), never deletes there, lists files not on the list; then searches every file it would publish for API keys, local paths, e-mail addresses, IC and phone numbers, the `[redact] names`, client PDF names and client project folders (known fictional test data allowed) | HANDOFF_GitHub sections 2 and 5 | `tools\sync_repo.py` |
| `docs\setup.md` rewritten as a first-install guide for coworkers (Python, GitHub Desktop, venv, shortcut, API key, first category, Ollama optional, updating) – no local paths | HANDOFF_GitHub section 4 | `docs\setup.md` |
| `tests\test_publish.py` (23 checks) | example config, first start, `.gitignore`, the allow-list, the check, `--list` | `tests\test_publish.py` |
| **User's decisions (HANDOFF_GitHub section 0):** own account; own masters; own keys; developer notes in, nothing private; no licence yet; the user's own publishing folder, filled with robocopy | – | – |
| `tools\publish_repo.ps1 -Dest <folder>` – the check, then robocopy of exactly the allow-list (`sync_repo.py --list`, new), folder by folder; lists repository files not on the list, deletes nothing | user: robocopy into their publishing folder | `tools\publish_repo.ps1`, `tools\sync_repo.py` |
| Developer notes published: `HANDOFF_*`, `CHANGELOG`, `REVIEW_2026-11-05`, `docs\history\` on the allow-list (`.ts` searched too), out of `.gitignore`; local paths → `%USERPROFILE%`, the user's full name and contract date removed | user: prompts and handoffs give context; nothing private | `tools\sync_repo.py`, `.gitignore`, `docs\*.md`, `docs\history\*.md` (backup `backups\2026-11-27_publish-docs\`) |
| `docs\developers.md` – Publishing section | – | `docs\developers.md` |
| **No names or personal details** (user): the Prepared by name in the test data → "A. Tester" (4 test files, a docstring), the New project screenshot's Prepared by → "A. Tester", the dummy tender's contact officer and e-mail → placeholders, the city and laptop model out of the notes, the template's "last modified by" (the user's full name) cleared in `docProps\core.xml` (zip edit – the workbook itself untouched) | user, 27 Nov; project names may stay | `tests\*.py`, `gui\model\projects.py`, `docs\images\06-new-project.jpg`, `tools\make_dummy_tender2.py`, `docs\*.md`, `docs\history\*.md`, `masters\template\Compliance_Master_Template.xlsx` |
| The check also finds: the Windows account name and the remembered Prepared by name (whole words; `state.json`), and author names in Excel files' properties | the template's author slipped past the first check | `tools\sync_repo.py`, `tests\test_publish.py` (+2 checks) |
| `publish_repo.ps1` copies to `Documents\repos\Product-Compliance-Spreadsheet-Maker` by default | user's repository folder | `tools\publish_repo.ps1`, `docs\developers.md` |
| README: *How this project was built* (AI-assisted development, kept apart from the AI the program uses) | user | `README.md` |
| **Developer notes moved to `docs\dev-notes\`** (`HANDOFF_Current`, `HANDOFF_GitHub`, `CHANGELOG`, `REVIEW_2026-11-05`) – `docs\` keeps only the pages the README links to; every path to them updated. `docs\history\` is no longer published (user) | user: handoffs and changelogs apart from the user documentation | `docs\dev-notes\*.md`, `README.md`, `docs\developers.md`, `tools\sync_repo.py`, `tests\test_publish.py` (backup `backups\2026-11-27_docs-reorg\`) |

Tests: all 20 files pass in the cloud workspace. `publish_repo.ps1` not run yet (no PowerShell in Claude's workspace).

---

## 2026-11-26 (evening) – guessed values dropped; batch calls tried and reverted

Backup: `backups\2026-11-26_batches\`. User: try them; revert if no clear accuracy gain or a big speed loss.

| Change | Result | Files |
|---|---|---|
| **Kept: a value whose own quote says it's implied / assumed / not explicitly stated** (`validate.HEDGE_RE`) **and isn't in the PDF is read as Not stated** (Source "AI value dropped – its own quote said it isn't stated"), then checked like any Not stated. No extra AI time | Scored on the saved replies (no new calls): qwen3.5:4b slim, Hisense – made-up values 19 → 13, Pending 43 → 38, nothing lost (39 same, 2 missed both ways); the other saved replies (gemma4, phi4, ling; Promethean, Logitech) unchanged – their quotes don't hedge | `validate.py`, `tests\test_compact.py` |
| **Kept: Compare counts a range with or without its unit letter as the same** ("100 to 240 V" = "100 to 240") | one false "different" in every reply | `specs_cmd.py` |
| **Reverted: the Library in parts** (4 calls of 24 attributes, merged into one saved reply) | qwen3.5:4b, Hisense: 327 s vs 272 s in one call, and less accurate – 38 same / 4 missed / 18 extra / 4 unchecked vs 39 / 2 / 13 / 1. The merged reply and its parts are in `_archive\2026-11-26_qwen-hisense-tests\batch-run\` | – |

Tests: all 19 files pass in the cloud workspace.

---

## 2026-11-26 – local models: short replies; Compare scores against the cloud

Backup: `backups\2026-11-26_local-compact\`. New: `tests\test_compact.py` (19 checks).

| Change | Why | Files |
|---|---|---|
| **Short `specs` replies for local models** (`[profiles.*] compact`, default on for Ollama): the prompt's JSON shape and "a row for every attribute" lines are swapped for SHORT OUTPUT rules C1–C4 – rows only for what the document gives, `page` (a number) instead of a source text, `options` only when rule 9 applies; the schema follows. `validate` recognises a short reply (rows with `page`, no `source`): every attribute left out becomes Not stated and is checked like any Not stated (the "datasheet mentions …" hint still applies; no "not returned by AI"); `page` → Source "Page N". Cloud profiles unchanged | User: local imports took 2.5–7 min. Ollama runs 100 % on the iGPU (user's `ollama ps`); ~90 % of the time is writing ~3,600–4,300 tokens at ~11 tokens/s. Re-writing the local models' saved replies in short form: 18–55 % of the length (qwen3.5:4b 49 %) | `prompts.py`, `common.py`, `specs_cmd.py`, `validate.py` |
| **Compare: time and agreement with the cloud reply** – per model the seconds and tokens written, and against the cloud profile's reply: the same, missed, different, found where the cloud found none, and differences that would go in as Auto (`specs_cmd.cloud_agreement`); in the run log and the workbook's summary | To judge each change by numbers; the cloud reply is a guide, not the truth | `specs_cmd.py` |

The prompt changes the cache key, so the first short read of a datasheet is a new AI call; older full replies stay
readable (compare, use a reply).

**Tried on the laptop the same afternoon (Hisense 75WE3FE; Advanced → Add a model; scored against the cloud's 44
values with the new Compare columns):**

| Reply form | Model | Time | Tokens written | Same | Missed | Extra | Unchecked |
|---|---|---|---|---|---|---|---|
| full rows (before) | qwen3.5:4b | 347 s | 3,696 | 38 | 4 | 24 | 5 |
| found values only (15:37) | qwen3.5:4b | 142 s | 1,401 | 27 | 16 | 7 | 3 |
| **slim rows – kept** (15:54) | qwen3.5:4b | 272 s | 3,222 | 39 | 2 | 19 | 1 |
| rows as lists (16:04) | qwen3.5:4b | 238 s | 2,943 | 36 | 5 | 24 | 0 – but 62 quotes "not found" (positions mixed up) |
| **slim rows** (16:14) | gemma4:e4b | 195 s | 3,194 | 38 | 3 | 23 | 4 |

"Found values only" skipped whole groups; "lists" confused the model. **Kept: slim rows** – a row for every attribute
(that keeps the model going through the whole list), Not stated as just id + value, found values with page + quote,
no section text. Ollama refuses `"items": false` in a schema ("schema must be an object") – noted in `prompts.py`.
Compare workbook: column A now fits the model names in the summary (it was 10 wide – very tall rows). Tests: all 19 files pass in the cloud workspace; no existing test changed.

---

## 2026-11-26 – refactor sitting 6: the commands' shared checks (item 9 done)

Backup: `backups\2026-11-26_refactor-6\`.

| Change | Why | Files |
|---|---|---|
| `workbook.ensure_writable(path)` – "Workbook not found" + open-in-Excel check | 3 copies (`specs`, `client`, `library`) | `workbook.py`, `specs_cmd.py`, `client_cmd.py`, `library_cmd.py` |
| `workbook.warn_format_drift(wb, template)` – the template-format warning | 2 copies (`specs`, `client`) | same |
| `verify.verifier_for(cfg, args, profile, pcfg)` – the `--verify` / `[verify] always` pass | 2 copies | `verify.py`, `specs_cmd.py`, `client_cmd.py` |
| **Not changed:** `validate.py` – small single-purpose rule functions plus the two validators; no real duplication, and the review rules are where a slip costs most | – | – |

+6 lines (the helpers' docstrings). Tests: all 18 files pass in the cloud workspace, unchanged. Item 9 (refactor) ends
here: across sittings 1–6 the code came out about even in length and is now organised by screen / area.

---

## 2026-11-26 – refactor sitting 5: `gui\main.py`

Backup: `backups\2026-11-26_refactor-5\`.

| Change | Why | Files |
|---|---|---|
| `run_command` runs through `run_task` (one "another step is still running" check); the window's own Yes/No and warnings go through `ask_yes_no` / a new `warn` | 2 and 6 copies | `gui\main.py` |
| **Not done:** moving the export, API key and Help code out of the window class – the screens and the tests call them as `app.export_redacted` etc., so moving them would only add wrapper methods | – | – |

−4 lines. Tests: all 18 files pass in the cloud workspace, unchanged.

---

## 2026-11-26 – refactor sitting 4: Review's tabs in their own modules

Backup: `backups\2026-11-26_refactor-4\`. New: `gui\screens\review_specs.py`, `review_client.py`, `review_library.py`.

| Change | Why | Files |
|---|---|---|
| `review.py` (693 lines) → the screen itself (178: building it, reading the workbooks, tab labels, Discard, unsaved changes) + one module per tab as a mixin class (`SpecsTab`, `ClientTab`, `LibraryTab`); `ReviewScreen(SpecsTab, ClientTab, LibraryTab, Screen)` – every attribute name (`rv.spec_table`, `rv.lib` …) unchanged | refactor plan, sitting 4 | `gui\screens\review*.py` |
| `widgets.table_pane` – the table / details split each tab built by hand (3 copies) | shared code | `gui\widgets.py` |
| `Screen.open_master` – one "open the master in Excel" for Products and Review → Library (2 copies) | shared code | `gui\widgets.py`, `products.py` |
| The Edit forms open through `ReviewScreen._form`, so the tests' stand-in for `review.EditRowDialog` still applies | no test change | `review.py` |

+25 lines overall (three module headers outweigh the shared code). Tests: all 18 files pass in the cloud workspace, unchanged.

---

## 2026-11-26 – drop-down scrolling; refactor sitting 3: `gui\model\` package

Backups: `backups\2026-11-26_wheel-focus\` (`widgets.py`, `test_window_common.py`), `backups\2026-11-26_refactor-3\`
(`model.py`; the old file itself moved to `_archive\2026-11-26_model.py`).

| Change | Why | Files |
|---|---|---|
| **Wheel goes to the widget under the pointer**, not the focused one (Tk on Windows can hand it to a clicked drop-down); scrolling over a closed drop-down moves the page and never changes its value; an open drop-down's list (known to Tk only by name) still scrolls | User: after clicking a drop-down on Advanced, the wheel / touchpad scrolled the drop-down, not the page | `gui\widgets.py`, `tests\test_window_common.py` (+3 checks) |
| **`gui\model.py` (1,335 lines) → `gui\model\`**: `common` (steps, sorting, times, saved settings, changed marks), `projects`, `ai` (model drop-down, per task, compare, replies), `products`, `review`, `new_project` (typed requirements, new category), `rank`. `__init__` re-exports everything – `model.X` unchanged for the screens and the tests. Moved by a script (each definition with the comments above it, in its original order); `NO_CHANGE` went to `common` so `review` → `new_project` stays one-way. All 138 public names checked present | refactor plan, sitting 3: find things by screen, not by date | `gui\model\*.py`, `docs\developers.md` |

The three number helpers (`fmt_value`, `_number`, `_numbers`) were looked at for merging: they do different jobs (format, one number, a range), so they stay. +27 lines (each module's docstring and imports). Tests: all 18 files pass in the cloud workspace, unchanged.

---

## 2026-11-26 – touchpad scrolling; refactor sitting 2: the Screen base class

Backup: `backups\2026-11-26_refactor-2\` (every `app\gui\` file). New: `tests\test_window_common.py` (16 checks).

| Change | Why | Files |
|---|---|---|
| **Touchpad scrolling:** one wheel handler for tables, lists, text boxes and scrolling pages (`widgets.install_wheel`). A mouse notch is ±120; a touchpad sends many small steps, which Tk 8.6's own bindings rounded to nothing – they are now added up per widget. Same amounts per notch as before (table 1 row, text 4 lines). A table at its end hands the scroll to the page (Advanced); Shift + wheel / a sideways swipe scrolls a table sideways; over a drop-down the page stays put | User: the laptop's touchpad scrolled nothing, e.g. the AI cost table | `gui\widgets.py`, `gui\main.py` |
| AI cost table shows 8 rows (was 6) | user couldn't read the lower rows | `gui\screens\advanced.py` |
| **`widgets.Screen`** – base of the 8 screens: `self.app`, `ask()` (Yes/No), `warn()`, `need()` ("select a row first"); `APP_NAME` once in `widgets.py` (was 8 copies); unused `TextDialog` and `ReviewScreen._legend` removed. The screens keep `from tkinter import messagebox` where the tests patch `screen.messagebox` | refactor plan, sitting 2 | `gui\widgets.py`, `main.py`, `dialogs.py`, `gui\screens\*.py` |

Checked on the laptop with a mouse wheel: Advanced (page and cost table), Products table, Projects → Delete… (note without a selection; Yes/No with the warning icon – answered No). Not checked: a real touchpad (the user's). Net lines: sitting 2 about −45, the wheel handler +45. Tests: all 18 files pass in the cloud workspace; no existing test changed.

---

## 2026-11-26 – refactor sitting 1: shared back-end helpers (no behaviour change)

Backup: `backups\2026-11-26_refactor-1\`. Section 4 item 9 – plan agreed with the user 26 Nov (comments stay: "better to
have more information than less"; the terminal commands and their docs stay as they are).

| Change | Why | Files |
|---|---|---|
| `WorkbookLocked` is a `UserError`; `ensure_not_open` takes a str or Path. The 10 `try / except WorkbookLocked → UserError` wrappers and the two `_unlocked` helpers became one call each – same messages, same Retry in the window | written out 12 times | `workbook.py`, `apply.py`, `project.py`, `cleanup.py`, `rank_cmd.py`, `report_cmd.py`, `library_cmd.py`, `client_cmd.py`, `specs_cmd.py`, `replies.py` |
| `validate.datasheet_text(pdf)` – the datasheet's text for the quote check, None without a PDF / text layer | 3 copies (compare, eval, use a reply); the import keeps its own (it reports the failure) | `validate.py`, `specs_cmd.py`, `evaluate.py`, `replies.py` |
| `getattr(args, "x", None)` → `args.x` (18 places) – every option checked against the command's parser first; `api.options` always fills every option | the options always exist | `specs_cmd.py`, `client_cmd.py`, `category_cmd.py`, `library_cmd.py`, `redact.py`, `rank_cmd.py`, `evaluate.py`, `models_cmd.py` |
| Unused imports removed (`now_stamp`, `cpath`, `copy`, `dataclass`, `write_csv`) | – | `library_cmd.py`, `specs_cmd.py`, `category_cmd.py` |

Net −43 lines. Tests: all 17 files pass in the cloud workspace, unchanged (the redaction tests need the Windows venv).

---

## 2026-11-26 – a product's saved replies; Open master in Excel

Backup: `backups\2026-11-26_use-reply\`. New: `app\replies.py`, `tests\test_replies.py`.

| Change | Why | Files |
|---|---|---|
| **Advanced → Compare: saved replies table (D80)** – AI model, saved, ✓ in master; *Use for the master…* replaces the product's Product Specs rows with that reply (no AI call, import rules, OK kept where the value is the same, Notes / Date checked / Brand / Configuration updated, history copy, refused while open in Excel); *Delete reply…* moves that model's replies to the bin | User: use a different model's reply for a product, and delete replies; "keep it simple" – whole reply | `replies.py`, `api.py`, `gui\model.py`, `gui\screens\advanced.py` |
| *Open master in Excel* on Products; Projects' *Open Library* renamed (it opens the master) | User: open the master from the window | `gui\screens\products.py`, `start.py` |
| **Advanced scrolls** instead of squeezing (`widgets.ScrollPage`): panels keep their natural size, a scrollbar and the mouse wheel reach C and D when the window is short or the run log is dragged taller; the saved-replies table shows 4 rows. Checked on the laptop (maximised, 150 %, log dragged up) | User: C and D were small and cut off when the log pane was resized | `gui\widgets.py`, `gui\screens\advanced.py` (backup `backups\2026-11-26_advanced-scroll\`) |
| `test_stage7c.py`, `test_stage7d.py`: the saved replies are read from the new table instead of the line of text | the line now only counts them | `tests\` |

Tests: all 17 files pass in the cloud workspace (`test_replies.py` new, 26 checks).

---

## 2026-11-24 (17:15) – docs shortened, Products button fix

Backup: `backups\2026-11-24_docs-shorten\`. New: `docs\developers.md`.

| Change | Why | Files |
|---|---|---|
| **Docs rewritten short (D79):** "Every screen" 2,690 → ~1,000 words, "How it works" 4,720 → ~1,250, Terminal commands as tables by task; the Python API, code layout, tests and config moved to a new `developers.md` (also in the Help menu) | User: "too lengthy and wordy", the commands page "messy" | `docs\window-reference.md`, `how-it-works.md`, `commands.md`, `developers.md`, `README.md`, `gui\helpdocs.py` |
| Products: *Delete selected…* no longer squeezed – buttons packed before the hint text, which wraps; Advanced's clean-up row split in two | User: the button was cut off | `gui\screens\products.py`, `advanced.py` |
| In-app pointers now say "Help → …" instead of naming .md sections that no longer exist | the docs' sections changed | `common.py`, `gui\screens\advanced.py`, `new_category.py` |

Tests: all 16 files pass in the cloud workspace.

---

## 2026-11-24 (16:30) – Help menu, Compare workbook, Delete to a bin

Backup: `backups\2026-11-24_delete-help-compare\`. New: `app\cleanup.py`, `app\gui\helpdocs.py`, `tests\test_stage7e.py`.

| Change | Why | Files |
|---|---|---|
| **Help menu (D76):** User guide, Every screen in detail, How it works, Terminal commands, Limitations, Troubleshooting, Setup – the .md files converted to HTML (headings with anchors, lists, tables, code, links between pages, the screenshots) and opened in the browser | User: read the docs from the window, formatted | `gui\helpdocs.py`, `gui\main.py` |
| **Compare workbook (D77):** `compare_<product>.xlsx` – Compare sheet (summary per model; one value column per model; differing rows first in orange; yellow Pending, red quote not found, grey nothing found; filter, frozen panes, landscape print) and Details sheet (source, quote, review, reasons) | User: the CSV (5 columns per model, every Library row) was messy | `specs_cmd.py` (`write_compare_xlsx`), `docs\*.md` |
| **Delete to a bin (D78):** Projects → *Delete…*; Products → *Delete selected…* (rows selected with Ctrl / Shift); Advanced → old outputs *Move to the bin…* / *Open the bin*. Yes/No lists what moves; refused while Excel has a file open | User: delete projects, outputs, products and their files from the window | `cleanup.py`, `gui\screens\start.py`, `products.py`, `advanced.py`, `gui\model.py` |

Tests: `test_stage7e.py` (new, 24 checks); `test_stage6b.py` reads the compare workbook. All 16 files pass in the cloud
workspace. Not checked on screen.

---

## 2026-11-24 (late) – stage 7d: AI model per task, Compare with chosen models, docs split

Backup: `backups\2026-11-24_docs-taskmodels-compare\`. New: `tests\test_stage7d.py`, `docs\how-it-works.md`,
`docs\commands.md`, `docs\window-reference.md`, `docs\setup.md`, `docs\troubleshooting.md`, `docs\limitations.md`,
`docs\images\workflow.png` (+ `.dot`, Graphviz source).

| Change | Why | Files |
|---|---|---|
| **AI model per task (D73):** Settings → *AI model per task…* – Product data, Client requirements, Library draft ("Same as the top bar" or a model), Redaction helper (none or a local model). Used by Products → Import, New project (mapping + its redaction), New category (draft + redaction); the top bar's AI tooltip lists the overrides. `new-category --llm-profile / --llm-model` | User 24 Nov: separate models for redaction, client requirements and product data, keeping the one general choice | `gui\model.py` (`TASKS`, `task_choice` …), `gui\widgets.py` (`TaskModelsDialog`), `gui\main.py` (`task_ai`, `redaction_llm`), `gui\screens\products.py`, `new_project.py`, `new_category.py`, `category_cmd.py`, `cli.py` |
| **Compare with chosen models (D74):** Advanced → A has a tick box per model (saved replies ticked); a model without a reply reads the one datasheet first after a Yes/No (time / cost from `usage.csv`). `specs --only`, `--reread` (dry run only; looks in `processed\` too), `compare --with`; `readers.cached_models` | User 24 Nov: "if the product only has one review from a specific AI model … how do I compare it" – `specs` skipped imported products even in a dry run | `specs_cmd.py`, `cli.py`, `readers.py`, `gui\screens\advanced.py`, `gui\model.py` (`compare_rows`, `compare_question`) |
| **Docs split (D75):** the README's reference parts moved to `docs\` unchanged in substance; new `limitations.md` (not a decision maker, where the AI can be wrong, what it can read, privacy, practical limits) and a workflow picture. The window's pointers now name `docs\how-it-works.md`. `README.md` itself not replaced yet (screenshots pending – HANDOFF section 4 item 8) | User 24 Nov: README too long; GUI use first, the rest in a docs folder; images, a workflow, limitations | `docs\*.md`, `common.py`, `gui\screens\advanced.py`, `new_category.py` |

**Later the same day (user's look at 7d):** Compare without tick boxes – *Compare* uses every saved reply, *Add a
model* + *Read and compare* reads the datasheet with one more model (the tick list pushed the other panels off the page);
embedding models left out of the window's model lists (`providers.is_embedding_model`, `models_cmd`, `gui\model.py`);
`test_stage7.py` closes the workbooks it opens (Windows couldn't delete the temp folder); **README.md replaced** by the
short GUI guide with 8 screenshots (`docs\images\*.jpg`). Backup of the replaced files:
`backups\2026-11-24_docs-taskmodels-compare\after-7d\`.

Tests: `test_stage7d.py` (new, 29 checks); `test_stage7c.py` (compare now needs two ticked models), `test_gui_logic.py`
(state default `task_models`). All 15 files pass in the cloud workspace. Not checked on screen yet.

---

## 2026-11-24 – GUI stage 7c: Advanced tab, horizontal scrollbars, README as the guide

Backup: `backups\2026-11-24_stage7c-advanced\`. New: `app\gui\screens\advanced.py`, `tests\test_stage7c.py`.

| Change | Why | Files |
|---|---|---|
| **Horizontal scrollbar on every table**, shown only when the columns are wider than the table; columns keep their width (minwidth) instead of being squeezed; scrolling closes an open cell editor | User 24 Nov: wide tables in a smaller window | `gui\widgets.py` |
| **Advanced tab** (replaces the placeholder): A compare AI models (one product's saved replies, products with a cached reply), B accuracy (*Start golden file* → opens in Excel; *Score every model*), C AI cost (`usage.csv` per month and model, total), D tools (*Run the tests* as `run.py test` in a separate process – the tests swap parts of tkinter –, output in the run log, Stop works; *Show the test profile* (mock) in the AI model list, remembered; open logs / config.toml / project folder). Compare / eval / golden outputs open by themselves | GUI plan stage 7 (compare, eval, tests, profiles in an Advanced tab) | `gui\screens\advanced.py`, `gui\main.py`, `gui\model.py` (`duration_text`, mock entry), `readers.py` (`cached_products`, `usage_summary`) |
| **README = the user guide (D69):** a "First time? Start here" section (eight steps in the window) and "Words you will see" at the top; the window section renamed "every screen"; Advanced and scrollbars described | User 23 Nov: users read the README before first use | `README.md` |

Tests: `test_stage7c.py` (new, 15 checks); `test_gui_logic.py` (state default `show_mock`). All 14 files pass in the cloud
workspace. **Not checked on screen by Claude** (the user was using the laptop – another window in front).

---

## 2026-11-23 (evening) – GUI stage 7b: readability

Backup: `backups\2026-11-23_stage7b-readability\` (every GUI file and test as it was, README, handoff, changelog). New:
`tests\test_stage7b.py`. From the user's findings (23 Nov): editing inside cells confusing; ticks vs edits unclear; the
Library tab (what *Keep as is* does); whole rows shown – crowded; parts of the window can't be resized.

| Change | Why | Files |
|---|---|---|
| **Edit form for a row** (`EditRowDialog`): double-click a row or *Edit…* – what the row is and why it was flagged at the top, one labelled field per value with what to type; *OK* keeps it in the window, the tab's Save writes it. Product specs (Decision in plain words, New value), Client requirements (Requirement, Up to – read-only unless a range or a stray value to clear –, Priority, Map to another attribute = filtered Library list), typed requirements (Attribute filtered, Requirement, Up to, Priority). Cell editing stays as a shortcut; a click on a ✎ cell waits out a double-click (330 ms) so the double-click reaches the form | Editing inside cells confusing | `gui\widgets.py`, `gui\model.py` (`spec_form`, `check_form`, results), `gui\screens\review.py`, `gui\typed_table.py` |
| **Fewer columns**: Product specs without the quote; Client requirements without the client's wording and Other ID (a re-mapped row reads "SM-I01 → SM-C09 …"); Library without Check – the rest in the text below / the form | Rows crowded | `gui\screens\review.py`, `gui\model.py` |
| **Ticks named by what they do**: Done (Client requirements), Apply (Library), Compare (Products); **Keep as is → "No change needed"** everywhere in the window | Ticks vs edits unclear; Keep unclear | `gui\widgets.py` (`tick_label`), screens, `gui\model.py` (`NO_CHANGE`) |
| **One save bar per tab** (`SaveBar`): "n … not saved yet" in yellow, *Discard changes* (asks), *Save* | Saving / yellow rows | `gui\widgets.py`, `gui\screens\review.py` |
| **Panes you can drag**: each Review table / the text below it; the screens / the run log | "cannot resize the window of certain things" | `gui\widgets.py` (`vpane`), `gui\main.py`, `gui\screens\review.py` |
| **Heading tips** on the Review, Products and typed tables; texts naming the form instead of "click the cell" | Context where it's needed (sparingly, D69) | `gui\widgets.py`, `gui\model.py`, screens |

Tests: `test_stage7b.py` (new, 26 checks); `test_gui_logic.py` (stand-in PanedWindow), `test_stage6.py`, `test_stage6b.py`,
`test_stage7.py` updated for the new names / columns. All 13 files pass in the cloud workspace. **Screen check by Claude
(23 Nov 17:12–17:24)** on a throw-away copy (`_archive\2026-11-23_ui-check-7b\`): columns, Done / Apply, save bar,
Client requirements form with Map to another attribute (filtered, re-map shown in the row), typed requirements form via
Edit… and by double-click (fixed: the cell editor swallowed the double-click), detail pane height (fixed: too small at
first), Library strip wording.

---

## 2026-11-23 (afternoon) – New category → project offer

Backup: `backups\2026-11-23_stage7a-project-offer\`. User (23 Nov, after testing New category): "if I provide the client's
requirements then … an option to create a project based on those requirements should be given".

| Change | Why | Files |
|---|---|---|
| After **Mark Library reviewed**, the window offers a **project from the category's client documents that have none yet** (`project.unmapped_documents`): a small dialog – requirements ▾, project name, prepared by – *Create project* runs `client` on that document + `finish_project`, opens it on Products; *Not now* closes. Not offered right after Create: `client` is blocked until the Library is reviewed (D22) | User | `gui\main.py` (`offer_project`, `project_from_document`), `gui\widgets.py` (`ProjectOfferDialog`), `gui\screens\review.py`, `project.py` |
| **`client` maps typed requirements** (`<Label> - typed requirements.txt` in client_docs, written by New category): read as text, sent as typed (no redaction check), wording checked against the text; project source `text`; *Export redacted PDF…* exports that text (".txt", "Sent as typed" in the record) | So a typed new category can become a project too | `client_cmd.py`, `category_cmd.py`, `project.py`, `gui\main.py`, `gui\model.py` |

Tests: `test_stage7.py` 50 checks (offer, typed mapping, export of typed, the dialog's project in the stand-in Tk).
All 12 files pass in the cloud workspace. The user's new category **video-conferencing-equipment** (23 Nov, from a
PDF) will get the offer when its Library is marked reviewed.

---

## 2026-11-23 – GUI stage 7a: New category in the window

Backup: `backups\2026-11-23_stage7-newcategory\` (13 code / test files, README, handoff, changelog as they were). New:
`app\gui\screens\new_category.py`, `tests\test_stage7.py`. User's answers (23 Nov): New category first, then the
readability pass; typed requirements allowed for a new category; the full row-by-row Library check stays in Excel for
now, with a *Mark Library reviewed* button in the window; the README is the user guide, in-app help sparingly.

| Change | Why | Files |
|---|---|---|
| **New category screen** (D67): A names (shown name → short name and ID prefix filled in, editable), B client PDF (1–3, redacted with the preview) or typed lines, C datasheets (brand = first word; one per brand goes to the AI), D optional old compliance sheet (tooltip). *Create* is off until complete ("Still needed: …"); a local model asks first. Files **copied** by `category_cmd.stage_new_category` (a redacted PDF → client_docs, typed → `typed requirements.txt`; same file again is fine, a different one with the same name refused), then `new-category` with the top bar's model; `config.toml` read again in place (`App.category_added`, `cfg["_path"]`), category switched, Review → Library opened, next steps shown | GUI plan stage 7 | `gui\screens\new_category.py` (new), `category_cmd.py` (`check_names`, `stage_new_category`, `--spec-text`, return value), `cli.py`, `api.py`, `common.py`, `gui\main.py`, `gui\model.py` |
| Entry points: Projects → *New category…*, the category drop-down's *New category…*, New project → *Set up a new category first…* | Replaced the "stage 7" placeholders | `gui\screens\start.py`, `gui\main.py`, `gui\screens\new_project.py` |
| **Library review strip** (D68) on the Library tab: reviewed or not (green / amber), *Open the Library in Excel*, **Mark Library reviewed…** (asks, names the rows still flagged; `apply.set_library_reviewed` – history copy `…_before-library-reviewed`, refused while open in Excel) | A new category must reach E1 = Yes before `client` runs; until now only by typing in Excel | `gui\screens\review.py`, `apply.py`, `gui\model.py` |

Tests: `test_stage7.py` (new, 41 checks); `test_gui_logic.py` (the drop-down's New category… opens the screen).
All 12 files pass in the cloud workspace. **Screen check by Claude (23 Nov 11:30):** the screen's layout (fixed: the
datasheet table had no room, text cut off at the right – the old-sheet note became a tooltip, wraps narrowed), name →
short name / prefix filled in, typed option, "Still needed" line; the Library strip on smartboard (green, button off).
**Not checked:** a real Create (one AI call, adds a category to your config.toml) – the user's test.

---

## 2026-11-21 / 23 – GUI stage 6b: Client requirements columns, Export redacted PDF, choosing the AI model

Backups: `backups\2026-11-21_stage6b-A\` (part A), `backups\2026-11-23_stage6b-C\` (part C), `backups\2026-11-23_stage6b-B\`
(part B), `backups\2026-11-23_stage6b-docs\` (handoff, changelog). New: `app\models_cmd.py`, `tests\test_stage6b.py`.
User's answers (21 Nov): one model choice for every step; local models allowed for client mapping and new category,
labelled "not validated"; Other ID as a drop-down; Export = PDF + record, one at a time; no more cloud APIs now.

| Change | Why | Files |
|---|---|---|
| **A – Review → Client requirements columns** (D63) as in the typed table: Attribute, Rule, Requirement ✎, Up to (ranges only) ✎, Unit, then Priority ✎, **Other ID ✎** (filtered, wide Library drop-down "Name (unit)  [ID]", *(keep this attribute)* undoes it; Rule / Unit follow a re-map), wording, flags. The text under the table = rule, unit, what to type, example (`attribute_hint`), "Up to not used for …" (and "clear it" when a value is there), NEW- rows told to pick an attribute | User 20 Nov: "Value" / "Value 2" lack context | `gui\model.py`, `gui\screens\review.py` |
| `apply_check_fixes` refuses **Up to on a rule that isn't a range** – also on a ✓ without edits – and a **re-mapped row whose value doesn't fit the new attribute**; messages say Requirement / Up to | Found on screen 23 Nov: a stray Up to and a text value re-mapped to a MIN attribute were saved silently | `apply.py` |
| Error dialogs offer **Retry only when a file was in the way** (open in Excel / lock file); a wrong value gets OK | Retry on a validation error repeated the same refusal | `gui\main.py` |
| Column widths so every heading (✎) shows; "rank again" message no longer says "until stage 6" | Screen check 23 Nov | `gui\screens\review.py` |
| **C – Export redacted PDF…** (D64) on step 1 (PDF projects; off for typed) and Projects: `project.export_redacted` copies `inputs\client_docs\<cat>\<document>.pdf` + `<name> - record.txt` (date redacted from the marker, size + SHA-256, every `client` call with that file name from `usage.csv` – profile, model, cloud / local, cost –, the cached replies whose key holds this file's hash = proof the model read *this* file, mapping runs). Refuses a typed project, a missing file, a PDF without `redact`'s marker, the source itself; never the original, preview or findings CSV | User 20 Nov: a bookkeeping record of what left the laptop (D9 / D42) | `project.py`, `api.py`, `gui\main.py`, `gui\model.py`, `gui\screens\requirements.py`, `gui\screens\start.py` |
| **B – choosing the AI model** (D65): `resolve_profile(cfg, profile, model)`; `--model` on specs, client, new-category, library, redact (`--llm`, local only); `run.py models` (`models_cmd.ai_models` – Ollama `GET /api/tags`, 3 s timeout); top bar drop-down = every installed local model ("local – qwen3:8b (8.2B, 4.8 GB) – not validated", "may not fit" > 10 GB, configured-but-not-installed, "Ollama not running") + cloud profiles, mock hidden, ↻, remembered (`state.json` profile + model), tooltip; Import / New project pass `model=`; `average_cost` per model; run tags `…_specs_local-qwen3-8b` for a non-configured model; verifier follows the run's model unless `[verify] profile`; `compare` / `eval` one result per AI model (cache JSON `model`); `redact --llm` refuses any provider that isn't local | User 20 Nov: choose every installed local model in the program and the window | `common.py`, `providers.py`, `models_cmd.py` (new), `cli.py`, `api.py`, `specs_cmd.py`, `client_cmd.py`, `category_cmd.py`, `library_cmd.py`, `redact.py`, `verify.py`, `evaluate.py`, `readers.py`, `gui\main.py`, `gui\model.py`, `gui\screens\products.py`, `gui\screens\new_project.py` |
| **No cache migration:** the handoff's warning was wrong – the model id was already in every cache key (`Caller.get` hashes `model|text/file|web` into the prompt hash). Only `compare` / `eval` grouped by profile | Checked in the code 21 Nov | – |

Tests: `test_stage6b.py` (new, 80 checks – A model / apply / re-map / stand-in screen; C export, record, refusals,
buttons; B resolve_profile, run tags, cache key per model, Ollama stood in (running / stopped / not installed / may not
fit), drop-down labels and pick, `run.py models`, verifier model, redact refusal, eval / compare per model, top bar in the
stand-in Tk incl. ↻ and the model passed to specs). `test_gui_logic.py`: state default has `model`. All 11 files pass in
the cloud workspace.

**Screen check by Claude (23 Nov 08:30–09:00, user's request):** A on a throw-away copy of the Dummy Tender (CHECK rows
added; moved to `_archive\2026-11-23_ui-check-6b\` afterwards): columns, hint + example, Up to warning, Other ID filter
("hard" → Touch glass hardness, Rule / Unit followed, keep undid it), refusal of a stray Up to (edited and as-is), save
after clearing. C on real data: Dummy Tender exported (to Downloads and to `_archive\…`): record correct, PDF identical to
the redacted copy (md5); typed Tester Project → message, step 1 button off; Attachment 1 step 1 button on. B: drop-down
shows "local – qwen3.5:4b (Ollama not running) – not validated" + OpenAI, mock hidden. **Not checked:** the list with
Ollama running (user), a real import / mapping with a chosen local model (user).

---

## 2026-11-19 (evening) – Fixes from the user's stage 5 test; GUI stage 6: Rank

Backup: `backups\2026-11-19_stage5-fixes-stage6\` (the 13 changed code / test files, the smartboard master, README,
CHANGELOG and handoff as they were). New: `app\gui\typed_table.py`, `app\gui\screens\requirements.py`,
`app\gui\screens\rank.py`, `tests\test_stage6.py`. Master history copy: `…_before-keep-dropdown.xlsx`.

| Change | Why | Files |
|---|---|---|
| **Step 1 with a project open = its requirements** (D59): ID, attribute, rule, requirement, up to, unit, priority, CHECK, wording; *New project…*, *Open in Excel*. **Typed** project: *Edit requirements* reopens the typed table filled with its rows; *Save changes* → `project.update_typed_copy` (same copy, in place like `rank`; all-or-nothing; refused while open in Excel and for a PDF project; unchanged rows keep wording and note; `project.json` `requirements_changed`); step 1 and Rank say "rank again" when the ranking is older | User: "keep track of what attributes I have placed and whether I want to change them later if the requirements in real life are updated" | `gui\screens\requirements.py` (new), `project.py`, `readers.py` (`requirements`), `gui\main.py` (step 1 → requirements / New project, `new_project()`), `gui\screens\start.py` |
| **Export requirements…** → a values-only .xlsx where the user chooses (project, prepared by, date, category, one row per requirement) | Documentation (user) | `project.py` (`export_requirements`) |
| **Attribute drop-down:** opens as wide as the longest label (ttk `postoffset` on a `Wide.TCombobox` style); typing filters it (every word, any order); Enter / choosing takes only a label from the list (exact, or the only one left), otherwise the list opens | User: long names were cut off – keep it simple | `gui\widgets.py` (`filter_keys`), `gui\model.py` (`filter_choices`, `pick_choice`) |
| **Clearer typed columns:** Value → **Requirement**, Value 2 → **Up to (ranges only)**, read-only **Rule** column; the hint gives rule, unit, what to type and an example – (a) the category's products' values, (b) the Library's *What to look for*, (c) a generic example per rule – saying which | User: "Value / Value 2" unclear; no example to go by | `gui\typed_table.py` (new – shared by New project and Edit requirements), `gui\model.py` (`value_examples`, `attribute_hint`, `rule_for`), `project.py` (`RULE_WORDS`, `look_for` in `library_choices`), `gui\screens\new_project.py` |
| **Library Keep as is** (D60): Library N = `Keep` (dropdown Yes / Keep – `prepare_columns` widens an old Yes-only one; the smartboard master migrated); `library` keeps Keep while the row's flag text is the same, drops it when the flag changes (and says so), and leaves kept rows out of the "E1 = Yes but rows flagged" warning; `apply_library_marks` takes `keep` (tick + keep refused); the Library tab hides kept rows (*Show kept rows*, *Keep as is / undo*, a Kept column); after *Apply ticked fixes* a message names each row still flagged and why | Found on the user's data: SM-B10's "no datasheet contains any keyword" stays true after its fix – a judgement call with nothing to fix | `library_cmd.py`, `apply.py`, `readers.py` (`keep`), `gui\model.py`, `gui\screens\review.py`, master |
| **GUI stage 6 – Rank** (D61): Top N, Rank order (B33 via `set_rank_order`, yellow until ranked), *Rank n selected products* (ticked on step 2 → `rank --models`); the copy is **refreshed from the master first** when the master was saved after the copy was made (time in the copy's name) or a ticked product isn't in it (`refresh_copy`: new copy keeping Client Input, B2–B7, D7, Settings scores / weights / B33, picks and overrides); sortable table with ★, score bar and status colours; **Why?** panel; *Copy not-stated list*; Open in Excel / client report / full ranking (CSV); last ranking read back with `rank_results` (CSV named in Ranking A3, else the sheet's top N) | GUI plan stage 6; D51 (decisions saved to the master reach a copy only by a new copy; typed projects have no PDF to re-map) | `gui\screens\rank.py` (new), `project.py`, `readers.py` (`rank_results`, `copy_models`), `api.py`, `gui\model.py` |
| **Ticks per project** (D62): with a project open, the Products ticks are stored in its `project.json` (`unticked`); a project without its own starts from the category's | D54 / handoff stage 6 item c | `gui\main.py`, `project.py` |

Tests: `test_stage6.py` (new, 78 checks – drop-down filter, rule words, hint examples (a)/(b)/(c), Keep logic,
still-flagged text, Rank texts; requirements read; edit typed (bad row → nothing saved, lock refused, changed / removed /
added, notes kept, nothing changed → not saved, stale ranking); export; PDF project refused; `rank_results` = `rank`'s
value, Ranking-sheet fallback; `set_rank_order`; `master_changed`; `refresh_copy` keeps B3, CHECK fix, B33, B9, picks,
overrides; ticks per project; Library Keep kept / dropped on a changed flag / dropdown / still flagged after apply; and
in the stand-in Tk: step 1 requirements → edit → save → export, New project with a project open, Rank (order flag,
ticks saved per project, refresh → new current copy, only the ticked product, Why), Library Keep → hidden → shown →
saved as N = Keep). `test_gui_logic.py` / `test_review.py` updated. All 10 files pass in the cloud workspace (redact
PDF test skipped there).

**Screen check by Claude (19 Nov 19:08–19:21) and fixes** (backup `backups\2026-11-19_stage6-screen-fixes\`): Rank
table widths (Mandatory misses / Not stated were off the right edge) and a scrollbar on Why?; Library help text on its
own line (*Show kept rows* was cut off); export header labels merged A:B, values in C (the date showed ####); *Save
changes* disabled until something changes; hint capitalised after the unit; `workbook.safe_name` (and
`client_cmd._safe`, now the same function) strip trailing dots / spaces – Windows drops them from folder names, so
"Smartboard for XYZ Corp." got folder "…Corp" and file "…Corp._…" and vanished from the project list (file renamed).
`test_stage6.py` +2 checks (80). Files: `gui\screens\rank.py`, `gui\screens\review.py`, `gui\screens\requirements.py`,
`project.py`, `gui\model.py`, `workbook.py`, `client_cmd.py`.

---

## 2026-11-19 – GUI stage 5: New project (PDF or typed requirements); Review usability fixes

Backup: `backups\2026-11-19_gui-stage5\` (the 13 changed files, README, CHANGELOG and handoff as they were). New:
`app\project.py`, `app\gui\screens\new_project.py`, `tests\test_new_project.py`.

| Change | Why | Files |
|---|---|---|
| **Step 1 – New project** (D57): category from the top bar; project name + Prepared by → copy B3 / B6 (Prepared by remembered); **from the client's PDF** – copied into `incoming\` (original untouched), `redact` on that one PDF with the preview opened automatically and the Yes/No, then `client` with the top bar's model; a PDF carrying `redact`'s marker goes straight to `client`; **typed** – Library attribute ▾ / Value / Value 2 / Priority ▾ table, hint per check type, copy made without AI. Then current project + step 2 | GUI plan stage 5, back-end items 4 and 6 | `gui\screens\new_project.py` (new), `gui\main.py` (screen, preview auto-open), `gui\screens\start.py` (*New project…* active), `gui\model.py` |
| `project.py`: `stage_client_pdf` (refuses a different file with the same name), `typed_copy` (values converted like the client's, wording "Screen size: at least 75 inch", note "Typed by hand <date>", empty priority = the Library's, refuses an existing project name, all problems listed at once), `finish_project` (B3 / B6 + `project.json`), `library_choices` | Item 4 (typed requirements) and item 6 (`project.json`) of the plan | `project.py` (new), `api.py` |
| `redact "<PDF name>"` – only the named PDFs in `incoming\` | The window redacts the one PDF a project starts with | `redact.py`, `cli.py` |
| **Library fix form** (D58): *Edit fix…* / double-click → every field of the row (current value, new value, Check / Priority drop-downs, the script's suggestion filled in and marked "suggested", an example, Undo all changes); writes `Field: value` lines to M | User: the fix box had no example and `→` can't be typed | `gui\dialogs.py` (`FixDialog`), `gui\model.py` (`fix_fields`, `fix_text`), `readers.py` (`look_for`, `mapping` in `library_flags`) |
| Fix text accepts `:` `=` `->` `=>` as well as `→` (first separator wins, so `Keywords: 16:9` works) – the window and column M in Excel | Same | `library_cmd.py` (`split_fix_line`) |
| **Tick all / Untick all** (Client requirements; Library: *Tick all with a fix* – a row without a fix can't be applied), **Clear all shown** (Product specs); **yellow = changed, not saved yet** on all three tabs with a legend; **✎** on editable column headings | User: no mass tick, edits not visible before applying, editable cells not obvious | `gui\screens\review.py`, `gui\widgets.py` (`CHANGED_BG`, `update_row` re-tags, `refresh_all`) |

Tests: `test_new_project.py` (new, 49 checks – fix separators and the form logic, PDF staging (incoming / already
redacted / same name refused), typed copy (conversion, wording, errors, duplicate name), `project.json`, a typed project
ranks, and in the stand-in Tk: typed project → Products, an already-redacted PDF → `client` (mock) → copy with B3 / B6,
Tick all / Untick all, yellow tags, Clear all shown); `test_redact_pdf.py` +2 (`redact <name>`, laptop only);
`test_gui_logic.py` updated (72). All 9 files pass in the cloud workspace (redact PDF test skipped there). **Not
checked on screen:** IDLE didn't open through computer use on 19 Nov – the user checks this stage.

---

## 2026-11-18 – GUI stage 4: Review screen; API key in Windows Credential Manager

Backup: `backups\2026-11-18_gui-stage4\` (the 8 changed files, README, CHANGELOG and handoff as they were). The rest is
new: `app\credentials.py`, `app\gui\dialogs.py`, `app\gui\screens\review.py`, `tests\test_review.py`.

| Change | Why | Files |
|---|---|---|
| **Review screen**, 3 tabs (D55): *Product specs* – Pending rows grouped by first reason (groups table above, rows below, product filter), Decision OK / Fix / Not stated or a typed New value (= Fix, checked before saving with the same test `apply` uses), Selected rows / Mark all shown, detail text with every reason, quote and source, double-click opens the datasheet, save → `apply_spec_decisions`. *Client requirements* – the open project's CHECK rows; Value / Value 2 / Priority / Other ID editable, ✓ = save as it is → `apply_check_fixes`. *Library* – flags + suggested fix, ✓ Apply, Edit fix… (text box), Apply ticked fixes → `apply_library_marks` + `library --apply`; Check the Library again → `library` | GUI plan stage 4: review in the window, not in Excel | `gui\screens\review.py` (new), `gui\model.py`, `gui\main.py` (Library step → Review's Library tab; unsaved changes asked about on close / category change / another project) |
| **Editable table**: one editor box (drop-down or text) over the clicked cell, Enter / choose / leave = keep, Esc = cancel; several rows selectable; one row redrawn without rebuilding; **TextDialog**; dialogs centred over the window | Tk's table has no cell editing | `gui\widgets.py` |
| `apply_library_marks(cfg, marks)` – Library M (fix) / N (Apply?) for the ticked / edited rows, every fix checked with `library`'s own parser first, all-or-nothing, history copy `…_before-library-marks.xlsx` (none when nothing changed) | The handoff's open item for the Library tab | `apply.py`, `api.py` |
| **Settings → Set API key…** (D56): key saved in Windows Credential Manager (ctypes, no package), shown masked (`sk-…wxyz`), checked with one free OpenAI request; *Remove saved key*. `providers.api_key()` = saved key, then the environment variable; no key → "set one in the window". After a refused-key import the box offers the dialog | User, 17 Nov: simpler than PowerShell without risking the key – not in the project folder (copied, shared), not plain text in the user's environment | `credentials.py` (new), `gui\dialogs.py` (new), `providers.py` (`api_key`, `key_source`, `check_key`), `gui\main.py` (menu), `gui\screens\products.py`, `gui\model.py` (`key_problem`) |

Tests: `test_review.py` (new, 57 checks – key store and lookup order, `check_key` with a stand-in `openai`, the model
functions, `apply_library_marks` + `library --apply`, and the Review screen in the stand-in Tk: save spec decisions incl.
a refused Fix, fix a CHECK row, apply a Library fix, unsaved changes, Library step, the API key dialog);
`test_gui_logic.py` updated (72). All 8 files pass in the cloud workspace. **Checked on the laptop by screenshots:** the
three tabs on real data, cell editors, Edit fix and Set API key dialogs; Credential Manager save / read / remove with a
dummy name in IDLE. Fixed then: dialogs opened in the screen's top-left corner – now centred over the window.

---

## 2026-11-17 (evening) – failed imports are shown, not just logged

Backup: `backups\2026-11-17_import-failures\`. Asked by the user after an LG import failed unnoticed: the OpenAI key had
expired (401) and the only sign was one `FAILED` line under seven `SKIPPED` lines in the log.

| Change | Why | Files |
|---|---|---|
| After an import, any failed datasheet → **warning box** naming each file and the reason (also in the log, in red); says whether the run stopped early or the other files were done | The failure was easy to miss | `gui\screens\products.py`, `gui\model.py` (`failure_text`) |
| A refused key (401) gets its **own message** ("OpenAI refused the API key (expired, revoked or mistyped) …"); a missing model / no access keeps the model-id message. Both still stop the run | The old message pointed at the key *and* the model id | `providers.py` |
| When a settings/connection error stops a run, it now says so: "STOPPED – n more PDF(s) not tried …". `specs` and `client` return `failed` [(file, reason)] and `halted` | The run already stopped there, but didn't say so | `specs_cmd.py`, `client_cmd.py` |

Tests: `test_backend_gui.py` +7 (48: non-fatal failure listed and the rest imported, fatal failure stops with the
count, client the same, the two OpenAI messages via a stand-in `openai` module), `test_gui_logic.py` +5 (71:
`failure_text`, warning box after a failed import, none after a clean one). All 7 files pass in the cloud workspace.

---

## 2026-11-17 (late afternoon) – GUI stage 3: Products screen; Azure removed; top-bar fixes

Backup: `backups\2026-11-17_gui-stage3\` (every changed file as it was, incl. `config.toml` and the two old handoffs in
`docs\history\`). Asked by the user together with stage 3.

| Change | Why | Files |
|---|---|---|
| **Products screen**: filters (model search, brands, any Library attribute with at least / at most / equals / contains – its values shown as a column; ranges pass *at least* on the upper end, *at most* on the lower; Not stated never passes; only fully reviewed), tick boxes with "n of m selected – Rank compares only these", Select all / none (shown rows), double-click opens the datasheet; **Add datasheets…** (copy, never move; refuses a name already in the folder or already a product, non-PDFs); **Import new datasheets (n)** → `specs` with the top bar's AI model after a Yes/No giving the average time / cost per datasheet so far (`usage.csv`) (D54) | GUI plan stage 3 | `gui\screens\products.py` (new), `gui\model.py`, `readers.py` (`datasheet_files`, `datasheet_path`, `average_cost`), `apply.py` (`add_datasheets`), `api.py` |
| **Remembered:** last category, AI model, and the products un-ticked per category (new products come in ticked) – `outputs\logs\gui\state.json` | User: the ticks shouldn't be lost when the window closes; per project once projects exist (stage 5) | `gui\main.py`, `gui\model.py` |
| **Project name** in the top bar shortened in the middle, full name + stage on hover and in the title bar; tags shortened ("Library reviewed (95)", "0 rows to review") | User: the name was cut off | `gui\main.py`, `gui\widgets.py` (`Tooltip`) |
| **"New category…"** at the end of the category drop-down – explains `new-category` until stage 7 | User expected it there | `gui\main.py` |
| **Resizing:** only one column per table stretches (the others keep their width), tick column without per-row redraws | User: resizing felt laggy. Tk on Windows redraws on every step of a drag, so it can't be made as smooth as a native program – judged by the user | `gui\widgets.py` |
| **Azure removed everywhere** – provider code, `CLOUD_PROVIDERS`, the `[profiles.azure]` block in `config.toml`, README, handoff, this changelog's earlier entries, the two old handoffs in `docs\history\` and the project copy | User: Azure will not be used in this project | `providers.py`, `common.py`, `config.toml`, docs |

Tests: `test_gui_logic.py` +31 (66 checks: top-bar text, remembered state, product filters / ticks / selection text,
import question, `datasheet_files` / `add_datasheets` / `average_cost`, and the Products screen in the stand-in Tk:
loading, filters, ticks remembered, Import running `specs`, New category entry, long project name); all 7 files pass
in the cloud workspace. **Checked on the laptop by screenshots:** project name + hover, category list with New
category… and its message, Products screen (15 products, brightness ≥ 450 → 7 with their values, tick / untick,
maximised layout); fixed then: the attribute's value column was off the right edge, the third tag ran under the
project name. Not checked on screen: an actual import (nothing new to import; it costs a model call).

---

## 2026-11-17 (afternoon) – GUI stage 2: the window, Start screen, background runner, desktop shortcut

Backup: `backups\2026-11-17_gui-stage2\` (`readers.py`, `api.py`, README, docs as they were). The rest is new.

| Change | Why | Files |
|---|---|---|
| **The window** (Tkinter + ttk, layout of the 12 Nov preview): top bar (category, AI model, master tags, current project), step list (Projects, 1–4, Library, Advanced – unbuilt steps name their stage), run log with progress bar, Stop and "Files from the last run"; size follows Windows display scaling but never exceeds the screen (D53) | GUI plan stage 2 | `app\gui\main.py`, `widgets.py`, `screens\placeholder.py`, `Compliance Agent.pyw` |
| **Start screen**: categories (Open Library), previous projects with search, sortable columns, Open (current project) / Open in Excel / Open client report / Open folder / Refresh | GUI plan | `screens\start.py`, `model.py` |
| **Background runner**: one command at a time in a worker thread; messages / progress / files via a queue the Tk loop drains every 100 ms; y/N as Yes/No dialogs (the worker waits); UserError → dialog with Retry; other errors → dialog + log + `outputs\logs\gui\gui_errors.log`; quiet background reads for tags and tables | The window must not freeze during a model call, and pythonw has no console to show errors | `runner.py` |
| `readers.category_status` (Library reviewed, attributes, products, rows to review; an unreadable master is reported, not raised); `products()` returns the category label; project stage shows both "Ranked …" and the CHECK rows left | Top bar / Start screen | `readers.py`, `api.py` |
| **Desktop shortcut** `tools\make_shortcut.ps1` (WScript.Shell, no packages) with a generated icon (`tools\make_icon.py` → `app\gui\icon.ico`) | User's decision 11 Nov | `tools\` |

Tests: `test_gui_logic.py` (new, 35 checks – model, runner incl. Retry / errors / Stop through a real `specs` run, and a
smoke test of the window and every screen with a stand-in for Tk where Tk is missing); all 7 files pass in the cloud
workspace. **Checked on the laptop by screenshots** (Claude, computer use): the window starts from IDLE and from the
desktop shortcut (no console), tags and tables load, search / sort / Open / Refresh work; fixed then: window taller
than a 150 %-scaled screen, buttons under the projects table squeezed out, stage text hiding "Ranked".

---

## 2026-11-17 – Rank order setting (Mandatory first / Score first), filter buttons on Ranking

Backup: `backups\2026-11-17_rank-order-setting\` (`rank_cmd.py`, `report_cmd.py`, two tests, template, master, README,
docs as they were; `rank_order_setting_1117.py` = the workbook change). Asked by the user: highest score first, or at
least a way to sort the ranking.

| Change | Why | Files |
|---|---|---|
| **Settings B33 "Rank order"** – dropdown *Mandatory first* (default) / *Score first*; `rank`, the Ranking sheet (A3 names it), Summary's rank (sort key P5:P14 reads B33) and the client report ("How it was evaluated" says which) follow it. Copies without B33 = Mandatory first (D52) | User wanted score first. On the real data that puts MAXHUB U7540 (64.7 %, misses 3 Mandatory) first and drops ViewSonic IN7504V-C (55.7 %, misses 1 – the only BEST AVAILABLE) out of the top 5, so the user kept Mandatory first as the default and score order as a choice per tender | template + master Settings A33:C33, Summary P5:P14; `rank_cmd.py` (`read_order`, `order_key`), `report_cmd.py` |
| **Filter / sort buttons** on the Ranking sheet header (A4:O) | User asked for a way to sort; Summary can't be sorted safely (formula rows), the Ranking sheet holds values | `rank_cmd.py`, template Ranking |
| Settings C18 and Ranking A2 wording (still said "FAIL MANDATORY" / the fixed order) | Stale since D43 | template, master |

Tests: `test_fixes.py` +4 (Score-first order and tie, `read_order`), `test_end_to_end.py` +11 (a case where the two
orders differ: rank, Ranking A3, filter buttons, recalculated Summary rank, client report, in both orders); all pass in
the cloud workspace. On a copy of the real smartboard client copy, both orders: Summary's rank = `rank`'s, no formula
errors.

---

## 2026-11-16 – GUI stage 1: back end for the GUI (readers, review decisions, rank --models, Stop, Quote column)

Backup: `backups\2026-11-16_gui-stage1\` (the 8 changed code files, template, master, README, docs as they were;
`add_quote_column_1116.py` = the one-off workbook change). Build stage 1 of the GUI plan (handoff section 8): back-end
items 2, 3, 5, 7 – no GUI code yet.

| Change | Why | Files |
|---|---|---|
| **Quote column** at the end of `tblSpecs` (Product Specs column I) in the template and the smartboard master; `specs` writes the model's verbatim quote there (D49). Rows imported before 16 Nov have it empty | The quote was only in each run's CSV; the Review screen shows it next to the value. User chose (a) a column over (b) reading the log CSVs. At the end so A–H keep their positions (D30) | template, master, `workbook.py` (`SpecDB.add`) |
| **Read helpers** for the screens: `products`, `pending_specs` (+ reasons split and grouped), `check_rows`, `library_flags`, `list_projects` (from the client folders; reads `project.json` when it exists), `newest_copy` (D50) | GUI plan: the GUI reads workbooks only through `api` | `readers.py` (new), `api.py` |
| **Review decisions**: `apply_spec_decisions` (OK / Fix / Not stated → master Product Specs, Review = OK, Source notes a hand correction, history copy `…_before-review.xlsx`) and `apply_check_fixes` (value / value 2 / priority / other ID → Client Input, note becomes "Checked by hand <date>", saved in place like `rank`). All-or-nothing: one bad decision = UserError, nothing saved; refused while open in Excel (D51) | GUI plan item 3: reviewing happens in the GUI | `apply.py` (new), `api.py` |
| **`rank --models "A; B"`** (`models=[...]` from Python): ranks only those products; statuses relative to them; unknown name = UserError | GUI plan item 5: Rank compares only the products ticked on the Products screen | `rank_cmd.py`, `cli.py` |
| **Stop**: `ui.cancelled()`; `specs`, `client`, `redact` check it before each PDF (the PDF in progress finishes, what's done is saved, `stopped` in the result) | GUI plan item 7 | `ui.py`, `api.py`, `specs_cmd.py`, `client_cmd.py`, `redact.py` |

Tests: `test_backend_gui.py` (new, 41 checks – every reader and apply function, refusals, history copy, dropdowns kept,
rank subset, Stop). All 6 files pass in the cloud workspace (redact PDF test skipped there – no PyMuPDF). Tried on the
real data: `apply_check_fixes` on a copy of the smartboard client copy (the 2 weight CHECK rows) + `rank --models` on 3
products, recalculated in LibreOffice – no formula errors, sheet statuses equal `rank`'s.

---

## 2026-11-13 – statuses reworded, client report, numbers made comparable, Why column, Specs by product

Backup: `backups\2026-11-13_statuses-report\` (code, tests, template, master, README, docs as they were).
Asked by the user after redoing smartboard from scratch (13 Nov morning).

| Change | Why | Files |
|---|---|---|
| **Statuses** (D43): FULLY COMPLIANT · COMPLIANT – n TO CONFIRM · BEST AVAILABLE – MISSES n MANDATORY · PARTIAL – MISSES n MANDATORY · REVIEW n ROWS (was MEETS MANDATORY · MANDATORY UNCONFIRMED · FAILS MANDATORY · INCOMPLETE – REVIEW); colours follow; Summary E11:E14 rules pointed at E5 – fixed | User: "FAILS MANDATORY" too heavy-handed when every product misses something – "there will always be compromises"; must not lie or confuse. "Best available" is only said when 2+ products are compared and none misses fewer | template Compliance row 12 + CF, Summary CF, How to use B20; `rank_cmd.status()` |
| **Client report** (D48): `run.py report` and every `rank` write `<PDF name>_report_<time>.xlsx` beside the copy – values only: Summary (rank, score, status, Mandatory missed, to confirm), Compliance (each requirement × product: value, result, * = reviewer's override), How it was evaluated (results, points, weights, statuses, ranking). Reports are never taken for a client copy | User: the client's file should hold only what is pertinent to the summary and the compliance, with the reasoning – not the Library, specs, prompts | `report_cmd.py` (new), `rank_cmd.py`, `client_cmd.py` (`is_client_copy`), `cli.py`, `api.py` |
| **Numbers made comparable** (D45): `normalise_number` for `specs` and `client` – ratios, bound signs, thousands, units equal to the Library's; 3840 × 2160 / 4K / UHD → 2160 vertical lines (MP rows → megapixels); "2 × 20 W" supports 40; confidence Medium dropped for the lowest listed option of a minimum and for MANUAL rows; table headings / section titles not "not mapped"; `library` suggests unit "lines (vertical)" for W × H rows | User: resolution and contrast should compare by themselves; "anything that makes the spreadsheet work without client input review checks". Smartboard: 9 CHECK rows → 2 | `validate.py`, `library_cmd.py` |
| Existing master: 15 resolution values converted (3840 × 2160 → 2160, conversion noted in Source) | Same rule for the products already imported | `backups\…\migrate_values_1113.py` |
| **Why it needs checking** column in Product Specs, written by `specs` for Pending rows; bulk-check notes in Product Specs A2 / Library A2 / How to use B7 (filter + Ctrl+Enter) (D46) | User: mass OK / mass Yes in Excel, and say so in the sheets | template, `workbook.py` |
| **Specs by product** sheet: attributes × products (first 40), formulas from tblSpecs, yellow = not reviewed (D47) | User: too many spec rows to manage | template |
| Product-data proposal (catalogue outside Excel) – handoff section 9 | User: "a more futureproof idea" | docs |

Tests: `test_end_to_end.py` +8 (Why column, report sheets / no formulas / content, `report` command, reports not
client copies, Specs by product after recalculation), `test_fixes.py` +7 (statuses, number conversion, options,
2 × 20 W, headings); all pass in the cloud workspace. Replayed on the real smartboard data: statuses of the 5
placed products equal the recalculated sheet; no formula errors.

---

## 2026-11-12 – rank order A, finding 26 decided, Review dropdown, smartboard restart, GUI plan

Backup: `backups\2026-11-12_rank-order\` (template, `rank_cmd.py`, tests, README, docs as they were).

| Change | Why | Files |
|---|---|---|
| `rank` (and Summary's sort key `N(D)-10*N(G)`): **fewest** Mandatory FAILS first, then score, then fewest NOT STATED (was: none vs any) (D39) | On the real data every product failed ≥ 1 Mandatory item, so the first tier separated nothing: BenQ RP7505 (1 fail) ranked below MAXHUB U7540 (4 fails) on score. User chose option A; option B (near-miss tolerance) rejected as too hard for an average user | `rank_cmd.py`, template Summary P5:P14 |
| Ranking sheet: new column G **Mandatory failed items**; lists only the top N; A3 names the full-list CSV (which gains the same column). Older client copies get the new header on their next `rank` | User: "list the amount of fails … and mention what mandatory fails they have"; listing all 15 was unnecessary | `rank_cmd.py`, template Ranking |
| Product Specs Review dropdown: **Pending, OK** (Auto / Auto (config) removed) (D40) | User set 136 Pending rows to Auto in bulk: "if the user has to check them, Auto shouldn't be there" | template |
| Prompt 1 rule 4: no stated priority → **Important** (was Mandatory) (D41, finding 26 (a)) | All 87 smartboard requirements came back Mandatory | template Prompts A16 |
| Settings C18, How to use B17 (`outputs\clients`), README (rank order, Review values) | – | template, README |
| **Smartboard restarted:** master, history, client copies, logs, cache and the config block removed (the first run's master, client copy and ranking kept in `_archive\2026-11-12_smartboard-run1\`); original client PDF and the 15 datasheets kept | User: redo the category from `new-category` to test everything on a clean run | – |
| **GUI plan** written to the handoff (section 8): screens, decisions, code layout, back-end additions, build order; preview https://claude.ai/artifact/X5RAaPXWaC8dYacJd34UFq | Built in a new chat | `docs\dev-notes\HANDOFF_Current.md` |

Tests: `test_end_to_end.py` +5 (Ranking column, top N only, A3, template dropdown and Prompt 1), `test_fixes.py`
+1 (order); all pass in the cloud workspace; on the first run's data `rank` and the recalculated Summary agree.

---

## 2026-11-11 (evening) – project folders reorganised, GUI-ready core (`app\api.py`, `app\ui.py`)

Backup: `backups\2026-11-11_reorganise\` (every code / config / doc file as it was, in the old layout).
Asked by the user: consolidate the folders, archive what doesn't add to the project, and refactor so a
GUI can be built next ("much easier for a first-time user than the CLI").

### Folders (D37 – layout chosen by the user)
| Change | Why |
|---|---|
| 14 modules → `app\`; `run.py` puts `app\` on the path | Top level was 14 `.py` files, 5 docs, a `.ts` and 12 folders |
| `datasheets\`, `client_docs\`, `reference\` (and `golden\`) → `inputs\` | User: "a folder explicitly called `inputs`" |
| `template\` → `masters\template\`; `output\clients\` → `outputs\clients\`; `logs\` → `outputs\logs\` | What you open (masters) and what runs produce (outputs) in two places |
| HANDOFF, REVIEW, CHANGELOG → `docs\`; the two superseded handoffs and `AddProductSpecs_1.ts` → `docs\history\` | – |
| Backups from before 9 Nov → `_archive\backups\`; `__pycache__` deleted (with the user's permission) | User: archive, don't delete |
| `config.toml`: `[folders]` gains `inputs`, `masters`, `logs = "outputs/logs"`; category and mock paths updated; the unused `[workbook]` block removed. `new-category` and `library` read the folders from config (were hard-coded) | One place for every location |

### GUI-ready core (D38)
| Change | Why | Files |
|---|---|---|
| The commands no longer print, read y/N or `sys.exit`: they call `ui.say` / `confirm` / `progress` / `output_file` and raise `ui.UserError`; the command line uses `ConsoleUI` (same output, same exit code 1 on a stop) | A GUI has no console: it must show messages in the window, ask in a dialog, and survive a stop | `app\ui.py` (new), every `*_cmd.py`, `common.py`, `redact.py`, `evaluate.py`, `workbook.py` |
| `app\api.py`: `run(command, ui=…, **options)` → the command's result + every file written; `options()` takes the defaults from the command line's own parser (one source); `categories()`, `profiles()` | The GUI calls this, not the CLI | `app\api.py` (new) |
| Each command returns a result (e.g. `rank` → the ranked list, `client` → the copies) and reports its files (workbook, review, rows, ranking, preview …); progress per PDF in `specs`, `client`, `redact` | For "Open" buttons and a progress bar | commands |
| Argument parsing moved from `run.py` to `app\cli.py` | – | `run.py`, `app\cli.py` |
| `new-category`'s closing steps still described promoting copies from `output\` | Stale since the master is updated in place | `category_cmd.py` |
| GUI kind: desktop window with Tkinter (built into Python – nothing to install on the work laptop) | User's choice | – |

Tests: `tests\test_api.py` (new, 18 checks: options, messages / progress / files / y/N reach the UI,
UserError, specs → client → rank results); the other tests updated for the layout; all pass in the cloud
workspace. Checked on the real smartboard data: `specs --dry-run`, `client`, `rank` in the new layout.

---

## 2026-11-11 (afternoon) – `run.py rank`, 10 product slots, the master updated in place, output folders

Backup: `backups\2026-11-11_rank-master\` (every file this entry changes, as it was before; the old
master and the 11:04 `specs` copy are in `_archive\2026-11-11_superseded-output\`).

### Added: `run.py rank` (D34)
| Change | Why | Files |
|---|---|---|
| `rank ["<PDF name>"] --top N` (2–10, default 5): scores every product in Products against a client copy with the Compliance sheet's own rules, ranks them (no Mandatory FAILS first, then score, then fewest NOT STATED), puts the top N in Compliance row 3, lists all on the Ranking sheet (with each product's NOT STATED and failed items) and in `logs\rank\`. Overrides move with their product. No model call | User: "have the program recommend the best products … rather than sift through them". Not an AI ranking: a model's "best fit" can't be reproduced or audited (D1); the workbook's scoring already decides. User chose a separate command (manual picking stays possible) and 2–10 slots | `rank_cmd.py` (new), `run.py` |
| Python scoring = the formulas: `test_end_to_end.py` recalculates with LibreOffice and compares each slot's score / counts / status with `rank`'s. On the real smartboard data (15 products, 87 requirements) all 10 slots matched, 0 formula errors | openpyxl can't calculate; a formula change must not silently split the two | tests |

### Changed: template and smartboard master (D35, D36)
| Change | Why | Files |
|---|---|---|
| Compliance: 10 product slots (P7–P10 in AH:AS, after the hidden helper columns AC:AG, so no formula moved); pickers, override lists, colour rules copied; Summary rows 5–14, note to row 16; new **Ranking** sheet | User: 2–10 products | template, master (`backups\…\expand_slots.py`) |
| Settings B9: NOT STATED scores 0.25 (was 0) | User: "not stated shouldn't be dismissed entirely … keep it mentioned until reviewed" – the Ranking sheet lists the items | template, master |
| How to use B8 / B15 / B17 | New flow | template, master |

### Changed: the master is updated in place (D14 replaced)
| Change | Why | Files |
|---|---|---|
| `specs` adds products to the master itself; `library` writes K–N and `--apply` the approved fixes in the master; each first copies the master to `masters\history\<master>_<time>_before-<command>.xlsx` (newest 10 kept) | User: the master should update automatically with the product specs and Library, never with client requirements. Promoting by hand had already gone wrong once (a `client` run on the unpromoted master had no products) | `workbook.py` (`save_master`), `specs_cmd.py`, `library_cmd.py` |
| A `library` check keeps rows marked N = Yes (and their hand-edited M) for `--apply` | In the master a check would otherwise wipe approvals | `library_cmd.py` |
| Client copies: `output\clients\<category>\<PDF name>\<PDF name>_<time>.xlsx`; the old flat layout is still found | User: the output folders were cluttered | `client_cmd.py`, `workbook.py` |
| The 11:04 `specs` copy (15 products) became the master (expanded to the new format); the library / specs copies and the client copy made from the empty master moved to `_archive\2026-11-11_superseded-output\` | – | – |

Found on the real data: every client requirement came back **Mandatory** (finding 26), so every product
has Mandatory FAILS and the first ranking tier can't separate them – the ranking falls back to score.
Also SB-A11 "16.7 billion colours" (8-bit is 16.7 million) fails 12 products.

Tests: `test_end_to_end.py` +10 checks (rank, history copy, client folders), `test_new_category.py` and
`test_fixes.py` updated for the master-in-place flow; all pass in the cloud workspace.

---

## 2026-11-11 – second dry run, review-noise round 2, `run.py test`, one log folder per run

Backup: `backups\2026-11-11_logs-tests\` (every file this entry changes, as it was before).

### Second dry run (`specs --dry-run`, new prompt, $0.075)
223 Pending rows (15 per product; 721 / 48 on 10 Nov). Left: "Not stated, but …" hints from generic
keywords, speaker quotes without the keywords ("Soundbar 2 × 25 W", "20W x 2"), "converted / interpreted"
on values whose numbers are in the quote (incl. COVERS "100-240V" → "100 to 240"), "N/A" read as 0,
combined table cells ("HDMI (in | out) 3 × … | 1 × …") and 32 quote misses (E7530: 9).

### Fixed: review noise
| Change | Why | Files |
|---|---|---|
| "conversion / interpretation" dropped when the value's numbers are in the quote and the source only says "interpret…", or the row is COVERS (formatting a range is not a conversion). "convert…" with the number unchanged keeps its own reason; estimate / approx / assume / conflict / diameter always flagged | 12 rows: "±1mm interpreted as 1", "Octa-Core → 8", "100-240V → 100 to 240" | `validate.py` |
| "typical" in the source isn't a guess when the number is in the quote | "typ." is a datasheet value ("400 nits (typ.)") | `validate.py` |
| 0 is supported by "N/A", "none", "w/o", "without", "not available" in the quote | "Microphone N/A" → 0 | `validate.py` |
| A quote with no word of 2+ letters isn't keyword-checked | "20W x 2" under a SPEAKERS heading | `validate.py` |
| Library H (never sent to the model – the cache stays valid): datasheet wording for A16/A17 (`soundbar*`, `sound channel*`), B07/F16 (`USB-B`, `touch x*`), D03; generic words that fired the hint on most datasheets removed from B08, C07, C10, D04, D05, D07, D08, E09, F02, F04, F09, F12, F13, F17, G03, H06, J11 | Measured on the cached replies | master Library |

Replaying the 11 Nov replies in the cloud workspace: 337 → 263 Pending (−74: 48 hints, 16 wrong-attribute,
10 conversion / number). On the laptop that is about 150, ~10 per product.

### Added
| Change | Why | Files |
|---|---|---|
| `python run.py test` (or `python tests\run_all.py`): runs every `tests\test_*.py` in its own process, one line per file, FAIL lines at the end, exit code 1 on a failure; `-v` full output | User: running the four files one by one is tedious | `tests\run_all.py` (new), `run.py` |
| **One log folder per run:** `logs\<command>\<YYYY-MM>\<run tag>\`, files keep the run tag in their names; `eval` → `logs\eval\<YYYY-MM>\`, `compare` → `logs\compare\`; `usage.csv` stays in `logs\` | User: every run added 3–4 files to one flat folder | `common.py` (`run_folder`), `specs_cmd.py`, `client_cmd.py`, `library_cmd.py`, `category_cmd.py`, `evaluate.py`, tests |
| The existing flat logs moved into that layout (moves only) | – | `backups\2026-11-11_logs-tests\tidy_logs.py` |

Tests: `test_fixes.py` +7 checks; all pass in the cloud workspace.

---

## 2026-11-10 (afternoon) – smartboard Library finished, first dry run, COVERS check type, review-noise fixes

Backups: `backups\2026-11-10_library-review\` (11:19 library copy), `backups\2026-11-10_promote-library\`
(master before the 13:18 promotion), `backups\2026-11-10_covers\` (code, template, master and tests before
the COVERS / noise changes).

### Library review (smartboard)
| Change | Why |
|---|---|
| 8 of the user's 19 marked keyword fixes changed before applying (A08/A09 `viewing angle*`, A17 `speaker*`, C01 keeps `Android`, C02/C03 drop `model` / keep `processor`, C09 drops `5.0`/`6.0`/`frequency`, B06 `touch response; latency`); D01 not applied | Checked against the text of all 15 datasheets: e.g. ViewSonic writes "Viewing Angles", BenQ "2 × 25W speakers", `model` matched "Model RE6505AC" |
| 13 rows deleted (B03, C08, E03–E06, E11, J01–J06), rows compacted, IDs kept | Duplicates (J02≈D05, J05≈D01+D02 …), client thresholds built into YES/NO rows (J05 "48 MP" failed a 50 MP camera in the dry run), benchmark rows no datasheet states and D3 forbids filling |
| A18/A19 weight RANGE → MAX | "73 kg + 5 kg" is an upper limit; RANGE failed lighter boards |
| Promoted 13:18 (E1 = Yes set by the user) | – |

### First dry run (`specs --dry-run`, 15 datasheets, $0.087)
Ran on the 105-row Library (before promotion) – a preview only, nothing written; its cache doesn't match
the new prompt, so the next run calls the model again. 721 Pending rows (48 per product): 489 "Not stated,
but …" hints, 116 wrong-attribute, ~45 range values that the RANGE check can't hold, ~15 format issues.

### Added: COVERS check type (D30)
| Change | Why | Files |
|---|---|---|
| COVERS = a range the product must span: product lower ≤ client lower and product upper ≥ client upper (MEETS if equal, EXCEEDS if wider). Client limits in Requirement value / Value 2 (Value 2 empty = the product must include the value); product value stored as `100 to 240` in one cell, read by the Compliance formula | RANGE holds one product number; voltage, frequency and temperature specs are ranges, so A13/A14/J11 were Pending on every product. User: "two columns … so other attributes can have them too … work with different product categories". Not a second Product Specs column: every Compliance lookup refers to the Key column by position | `validate.py` (`parse_span`, `span_text`), `prompts.py`, `library_cmd.py`, `evaluate.py`; template + master: Compliance K/N/Q/T/W/Z rows 15–164, Client Input J9:J208 and C8, Library E dropdown, Settings row 30, Prompts A13/A15/C15/G15/E13/E15/E26/A28/C32/G32 |
| Smartboard A13, A14, J11 → COVERS; guidance "ignore ± tolerances" | ViewSonic's "100-240V ±10%" became 90–264 | master Library |

### Fixed: review noise
| Change | Why | Files |
|---|---|---|
| The "Not stated, but the datasheet mentions …" hint is dropped when every keyword it found is in the quote of another attribute the datasheet states | 119 of 324 hints on the new Library were words already explained by another row ("CPU" for the Windows processor on Android boards) | `validate.py` |
| `5000:1` → 5000, `<0.5` / `≤` / `＞` → the number, for MIN/MAX/RANGE | "expected a number" on every contrast ratio and standby value | `validate.py` |
| A quote joined from two places with `;` passes when each part is in the text | BenQ USB counts | `validate.py` |
| nits → cd/m² "converted" is not flagged | Same unit; 5 rows | `validate.py` |
| Number words seven, nine, eleven, twelve, sixteen | "Cast up to nine screens" | `validate.py` |
| Library: B04 → MANUAL (9H pencil vs 7 Mohs are different scales); guidance for A04, A16/A17 (no subwoofers), F05/F06 (Type-A only), J12; datasheet wording added to 16 rows' keywords; broad keywords replaced on E01/E02/E10/E12/E13, H03–H05/H07, B09–B11, D06; keyword check off for F01/F03/F14/F15 (counts under INPUT/OUTPUT headings) and J09 | Measured on the cached replies | master Library |

Effect, replaying the same 15 cached replies (no model call; my workspace has no PyMuPDF, so its quote
check misses more than the laptop's): 636 → 337 Pending rows. Without the workspace-only quote misses
about 200, i.e. ~13 per product (was 48). The real run should be lower again: the new guidance changes
what the model returns for A13, A16/A17, B04 and F06.

Tests: `test_fixes.py` +18 checks (COVERS parsing, client flags, ratios, joined quotes, nits, hint);
all tests pass in the cloud workspace; COVERS formula checked with LibreOffice on 11 cases.

---

## 2026-11-10 – `run.py library` (suggested fixes, bulk approval), check fixes, `masters\`

Backup: `backups\2026-11-10_library-review\`. Asked 9 Nov after the first live `new-category smartboard`
run (105 rows, 57 flagged, 54 spec lines "not covered"): too many checks to go through; suggest what to
do with them; approve in bulk; keep the masters in a folder.

### Fixed
| Change | Why | Files |
|---|---|---|
| The coverage and "keywords not in own evidence" checks also use the spec line the evidence was copied from | The spec is a table and the model copied only the value cell ("75 inches"), so the label was missing: 54 false "not covered" lines and 7 false keyword flags. On the real Library: 54 → 3 lines, 7 → 0 flags | `library_cmd.py` |
| Prompt 3 JSON rule 13: in a table, copy the label cell and the value cell together | Same cause, at the source (new drafts only) | `prompts.py` |
| "Colour / bit depth" no longer counts as lower-is-better | The direction check suggested MAX for colour depth | `library_cmd.py` |

### Added
| Change | Why | Files |
|---|---|---|
| Suggested fix per flag in Library column M (`Field → value` lines), Apply? dropdown in N – for what the script can fix mechanically: remove a too-short or single-word too-broad keyword (only if a keyword that still matches the row's own evidence is left), flip MIN/MAX, add the unit found in the evidence, remove a unit from a text check | Most flags were mechanical. On the real Library: 54 of 67 flagged rows got a fix; applying all of them left 31 flagged rows, all judgement calls | `library_cmd.py`, `category_cmd.py` |
| `run.py library`: re-checks a Library as it is (hand edits included) against the category's redacted spec(s) and **all** its datasheets → `output\<master>_<time>_library.xlsx`; `--apply` applies the rows with N = Yes in the newest library copy, re-checks, saves a new copy; a fix it can't read is reported, not applied | Bulk approval = filter M, fill N with Yes (Ctrl+Enter), so what was approved stays visible per row. The script still never writes a master (D14) | `library_cmd.py` (new), `run.py` |
| No AI suggestions for judgement calls ("typical" rows, invented evidence) | Asking the model whether to keep what it invented is the model grading itself | – |
| Masters live in `masters\`; `new-category` writes there and puts `masters/<file>` in `config.toml` | User's request – the top level was cluttered | `category_cmd.py`, `config.toml`, README |
| Checks and Library I/O moved from `category_cmd.py` to `library_cmd.py` (shared) | One set of checks for the draft and for later re-checks | `library_cmd.py`, `category_cmd.py` |

### Later the same day
| Change | Why | Files |
|---|---|---|
| `library --suggest-keywords`: one model call for rows whose keywords no datasheet uses or that keep a broad keyword; sends Library rows + datasheet text only (no client evidence); a phrase is kept only if it is in a datasheet, new, and not broad itself; kept phrases join the row's `Keywords →` fix in M | User: "a bit of leniency in how the keywords are reviewed". Checked against the datasheets, so it can't add invented wording. On the real Library: 14 rows, about 25k input tokens | `library_cmd.py`, `run.py` |
| **Conditional formats Excel moves to an x14 block are restored on load** (expression and cell-value rules; other kinds are reported) | The user saved the smartboard master in Excel: Excel moved the Summary A2:P2 banner (`Library!$E$1<>"Yes"`) into an x14 extension, which openpyxl drops – every copy would have lost the banner. Same class of bug as D15 (dropdowns) | `workbook.py` |
| `library` warns when E1 = Yes while rows are still flagged | The saved master had E1 = Yes with no row changed | `library_cmd.py` |
| The smartboard master moved to `masters\`; `config.toml` → `workbook = "masters/Smartboard_Compliance_Master.xlsx"` | User's request (backup: `backups\2026-11-10_masters-folder\config.toml`) | – |
| `--apply --type` not built | User chose the Excel method only | – |
| `library` copies named `…_library_check.xlsx`, `--apply` copies `…_library_applied.xlsx` (`--apply` takes the newest of either; the user's two 10 Nov copies renamed to match) | Two files with near-identical names confused the user | `library_cmd.py`, README |

---

## 2026-11-09 (evening) – `new-category`, brand subfolders, brand-folder offer

Backup: `backups\2026-11-09_new-category\` (every file this entry changes, as it was before).
Handoff next steps 3 and 3b. Step 3c (identify → rename → reorganise before import) is **not** built –
still for the user to decide.

### Added
| Change | Why | Files |
|---|---|---|
| `run.py new-category <name>`: creates the folders (and stops if files are missing), redacts the client spec (preview + y/N), drafts the Library in one model call, numbers the rows, checks the draft, writes `<Label>_Compliance_Master.xlsx` from the template, adds `[categories.<name>]` (+ `default_category` if none) to `config.toml` | Setting up a category by hand (copy the template, run Prompt 3 in a chat, paste, number, add the config block) was too much work to hand to someone else | `category_cmd.py` (new), `run.py`, `prompts.py` |
| One run, not two (setup, then `--draft`) | The files are put in first; a second command adds a step to forget. With no files the run creates the folders and says where to put them | `category_cmd.py` |
| IDs (`SB-A01` …) assigned by the script, by section in the model's order | IDs are keys for every client sheet; a model can skip, repeat or misnumber them | `category_cmd.py` |
| Prompt 3 is read from the template (column E) and adapted: JSON output, `section` instead of ID, `evidence` + `evidence_from` per row, `notes` | One source for the prompt (decision 21); evidence makes each row checkable | `prompts.py` |
| Draft checks, flag only (Library column K, review CSV): MIN/MAX direction, units, ranked without mapping, mapping form, keywords missing / too short / too broad / not in own evidence / in no sample datasheet, evidence not found, duplicate names, spec lines not covered, reference-sheet labels not matched. Mandatory default priority → Important (the only change) | A wrong check type or unit flips pass/fail silently for every product (decision 22); the review should start from the rows most likely to be wrong | `category_cmd.py` |
| Spec text is sent as "CLIENT SPECIFICATION 1"; the file name never goes to the model | Decision 25 | `category_cmd.py` |
| `reference\<name>\` (.xlsx / .csv) is read locally only; its labels are compared with the draft | An old compliance sheet may name a client – it never leaves the laptop | `category_cmd.py` |
| Datasheets in brand subfolders (any depth, not `processed\` / `review\`) for `specs`, `compare`, `eval`; the same file name in two folders stops the run; `--move-processed` keeps the brand folder | File name = product key, so it must stay unique | `common.py`, `specs_cmd.py`, `evaluate.py` |
| After `specs` has read the datasheets: plan of loose files → brand folder (brand from the reply, or Products for skipped ones; existing folder reused when the name matches ignoring case and punctuation), then `y/N`. Only moves, never renames | Agreed 9 Nov: the user adds files first, the script tidies them after reading | `specs_cmd.py` |
| `redact`'s loop is now `redact_pdfs()` (used by `new-category`); no answer at the prompt = No | Reuse, and a closed input mustn't crash | `redact.py` |
| Tests: `tests\test_new_category.py` (new); `test_redact_pdf.py` covers new-category's redaction step (PyMuPDF); `helpers.run_cli(..., answer=)` | | `tests\` |

### Not changed
- The template, the workbook formulas, the `specs` / `client` prompts and their cache keys.

---

## 2026-11-09 – Review fixes, master template, Library review gate

Backup: `backups\2026-11-09_review-fixes\` (all code, config, README, HANDOFF, requirements, the
blank template of 8 Nov, this changelog). Finding numbers refer to `REVIEW_2026-11-05.md`.

### Before this (7–8 Nov, no code change)
- All run data, the speakerphone and rugged-tablet masters, their folders, the old tests and the old
  `config.toml` category blocks were moved to `_archive\`. The program now starts with no category,
  to test adding a new device type (smartboards next).

### Changed
| Change | Finding | Files |
|---|---|---|
| The model never sees the PDF's file name (sent as `document.pdf`) | 1 | `providers.py` |
| `redact`: *aras / tingkat / bangunan / blok* count as address only next to a street word, postcode or state; file-name warning; `--yes` removed (always asks) | 2, 19 | `redact.py`, `run.py` |
| Reference model written to B7 only on an exact match; close match → `CHECK:` note in D7 | 3 | `validate.py`, `workbook.py` |
| `client` maps only PDFs without a client copy; `client "<PDF>"` for one; `--all` | 4 | `client_cmd.py`, `run.py` |
| `eval --verify` scores slipped-through with and without the verifier (cache only) | 5 | `evaluate.py`, `verify.py`, `common.py` |
| Cut-off replies aren't cached; cached warnings come back; cache written atomically; corrupt cache file quarantined | 6, 18 | `common.py`, `providers.py` |
| Wrong API key / no access / wrong model id stops the run | 7 | `providers.py` |
| Warning (and a `(not mapped)` review row for `client`) per page with no text | 8 | `extract.py`, `specs_cmd.py`, `client_cmd.py` |
| `specs`: duplicate IDs reported and Pending; `10,000` → 10000; Not stated + keyword in the PDF → Pending | 9, 10, 11 | `validate.py` |
| `client` clears B3, B6, D7, product pickers and overrides in the copy; warns when the master held overrides | 12 | `workbook.py`, `client_cmd.py` |
| A negative number needs its minus sign in the quote | 14 | `validate.py` |
| Python ≥ 3.11 check; exact package versions | 16, 17 | `run.py`, `requirements.txt` |
| `eval --init` leaves Expected empty; clear message for a non-UTF-8 CSV | 20 | `evaluate.py` |
| No category set up / unknown `--category` → stops with a message (was: silent fallback to one workbook) | 8 Nov | `common.py`, `config.toml` |
| Products → Configuration filled | 29 | `workbook.py` |
| `specs` ends with the attributes no datasheet stated (Library trial run) | design | `specs_cmd.py` |
| Category-specific examples removed from prompts and comments | 8 Nov | `prompts.py`, `validate.py`, `verify.py`, `evaluate.py` |

### Added
- **`template\Compliance_Master_Template.xlsx`** – the one format for every category (no Library, no
  data). Built from the 8 Nov blank workbook with:
  - **Library review gate:** Library E1 (`No` / `Yes`, red until Yes). While No: every Status reads
    `LIBRARY NOT REVIEWED`, red banners on Compliance A2, Summary A2 and Client Input D1, and
    `run.py client` refuses to run (`specs` warns).
  - Status `UNREVIEWED SPECS (n)` before any other result while a product has spec rows not reviewed (22).
  - Blank Review counts as not reviewed (Compliance row 13, Products → "Not reviewed") (23).
  - CLARIFY on a Mandatory row counts with NOT STATED, so it can't reach MEETS MANDATORY (27).
  - Prompt 1 rule 4: "not necessary" requirements are left out (28). Prompt 4 G10 JSON shape updated (30).
  - How to use rewritten for the script workflow (25). Product Specs freeze pane fixed (was row 43).
- `[template] path` in `config.toml`; **format check** in `specs` / `client` – warns when a master's
  formulas differ from the template.
- New self-contained tests (`tests\helpers.py` generates PDFs, a TEST Library and mock replies):
  `test_fixes.py`, `test_end_to_end.py`, `test_redact_pdf.py` (PyMuPDF only). Finding 13 (no workbook test) is covered by `test_end_to_end.py`.

### Fixed the same day
- The red Library E1 and the three banners were invisible in Excel (white text, no fill): the new
  conditional formats set the fill colour as `fgColor`, which Excel ignores for conditional
  formatting. They now use `bgColor`, like the workbook's other rules. LibreOffice had shown them, so
  the tests didn't catch it – check colours in Excel itself.

### Why
- **The template is the format's single source** (extends D5). The user asked that every future
  spreadsheet keeps one format. A copy-and-fill template plus a formula comparison makes drift
  visible instead of relying on people copying the right file.
- **The Library gate is in the workbook, not in config.toml**, because that's where the review
  happens and where the warning is seen. It blocks `client` (results go to sales) but not `specs`:
  a trial run on real datasheets is one of the best ways to find badly worded Library rows.
- **B7 only on an exact match** (finding 3): a wrong reference model silently changes every
  reference requirement. Asking the person is cheaper than a wrong comparison.
- **"Not stated" hint** (finding 11): the review rules only caught invented values. A missed value
  can fail a good product, and went straight to Auto. It depends on specific keywords – measure the
  false flags with `eval` on the first real category.
- **Not done here:** finding 26 (Mandatory by default) waits for sales; findings 15 (comma lists, false
  flags only) and 31–34 (old Libraries, archived) dropped; finding 21 is solved by starting fresh.
  `new-category` (automated steps 1–3 with Library checks) is the next change.

---

## 2026-10-26 – Review checks, redaction, golden-set scoring

Backup: `backups\2026-10-26_review-checks\` (all code, config, README, both masters, tests).

### Added
| Change | Files |
|---|---|
| Library columns **H Keywords / I Exclude / J Mapping**, filled in (draft) for both Libraries | both masters, `prompts.py`, `validate.py` |
| Wrong-attribute check from H–I, on `specs` quotes and `client` wording | `validate.py` |
| Number check uses the J mapping (Wi-Fi 6E → 6.5, USB 3.2 Gen 1 → 3, stereo → 2) | `validate.py` |
| `--verify`: second model call per PDF that checks unflagged rows against their quote | `verify.py` (new), `specs_cmd.py`, `client_cmd.py`, `run.py`, `providers.py`, `config.toml [verify]` |
| `client` priority sanity check (shall / must / wajib vs optional / preferred / pilihan) | `validate.py` |
| `client` coverage check: requirement-like lines no row covers → `(not mapped)` in the review CSV | `validate.py`, `client_cmd.py` |
| `run.py redact`: find → preview → confirm → redact → re-check | `redact.py` (new), `run.py`, `config.toml [redact]` |
| `client` warns before sending a PDF without the redaction marker to the cloud | `client_cmd.py` |
| `run.py eval` / `eval --init`: score cached replies against hand-checked values | `evaluate.py` (new), `run.py`, `config.toml [eval]` |
| Prompt 3 (new category → Library) now asks for the 10 columns A–J, rule 12 | both masters, Prompts E2, E8, E9, E24 |
| `tests\test_review_checks.py` | new |

### Fixed
- **Tokeniser:** "Android™" became `androidtm` (Unicode NFKC turns ™ into TM), so a quote with ™
  couldn't match a keyword. ™ and ℠ are now dropped before normalising. This applies to both the
  quote and the PDF text, so existing quote matches are unaffected (all old tests pass).

### Why
- **D16 – Wrong-attribute mapping needed its own check.** It was the largest known gap: a real
  quote under the wrong ID passed every check (handoff section 6). A keyword list per attribute is
  cheap, deterministic and easy to correct by hand. On the cached replies it flagged about 21 wrong
  values the 16 Oct local model had passed as Auto, while OpenAI's Pending count *fell* (64 → 57 on
  rugged tablets), because the mapping column also removed the old "number not in the quote"
  false flags.
- **Why the new columns are not sent to the model:** adding them to the prompt would change every
  prompt hash and invalidate the reply cache (every PDF would be paid for again), and it would
  give the model the answer key the check relies on. They live in the workbook, like the rest of
  the per-category knowledge (D5).
- **D17 – The verifier is optional and narrow.** It sees only attribute definition + value +
  quote, no PDF, and can only flag, never change a value. This keeps D1 (the AI extracts, formulas
  decide) and stops it "correcting" values from memory (D3). It only checks rows that would
  otherwise skip review, because flagged rows get a person's eyes anyway. It's off by default
  because it adds a call per PDF and its value hasn't been measured yet. `eval` is how to measure it.
- **D18 – The coverage and priority checks only flag.** Coverage targets the error the other checks
  can't see: a requirement the model **skipped**. "47 rows, 0 flagged" only proved nothing invented
  got through. Priority is checked against the client's own words because a wrong Mandatory/Optional
  changes the ranking. Both are heuristics (a document may set priority in a heading), so neither
  changes data.
- **D19 – Redaction design:**
  - **Three detectors combined:** patterns, a names list, and optionally a local model. A miss is a
    leak, and each method misses different things.
  - **The local model can only point at text that is already on the page.** Every suggestion is
    checked against the page text, so it can't invent anything to remove. The original never goes to
    a cloud profile.
  - **Preview and `y/N` before writing.** The user asked for a human review step, and over-removing
    a requirement silently loses it from the mapping.
  - **The output is refused if the re-check finds anything left.** A box that wasn't located on the
    page (for example a name split over two lines) would otherwise leak quietly.
  - **Images and metadata are removed by default.** Logos, stamps and signatures are images the text
    check can't see. Word writes Author and Title into the PDF. The real spec sent on 21 Oct carried
    `Author = <the user's full name>` (the user's own name, not the client's), which shows the field travels
    with the file.
- **D20 – Accuracy is measured against hand-checked values, not model against model.** `compare`
  shows disagreement, not correctness. A golden set makes prompt changes, model swaps and the
  verifier measurable. Its key number is **slipped through**: wrong values left Auto, which reach the
  Compliance sheet unreviewed. It runs on the cache only, so scoring is free.
- **The masters were edited directly** (Library H–J, Prompt 3), with backups. This is a template
  change made by hand, like the 21 Oct rule 9 edit. D14 (the *script* never writes a master) still
  holds.

### Considered, not built
- **OpenAI Batch API** (50 % cheaper, results within 24 h). At about 12k tokens per datasheet the
  saving per file is small. It pays off for bulk re-runs after a prompt change, or for repeated
  `eval` runs. If built, it should only fill the existing cache, so nothing downstream changes.
  First, check whether the batch and cached-input discounts stack.
- **`promote` command / copy stamping** (suggestion 6). The user is treating promotion as a
  workflow and organisation question first.
- **Pinned versions, `doctor`, a runbook for staff**
  (suggestions 9–12). Deferred until the project is near done.
- **`specs --fill-missing`.** Needed when a new Library attribute is added after products are
  imported: those products have no row for the new ID, and D6 blocks a re-import. Not built yet.

### Not yet tested
- `redact` on a real PDF: PyMuPDF isn't installed in the build environment, so its PDF steps run
  only on the laptop. `tests\test_review_checks.py` runs them there.
- `--verify` with a real model. It was only tested with the mock provider.
- Library H–J were drafted by Claude from the attribute names and the 7 cached datasheet replies.
  They need the same review as the Library itself.

---

## 2026-10-26 – Handoffs consolidated

- `HANDOFF_Current.md` replaces `HANDOFF_Product_Compliance.md` and
  `HANDOFF_Round2_Client_Mapping.md`. Those two are kept as history, marked superseded.
- **Why:** three documents with overlapping, partly outdated instructions were misleading new
  chats. Now there is one file for state and decisions, and `README.md` for how the code works.

---

## 2026-10-21 – Best configuration (rule 9) and the first live client run

Backup: `backups\2026-10-21_bestconfig\`.

- **D12 – best configuration** replaced "one product = one configuration". This was the user's
  decision.
  - A configuration named in the file name wins.
  - Otherwise, when the document lists complete SKUs, the single best SKU is used for every value,
    even where it is worse (the 5G model is heavier).
  - Otherwise, the best option is taken per attribute: highest for MIN, lowest for MAX, Yes for YESNO.

  Files: Prompts C26–27 and G26–27 in both masters, `prompts.py` (schema `configuration`,
  `options`), `validate.py`, `workbook.py`, `specs_cmd.py`, `tests\test_config.py`.
  - **Why:** datasheets for configurable products (tablets with 6/8 GB, Wi-Fi/5G) list options. The
    old rule left those attributes Not stated, so the products looked non-compliant.
  - **Trade-off:** sales must quote that configuration for the result to hold. That is why those
    rows are marked **Auto (config)** (light purple) rather than plain Auto, and why Products → Notes
    records "Compared at: …".
- "option" was removed from the interpretation words that force Pending, because otherwise every
  configurable value went Pending.
- First live `specs` runs on the rugged tablets. First live `client` run on a real redacted spec:
  47 rows, 0 flagged.
- **Mistake:** a client copy was promoted as a master. It is harmless, because each `client` run
  clears A9:G208, but it shows that manual promotion can fail (suggestion 6).

---

## 2026-10-20 – Round 2: `run.py client`

Backup: `backups\2026-10-20_round2\`.

- Built `client`: one redacted client PDF is mapped to Client Input in a new per-client copy. JSON
  schema with enums. Checks ported from Client Input H–J, plus review flags written as `CHECK:` in
  column G.
- **D13** – decisions the user took before coding:
  - **No `--compare`:** the user picks products in Compliance row 3.
  - **B3 and B6 are typed by hand:** the document is redacted, so the model mustn't fill in client
    identity.
  - **One PDF = one client copy:** simplest. Addenda are handled as separate PDFs.
- **D9 changed:** `--allow-cloud` became `[client] cloud_ok = true`, plus a reminder on every run.
  Redaction became the user's process, so a per-run flag was only friction. The reminder keeps the
  rule visible.
- **D11 extended:** the client's exact wording must be found in the PDF text. Invented requirements
  are worse than missed ones, because an invented requirement can fail a good product.
- **D15 – dropdown bug fixed:** openpyxl silently drops dropdowns whose list is on another sheet
  (the x14 extension). Every copy had lost its product pickers, override lists, Reference model and
  Priority dropdowns. `workbook.load_workbook()` reads them from the XML and adds them back. The
  earlier claim that the round trip kept every dropdown was wrong.
- **Categories:** each `[categories.<name>]` block has its own workbook and folders, and every
  command takes `--category`. **Why:** each device type has its own Library, while the code stays
  category-agnostic.
- Rugged Tablet Library drafted: 69 attributes from the user's example tender and 3 datasheets.
- `max_file_mb`: a PDF over 20 MB is sent as extracted text. **Why:** the Samsung brochure is 42 MB
  for 2 pages, which made the file input slow and costly.
- **Code split:** `run.py` (about 400 lines) became a thin CLI plus `common.py`, `specs_cmd.py` and
  `client_cmd.py`. `specs` behaviour was unchanged and re-tested.
- **Tests:** `tests\test_client.py` (fixtures marked TEST). The mock end to end through a
  LibreOffice recalc gave 0 formula errors.

---

## 2026-10-16 – Local vs cloud test; source rules and quote check

Backup: `backups\2026-10-16_round1\`.

- The same 3 speakerphone datasheets were run through qwen3.5:4b (local) and OpenAI. Every
  disagreement was checked against the PDF.
  - The local model stated about 55 values on its own. Only 1–2 were supported. Examples: Teams
    certified "Yes" when Teams isn't in the PDF; the Yealink 30 m Bluetooth range used as pickup
    range; gift-box size used as device size.
  - **32 of those 55 had passed as Auto** under the original rules.
  - Where both models stated a value and disagreed, OpenAI was right.
- **D10:** OpenAI became the normal profile, and local stays for evaluation. **Why:** that result,
  plus the laptop's 16 GB RAM, which caps local models at about 8B.
- **Source rules added:** Pending for "not stated" in Source; for infer / imply / likely / typical /
  presume / guess / probably / deduce; and for `WEB:` with no URL or with web search off.
- **D11 – quote check:** the schema requires a short verbatim quote per value, and the validator
  looks for it in the PDF text. **Why:** an invented value has no real text to quote, while page
  citations can be invented convincingly.
  - Limit, known from the start: a real quote used for the wrong attribute still passes. This is
    what the 26 Oct checks address.
- The fixes never reached the laptop, so they were rebuilt from the written description.
  `tests\test_quotes.py` was added (real quotes must pass, invented ones must fail).
- **Lesson:** check every file actually landed on the laptop (md5 after each write).

---

## 2026-10-15 – Round 1: `run.py specs`

- Built the script that replaced the Office Script / Power Automate route: one API call per
  datasheet PDF, then rows appended to `tblSpecs` / `tblProducts` in a **new copy** of the workbook,
  plus review CSVs and a cost log.
  - **Why not Power Automate:** it depended on AI Builder licensing, which was unknown. A script
    runs today on the laptop.
- **Design kept since:**
  - One provider interface (`providers.py`: OpenAI / Ollama / mock).
  - Prompts rebuilt from the workbook, because openpyxl can't calculate formulas.
  - Reply cache keyed on PDF hash + prompt hash, so re-runs are free.
  - Workbook safety: refuse while open, keep formulas, grow tables.
  - Never write the master (D14).
- Validation ported from `AddProductSpecs.ts` and tightened.
- **First real result:** Jabra Speak2 75 via `gpt-6-luna` (the user's choice of model and prices),
  with the PDF sent as a file. 57 rows: 38 stated, 4 Pending. 36 s, about 9.9k + 2.5k tokens.

---

## Before 15 Oct – Workbook, prompts, Office Script

- Speakerphone workbook: Library, Client Input, Compliance, Summary, Products, Product Specs,
  Prompts, Settings. Scoring, a mandatory gate and Reference model mode.
- Copy-paste Prompts 1–3, and Prompt 4 (JSON for automation). `AddProductSpecs.ts` written (never
  run in real Excel).
- **Decisions D1–D9 made here.** The reasons, in short:
  - **D1 – AI extracts and maps, formulas decide.** Results can be reproduced and audited, and the
    same inputs always give the same pass/fail.
  - **D2 – One product per call.** Several datasheets in one call leak values between products.
  - **D3 – No values from model knowledge.** Web values come only from official sources, with a URL,
    and the datasheet wins any conflict. Every value must be traceable to a document.
  - **D4 – "No" only when the document says absent.** "Not mentioned" isn't "absent", and a wrong No
    fails a good product.
  - **D5 – The Library lives in the workbook.** One source of truth per category, and no links
    between files that can break.
  - **D6 – Never overwrite an imported product.** Reviewed rows are protected, and a re-import is
    a deliberate act.
  - **D7 – Human review stays.** Automation shrinks it to a few rows per product rather than
    removing it.
  - **D8 – Commercial factors are out of scope.** Sales handles price and lead time.
  - **D9 – Client documents are redacted before any cloud AI sees them.** They come from companies
    and government agencies. Whether company policy allows OpenAI was never answered.
