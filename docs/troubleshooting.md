# Troubleshooting

| Message | Fix |
|---|---|
| `Python 3.11 or newer is needed` | Activate the venv: `.\.venv\Scripts\Activate.ps1`. |
| `No device category is set up yet` / `isn't set up` | Add a `[categories.<name>]` block (Adding a device category). |
| `THE LIBRARY OF THIS WORKBOOK HAS NOT BEEN REVIEWED` | Check every Library row, then set Library E1 to `Yes`. |
| `format differs from the master template` | Someone changed formulas in this master. Compare it with the template. |
| `looks open in Excel` | Close the workbook (and any `~$` file left by a crash). |
| `The Library sheet … is empty` | Fill the Library first. |
| `almost no text could be extracted` / `page(s) … have almost no text` | Scanned pages. Re-export from the original so the text is selectable, or add those requirements by hand. |
| `OpenAI refused the API key` / `No API key` | Create a new key and set it: window → Settings → Set API key… (or `setx OPENAI_API_KEY`, then restart). |
| `check the model id in config.toml` | `model` in config.toml, or the key's project has no access to that model. |
| `sends client documents to openai` | Set `[client] cloud_ok = true` once redaction is your process. |
| `Nothing new to map` | Every PDF already has a client copy: `run.py client "<PDF name>"` or `--all`. |
| `Could not reach Ollama` / `HTTP 404` | Start Ollama / `ollama pull <tag>`. |
| Many `Not returned by AI` rows | The model ran out of context or gave up. Try the cloud profile. |
| `wrong attribute? … none of the keywords` on a correct row | Add the datasheet's wording to Library column H. |
| `NOT written … still in the text` (redact) | Redact that item by hand, or add a shorter form to `[redact] names`. |
