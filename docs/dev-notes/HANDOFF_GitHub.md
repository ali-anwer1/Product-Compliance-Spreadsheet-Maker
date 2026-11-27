# Handoff – compliance-filler: GitHub repository and sharing with coworkers

Written 26 Nov 2026 for a new chat. This is section 4 item 10 of `docs\dev-notes\HANDOFF_Current.md`, split out so the
repository work runs on its own, **in its own folder**, apart from the working folder.

## Opening message for the new chat

> Continuing the compliance-filler project (Local Office Agents). The working folder is
> `%USERPROFILE%\Documents\Office Agents\compliance-filler`; the repository goes in a **new folder** (connect
> both). Read `docs\dev-notes\HANDOFF_GitHub.md` in the working folder, then `README.md` and `docs\developers.md`. Ask me the open
> decisions in section 3 first. Back up before editing, check md5 after every write to the laptop. Nothing is
> pushed without my go-ahead.

## 0. State on 27 Nov – decisions answered, files ready; the user publishes

**The user's answers (27 Nov) to section 3:**
1. The user's **own GitHub account**; anyone in the organisation who wants it can clone it. (A private repository on
   a personal account needs each coworker added as a collaborator; a public one is open to anyone – the user's call.)
2. Each coworker keeps **their own masters**. Shared masters may be added later (would need the write guard in 3.2).
3. **Individual API keys.**
4. **Developer notes are in** – prompts and handoffs that give context are fine; nothing private. Done 27 Nov: local
   paths → `%USERPROFILE%`, the user's full name and contract end date taken out of `CHANGELOG.md` /
   `docs\history\`. The notes live in **`docs\dev-notes\`** (moved 27 Nov, apart from the user pages) and are on
   the allow-list; `docs\history\` stays private (the user took it out of the repository).
5. **No licence for now** (the user will decide).
6. **The repository folder is `%USERPROFILE%\Documents\repos\Product-Compliance-Spreadsheet-Maker`** (the user's
   folder for publishing; the working folder stays separate). Filled with **robocopy**: `tools\publish_repo.ps1`
   (that folder by default, `-Dest` for another) runs `tools\sync_repo.py --check`, then robocopies exactly
   `sync_repo.py --list`; nothing is deleted there.
7. **No names or personal details** (user, 27 Nov; project names may stay). Done: test data and the screenshot's
   Prepared by → "A. Tester"; the dummy tender's contact → "Encik Nama bin Contoh"; the city and the laptop model out
   of the notes; the template's saved author ("last modified by") cleared. The check now also looks for the Windows
   account name, the remembered Prepared by name (whole words) and author names inside Excel files.

**Files (all in the working folder):** `.gitignore`, `config.example.toml` (first start copies it to `config.toml`),
`docs\setup.md` (coworker install guide), `docs\local-models.md`, `tools\sync_repo.py` (allow-list, `--check`,
`--list`), `tools\publish_repo.ps1`, `tests\test_publish.py`. The check passes on the working folder (27 Nov).

**27 Nov: first copy made by Claude** into the repository folder (113 files, same allow-list and check as the
script, every file md5-checked; the `repos` folder above it is itself a git repository). **Still to do (user):** look
at the changes, commit and push; next updates with `tools\publish_repo.ps1` (not yet run on Windows – Claude's
workspace has no PowerShell); then the fresh-clone test (section 5).

## 1. Where things stand

- The program works and is in daily use by the user (GUI "Compliance Agent" + `run.py` commands). Item 9 (refactor)
  was finished 26 Nov; 18 test files pass (`python run.py test`, or Advanced → Run the tests).
- Code layout, tests, settings: `docs\developers.md`. History and reasons: `docs\dev-notes\CHANGELOG.md`. Decisions:
  `docs\dev-notes\HANDOFF_Current.md` section 2 (D1–D80).
- The working folder holds **client data** (`inputs\`, `outputs\`, `cache\`, client copies, `masters\` with real
  products, `config.toml` with the `[redact] names` list) and **must never become the repository**.

## 2. The plan: a separate repository folder

User, 26 Nov: the repository lives in **a new folder used only for the repository**. Proposed:
`%USERPROFILE%\Documents\Office Agents\compliance-agent-repo` (name to confirm).

- The repo folder is filled **by copying an allow-list** of files from the working folder (never by copying the
  whole folder and deleting things – a missed delete would publish client data).
- Allow-list (to confirm with the user):
  `app\` (without `__pycache__`), `tests\` (generated test data only – `tests\mock\` is created by the tests; check
  it's empty or generated), `tools\`, `run.py`, `Compliance Agent.pyw`, `requirements.txt`, `README.md`,
  `docs\` user pages (`setup.md`, `window-reference.md`, `how-it-works.md`, `commands.md`, `developers.md`,
  `limitations.md`, `troubleshooting.md`) + `docs\images\`, `masters\template\Compliance_Master_Template.xlsx`
  (the empty format), and new files: `config.example.toml`, `.gitignore`, a licence line.
- A small copy script (`tools\sync_repo.py` or a PowerShell file) that copies exactly the allow-list from the working
  folder into the repo folder, so later code changes reach the repo the same way. It prints what it copied and
  refuses anything outside the list.
- The working folder keeps being where the user works; the repo folder is only for git.

## 3. Decisions (answered 27 Nov – see section 0)

1. **Where the repository lives:** the company's GitHub organisation or the user's own account (private either
   way)? The code is work for the employer and the program handles client documents – the user may want to check
   with the manager. Who gets access?
2. **Product data:** (A) each coworker keeps their own masters and imports their own products, or (B) one shared
   master on a network drive / OneDrive. Two people writing the same master at once is **not guarded** today – B
   needs a rule (one person imports) or a lock-file check before writes (would be new code).
3. **API keys:** each person their own OpenAI key, or one shared company key? (`usage.csv` is per laptop either
   way; *Settings → Set API key…* stores it in that person's Windows Credential Manager.)
4. **Developer notes:** `HANDOFF_Current.md`, `HANDOFF_GitHub.md`, `CHANGELOG.md`, `REVIEW_2026-11-05.md` name real
   products, the user and the history – in the repository, or kept as the user's own notes outside it?
5. **Licence line:** "Internal – all rights reserved" (suggested) unless the company says otherwise.
6. **Folder name** for the repo (section 2) and the repository name on GitHub.

## 4. Files to write

- **`.gitignore`** – belt and braces even with the allow-list: `.venv/`, `__pycache__/`, `*.pyc`, `inputs/`,
  `outputs/`, `cache/`, `backups/`, `_archive/`, `masters/*` except `masters/template/`, `config.toml`, `~$*.xlsx`,
  `*.tmp`, `*.bad.json`, `state.json`.
- **`config.example.toml`** – from `config.toml` with: no categories (or one example block, commented), the
  `[redact] names` list **empty**, `keep` empty, no local paths, the profiles (`openai` with its model id, `local`
  with `qwen3.5:4b`, `mock`), prices, `[client] cloud_ok`, `[verify]`, `[eval]`, `[folders]`. Each line commented.
  Check `run.py` / the window start cleanly from a copy of it (`copy config.example.toml config.toml`).
- **`docs\setup.md` → a first-install guide for coworkers:** Python 3.14 (python.org, "Add to PATH"), Git or GitHub
  Desktop, clone, `python -m venv .venv`, `.venv\Scripts\pip install -r requirements.txt`,
  `copy config.example.toml config.toml`, the desktop shortcut (`tools\make_shortcut.ps1`), Settings → Set API
  key…, Ollama optional (local models – "not validated"), the first category (New category…) or a shared master
  (decision 2). How to update (`git pull` / GitHub Desktop *Fetch* + *Pull*, restart the window). Where to report
  problems.
- **README** – only a link to the install guide at the top if needed; it is the user guide already.

## 5. Checks before the first push (all must pass)

- Search **every file that would be committed** for: client and tender names (the `[redact] names` list in the
  working `config.toml`, client document names under `inputs\client_docs\`, project names under
  `outputs\clients\`), "Lembaga" / agency-style names, e-mail addresses, phone numbers, IC-like numbers, API keys
  (`sk-`), local paths (`%USERPROFILE%`), the user's name where it isn't wanted.
- A secret scanner over the repo folder (e.g. gitleaks, if it can be installed; otherwise the search above).
- `docs\images\*.jpg`: only dummy data (taken with the Dummy Tender) – Prepared by shows "A. Tester" since 27 Nov; ask whether
  that's fine.
- `tests\`: generated data only; `tests\mock\` empty or generated.
- A **fresh clone** into a temp folder → new venv → `pip install -r requirements.txt` → copy the example config →
  `python run.py test` passes (the user runs this on Windows; PyMuPDF tests need it).
- The user looks at the final file list (`git status` / GitHub Desktop) before the first commit.

## 6. Mechanics

- In the laptop shell (Claude's link) **deleting is off**: git there leaves `.lock` files and fails. Either ask for
  delete permission on the repo folder only, or – simpler – the **user** runs git (GitHub Desktop is easiest for
  coworkers too). Claude prepares files; the user commits and pushes.
- **Nothing is pushed by Claude.** Tag the first shared version (`v1.0`) after the user's own test from a fresh
  clone.
- Writes to the laptop: one file copy once silently didn't land, and a second commit from the same staged path keeps
  the old content (seen again 26 Nov) – send files in a `.tgz` from a **new** staged path each time, extract on the
  laptop with `tar xzf x.tgz -O name > name`, check md5.
