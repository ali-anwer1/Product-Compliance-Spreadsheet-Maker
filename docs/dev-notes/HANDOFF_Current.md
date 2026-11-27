# Handoff – compliance-filler (current)

Updated 27 Nov 2026 (**item 11 local models: time split kept, six ideas tried – `docs\local-models.md`; item 10 GitHub: decisions answered, files ready – the user publishes with `tools\publish_repo.ps1` (robocopy into their own publishing folder); state in `docs\dev-notes\HANDOFF_GitHub.md` section 0**). Earlier 26 Nov afternoon (**item 9 refactor done; item 10 GitHub moved to `docs\dev-notes\HANDOFF_GitHub.md` (new chat, new folder); now: local models' speed and accuracy – section 4 item 11**). Earlier 26 Nov (**item 8 checked by the user; + a product's saved replies – use one for the master, delete one; Open master in Excel – D80; next: item 9 (refactor) → 10 (GitHub and sharing)**). Earlier 24 Nov 17:15 (**docs shortened – D79**). Earlier 16:30 (**+ Help menu, Compare workbook, Delete to a bin – D76–D78**). Before: 24 Nov late (**stage 7d: AI model per task, Compare with chosen models, docs split into `docs\`** (D73–D75).
**Next: section 4 item 8** – the README swap with screenshots, the `test_stage7.py` failure in the venv, the user's
check of 7d, then the code refactor (item 9, a new chat).)
Earlier 24 Nov (**stage 7c done – Advanced tab, horizontal scrollbars, README first-time section** (D72). **Next:
the user's check of 7c (incl. *Advanced → Run the tests* = the venv test run), then the first-time-user test, then fixes.**)
23 Nov evening (**stage 7b done – readability** (D71): Edit row forms, fewer columns, ticks named Done /
Apply / Compare, "No change needed", save bar per tab, panes to drag, heading tips. **Next: the user's check of 7b, then
7c – Advanced tab + README as the guide, then the first-time-user test.** 7a (New category, D67–D70) was tested by the user.)
Earlier 23 Nov (**stage 6b done** – D63–D66: Client requirements columns + Other ID drop-down, Export redacted PDF
with a record, choosing any installed local model / cloud profile (`--model`, `run.py models`, top bar). **Next: the
user's checks listed in section 4 item 1, then stage 7** – section 4 item 5. `run.py test` passed in the venv on 21 Nov
(13–19 Nov changes); the 6b tests pass in the cloud workspace, not yet in the venv.)
20 Nov: the user tested stages 5–6: "shaping up well"; asked for 6b.
19 Nov evening: **GUI stage 6 done** – Rank screen, refresh a copy from the master, ticks per project;
**the 5 fixes from the user's stage 5 test done** – requirements view / edit / export on step 1, clearer typed table,
Library Keep as is; D59–D62; next: **user's on-screen check + `run.py test` in the venv, then stage 7** – section 4.
19 Nov: GUI stage 5 – New project from a PDF or typed requirements, `project.json`; Review: fix
form, Tick all, yellow = unsaved, D57–D58. 18 Nov: GUI
stage 4 – Review screen, API key in Windows Credential Manager, D55–D56. 17 Nov evening: failed imports shown in a box. 17 Nov: GUI stage 3 – Products screen, D54; GUI stage 2 – the window, Start screen, runner, shortcut, D53; **Rank order setting** – Settings B33, D52; 16 Nov: **GUI stage 1 done**: back end for the GUI – read helpers, review decisions, `rank --models`, Stop,
Quote column; next: **stage 2**, section 8. Before that: 13 Nov statuses, client report, number conversion, Why column,
Specs by product; product-data proposal in section 9 – see `docs\dev-notes\CHANGELOG.md`).
For how the code works (commands, rules, files), `docs\how-it-works.md` and `docs\commands.md` are the reference
(split out of the README on 24 Nov, D75; the README itself will become the short GUI guide – section 4 item 8). This file holds the
state, the decisions, and what's next. `docs\dev-notes\CHANGELOG.md` holds the history and the reasons
behind each decision; `docs\dev-notes\REVIEW_2026-11-05.md` holds the 5–6 Nov review findings.

## Opening message for a new chat

> Continuing the compliance-filler project (Local Office Agents project, folder
> `%USERPROFILE%\Documents\Office Agents\compliance-filler` connected). Read `docs\dev-notes\HANDOFF_Current.md`,
> then `README.md`, `docs\how-it-works.md` and `docs\developers.md`. Everything described there is built – don't rebuild
> it. Next task: <task> (e.g. "section 4 item 9: the refactor").
> Ask before writing large amounts of code. Back up before editing, check md5 after every write to
> the laptop. The master holds products and the Library only – never client requirements.

---

## 1. What it is

An IT reseller's sales team compares candidate products against a client's requirements in an Excel
**compliance workbook**. There is one workbook per device category, and each has its own **Library**
(the fixed checklist of attributes). The script uses an LLM only to **extract** and **map**. Excel
formulas decide pass/fail.

| Command | Input → output |
|---|---|
| `python run.py new-category <name>` | spec + datasheets of a new device type → `masters\<Label>_Compliance_Master.xlsx` (drafted, flagged Library with suggested fixes; E1 = No) + `[categories.<name>]` in `config.toml` |
| `python run.py library [--apply] [--suggest-keywords]` | the master's Library re-checked **in the master** (K flags, M suggested fix, N Apply?); `--apply` applies the rows marked Yes; `--suggest-keywords` adds the datasheets' wording (one model call) |
| `python run.py specs` | product datasheet PDFs → rows in `tblSpecs` / `tblProducts` **of the master** (history copy first) |
| `python run.py client` | one **redacted** client requirement PDF → **Client Input** filled in a new per-client copy (`outputs\clients\<cat>\<PDF>\`) |
| `python run.py rank ["<PDF>"] --top N` | a client copy → every product ranked (fewest Mandatory FAILS, then score); top N (2–10) into Compliance row 3 and the Ranking sheet, all in the CSV |
| `python run.py report ["<PDF>"]` | a client copy → **the file for the client**: values only (Summary, Compliance, How it was evaluated); `rank` writes it too |
| `python run.py test` | every `tests\test_*.py` |
| `python run.py compare "<model>"` | cached replies of different profiles side by side (to evaluate models) |
| `python run.py redact` | client's original PDF (`inputs\client_docs\<cat>\incoming\`) → redacted copy in `inputs\client_docs\<cat>\`, after a preview and `y` |
| `python run.py eval` | hand-checked `inputs\golden\<cat>\<model>.csv` → accuracy per profile (cache only) |

`specs` and `client` take `--verify` (second, small model call per PDF that checks unflagged rows).

Workflow:
1. `specs` on the candidates' datasheets (added to the master); review the Pending rows in the master.
2. `redact` on the client's original, check the preview, then `client` on the redacted copy.
3. In Excel: type B3 and B6, fix the `CHECK:` rows; close; `rank --top N` (or pick up to 10 in row 3).
4. Read Summary and the Ranking sheet.

The code is **category-agnostic**: everything specific to a device type lives in the workbook
(Library, prompts) and in `config.toml` → `[categories.<name>]`.

## 2. Decisions (don't reopen without reason)

1. The AI only extracts and maps. Workbook formulas decide results, so they can be reproduced.
2. One product per AI call. Several datasheets in one call leak values between products.
3. Never fill specs from model knowledge. Missing = "Not stated".
   - Web search (`--web`) is official sources only, with `WEB:` + URL in Source.
   - The datasheet wins any conflict.
4. "No" only when the document says the feature is absent.
5. The Library lives inside the workbook as the single source of truth. No links between files.
6. An import never overwrites an existing product. To re-import, delete its rows first.
7. Human review is required. Automation should shrink it to a few rows per product, not remove it.
8. Commercial factors (price, lead time) are out of scope.
9. Client documents are redacted before any cloud AI sees them. Cloud is allowed for `client` only
   with `[client] cloud_ok = true`. A reminder prints on every run.
10. **OpenAI (Responses API, model id in `config.toml`) is the normal profile.**
    - Local (Ollama) stays available, for evaluation with `compare`.
    - qwen3.5:4b failed on 16 Oct: it invented values, then mapped real text to the wrong attributes.
    - The laptop's 16 GB RAM caps local models at about 8B.
11. **Every value needs a verbatim quote** (`specs`), and every requirement needs the client's exact
    wording (`client`). Both are checked against the PDF text; a failure goes Pending / `CHECK:`.
12. **Best configuration (rule 9).** For configurable products:
    - a configuration named in the file name wins;
    - else, if the document lists complete SKUs, the single best SKU is used for every value, even where it's worse;
    - else, the best option per attribute: highest for MIN, lowest for MAX, Yes for YESNO.

    Those rows get Review = **Auto (config)**, and Products → Notes says "Compared at: …".
13. `client`:
    - one PDF = one client copy;
    - no `--compare`: the user picks products in Compliance row 3;
    - B3 (Project) and B6 (Prepared by) are typed by hand;
    - B7 (Reference model) is set only if the named product is in Products.
14. **(Changed 11 Nov, user's decision.)** `specs` and `library` update the master in place, after copying it to
    `masters\history\<master>_<time>_before-<command>.xlsx` (newest 10 kept). The master holds products and
    the Library only; `client` / `rank` work in client copies (`outputs\clients\<cat>\<PDF name>\`).
15. Workbooks are always loaded with `workbook.load_workbook()`. Plain openpyxl drops cross-sheet
    dropdowns (product pickers, Reference model, Priority, overrides) and the conditional formats
    Excel moves into x14 blocks (the Summary banner, found 10 Nov) on save; both are restored.
16. **Library columns H–J** (Keywords / Exclude / Mapping) drive the wrong-attribute and number checks.
    They are **never sent to the model**: the prompt and the cache stay unchanged.
17. **The verifier (`--verify`) only flags.** It sees definition + value + quote, never the PDF, and
    only checks rows that would otherwise skip review. Off by default until `eval` shows it helps.
18. The `client` coverage and priority checks only flag; they never change rows.
19. **Redaction:** patterns + `[redact] names` + optional **local** model (never cloud), preview and
    `y/N`, then the output is re-read and refused if anything found is still there. Images and
    metadata are removed by default.
20. **Accuracy is measured against hand-checked golden values** (`eval`), not model against model.
21. **One master template** (`masters\template\Compliance_Master_Template.xlsx`) is the format for every
    category: no Library, no data. New categories are copies of it; format changes are made in the
    template first. `specs` / `client` warn when a master's formulas differ from it.
22. **Library review gate:** Library E1 = Yes only after a person checked every row. Until then
    every Status reads LIBRARY NOT REVIEWED, banners show on three sheets, and `client` refuses to
    run. `specs` only warns (a trial run helps the review).
23. **B7 (Reference model) only on an exact match.** A close match is reported, never written.
24. **Status shows UNREVIEWED SPECS (n)** while a product has spec rows that are Pending or empty;
    a blank Review counts as not reviewed.
25. **The model never sees the client file name** (`document.pdf`; `new-category` sends "CLIENT SPECIFICATION 1").
26. **`new-category` is one run** (files first; with no files it creates the folders and stops). One model
    call drafts the Library; the **script** assigns IDs; draft checks only flag (Library column K), except
    a Mandatory default priority → Important. Refuses an existing category or workbook.
27. **Datasheets may sit in brand subfolders**; the file name stays the product key and must be unique
    across folders. `specs` offers (y/N) to move loose datasheets into brand folders after reading them –
    move only, never rename.
28. **Suggested fixes only for mechanical flags; the person approves them** (Library column N = Yes,
    bulk by filter + Ctrl+Enter – no per-type command), `library --apply` writes a copy. AI only for
    keyword wording (`--suggest-keywords`), kept only when found in a datasheet. No AI opinion on
    judgement calls ("typical" rows, invented evidence) – that would be the model grading itself.
29. **Masters live in `masters\`** (one per category, + `history\`, `template\`); client copies and logs in `outputs\`.
30. **COVERS check type** for ranges the product must span (voltage, frequency, temperature …, any
    category): client limits in Requirement value / Value 2, product value stored as `100 to 240` in one
    Product Specs cell (no second column – every Compliance lookup refers to the Key column by position).
    RANGE stays for one product number between two limits.
31. **The "Not stated, but …" hint is dropped** when every keyword it found is in the quote of another
    stated attribute of the same datasheet (the word is accounted for).
32. **"Converted / interpreted" is not a review reason when the value's numbers are in the quote** (and
    the row is COVERS, or the source only says "interpret…"). Estimate / approx / assume always are.
33. **Logs: one folder per run** – `outputs\logs\<command>\<YYYY-MM>\<run tag>\`; file names keep the run tag.
34. **`rank` uses the workbook's scoring, not an AI judgement** (D1): same result rules, Settings scores and
    weights, Mandatory gate; order = **fewest** Mandatory FAILS, score, fewest NOT STATED (D39). A separate command (manual
    picking stays possible). The Python scoring is tested against a LibreOffice recalculation.
35. **10 product slots** (P7–P10 in AH:AS, after the hidden helper columns); `rank --top` 2–10.
36. **NOT STATED scores 0.25** (Settings B9), and the Ranking sheet lists each product's NOT STATED items.
37. **Project layout (11 Nov, user's choice):** top level = `run.py`, `config.toml`, `README.md`, `requirements.txt`;
    `app\` code, `inputs\` (datasheets, client_docs, reference, golden – one subfolder per category), `masters\`
    (+ `history\`, `template\`), `outputs\` (`clients\`, `logs\`), `cache\`, `docs\` (+ `history\`), `tests\`
    (+ `mock\`), `backups\`, `_archive\` (old runs, backups before 9 Nov). Locations in `config.toml` `[folders]`.
38. **GUI-ready core:** the commands never print, ask or exit – they call `ui.say / confirm / progress /
    output_file` and raise `ui.UserError`; `app\api.py` runs any command from Python with a UI object and
    returns the command's result + the files written. The CLI (`app\cli.py`) is one user of it, the GUI will be
    another. **GUI: a desktop window (Tkinter – built into Python, nothing to install)**, user's choice 11 Nov.
39. **Rank order A (12 Nov, user):** fewest Mandatory FAILS first (a count, not "any / none"), then score, then
    fewest NOT STATED; the Ranking sheet names each product's Mandatory failed items and lists only the top N
    (full list: the CSV named in Ranking A3); Summary sorts the same way (sort key `N(D)-10*N(G)`). Near-miss
    tolerance (option B: NEAR within X % of a limit) was **rejected** – too hard for an average user to
    understand and edit.
40. **Review dropdown = Pending / OK only.** Auto and Auto (config) are written by the script; a person can only
    mark a row checked (OK) or leave it Pending (user: "if the user has to check them, Auto shouldn't be there").
41. **Finding 26 decided (a), 12 Nov:** Prompt 1 – when the document doesn't say, priority = **Important**;
    Mandatory only where the wording makes it mandatory (the priority wording check still flags "shall" rows
    that aren't Mandatory).
42. **Redaction stays local; maintenance after December is not a concern for now** (user, 12 Nov). Only the
    redacted copy goes to OpenAI for `client` (D9 – company policy still unconfirmed, user accepts it).
43. **Statuses (13 Nov, user: "FAILS MANDATORY" too heavy-handed; must not lie or confuse):** FULLY COMPLIANT /
    COMPLIANT – n TO CONFIRM / BEST AVAILABLE – MISSES n MANDATORY (fewest misses among the products compared,
    2+ products) / PARTIAL – MISSES n MANDATORY / REVIEW n ROWS; LIBRARY NOT REVIEWED and UNREVIEWED SPECS (n) as
    before. Compliance row 12, Summary, Ranking, report; `rank_cmd.status()` mirrors the formula.
44. **A "Minimum Technical Requirement" heading makes every row Mandatory** (user, 13 Nov: keep it so) – the
    statuses (D43) are the answer to "everything fails", not the priority.
45. **Numbers are made comparable by the script, not by a person** (user: "work without needing client input
    review checks"): one conversion for `specs` and `client` (`validate.normalise_number`) – ratio, bound signs,
    thousands, a unit equal to the Library's; resolution W × H / 4K / UHD → vertical lines (2160), in an MP row →
    megapixels; "2 × 20 W" supports 40; the lowest listed option of a minimum and MANUAL rows need no CHECK for
    confidence Medium; table headings aren't "not mapped". Left for a person: scale words, other units, genuinely
    unclear wording ("73 kg + 5 kg"). On the smartboard spec: 9 CHECK rows → 2.
46. **Product Specs "Why it needs checking" column** (written by `specs` for Pending rows) and bulk-check notes
    in Product Specs A2 and Library A2 (filter + Ctrl+Enter – Excel changes only the visible rows).
47. **"Specs by product" sheet:** attributes × products (first 40), formulas from tblSpecs, yellow = not reviewed;
    a view – values are edited in Product Specs. The long-term answer to "too many spec rows" is section 9.
48. **Client report** (`report_cmd.py`; `rank` writes it, `report` rebuilds it for the products in row 3 with
    the overrides): a separate values-only workbook – Summary, Compliance, How it was evaluated – with nothing
    internal (no Library, Product Specs, Prompts, Settings, quotes, notes). Built from `rank`'s scoring, so it
    needs no recalculation. The client copy stays the working file.

49. **Quote column (16 Nov, user chose a over reading log CSVs):** `tblSpecs` column I = the model's verbatim quote,
    written by `specs`; at the end so A–H keep their positions (D30). Template first, then the master (D21).
50. **The GUI reads through `readers.py`** (plain openpyxl, never saves) and **writes through `apply.py`** or the
    commands. `list_projects` works from the client folders (`outputs\clients\<cat>\<PDF>\`) and the newest copy
    (B3, Client Input, Compliance row 3, Ranking, report file); `project.json` (item 6) is read when present and is
    to be added with typed requirements (stage 5).
51. **Review decisions are all-or-nothing** (one bad item → UserError listing all, nothing saved) and refused while
    the workbook is open. Spec decisions → master (history `…_before-review.xlsx`), Review = OK, Source notes
    "corrected by hand <date> (was …)"; Why and Quote kept. CHECK fixes → the client copy in place (like `rank`); the
    note becomes "Checked by hand <date> | <model's note>". A spec decision reaches an existing client copy only
    after `client "<PDF>"` again (free) – the GUI should do this before Rank (stage 6).
52. **Rank order is a per-copy setting (17 Nov, user):** Settings B33 *Mandatory first* (default – D39 stands) or
    *Score first* (higher score, then fewest Mandatory misses). `rank`, Ranking, Summary's sort key and the report
    follow it; the Ranking sheet has filter buttons. Summary itself is not sortable in Excel (formula rows).

53. **GUI structure (stage 2, 17 Nov):** `app\gui\model.py` holds everything the screens show, without Tk (tested in
    the cloud workspace, which has no Tk); `main.py` / `widgets.py` / `screens\*.py` only build widgets and call it.
    `runner.py` runs one command at a time in a worker thread (queue drained by `after(100)`), plus a second runner
    for quiet reads. Window size = 1280 × 800 × display scaling, capped at 94 % × 86 % of the screen. Errors the
    window didn't expect → dialog + `outputs\logs\gui\gui_errors.log` (pythonw has no console).

54. **Products screen (stage 3, 17 Nov):** ticks = the products Rank will compare; stored as the products
    *un*-ticked per category in `outputs\logs\gui\state.json` (so a newly imported product starts ticked), with the
    last category and AI model; per project once `project.json` exists (stage 5). *Add datasheets* copies, never
    moves. *Import* runs `specs` with the top bar's profile after a Yes/No showing the average cost so far. **Azure
    is not used in this project (user, 17 Nov)** – removed from code, config and docs.

55. **Review screen (stage 4, 18 Nov):** one screen, three tabs (Product specs / Client requirements / Library); the
    step list's *Library* opens its Library tab. Spec rows are grouped by their **first** reason only (the counts add
    up; the text under the table lists every reason) – a groups table above the rows, not group header rows with
    buttons as in the preview (Tk's table can't hold buttons). Decisions are kept per model + ID in memory until
    saved; moving between screens keeps them; closing the window, changing the category or opening another project
    asks first. Editing: one editor box over the clicked cell (drop-down or text), Esc cancels. The Library tab writes
    M / N through `apply_library_marks` (history copy `…_before-library-marks.xlsx`), then runs `library --apply`.
56. **API key (18 Nov, user):** *Settings → Set API key…* stores it in **Windows Credential Manager** (generic
    credential "Compliance Agent: <api_key_env>", this user / this computer; `app\credentials.py`, ctypes – no
    package). Lookup order: saved key, then the environment variable (a saved key can't be overridden by an old
    variable). After saving, one free request (`models.retrieve`) checks the key and the model. Never in the project
    folder, logs or config. A `.env` file was rejected (plain text, travels with the folder).
57. **New project (stage 5, 19 Nov):** the category is the top bar's (a new category = stage 7). PDF route: the chosen
    file is **copied** into `client_docs\<cat>\incoming\` (a different file with the same name is refused – the name is
    the document's name everywhere), then `redact "<name>"` (only that PDF) with the preview **opened automatically**
    before the Yes/No (`App.AUTO_OPEN`), then `client "<name>"`; a PDF already carrying `redact`'s marker goes to
    `client_docs\` and straight to `client`. Typed route: `project.typed_copy` – no AI; values converted like the
    client's (numbers per limit, Yes/No); wording generated ("Screen size: at least 75 inch"); note "Typed by hand
    <date>"; empty priority = the Library's; one row per attribute; refuses an existing project name. Both: B3 / B6
    from the window, `project.json` beside the copy {name, prepared_by, category, document, source pdf / typed,
    created, updated}; the copy becomes the current project → step 2.
58. **Review usability (19 Nov, user):** the Library fix is edited in a **form** (every field, current vs new,
    Check / Priority drop-downs, the suggestion filled in and marked) and stored as `Field: value` lines; fix text
    accepts `:` `=` `->` `=>` `→` (first separator wins). **Tick all / Untick all** (Library: only rows with a fix),
    **Clear all shown**; **yellow = changed, not saved yet**; **✎** marks editable columns.

59. **Step 1 with a project open shows its requirements (19 Nov, user).** A typed project's requirements are edited
    there and saved into the **same copy** (in place like `rank`, all-or-nothing, refused while open in Excel); a PDF
    project is read-only there (corrections: Review → Client requirements). Picks and overrides stay; "rank again" is
    shown when `project.json` `requirements_changed` is newer than the ranking. *Export requirements…* = values-only
    .xlsx. *New project…* (Projects or step 1) shows the New project screen even with a project open.
60. **Library N = Keep (19 Nov, user)** for flags with nothing to fix: `library` keeps it **only while the row's flag
    text is unchanged** (a new / different flag drops Keep so a person sees it – Claude's default, not objected to);
    kept rows are hidden in the window and left out of the E1 warning. Keep is not apply (tick + keep refused).
61. **Rank refreshes the copy from the master first** when the master was saved after the copy was made (the time in
    the copy's file name – the file time changes with every `rank`) or a ticked product isn't in the copy:
    `refresh_copy` = a new copy carrying Client Input A9:G208, B2–B7, D7, Settings B5–B10 / B18–B20 / B33, Compliance
    row 3 and overrides; the old copy stays. Used for typed and PDF projects alike (no AI). Any master save counts
    (also Library marks) – a refresh is free, so a false "changed" costs nothing.
62. **Product ticks per project** (`project.json` `unticked`); no own list yet → the category's (`state.json`), which
    each change also updates (the start for the next project).

63. **Review → Client requirements = the typed table's columns (21 Nov, user):** Attribute · Rule · Requirement ✎ · Up to
    (ranges only) ✎ · Unit · Priority ✎ · Other ID ✎ · wording · flags; the hint under the table as in the typed table.
    **Other ID = the filtered Library drop-down** (stores the ID; *(keep this attribute)* undoes it; Rule / Unit follow it;
    re-mapping *to* a NEW-xx ID is no longer offered). `apply_check_fixes` checks the row **as it will be saved**: Up to on
    a rule that isn't RANGE / COVERS is refused (also on a ✓ without edits), and so is a re-mapped row whose value doesn't
    fit the new attribute. Error dialogs offer Retry only for a file in the way (open in Excel).
64. **Export redacted PDF (21 Nov, user: PDF + record, one at a time):** step 1 (PDF projects) and Projects; the redacted
    PDF + `<name> - record.txt` (date redacted, SHA-256, every `client` call with that file name from `usage.csv`, the cached
    replies whose key holds this file's hash – proof the model read this exact file –, mapping runs). Never the original,
    the preview or the findings CSV; refuses a typed project, a missing file and a PDF without the redaction marker.
65. **AI model choice (21 Nov, user): one choice for every step**, in the top bar: every model installed in Ollama + each
    cloud profile; mock hidden (Advanced tab, stage 7); remembered. Local models allowed everywhere (client mapping and
    new category too) but labelled **"not validated"** (D10 stands: trust after `eval` / `compare`); client documents go to a
    cloud model only redacted (D9 / D42); `redact --llm` refuses any provider that isn't local. Commands: `--model` (this
    run only, `resolve_profile`), `run.py models`. The model id was already part of every cache key – no migration;
    `compare` / `eval` report per model; run tags carry a non-configured model (`…_local-qwen3-8b`).
67. **New category in the window (23 Nov, user):** a screen (names → client PDF *or typed lines* → datasheets → optional
    old sheet); files copied, never moved; one `new-category` run; config.toml read again; ends on Review → Library.
    Typed requirements (`--spec-text`) are sent as typed – the screen says not to type client details.
68. **The full Library check stays in Excel for now (23 Nov, user);** the window's Library tab has the review strip and
    *Mark Library reviewed…* (E1 = Yes, history copy). A full Library editor may come with the readability pass.
70. **Project offer after Mark Library reviewed (23 Nov, user):** the category's client documents without a project
    (the New category requirements) → project name / prepared by → `client` + `finish_project`. Typed requirements of
    a new category are a client document too (`<Label> - typed requirements.txt`, mapped as text, project source `text`).
75. **Docs split (user, 24 Nov: "the readme is simply far too long"):** `README.md` = how to use the window (short,
    with screenshots and the workflow picture); `docs\` holds `how-it-works.md`, `commands.md`, `window-reference.md`
    (every screen in detail), `setup.md`, `troubleshooting.md`, `limitations.md` (what the program is not for) and
    `images\`. Replaces D69's "the README is the user guide" in form, not in purpose.
74. **Compare with chosen models (user, 24 Nov):** Advanced → A ticks two or more models; a ticked model without a
    saved reply reads that one datasheet first – `specs --dry-run --reread --only <product>` (an AI call after a
    Yes/No, nothing written; `--reread` is refused without `--dry-run`) – then `compare --with`.
81. **Local models write slim `specs` rows (user, 26 Nov):** every attribute, Not stated as just id + value, `page`
    instead of a source text (found-values-only was tried and dropped: it skipped whole groups); left-out attributes
    are Not stated, checked as usual. Cloud models keep the full reply (Source with the section
    helps a reviewer; the cloud is fast anyway). `compact = false` in a profile turns it off. Compare scores every
    reply against the cloud reply – a guide, not the truth.
80. **A product's saved replies (user, 26 Nov):** Advanced → Compare lists them (✓ = in the master, read from
    Products → Notes); *Use for the master…* replaces the product's Product Specs rows with that reply – an exception
    to D6 the person asks for, with a Yes/No showing the counts and a history copy first; no AI call, checked by the
    same rules as an import. **OK stays where the value is the same**; changed values take the new review (Pending /
    Auto). Whole reply only (user: "keep it simple") – not per attribute. *Delete reply…* moves that model's replies
    to the bin; the master is never touched by it. Client copies keep the old values until refreshed. *Open master
    in Excel* on Products and Projects (was *Open Library* there).
79. **Docs kept short (user, 24 Nov: "too lengthy and wordy"):** README = using the window with pictures;
    `window-reference.md` "Every screen" (~1,000 words: what each screen is for and its buttons); `how-it-works.md`
    (~1,250: the rules behind results); `commands.md` (tables by task); `developers.md` (code layout, tests, config,
    Python API – new, also for GitHub). Detail that was cut is in the code docstrings, this file and the CHANGELOG;
    the long versions are in `backups\2026-11-24_docs-shorten\`. Keep new text in this style: short sentences,
    bullets, no history ("from 16 Nov …") in user docs.
78. **Deleting from the window goes to a bin (user, 24 Nov):** `outputs\_deleted\`, paths mirrored, `deleted.json`;
    a project takes its client PDFs and saved client replies with it; a product's rows leave the master (history copy
    first – the master still only ever holds products and the Library) and its datasheet, replies and golden file
    go to the bin. Nothing is deleted for good by the program.
77. **Compare output is a workbook, not a CSV (user, 24 Nov: "messy").**
76. **Docs open from the window's Help menu, rendered in the browser (user, 24 Nov)** – not in a Tk pane (no JPG
    support without a package, plain tables).
73. **AI model per task (user, 24 Nov: "a general AI model choice as it is now should be maintained for simplicity
    sake"):** the top bar stays the default for everything; Settings → *AI model per task…* can give Product data,
    Client requirements and Library draft their own model, and the Redaction helper a **local** model only (default
    none = patterns + names list – D19 / D42 unchanged). Stored as profile + model in `state.json` (`task_models`); an
    override whose model is no longer listed falls back to the top bar. Compare / eval measure product data only –
    a local model for client requirements is unmeasured (`docs\limitations.md`).
72. **Advanced tab and the README's first-time section (24 Nov):** compare / eval / golden / cost / tests / mock toggle
    in the window, nothing there calls the AI; tests run in a separate process. Every table scrolls sideways when wider
    than the window (user, 24 Nov).
71. **Readability (23 Nov, user's findings):** a row is edited in a form (double-click / *Edit…*), cell editing only a
    shortcut; tables keep only what's needed to decide; tick columns say what a tick does; "No change needed" replaces
    *Keep as is*; one save bar per tab with Discard; panes the person can drag; heading tips.
69. **The README is the user guide** (user, 23 Nov: users read it before first use); in-app help only sparingly and
    where it matters.
66. **No other cloud APIs for now (user, 21 Nov).** When wanted: an OpenAI-compatible provider (`base_url` + key) first, then
    native ones – see section 4 item 2 B "Later". Azure stays excluded (D54).

## 3. State on 23 Nov 2026

- **Stage 6b built and checked on screen by Claude (21–23 Nov)** – D63–D66, `docs\dev-notes\CHANGELOG.md` entry of 21 / 23 Nov.
  Tests: 11 files pass in the cloud workspace (`test_stage6b.py` new, 80 checks); **not yet run in the Windows venv**.
  The user reported `run.py test` passing in the venv on 21 Nov for the 13–19 Nov changes.
- Screen check (23 Nov): A on a throw-away copy (`_archive\2026-11-23_ui-check-6b\`, can be deleted), C on the Dummy
  Tender (an export was saved in the user's **Downloads**: `Dummy Tender - Interactive Smartboard 2026 - redacted
  2026-11-23.pdf` + its record – can be deleted), B with Ollama **not running** on the laptop. Every project's CHECK rows
  had already been checked by hand (Attachment 1's A14 / A15 note reads "Checked by hand 2026-11-19").
- `_archive\transfer\cf_src_20261121.tgz` (code + masters + client copies for the cloud workspace) can be deleted.

### 19 Nov

- **Evening: the 5 fixes + GUI stage 6 built** (D59–D62). Tests pass in the cloud workspace (10 files;
  `test_stage6.py` new, 80 checks incl. the screens in the stand-in Tk); **not yet run in the Windows venv**.
  **Checked by Claude on screen (19 Nov 19:08–19:21, user's permission)** on real data: step 1 requirements view, Edit
  requirements (added SM-A13 ≥ 20 W to *Tester Project* and saved – that project now has 2 rows), Export (file left
  in the user's Downloads: `Tester Project - requirements 2026-11-19.xlsx`), attribute drop-down typing / width / Rule
  / hint example; Library Keep on **SM-B10** saved to the master (N = Keep) and kept by a real `library` run; Rank on
  *Tester Project* (copy refreshed, 16 ranked), Attachment 1's last ranking read from its CSV (not re-ranked), Why?,
  Copy not-stated list (clipboard read back), order flag, header sort, Open client report. Fixed after the check
  (backup `backups\2026-11-19_stage6-screen-fixes\`): Rank columns off the right edge + Why? scrollbar; Library help
  text squeezing *Show kept rows*; export header cramped (#### date); Save enabled before any edit; hint lower-case
  after the unit; **`safe_name` now strips trailing dots / spaces** – Windows had dropped the "." of
  "Smartboard for XYZ Corp." from the folder but not the file, so that project was missing from the list (its copy
  was renamed to `Smartboard for XYZ Corp_20261119-144729.xlsx`). Remote clicks on the right half of the screen
  often only focus a control (the Claude app overlay) – click, then Space. The smartboard master's Library N dropdown is
  now Yes / Keep (history `…_before-keep-dropdown.xlsx`; nothing else changed). The template has no Library K–N, so
  nothing to change there (`library` adds the columns and the dropdown). A transfer archive
  `_archive\transfer\cf_src_20261119.tgz` (code + masters + client copies, for the cloud workspace) can be deleted.

- **User tested stage 5 (19 Nov afternoon):** it works; 5 changes asked for – section 4 item 2. Three Library applies
  done through the window (history copies `20261119-16…_before-library-marks / -apply`).
- **GUI stage 5 done (19 Nov):** New project (D57) and the Review fixes (D58). Tests pass in the cloud workspace
  (9 files; `test_new_project.py` new, 49 checks); **not yet run in the Windows venv**. **Not checked on screen:**
  IDLE didn't open through computer use on 19 Nov (see section 7) – the user checks this stage (list in the chat of
  19 Nov; summary: New project typed + PDF, Review fix form / Tick all / yellow).
- The history copies show the user imported the LG 75TR3DK-B (18 Nov 17:06, `…_before-specs.xlsx`) and saved review
  decisions (17:19, `…_before-review.xlsx`) through the window.

### 18 Nov

- **GUI stage 4 done (18 Nov):** Review screen (3 tabs) and Set API key (D55, D56). Tests pass in the cloud workspace
  (8 files; `test_review.py` new, 57 checks incl. the screen in the stand-in Tk); **not yet run in the Windows venv**.
  Checked by Claude on screen: all three tabs on real data (0 spec rows to check; the 2 weight CHECK rows; 23 Library
  flags, none with a suggested fix), cell editors (drop-down and text, Esc), Edit fix dialog, Set API key dialog
  (says the environment variable's key is in use), dialogs centred over the window; Credential Manager save / read /
  remove with a dummy name in IDLE. **Not checked:** saving anything (no real decisions made on the user's data), and
  the key check against OpenAI (the user sets the new key). The user's OpenAI key **expired on 17 Nov** (401) – the
  LG 75TR3DK-B import failed; the PDF is in `inputs\datasheets\smartboard\` waiting for the re-import.
- **17 Nov evening:** a failed import is shown in a box (file + reason); a refused key has its own message and stops
  the run, saying how many PDFs weren't tried (`specs` / `client` return `failed`, `halted`).

### 17 Nov

- **GUI stage 3 done (17 Nov, late afternoon):** Products screen; top-bar fixes (project name shortened + hover, New
  category… in the drop-down, shorter tags); remembered state; one cloud provider dropped (D54). Checked by Claude on screen (filters,
  ticks, maximised layout, New category message). **Not checked:** a real import through the window (the user's next
  test, with new datasheets). Resizing: the user found it laggy – one stretching column per table now; still to be
  judged by the user.
- **GUI stage 2 done (17 Nov afternoon):** the window, Start screen, runner, desktop shortcut (created on the user's
  desktop: `%USERPROFILE%\Desktop\Compliance Agent.lnk`). Checked by Claude on the laptop by screenshots:
  starts from IDLE and from the shortcut, no console, tags / tables / search / sort / Open / Refresh work, no
  `gui_errors.log`. Not yet clicked through by the user. Laptop display: ~1389 × 868 logical (150 % scaling) plus a
  DELL P2419H second monitor.
- The user ran `client` + `rank` on 17 Nov 11:02 (new copy with B33, client report); its 2 weight CHECK rows are still
  open.
- **Rank order setting (17 Nov, D52)** in the template and the smartboard master; tests pass in the cloud workspace,
  **not yet in the Windows venv**. The existing client copy (13 Nov 12:53) has no B33 – it ranks Mandatory first;
  `client "<PDF>"` again (free) gives a copy with the setting.
- Known, unchanged: Summary's sort key has no NOT STATED tie-break, so two products with the same score and misses
  share a rank number there (BenQ RM7505 / RP7505 both "2"); `rank` breaks the tie by NOT STATED, then name.

### 16 Nov

- **GUI stage 1 built (16 Nov)** – back-end items 2, 3, 5, 7 of section 8, no GUI code: `app\readers.py`, `app\apply.py`,
  `rank --models`, `ui.cancelled()`, Quote column (D49–D51). Tests pass in the cloud workspace (41 new checks);
  **not yet run in the Windows venv**. Template and smartboard master have the Quote column (I); the master's 1,425
  rows have it empty (all reviewed already, so nothing to back-fill). The master has **no Pending rows**, so the Review
  screen's Product specs tab can only be tried on real data after the next `specs` import.
- Code size came out at ~600 lines + 220 test lines (estimate was ~350 + 200): input checking in the apply functions
  and the read-only project summary took more than planned.

### 13 Nov

- **Smartboard redone from scratch (user, 13 Nov morning):** new Library (95 rows, E1 = Yes), 15 products
  imported and reviewed (444 rows set OK), client copy and ranking made. Then the 13 Nov changes (D43–D48) were
  applied to the master (`backups\2026-11-13_statuses-report\` holds it as it was; resolution values
  3840 × 2160 → 2160 converted, Source notes the conversion).
- Replayed on the cached replies: `client` 9 CHECK rows → 2 (the unclear "73 kg + 5 kg"); A02 resolution and
  A03 contrast now compare (MEETS / EXCEEDS / FAILS instead of REVIEW); ViewSonic IN7504V-C = BEST AVAILABLE –
  MISSES 1 MANDATORY (SM-F05 USB 3.0 count); the recalculated sheet and `rank` agree; no formula errors.
- The first run (11–12 Nov) is in `_archive\2026-11-12_smartboard-run1\`.
- **Open:** Library A02's unit still says "pixels" – `library` now suggests "lines (vertical)" (cosmetic;
  changing it changes the prompt, so the next `specs` / `client` calls the model again, about $0.08).

## 4. Next steps

1. **The user's checks of stage 6b** (Claude couldn't): `python run.py test` in the venv (11 files); start Ollama and
   look at the AI model drop-down (every installed model, sizes, "may not fit", ↻ after an `ollama pull`); one import
   or a mapping with a chosen local model (the log / run folder names the model; check the result like any local run);
   the Client requirements tab on a real CHECK row from the next client PDF. 21 Nov: `run.py test` passed (13–19 Nov). Dummy client PDF for testing the PDF route: `inputs\samples\Dummy Tender - Interactive Smartboard 2026.pdf`
   (fictional buyer "Lembaga Teknologi Pendidikan Pulau Rekaan"; traps: 4K → 2160, 100–240 V COVERS, 2 × 20 W, "60 kg + 5 kg"
   CHECK, hardness 7H vs Mohs, Octa-core, 8 GB / 16 GB, Preferred → Optional, trolley stand not in the Library, reference
   model Hisense 75WE3FE; generator script: Claude's cloud workspace only – rebuild with reportlab if needed).
2. ~~**Stage 6b – three changes the user asked for on 20 Nov**~~ – **done 21–23 Nov** (D63–D66). Plan kept for reference;
   where the build differs: no cache migration (the model was already in the key), and the checks found on screen (D63).
   (Estimate was ~150 lines for A, ~450–600 for B, ~80 for C incl. tests; built ~160 + ~330 + ~150 changed code lines, plus ~490 test lines in `test_stage6b.py`.)

   **A. Review → Client requirements: the same clear columns as the typed table** (user: "Value" and "Value 2" "still
   present even though they lack context, as mentioned before" – 19 Nov fix 4 changed only the typed table).
   - Table (`gui\screens\review.py` `_build_checks`, `model.check_table_row`): Requirement → **Attribute** ("SM-A11
     Operating voltage…"), new read-only **Rule** (`model.rule_for(check)`), Value → **Requirement ✎**, Value 2 → **Up to
     (ranges only) ✎**, + **Unit** (read-only); Priority / Other ID / Flagged because stay. `check_rows` already returns
     `check` and `unit`.
   - The text under the table (`model.check_detail`): the rule, unit and what to type (`CHECK_HINTS`) and the same
     example as the typed table (`model.value_examples` from `readers.products` – load once per category), besides the
     client's wording and the flags. *Up to* only means something for RANGE / COVERS: say so for other rules (the
     editor may stay; `apply_check_fixes` already refuses Value 2 where it doesn't belong – check its message wording).
   - **Other ID ✎** (re-map to another attribute): a typed ID is hard – use the same filtered, wide drop-down as the
     typed table (`Table(filter_keys=…)`, Library labels "Name (unit)  [ID]"; store the ID). Ask the user if wanted.
   - Also check the other editable tables for leftover "Value / Value 2" wording (Product specs tab has "Value" = the
     datasheet value – that one is right; README's Review text says "Value, Value 2" – update).

   **B. Choose the AI model in the program and the window: every installed local model, later more cloud APIs.**
   Today: the top bar's *AI model* drop-down lists `config.toml` profiles (`local` = Ollama with one fixed `model`,
   `qwen3.5:4b`; `openai`; `mock` – all three are listed, mock included: hide it outside the Advanced tab), `App.profile()` passes
   the profile name to the commands.
   - **Local models:** Ollama lists installed models at `GET {host}/api/tags` (name, size, `details.parameter_size`,
     `quantization_level`). New `providers.ollama_models(cfg) -> list[dict]` (requests, short timeout; Ollama not running
     → [] and a reason). The drop-down shows one entry per installed model under the local profile – "Local – qwen3.5:4b
     (4B, 3.4 GB)" – plus the cloud profiles; *Refresh* re-reads the list; Ollama not running → the configured model only,
     marked "(Ollama not running)". Size hint: the laptop has 16 GB RAM (D10: about 8B max) – mark models bigger than
     ~10 GB "may not fit". The choice is remembered in `state.json` (`profile` + `model`).
   - **Commands:** a `--model <id>` option (overrides the profile's `model` for that run) on `specs`, `client`,
     `new-category`, `library --suggest-keywords`, `redact --llm`, `compare` / `eval` where it applies; `api.run(...,
     model=…)`; `resolve_profile` returns the overridden copy. New `run.py models` – lists the installed local models
     and the cloud profiles (what the drop-down shows).
   - **⚠ Cache key must include the model id.** Today `common.cache_file` = `cache\<profile>\<task>\<pdf>__<pdf
     hash>__<prompt hash>.json` – a second local model in the same profile would silently get the first model's cached
     replies. Put the model in the path (`cache\<profile>\<model, safe name>\<task>\…`) and move the existing files
     there once (a migration step that knows today's model per profile: local = qwen3.5:4b, openai = gpt-6-luna); or add
     the model to the hash – but then `compare` / `eval`, which read caches per profile, must group by model too.
     Usage log (`outputs\logs\usage.csv`) and run tags should carry the model id (check they do).
   - **Rules that stay:** D9 / D42 (client documents go to a cloud model only redacted, `[client] cloud_ok`); `redact
     --llm` only local models (`redact.py` refuses cloud – keep that for any new provider); D10 – a local model is not
     trusted until `eval` / `compare` show it works: label local models "not validated" in the window and keep the
     existing `client` note for Ollama. Model knowledge never fills specs (D3).
   - **Later – more cloud APIs** (not now unless the user asks): `providers.py` has OpenAI (Responses API), Ollama, mock;
     `make_provider` dispatches on `provider`. Cheapest broad option: an **OpenAI-compatible** provider (`base_url` +
     key – covers many hosted services and local servers like LM Studio); then native ones (e.g. Anthropic Messages,
     Google Gemini) if the user wants them. Each needs: structured JSON output (the schemas from `prompts.py`), PDF as file
     or text (`pdf_mode`), token counts and prices for `usage.csv`, the refused-key handling (`ProviderError(fatal)`), a
     key in Credential Manager (`credentials.py` already works per `api_key_env`), and *Set API key…* per provider.
     **Azure is excluded** (D54, user 17 Nov).
   - **Ask the user first:** (1) one model for every step, or a separate choice per step (e.g. local for `specs`, cloud
     for `client`)? (2) which cloud APIs, if any, and when? (3) should local models be allowed for `client` in the window
     (today only a note) and for `new-category`? (4) Other ID as a drop-down (A)? (5) the questions under C.

   **C. Export the redacted (censored) PDF for bookkeeping** (user, 20 Nov late): a record of exactly what left the
   laptop for a cloud model (D9 / D42).
   - **Where it is:** a PDF project's redacted copy is `inputs\client_docs\<category>\<document>.pdf` (written by
     `redact`, or copied there by `project.stage_client_pdf` when it already carried `redact`'s marker –
     `redact.redaction_mark(pdf)`); the original stays in `…\incoming\`. The document name = the project folder name /
     `project.json` `document` (`source` = `pdf`).
   - **Back end:** `project.export_redacted(cfg, copy_or_folder, out, category=None) -> Path` – finds the redacted PDF for
     the project, **refuses** if it's missing or has no redaction marker (never export the original by mistake), copies it
     (never moves) to `out` (`.pdf` added; refuses an `out` that is the source itself). `api.export_redacted`. Optional
     CLI: `run.py redact --export "<document>" --to <path>`? – only if cheap.
   - **Window:** *Export redacted PDF…* next to *Export requirements…* on step 1 (PDF projects only; disabled for typed
     projects – "typed by hand: nothing was sent"), and on the Projects screen's button row for the selected project.
     Save dialog (`asksaveasfilename`), default name "<document> - redacted <YYYY-MM-DD>.pdf"; the file goes into *Files
     from the last run*.
   - **Keep out of the export:** the `incoming\review\…_PREVIEW.pdf` (the original with boxes – it shows the client's
     details) and the findings CSV (it lists the removed text). Say so in the README.
   - **Ask the user:** (a) the redacted PDF only, or also a small record beside it (date redacted, date sent, AI model /
     profile, run tag – from `project.json` + the `client` run log; no removed text)? (b) export one at a time, or also
     a bulk export of every project's redacted PDF into a folder (e.g. for month-end)?
   - Tests: export of a redacted copy; refusal for a typed project, a missing file and an unmarked PDF; the original never
     exported; the screen button state.

3. ~~Fixes from the user's test of stage 5~~ – **done 19 Nov evening** (D59–D60; as planned below, except: Keep is
   dropped when the flag changes, and the template needed no change). Plan kept for reference:
   1. **Requirements view of the current project:** step 1, when a project is open, shows its requirements (ID,
      attribute, rule, value(s), priority, wording – read from the copy's Client Input). For a **typed** project
      (`project.json` source = typed) *Edit requirements* reopens the typed table filled with the rows and saves
      changes back to the same copy (add / change / remove rows; in place like `rank`, refuses a copy open in Excel,
      all-or-nothing; `project.json` updated). User: "keep track of what attributes I have placed and whether I want
      to change them later if the requirements in real life are updated." A PDF project shows them read-only
      (corrections go through Review → Client requirements).
   2. **Export requirements…** → an .xlsx the user saves where they choose (save dialog): project name, prepared by,
      date, category, then one row per requirement (attribute, rule, value(s), unit, priority, wording). Values
      only, no formulas. For documentation.
   3. **Attribute drop-down readable:** labels "Name (unit)" with the Library ID at the end; the drop-down list opens
      as wide as the longest label (ttk Combobox `postcommand` → widen the popdown listbox); typing filters the
      list (an editable combobox matched against the labels on each key; only a label from the list is accepted).
      User: long names were cut off – keep it simple.
   4. **Clearer value columns:** "Value" → **Requirement**, "Value 2" → **Up to (ranges only)**; a read-only
      **Rule** column filled from the attribute's check (MIN "at least", MAX "at most", RANGE "between", COVERS
      "must cover", YESNO "Yes / No", CONTAINS "contains", MANUAL "free text"). The hint under the table gives the
      unit and an **example**, in this order (and says which it is): (a) the category's products' values for that
      attribute (numbers: lowest–highest, e.g. "your 16 products: 65–86 inch"; text: up to 3 distinct values);
      (b) with no products yet (a new category): the Library row's "What to look for" (G), unit and rule;
      (c) if that is empty: a generic example for the rule ("a number – for 'at least 75 inch' type 75", "Yes").
   5. **Library flags that stay true after a fix** – found on the user's data 19 Nov: every apply worked (SM-A02 unit →
      flag cleared; SM-B10 rename and keyword "touch driver" applied), but SM-B10's flag "no datasheet contains any
      keyword" is re-computed after the apply and is still true (no datasheet has "touch driver" either) – a
      judgement call with nothing to fix. Add **Keep as is** per row: Library column N gets a second value **Keep**
      (template + smartboard master dropdown: Yes / Keep); `library` checks keep N = Keep rows (as they keep Yes)
      and the Library tab hides them, with *Show kept rows* to see / undo; Keep is not "apply". After *Apply ticked
      fixes*, a message names each row **still flagged and why** ("SM-B10: still no datasheet contains any keyword –
      Keep as is if datasheets don't state it"). Template first, then the master (D21); backup both.
4. ~~GUI stage 6 – Rank~~ – **done 19 Nov evening** (D61–D62; built as planned below; ~1,900 lines added or changed incl. tests for
   2 + 3 together – ~1,000 of them in new files; estimate was ~1,150). Plan kept for reference:
   - **Screen (step 4):** the current project's name; **Top N** (2–10, default 5); **Rank order** ▾ *Mandatory first*
     / *Score first* (the copy's Settings B33, D52); **Rank n selected products** = the products ticked on step 2
     (`rank --models`, D50); table: rank, model, score (bar or %), status (D43), Mandatory misses, NOT STATED, ★ = in
     Compliance row 3 (top N); **click a column header to sort** (user, 17 Nov); **Why?** panel for the selected
     product: Mandatory failed items, NOT STATED items, *Copy not-stated list* (clipboard – for asking the vendor);
     *Open in Excel* (the copy), *Open client report* (`rank` writes it, D48), *Open full ranking (CSV)*. Yellow /
     ✎ conventions as on Review (D58).
   - **Back end needed first:**
     a. **Refresh a copy's products** – spec decisions saved to the master (D51) reach a client copy only through
        `client "<PDF>"` again, and **typed projects have no PDF**. Add `refresh_copy(cfg, copy)`: a new copy from the
        current master carrying the old copy's Client Input (A9:G208, B2–B7), Settings B33 and the Compliance
        override columns; the old copy stays (newest = current). The Rank screen offers it when the master changed
        after the copy (compare mtimes; say so in one line).
     b. `set_rank_order(copy, order)` – writes Settings B33 (all-or-nothing, refuses a copy open in Excel).
     c. **Ticks per project** (D54 said so): `project.json` gets `"unticked": [models]`; the Products screen reads /
        writes the open project's list when a project is open, else the category's in `state.json`.
     d. `rank_results(copy)` – reads the newest full ranking CSV named in the copy's Ranking A3 (rank, model, score,
        status, Mandatory misses and items, NOT STATED and items) so an already-ranked project shows without
        re-running; `rank` itself returns the same per product in `value["ranked"]` (`rank`, `model`, `brand`,
        `score`, `status`, `mand_fails`, `mand_fail_items`, `mand_ns`, `fails`, `not_stated`, `ns_items`,
        `fail_items`, `review`, `slot`, `unreviewed`).
   - Note: `rank`'s `names` is **one string** (`nargs="?"`), not a list like `client`'s / `redact`'s.
5. **Stage 7** – order chosen 23 Nov: **7a New category ✔ (23 Nov)** → **7b readability pass ✔ (23 Nov)** → **7c ✔ (24 Nov)** Advanced tab +
   README as the guide → the user's first-time-user test → fixes. **7b – the user's findings (23 Nov):** editing inside
   cells is confusing; ✓ ticks vs edits unclear; the Library tab (flags, fix form, Apply, *Keep as is* – unclear what
   Keep does); whole rows shown → crowded, unclear what needs editing; parts of the window can't be resized. Agreed:
   an **Edit row form** (double-click / button: labelled fields, rule, example – like the Library fix form; cell editing
   stays for quick changes); fewer columns (details in the form / text below); resizable panes; one clear "n changes
   not saved – Save / Discard" bar; plain names (*Keep as is* → e.g. "Flag checked – no change needed"); hover help on
   headings; short "what this step is for" lines. Original plan text:
   **Stage 7:** New category flow (the New project screen's disabled "A new category" – `new-category` with the PDF
   or typed requirements + datasheets), Advanced tab (compare, eval, tests, profiles), first-time-user test by the
   user, then fixes.
6. Product data at scale – section 9: decide with the user when (after the GUI's Review screen, or with it).
7. Later: identify → rename → reorganise before import (design proposed 9 Nov, not agreed); golden set
   (`eval --init`) for 3–4 datasheets; `new-category --extend`, `specs --fill-missing`; the one-step "job
   folder" flow. 32 quote misses on the laptop (MAXHUB E7530: 9) – look at its extracted text.
8. **Stage 7d – done 24 Nov late (D73–D75); still open:**
   - ~~README swap~~ – **done 24 Nov 15:50**: `README.md` is the short GUI guide with `docs\images\01-…08-*.jpg`
     (taken by Claude on the laptop with the Dummy Tender; 05 and 07 show empty tables – nothing was left to check;
     retake them when a project has Pending / CHECK rows). The old README is in
     `backups\2026-11-24_docs-taskmodels-compare\`.
   - ~~`test_stage7.py` fails in the venv~~ – **fixed**: the test left two read-only workbooks open, so Windows couldn't
     delete the temp folder (the code under test was fine).
   - **Compare reworked after the user's look (24 Nov):** the tick box per model pushed C and D off the page and
     listed embedding models. Now: *Compare* = every saved reply; one line names them; **Add a model** (drop-down) +
     *Read and compare*. Embedding models (`providers.is_embedding_model`: name has "embed" / starts "bge" / BERT
     family – a guess, Ollama's tags carry no capability) are left out of the window's lists; `run.py models` marks them.
   - **Added 24 Nov 16:30 (user's three requests, D76–D78):** **Help menu** – README + `docs\*.md` rendered to HTML
     (`gui\helpdocs.py`, no Markdown package; pages in `outputs\logs\gui\help\`) and opened in the browser (D76).
     **Compare = an Excel workbook** (`compare_<product>.xlsx`: summary per model, one value column per model,
     differing rows first; Details sheet) instead of the CSV (D77). **Delete to a bin** (D78, `app\cleanup.py`):
     Projects → *Delete…* (folder + client PDFs + saved client replies), Products → *Delete selected…* (master rows
     out with a history copy; datasheet, saved replies, golden file to the bin), Advanced → old run logs / compare /
     eval files; all to `outputs\_deleted\<stamp> <what>\` with `deleted.json`; never deleted for good, emptying
     the bin is the user's. Tests: `test_stage7e.py` (24). **Not checked on screen** – the user's check: Help menu,
     Delete on a throw-away project / product (e.g. a dummy one), Compare workbook in Excel.
   - ~~**The user's check of 7d and 7e**~~ – **done 26 Nov**: per-task list, Add a model, the tests from Advanced, Help
     in Edge, Delete of a project and a product (both in the bin), Compare workbook – all as expected. Still to do: an
     import with a per-task product model (the log's first line and the run folder name the model).
   - **Added 26 Nov (user, D80):** a product's saved replies on Advanced → Compare – *Use for the master…*, *Delete
     reply…* (`app\replies.py`, `tests\test_replies.py`, 26 checks); *Open master in Excel* on Products and Projects.
     User 26 Nov: tests pass (17 files), Open master works. Claude checked on screen: the reply table and the Yes/No
     with counts (Hisense 75WE3FE, gemma4:e2b – answered No, nothing written). Only Hisense 75WE3FE, Logitech Rally
     Bar 2 and Promethean ActivPanel 10 Premium have more than one saved reply. Still the user's: *Use* answered Yes
     on a test product, then Review → Product specs. **Advanced now scrolls** (`widgets.ScrollPage`) instead of
     squeezing C and D – checked on screen; other screens could use it too if they get cramped. Later (user): improve local models' results – input as text vs the PDF, model
     size, splitting the Library into smaller calls; measure with `eval`.
   - **Resize lag:** looked at – the only `<Configure>` handler is cheap; likely Tk redrawing at 150 % scaling. Not
     fixable without leaving Tkinter; no action unless the user asks.
9. ~~**Code refactor and shortening**~~ – **done 26 Nov** (sittings 1–6 below). The code is organised by screen / area;
   app code 14,191 → 14,546 lines over the day, all of it the day's new features (saved replies, scrolling page, wheel /
   touchpad) – the refactor itself came out about even. Sitting 6: `workbook.ensure_writable` / `warn_format_drift`,
   `verify.verifier_for` (+6 lines); `validate.py` left as it is (small single-purpose rule functions, no real
   duplication; the review rules are where a slip costs most). Plan as agreed 26 Nov: sittings
   1 shared back-end helpers ✔ (26 Nov, −43 lines) → 2 one base class for the screens ✔ (26 Nov, `widgets.Screen`:
   ask / warn / need, `APP_NAME`; + touchpad scrolling, `widgets.install_wheel`) → 3 split `gui\model.py` into a `gui\model\` package ✔ (26 Nov, 7 modules + `__init__` re-export; +27 lines) → 4 split
   `review.py` per tab ✔ (26 Nov: `review_specs` / `review_client` / `review_library` mixins; `widgets.table_pane`, `Screen.open_master`; +25 lines) → 5 `gui\main.py` ✔ (26 Nov: only `run_command` via `run_task` and one Yes/No / warning helper – the export, key and help
   code stay in the window class: screens and tests call them as `app.…`, so moving them would add wrappers, −4 lines) → 6 the
   commands' run plumbing ✔. **No comment trim** (user: keep comments – "better to have more information
   than less"); terminal commands and their docs stay. Expected: 2–5 % shorter; the gain is structure. Tests reach into
   screen attributes (`adv.reply_table`, `st.proj_table`, `rv.lib` …) – keep those names. Original note: Goal: less code, same behaviour; the
   tests (15 files, ~1,000 checks) are the safety net – no test may change except imports. Plan first, show it to the
   user, then one module per sitting, tests after each, md5 after every write. Look at, biggest first:
   `gui\screens\review.py`, `gui\model.py` (one big module → split by screen?), `gui\widgets.py`,
   `specs_cmd.py`, `client_cmd.py`, `category_cmd.py`, `redact.py`, `workbook.py`. Known duplication: `APP_NAME =
   "Compliance Agent"` in 8 files; Yes/No + run_command patterns in every screen; per-screen table-row builders in
   `model.py`; the `getattr(args, …)` options added since 6b (an options object for `api.run`?). Don't touch the
   file formats (master, client copy, cache, `project.json`, `state.json`).
10. **GitHub and sharing → its own handoff: `docs\dev-notes\HANDOFF_GitHub.md` (26 Nov, user: a new chat and a new folder used
    only for the repository).** The notes below were the first plan; the new handoff supersedes them.
    **GitHub and sharing with coworkers (user, 24 Nov) – a new chat, after item 9.** Plan first, then ask the user
    before anything leaves the laptop. Nothing is pushed by Claude unless the user asks.
    - **Decide with the user (ask first):** a **private** repository – in the company's GitHub organisation or the
      user's account (check company policy / the manager: the code is work for the employer, and the program
      handles client documents). Who gets access. A licence line ("internal – all rights reserved") rather than an
      open-source licence unless the company says otherwise.
    - **What goes in:** `app\`, `tests\` (generated test data only), `tools\`, `run.py`, `Compliance Agent.pyw`,
      `README.md`, `docs\` user docs + `images\`, `requirements.txt` (pin versions), `masters\template\` (the empty
      format), and a new `config.example.toml`.
    - **What stays out (`.gitignore`):** `.venv\`, `inputs\`, `outputs\`, `cache\`, `masters\*` except `template\`,
      `backups\`, `_archive\`, `config.toml` (holds the `[redact] names` list = client names, local paths),
      `__pycache__\`, `~$*.xlsx`, `*.tmp`. Decide whether `docs\dev-notes\HANDOFF_Current.md`, `CHANGELOG.md` and
      `REVIEW_2026-11-05.md` go in (they name real products and the user; no client names expected – check) or stay
      as the developer's notes.
    - **Checks before the first push:** search every tracked file for client names, tender names, personal data,
      keys and local paths (`%USERPROFILE%`); a secret scanner (e.g. gitleaks) over the repo; the screenshots
      show only dummy data (Prepared by shows "A. Tester" since 27 Nov); `tests\mock\` is generated; the test run passes in a
      fresh venv from a fresh clone.
    - **For coworkers:** `docs\setup.md` rewritten as a first-install guide – Python 3.14, `git clone`, venv,
      `pip install -r requirements.txt`, `copy config.example.toml config.toml`, the desktop shortcut, Settings →
      Set API key (each person their own key, or a shared one – decide; `usage.csv` is per laptop), Ollama optional.
      How to update (`git pull`, restart the window). Where to report problems.
    - **Shared data – decide with the user:** each laptop has its own masters (products imported per person), or one
      shared copy (network drive / OneDrive). Two people writing the same master at once is **not guarded** – a
      shared master needs a rule (one person imports) or a lock file check before writes. Client projects stay per
      person unless decided otherwise.
    - **Mechanics:** deleting is off in the laptop shell, so `git` there leaves lock files – ask for delete
      permission on the project folder first, or have the user run git (GitHub Desktop is simplest for coworkers).
      Tag the first shared version (e.g. `v1.0`) after the user's test.

11. **Local models: speed and accuracy (user, 26 Nov – in progress).** Baseline from the cache and `usage.csv`
    (26 Nov): a local `specs` call takes 2.5–7 min (in ~5.4–9.6 k tokens, out ~2.6–4.3 k tokens – output dominates);
    the cloud ~36 s. Against the cloud reply for Hisense 75WE3FE (44 of 95 attributes stated by the cloud):
    qwen3.5:4b matched 37, said 24 values the cloud had as Not stated; gemma4:e2b 36 / 39; ling-3.0-tiny 8b 22 / 17;
    phi4-mini 22 / 2. Local models fill in attributes the datasheet doesn't give – the quote check sends most of
    those to Pending, so the cost is review work. Ollama runs 100 % on the iGPU (user's `ollama ps`, Ollama 0.40.15),
    so writing speed (~11 tokens/s) is the limit. **Built 26 Nov (D81):** short replies for local models (`compact`,
    default on for Ollama) and Compare's time + agreement with the cloud reply. Next ideas, in order: Library in
    batches with the datasheet first (Ollama reuses the read prefix); text vs PDF check for the cloud (≈US$0.01);
    gemma4:e4b on Hisense; golden files for a truth to score against.
    **Tested 26 Nov afternoon (Claude, on the laptop, Hisense 75WE3FE, against the cloud's 44 values – table in the
    CHANGELOG):** found-values-only 142 s but 16 missed; **slim rows (kept)** qwen3.5:4b 272 s, 39 same / 2 missed /
    19 extra / 1 unchecked (full rows: 347 s, 38 / 4 / 24 / 5); rows-as-lists 238 s but positions mixed up (dropped);
    gemma4:e4b slim 195 s, 38 / 3 / 23 / 4. Writing speed is the limit (qwen ~12 tokens/s, gemma4:e4b ~16, gemma4:e2b
    ~21 on the iGPU); key names cost few tokens, so the reply form is about as short as it usefully gets.
    **Evening 26 Nov:** kept – a value whose own quote says "implied / not explicitly stated" (and isn't in the PDF)
    is read as Not stated (qwen slim on Hisense: made-up 19 → 13, nothing lost). Tried and **reverted** – the Library
    in 4 calls: 327 s and less accurate. **Open:** default local model (qwen3.5:4b most careful, gemma4:e4b ~30 %
    faster); a second product to confirm (Promethean has a cloud reply); golden files for a real truth.
    **27 Nov (Claude, on the laptop – CHANGELOG 27 Nov, `docs\local-models.md`):** kept – Ollama's time split
    (load / read / write) in the log and Compare: writing is 80–85 % of the time. Promethean baseline qwen slim 298 s,
    24 of 35 same / 4 missed / 20 extra / 9 unchecked. Tried and reverted: quote before value + Not stated as its own
    shape (mixed), short quotes (quotes not found), repeated lines once (−10 % input only); keyword skip measured
    and not built (loses values). gemma4:e4b slim: ~25 % faster than qwen at the same accuracy on both products
    (recommended for the datasheet step; not made the default – other steps untested with it). Cloud text vs PDF:
    the reference is steady (42/44, 34/35). Golden-file drafts in `inputs\golden\smartboard\` (user to check).
    **Open (user):** the Ollama environment settings (flash attention, q8_0 KV cache; then maybe parallel) – the
    procedure is in `docs\local-models.md`; check the golden files, then Score every model.

## 5. Adding a device category

`python run.py new-category <name>` (or New category in the window) – see `docs\how-it-works.md` → The Library. Points that still hold:
- Seed the Library from datasheets as well as the client spec: a thin first spec gives a thin Library
  (`new-category` sends one datasheet per brand for this reason). A NEW-xx requirement that recurs
  becomes a new Library row (new ID at the end of its section).
- 30–90 attributes; at most 150 (Library rows 4–153 map to Compliance rows 15–164).
- Default priority Important or Optional only; Mandatory is set per client.
- Kits and bundles (camera + mic + controller): decide whether a kit is one product; rule 9 treats
  bundle variants as configurations. Platform certifications work best as separate YESNO rows.

## 6. Known limits and open items

- **Wrong-attribute mapping** is partly detected (Library H–I, `--verify`). It is only as good as the
  keywords: generic ones (`card`, `usb`, `x`) let wrong quotes through (finding 24, old Libraries).
- **"Not stated" hint** (finding 11) can be noisy with broad keywords – measure with `eval`.
- **Comma lists** ("64,128 GB") are read as one number – false flags only (finding 15, not fixed).
- **Hint suppression (D31)** can hide a missed value when the keyword it found really belonged to this
  attribute but also appears in another row's quote. Measure with `eval` once the golden set exists.
- **COVERS** reads at most two numbers: a datasheet giving several ranges in one line ("100–240 V, 50/60 Hz")
  needs the model to split them (it does, by attribute); a hand-typed `100-240` shows REVIEW – type `100 to 240`.
- **New Library attribute after products are imported:** those products have no row for it and D6
  blocks re-import. Needs `specs --fill-missing` (not built).
- **Format check** compares formula text. A master saved by Excel might show harmless differences
  (Excel rewriting a formula); if the warning appears on an untouched master, report it.
- Model id and prices in `config.toml` come from the user.
- D9: company policy on redacted client documents going to OpenAI is unconfirmed; the user accepts it (D42).
- `new-category` draft checks are heuristics: the MIN/MAX direction check reads the attribute name only
  (English words), and the reference-sheet comparison has not been tried on a real old sheet.

## 7. Environment and working notes (for Claude)

- **User's machine:**
  - Windows; Python 3.14 venv in `compliance-filler\.venv`, with openpyxl, PyMuPDF, pypdf, openai and requests.
  - The OpenAI key: saved in Windows Credential Manager from the window (D56), or the `OPENAI_API_KEY` user
    environment variable (VS Code / the window must be restarted after changing that).
  - **Live model calls only happen here.** The user runs them and shares the logs.
- **Claude's cloud workspace:** `~` is `/root` there, not the working directory `/home/claude` – use absolute paths
  (the Write tool and `~` once pointed at different folders). Has openpyxl, pypdf and LibreOffice (`soffice --headless --convert-to
  xlsx` recalculates, so read back with `data_only=True` to find formula errors). No PyMuPDF, and
  only limited PyPI access.
- **Checking the window (computer use, user's choice 17 Nov – "screenshots are done on your own"):** grant
  `Python 3.14 (64-bit)` + `IDLE (Python 3.14 64-bit)` (`c:\python314\pythonw.exe` – the venv's pythonw runs as it, so
  the window is visible). Open IDLE, type `import subprocess; R = r'%USERPROFILE%\Documents\Office
  Agents\compliance-filler'; subprocess.Popen([R + r'\.venv\Scripts\pythonw.exe', R + r'\Compliance Agent.pyw'],
  cwd=R)`. File Explorer and PowerShell are click-only (no typing). Release the lock at the end.
  18 Nov: grant File Explorer (click) too – when the desktop has focus, clicking IDLE needs it. The Claude app pops up
  over the **right half** of the screen while Claude works, so a click there can land on it: use controls on the
  left, double-click / Esc, or maximise the window and keep to the left.
  19 Nov: `open_application` said IDLE opened but no window appeared (checked both monitors), and the desktop
  shortcut needs a double-click, which the click-only File Explorer grant doesn't allow.
  **23 Nov: what works** – grant `IDLE` + `File Explorer` (click), then **double-click the desktop shortcut "Compliance
  Agent"** (the double-click was allowed); maximise with the title-bar button. IDLE again showed no window. In a save
  dialog, type a short full path after Ctrl+A (a long path was refused). A click on the right half often lands on the
  Claude overlay or only focuses a button – click again, or Space. If that happens, ask the
  user to start the window from the shortcut first (then grant only `IDLE`'s pythonw), or leave the check to them.
- **24 Nov: a PNG committed with device_commit_files arrived changed** (145,959 → 151,729 bytes, md5 differs). Send
  images (and any binary) inside a `.tgz`, then on the laptop `tar xzf x.tgz -O name.png > docs/images/name.png`
  (plain `tar x` can't replace an existing file – deleting is off) and check the md5.
- **Shell on the laptop (Linux VM, through the link):**
  - It reaches the connected folder, with Python 3.10, openpyxl and pypdf. No PyMuPDF, no PyPI. Deleting needs the
    user's permission (device_request_delete_permission) – otherwise move to `_archive\`.
  - Python 3.10 can't run `run.py` or the tests (tomllib needs 3.11). Run them in the cloud workspace
    (copy the files there) or ask the user to run them in the Windows venv.
  - **One file copy to the laptop once silently didn't land. Check md5 after every write.** On 17 Nov a second
    commit from the *same* staged path (a file re-edited after its first commit) kept the old content, even with
    force – copy the new version to a new staged path (e.g. a new folder under outputs) and commit that.
- **Before editing:**
  - Copy each file you'll change into `backups\<YYYY-MM-DD>_<change>\` under its original name
    (e.g. `backups\2026-10-21_bestconfig\validate.py`). Never put a backup next to the original.
    To restore, copy it back.
  - Make sure the workbook isn't open (`~$` lock file).
- **Testing:** `--profile mock` reads `tests\mock\<PDF name>.json` as the reply (`tests\mock\<PDF name>.verify_specs.json`
  / `.verify_client.json` for the verifier, `.redact_p<N>.json` for `redact --llm`). Run `python run.py test`
  after any change (all `tests\test_*.py`); they build their own PDFs, Library and mock replies (`tests\helpers.py`).
  Replaying cached replies: copy `cache\openai\specs\*.json` → `tests\mock\<PDF name>.json` (the `raw` field) and run
  `specs --dry-run --profile mock` – free, and shows the effect of a review-rule or Library H–J change.
- PyMuPDF can't be installed in the cloud workspace (no PyPI), so `redact`'s PDF steps are only
  testable on the laptop.
- **Code map (`app\`):** `cli.py` (options, `main`) · `api.py` (`run`, `options`, `dispatch`) · `ui.py` (`say`,
  `confirm`, `progress`, `output_file`, `UserError`, `ConsoleUI`) · `category_cmd.py` (`new-category`) · `library_cmd.py`
  (`library`, draft checks, fixes) · `specs_cmd.py` (+ brand folders, `compare`) · `client_cmd.py` · `rank_cmd.py` · `report_cmd.py` (client report) ·
  `readers.py` (GUI read helpers) · `apply.py` (GUI review decisions, `add_datasheets`, `apply_library_marks`) · `gui\` (`main.py`, `runner.py`,
  `model\` (package since 26 Nov), `widgets.py`, `dialogs.py`, `typed_table.py`, `screens\start.py`, `screens\new_project.py`,
  `screens\requirements.py`, `screens\products.py`, `screens\review.py`, `screens\rank.py`, `screens\placeholder.py`) · `credentials.py` (API key in Windows Credential Manager) ·
  `project.py` (new projects: PDF staging, typed requirements, `project.json`, export redacted PDF + record) · `models_cmd.py` (`run.py models`, `ai_models`) · `verify.py` · `redact.py` · `evaluate.py` · `common.py` (config, `folder()`, categories, cache, usage) · `providers.py` (OpenAI / Ollama / mock) ·
  `prompts.py` (prompts and schemas built from the workbook) · `extract.py` · `validate.py` · `workbook.py`. `run.py` only
  puts `app\` on the path and calls `cli.main`. **New code: no print / input / sys.exit in `app\`** – use `ui`.
  The prompt rule lines are read from the workbook (Prompts column G for `specs`, A for `client`).
  `masters\template\Compliance_Master_Template.xlsx` is the format reference. The script adds its own rules:
  quote/options rules 12–16 for `specs`, and JSON rules 14–18 for `client`.

## 8. GUI plan (agreed 11–12 Nov – build in a new chat)

**Preview (5 screens, real smartboard data, click through in Play):** https://claude.ai/artifact/X5RAaPXWaC8dYacJd34UFq
– it is the user's reference for layout; the look is plain Windows, which Tkinter/ttk can match. Read its
files with the artifact tools (`project/Main.dc.html`, `NewProject`, `Products`, `Review`, `Rank`).

### Decisions (user)
- **Tkinter + ttk** (built into Python – no installs on the work laptop). Desktop **shortcut** to start it.
- **Reviewing happens in the GUI** (spec rows, `CHECK:` rows, Library flags) – no Excel review sheet. Excel stays
  for reading results; the GUI opens files with `os.startfile`.
- **`new-category` is in the GUI.** Users: the user first, then "average person" tests – keep advanced things
  (compare, eval, tests, profiles) in an **Advanced** tab.
- **Rank screen:** clicking a column header sorts the table (user, 17 Nov); the Rank order setting (D52) is offered
  there as a choice next to Top N.
- **Workflow (user's own):** Start → *New project* or *Open a previous project* → new project: **existing
  category** (choose products, optionally add datasheets) or **new category** (requirements from the client
  PDF *or* typed by the user, + datasheets to build the Library) → review → rank. **Filters** for choosing
  products: brand, model search, any Library attribute (e.g. screen size ≥ 75), "only fully reviewed".

### Screens (as in the preview)
| Screen | Contents | Calls |
|---|---|---|
| Top bar (all) | Category, AI model (profile), master status tags (Library reviewed / products / rows to review), project name | `api.config`, new read helpers |
| Start | New project…; categories table (Library state, product count, Open Library, New category…); previous projects (client document, category, last run, where it stands, Open) + search | `list_projects` (new) |
| New project | A: existing category / new category (name, Add datasheets…, old compliance sheet); B: client PDF (redact → preview → Yes/No dialog → `client`) or **typed requirements** (Library attribute ▾, requirement, priority ▾, + Add); project name; Cancel / Map and continue | `redact`, `client`, `new-category`, typed → new |
| Products | Filters panel; product table with tick boxes ("n of m selected – Rank compares only these"); Add datasheets… (copies into `inputs\datasheets\<cat>\<Brand>\`); Import new datasheets (n) with progress | `specs`, new read helper |
| Review | Tabs: **Product specs** (Pending rows grouped by reason – group header with count, *Mark all OK*, *Mark all Not stated*; rows: model, attribute, value, quote, Decision OK / Fix / Not stated, New value; Save decisions → master, history copy first), **Client requirements** (`CHECK:` rows with the client's wording; fix value / priority / attribute), **Library** (flags + suggested fix + Apply tick → `library --apply`) | new apply functions, `library` |
| Rank | Top N (2–10); "Rank n selected products"; table: rank, model, score bar, **status (D43)**, Mandatory FAILS, not stated; ★ = in Compliance; **Why?** panel (Mandatory failed items, not-stated list, *Copy not-stated list*); Open in Excel; **Open client report** (D48) | `rank` (+ `--models` subset, new), `report` |
| Log pane + progress (all) | messages from `ui`, progress bar, "Open" buttons for `result.files`, plain dialogs for `UserError` (e.g. workbook open in Excel) | `ui` |

### Code layout
- `Compliance Agent.pyw` (project root) → `app\gui\main.py`; run with `.venv\Scripts\pythonw.exe` (no console).
  `tools\make_shortcut.ps1` (PowerShell `WScript.Shell` COM, no packages) creates the desktop shortcut with an
  `.ico` from `app\gui\`.
- `app\gui\runner.py`: runs one `api.run(...)` at a time in a **worker thread**; `TkUI` implements
  message / progress / file by posting to a `queue.Queue` that the Tk main loop polls (`after(100, …)`);
  `confirm()` blocks the worker on a `threading.Event` while the main thread shows `messagebox.askyesno`.
  `UserError` → error dialog; any other exception → dialog + traceback in the log. A **Stop** button sets a
  flag the commands check between PDFs (add `ui.cancelled()` to `ui.py` and check it in the per-PDF loops).
- `app\gui\widgets.py`: `EditableTable` on `ttk.Treeview` (an Entry / Combobox overlay for cell edits, group
  rows with a button, tick-box column), `FilterPanel`, `LogPane`.
- `app\gui\screens\*.py`: one module per screen; screen logic (what to show, what to save) in plain functions
  that are **testable without a display**; Tk code only builds widgets and calls them.
- The GUI reads workbooks only through new **read helpers in `api.py`** and writes only through commands /
  new **apply functions** (history copy first, refuse while open in Excel) – never openpyxl calls in GUI code.

### Back-end additions the GUI needs (build first, each with tests) – 1, 2, 3, 5, 7 done (13 / 16 Nov)
1. ~~Why a spec row is Pending in the workbook~~ – **done 13 Nov** (D46): Product Specs column H "Why it needs
   checking". The Review screen groups by it (rows imported before 13 Nov have it empty).
2. **Done 16 Nov** (`readers.py`): `api.list_projects(cfg)`, `api.products(cfg, cat)` (Products + chosen spec values for filters),
   `api.pending_specs(cfg, cat)`, `api.check_rows(copy)`, `api.library_flags(cfg, cat)`.
3. **Done 16 Nov** (`apply.py`; signatures `(cfg, decisions, category=None)` and `(copy, fixes)`): `apply_spec_decisions(cfg, cat, decisions)` (OK / Fix value / Not stated → Product Specs, history copy) and
   `apply_check_fixes(copy, fixes)` (Client Input rows; clears the `CHECK:` note).
4. **Typed requirements → client copy** without a model call – **done 19 Nov** (`project.typed_copy`). Still open for
   stage 7: for a new category, a short text spec built from them for `new-category`.
5. **Done 16 Nov:** **`rank --models`** (rank only the products ticked in Products).
6. `project.json` beside each client copy – **done 19 Nov** (name, prepared_by, category, document, source, created,
   updated); the chosen products (ticks) are added in stage 6.
7. **Done 16 Nov:** `ui.cancelled()` and checks in the `specs` / `client` / `redact` loops.

### Build order (one stage per sitting; tests + a run on the laptop after each)
1. ~~Back-end additions 1–3, 5, 7 with tests (no GUI yet).~~ **Done 16 Nov.**
2. ~~GUI skeleton: window, step list, top bar, log pane, progress, runner + dialogs; Start screen; shortcut.~~ **Done 17 Nov.**
3. ~~Products (filters, add datasheets, import).~~ **Done 17 Nov.**
4. ~~Review (specs tab → Client requirements tab → Library tab).~~ **Done 18 Nov** (+ Set API key, D55–D56).
5. ~~New project (existing category: PDF → redact → client; typed requirements).~~ **Done 19 Nov** (D57–D58).
6. ~~Rank (subset, Why panel, Open in Excel).~~ **Done 19 Nov** (D61–D62, + the stage 5 fixes D59–D60).
   6b. ~~Client requirements columns + choosing local / cloud models + Export redacted PDF~~ **Done 21–23 Nov** (D63–D66).
7. New category flow; Advanced tab; first-time-user test by the user, then fixes.

### Testing
- The cloud workspace has no display: test the screen logic and back end there (`tests\test_gui_logic.py`);
  if `xvfb-run` is available, a smoke test that every screen builds. The user checks the real window on the
  laptop after each stage (screenshots back to Claude).
- Keep `python run.py …` working unchanged – the CLI and the GUI share `app\api.py`.

### Limits to keep in mind
- One run at a time; a workbook open in Excel can't be written (show the message, offer Retry).
- Editable tables are the biggest Tkinter effort – keep them simple (one editor overlay).
- A model call can't be interrupted mid-request – Stop works between PDFs.

## 9. Product data at scale (proposal, 13 Nov – not built; decide with the user)

The user: "with a lot of products the specs is going to have too many rows … a more futureproof idea".
Today every product is ~95 rows in each master's Product Specs (15 products = 1,425 rows; 100 products would
be ~9,500), and every client copy carries all of them.

**Proposal – a product catalogue per category, outside Excel:**
- `data\catalogue\<category>.sqlite` (Python's built-in `sqlite3`, nothing to install): products, one spec
  value per attribute with its quote, source, review state and reason, the datasheet file and its hash, the
  date imported, older versions when a datasheet is re-imported.
- `specs` writes there; the GUI's Review and Products screens read and write there (fast filters, thousands
  of products); `library` changes stay in the workbook (D5 – the Library is still the single source).
- The master keeps the Library, the format and the prompts only; `client` / `rank` copy into the client copy
  **only the products the project compares** (≤ 10, or the filtered set) – the copy stays small and readable.
- Excel remains what people read and send; the client report (D48) is unchanged.

**Cost:** a migration of today's Product Specs (script), `Table`/`SpecDB` replaced by a catalogue module,
`rank` reading the catalogue, tests. Best built together with or right after the GUI's Products/Review
screens, which would be its first users. **Until then:** the Why column, bulk OK by filter, and the
Specs by product sheet (D46–D47).
