# Terminal commands

Everything the window does can also be run from a terminal. Open PowerShell in the project folder and activate
the environment once:

```powershell
.\.venv\Scripts\Activate.ps1
```

Every command takes `--category <name>` (default: the one in `config.toml`). Close the workbook in Excel first.

## A client request, start to finish

| Step | Command |
|---|---|
| 1. Read new datasheets into the master | `python run.py specs` |
| 2. Redact the client's PDF (in `incoming\`) | `python run.py redact` |
| 3. Map the requirements (new client copy) | `python run.py client` |
| 4. Rank, top 5 into the client report | `python run.py rank --top 5` |
| 5. Client report again after editing row 3 | `python run.py report` |

Check the review files between steps (Product specs Pending rows, CHECK rows) – see [how it works](how-it-works.md).

## Products

| Command | Does |
|---|---|
| `python run.py specs` | Reads new datasheets into the master (history copy first) |
| `python run.py specs --dry-run` | Same, but writes only the reports |
| `python run.py specs --verify` | Adds a second, small AI check per datasheet |
| `python run.py specs --web` | Adds an official-source web search (cloud, extra cost) |
| `python run.py specs --move-processed` | Moves imported PDFs to `processed\` |

## Client requirements

| Command | Does |
|---|---|
| `python run.py redact` | Redacts every PDF in `incoming\` (always asks first) |
| `python run.py redact "<PDF name>"` | Just that PDF |
| `python run.py redact --llm` | A local AI also looks for names |
| `python run.py client` | Maps every redacted PDF that has no client copy yet |
| `python run.py client "<PDF name>"` | Maps that PDF again (free – the saved reply is reused) |
| `python run.py rank --top 8` | Ranks the newest client copy, top 8 (2–10) |
| `python run.py rank --models "A; B"` | Ranks only these products |
| `python run.py report` | Writes the client report again |

## Categories and the Library

| Command | Does |
|---|---|
| `python run.py new-category <name>` | Drafts a new category's master and Library (one AI call) |
| `python run.py new-category <name> --dry-run` | Draft and checks only, nothing written |
| `python run.py library` | Re-checks the Library: flags and suggested fixes |
| `python run.py library --apply` | Applies the fixes marked Apply? = Yes |
| `python run.py library --suggest-keywords` | Asks the AI for better keywords (one call) |

## AI models and accuracy

| Command | Does |
|---|---|
| `python run.py models` | Lists the models you can choose (installed local + cloud) |
| `python run.py specs --profile local --model qwen3:8b` | One run with another model |
| `python run.py compare "<product>"` | Workbook comparing every saved reply for a product |
| `python run.py compare "<product>" --with "openai/gpt-6-luna; local/qwen3:8b"` | Only these models |
| `python run.py specs --dry-run --reread --only "<product>" --profile local --model qwen3:8b` | Reads an imported product with another model, for compare (nothing written) |
| `python run.py eval --init "<product>"` | Starts a golden file (type the right values) |
| `python run.py eval` | Scores every model against the golden files |

## Options

| Option | Means |
|---|---|
| `--profile <name>` / `--model <name>` | Which AI to use for this run |
| `--refresh` | Ignore saved replies and call the AI again |
| `--in <folder>` / `--workbook <file>` | Another input folder / workbook |
| `--dry-run` | Reports only |

Running a step again is free: AI replies are saved per PDF and prompt (`cache\`).

## Tests

```powershell
python run.py test        # every test, one line per file (-v for full output)
```

No AI calls, no real data needed – the tests make their own PDFs and replies. Details: [developers.md](developers.md).
