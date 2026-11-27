# Local AI models – speed and accuracy

How fast and how accurate the local (Ollama) models are at reading datasheets, what was tried on 26–27 Nov 2026,
and what could still make them faster. The cloud model (*openai*) stays the normal choice. Local models are
**not validated**: check their results before trusting them.

## The short answer

- **A datasheet takes 3.5–5 minutes** with a local model on the test laptop (Ryzen 7 8840U, its iGPU, 16 GB),
  against ~35 s in the cloud.
- **80–85 % of that time is the model writing its reply**, at 13 tokens/s (qwen3.5:4b) or 20 tokens/s
  (gemma4:e4b). Reading the prompt takes 25–45 s (~240 tokens/s). Loading the model takes 10–20 s, but only when
  Ollama had unloaded it (after 5 idle minutes).
- **gemma4:e4b is ~25 % faster than qwen3.5:4b at about the same accuracy** on the two datasheets tested. It is the
  best local choice found so far for reading datasheets (*Settings → AI model per task…* → the datasheet step).
  It needs 6.1 GB of memory against qwen's 3.1 GB.
- Prompt and reply-format changes moved the numbers by a few values either way, never clearly better. The current
  format (slim rows, D81) stays.

## How to measure (Advanced → Compare)

1. Pick the product, then **Add a model** → **Read and compare**. Products with a cloud reply are scored against
   it: **Same** / **Missed** / **Different**, **Found where the cloud didn't** (extra), and **Differences that would
   go in as Auto** (unchecked – the ones that matter most, because nobody is asked to look at them).
2. **Time split (Ollama)** (new 27 Nov) shows where the seconds went: *load* (starting the model), *read* (the
   prompt), *write* (the reply), with tokens per second.
3. To read again with a model that already has a saved reply, move that reply from `cache\local\specs\` to
   `_archive\` first. The saved reply is keyed by the prompt, so after a prompt change the model reads again
   automatically.

The cloud reply is a guide, not the truth. Checked on 27 Nov, the same cloud model given the extracted text
instead of the PDF agreed on 42 of 44 (Hisense) and 34 of 35 (Promethean) values. So the reference is steady, but
it also left out values it could have stated: the text route found 2 and 10 more. Some local "extras" are real
values. For a real truth, use the golden files (below).

## Results (Hisense 75WE3FE: 44 cloud values · Promethean ActivPanel 10 Premium: 35)

| Change | Model | Hisense: s · same · missed · extra · unchecked | Promethean: s · same · missed · extra · unchecked | Kept? |
|---|---|---|---|---|
| Slim rows (current, 26 Nov) | qwen3.5:4b | 272 · 39 · 2 · 13 · 1 | 298 · 24 · 4 · 20 · 9 | **yes** |
| Slim rows | gemma4:e4b | 195 · 38 · 3 · 23 · 4 | 223 · 23 · 3 · 2 · 5 | **best speed** |
| Quote before value, Not stated rows as their own shape | qwen3.5:4b | 295 · 36 · 2 · 26 · 7 | 294 · 28 · 0 · 7 · 5 | no – mixed, slower |
| Short quotes (3–8 words) | qwen3.5:4b | 265 · 42 · 1 · 23 · 4 | 275 · 24 · 4 · 31 · 8 | no – 7 / 16 quotes not found |
| Repeated lines sent once | qwen3.5:4b | – | 307 · 24 · 4 · 18 · 9 | no – only 10 % fewer input tokens |
| Rows only for values found (26 Nov) | qwen3.5:4b | 142 · 27 · 16 · 7 · 3 | – | no – skipped whole groups |
| Rows as lists (26 Nov) | qwen3.5:4b | 238 · 36 · 5 · 24 · 0 | – | no – positions mixed up |
| Library in 4 calls (26 Nov) | qwen3.5:4b | 327 · 38 · 4 · 18 · 4 | – | no – slower |
| Skip attributes whose keywords aren't in the text (measured, not built) | – | 17 skipped, 0 cloud values lost | 29 skipped, 4 lost | no – loses real values |

Notes:
- One reading per change and product. The same model gives the same reply to the same prompt, but any change to
  the prompt reshuffles a few values, so differences of ±3 are noise. Only judge a change by both products together.
- *Keyword skip* would have shortened the reply by at most ~8 %. It lost Promethean values that the datasheet
  words differently from the Library keywords ("Soundbar", "USB-A 3.2 Gen 1", "Vellum Touch").

## What could still make it faster – in order of expected gain

1. **gemma4:e4b for datasheets.** Measured: ~25 % faster, same accuracy. Confirm on one more product (Compare)
   before relying on it, then pick it under *Settings → AI model per task…* for the datasheet step only. Other
   steps (client mapping, redaction with `--llm`) were not tested with it.
2. **Two Ollama settings** (not yet tested – needs Ollama restarted with them). In Windows: *Edit environment
   variables for your account* → New: `OLLAMA_FLASH_ATTENTION` = `1` and `OLLAMA_KV_CACHE_TYPE` = `q8_0`. Then quit
   Ollama from the tray and start it again, and re-read one datasheet in Compare. Expected: 0–15 % faster writing.
   Remove the two variables if the write tokens/s don't go up, or if accuracy drops.
3. **Read several datasheets in one go.** The rules and the Library (~4,500 tokens) come before the datasheet in
   every prompt. Ollama reuses that part when the next datasheet follows straight away, so the read time
   should drop by ~15–20 s per datasheet after the first. Check the *read* seconds in the run log.
4. **Keep the model loaded between runs:** environment variable `OLLAMA_KEEP_ALIVE` = `30m` (default 5 minutes).
   Saves the 10–20 s load on the first datasheet after a pause; the memory stays taken meanwhile.
5. **Keep Ollama up to date and on the iGPU.** `ollama ps` should say *100% GPU*. Newer Ollama versions keep
   speeding up the AMD (Vulkan) path. In the BIOS, a larger iGPU memory share (UMA frame buffer) can help if
   `ollama ps` ever shows part of the model on the CPU.
6. **A smaller variant of the same model** (e.g. a `q4_0` tag, where the model page offers one) – often 10–20 %
   faster to write, sometimes less accurate. Test with Compare like any other model.
7. **Two halves in parallel** (`OLLAMA_NUM_PARALLEL` = `2` plus code that sends two half-Libraries at once). Not
   built: the same split done one after the other (26 Nov) was slower and less accurate, and the iGPU is limited by
   memory speed, so the gain is uncertain. Worth a try only after 2.

Not worth trying again: shorter reply formats (lists, found-values-only, short quotes – each saved little and lost
values), and dropping the quote when the value is in the text (it would reopen decision 11: every value needs a
verbatim quote).

## Accuracy: golden files (a real truth to score against)

Drafts for both test products are in `inputs\golden\smartboard\`. *Expected* is the cloud's value. *Note* says
"all four AI replies agree" (cloud PDF, cloud text, qwen, gemma), or **CHECK** with what the others said.
Hisense has 35 rows to check, Promethean 47. Open each in Excel, check the CHECK rows against the datasheet and
correct *Expected*, glance over the rest, type **Y** in *Checked* for every row you checked, and save as *CSV UTF-8*.
Then **Advanced → Score every model** scores every saved reply against your values. Rows without Y are left out.
