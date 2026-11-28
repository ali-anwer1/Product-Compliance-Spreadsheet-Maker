# First Time Setup

For a new laptop. About 15 minutes; the parts marked *optional* can wait.

## 1. Install the program

1. **Python 3.11 or newer** (3.14 is what the program is tested with) from python.org. In the installer, tick
   **"Add python.exe to PATH"**.
2. **Get the files.** Easiest: **GitHub Desktop** → *File → Clone repository…* → choose the repository → pick a
   folder such as `Documents\Office Agents\compliance-filler`. (Or with Git: `git clone <repository URL>`.)
3. **Open PowerShell in that folder** (in File Explorer: right-click the folder → *Open in Terminal*) and run:

```powershell
python -m venv .venv                                     # the program's own Python packages live here
.\.venv\Scripts\pip install -r requirements.txt          # exact versions of the working install
powershell -ExecutionPolicy Bypass -File tools\make_shortcut.ps1   # the desktop shortcut "Compliance Agent"
```

4. **Start** the window with the desktop shortcut. On the first start the program copies `config.example.toml` to
   `config.toml` – your own settings file, never shared (details: [every screen in detail](window-reference.md)).

## 2. Cloud AI (OpenAI) – the normal choice

1. Give the program the key – never in the files. Easiest: in the window, **Settings → Set API key…** (Windows
   Credential Manager; used from the next run, no restart). Or as a user environment variable, then fully restart
   the window: `setx OPENAI_API_KEY "sk-..."`. A key saved in the window is used before the variable.
2. In `config.toml` → `[profiles.openai]`, check that `model` is the exact model id and the prices match the
   OpenAI pricing page. The cost log uses them. A wrong key or model id stops the run at the first PDF.

## 3. The first device category

The program starts with no category. Either:
- **New category…** (Projects screen) – builds the category's workbook and Library from the client spec and one
  datasheet per brand (see [how it works](how-it-works.md) → The Library), or
- copy a colleague's master workbook into `masters\` and add its `[categories.<name>]` block to `config.toml`
  (the block format is in `config.example.toml`).

Client names that must always be removed before a document goes to the cloud go in `config.toml` → `[redact]
names` (your copy only).

## 4. Local AI (Ollama) – optional

For trying models that run on the laptop. Install Ollama (ollama.com), then `ollama pull qwen3.5:4b` (or another
model). `python run.py models` lists every installed model; any of them can be used for one run with
`--profile local --model <name>` or picked in the window's AI model drop-down. Local models are marked **not
validated**: check their results (Advanced → Compare) before trusting them. Speed, accuracy and which model to
pick: [local models](local-models.md).

## Updating

GitHub Desktop → **Fetch origin** → **Pull**, then close and reopen the window. If `requirements.txt` changed, run
`.\.venv\Scripts\pip install -r requirements.txt` again. Your `config.toml`, masters, inputs and outputs are never
touched by an update – they are not in the repository.

## Problems

[Troubleshooting](troubleshooting.md) first. Then tell the maintainer what you did, what the window said, and the
log file it names (Advanced → Open logs folder).
