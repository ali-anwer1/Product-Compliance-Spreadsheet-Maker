# How it works

The rules behind the results – read this to understand or check what the program decided. Using the window:
[README](../README.md). Commands: [commands.md](commands.md). Code: [developers.md](developers.md).

## The idea

- **The AI only reads.** It pulls values out of datasheets and maps a client's requirements to a checklist.
- **Excel decides.** Formulas in the workbook compare every product with every requirement; ranking uses the
  same rules.
- **A person checks** whatever the script couldn't confirm. Every AI value comes with a quote from the
  document, and a value whose quote isn't in the PDF is held back for review.
- **Client documents are redacted on this laptop** before any cloud AI sees them.

## The workbooks

| Workbook | Where | Holds |
|---|---|---|
| Template | `masters\template\` | The format only – sheets, formulas, prompts. Never filled in. |
| Master (one per category) | `masters\` | The **Library** and the **products**. Never a client's requirements. |
| Client copy (one per project) | `outputs\clients\<category>\<project>\` | A copy of the master plus that client's requirements and the ranking. |
| Client report | next to the client copy | Values only – Summary, Compliance, How it was evaluated. **The file you send.** |

Before every change to a master, the old version is saved in `masters\history\` (the last 10 are kept – copy
one back to undo).

## The Library

One row per attribute the category is compared on (e.g. *Screen size, inch, at least*). Each row has:

- an **ID** (`SB-A01`) – numbered by the script, never changed once projects use it;
- a **check type** – how a product is compared (below);
- a **unit** and a **default priority** (Mandatory / Important / Optional);
- **keywords** – words a correct quote should contain (`pick*; mic*`); **exclude** words that point to a
  different attribute; an optional **mapping** for ranked values (`Wi-Fi 6E=6.5; 802.11ax=6`).

A new category's Library is drafted by the AI from a client document and a few datasheets, then **checked by a
person** row by row. The script flags what it can spot – a "higher is better" that should be "lower is better",
a number without a unit, vague keywords, a row whose evidence it can't find in the documents. Until someone marks
the Library reviewed, every status reads `LIBRARY NOT REVIEWED` and no client document can be mapped.

Keep keywords specific: `card` lets "SIM card" pass for a microSD attribute.

## Check types

| Check | Means | Product passes when |
|---|---|---|
| MIN | at least (higher is better) | its number ≥ the requirement |
| MAX | at most (lower is better) | its number ≤ the requirement |
| RANGE | between two limits | its number is inside them |
| COVERS | must cover a range (voltage, temperature) | its range includes the client's, e.g. `100 to 240` V |
| YESNO | has it or not | Yes |
| CONTAINS | text | it contains the client's text (else a person decides) |
| MANUAL | anything else | a person decides (Override) |

Results: EXCEEDS, MEETS, FAILS, NOT STATED, or REVIEW (a person must pick).

## Reading datasheets (Import)

One AI call per datasheet. A value is marked **Pending** – to be checked on Review → Product specs – when:

- its **quote isn't in the PDF**, or doesn't contain the number (the main guard against invented values);
- the quote doesn't contain one of the attribute's **keywords**, or contains an exclude word (wrong attribute?);
- a number field didn't get a number, or a Yes / No field something else;
- the AI says it converted, inferred or assumed the value, or it came from a web search;
- it is *Not stated* but the datasheet mentions the attribute's keywords (a value the AI may have missed).

A value whose own quote says it is *implied*, *assumed* or *not explicitly stated* – and isn't in the PDF – is read as
Not stated (Source: "AI value dropped …"), then checked like any Not stated.

Everything else is **Auto**. A person sets checked rows to **OK**. Numbers are cleaned first: `3,000:1` → 3000,
`≥ 50,000 hours` → 50000, `4K` → 2160 (vertical lines).

A product sold in several versions (8 / 16 GB) is compared at its best configuration, marked **Auto (config)**.

A product already in the master is skipped. To read it again, delete it on Products first.

## Mapping a client's requirements

One AI call maps the redacted document to the Library. A row is marked **CHECK** – to be checked on Review →
Client requirements – when:

- the client's wording quoted by the AI **isn't in the document** (an invented requirement?);
- the number isn't in the wording (`Octa-core` counts as 8, `2 × 20 W` as 40);
- the AI wasn't sure (confidence Medium / Low), or the wording doesn't fit the attribute's keywords;
- the priority contradicts the wording ("optional" but Mandatory, "must" but not);
- a value doesn't fit the check type.

Lines that look like requirements but weren't mapped are listed in the run's review file. A product the client
names is written as the reference model only on an exact name match.

## Ranking

No AI call. Every ticked product is scored with the same rules as the Compliance sheet: each result times the
priority weight (Settings sheet). *Not stated* scores 0.25, so a gap in a datasheet isn't treated like a fail.

| Rank order | Sorts by |
|---|---|
| Mandatory first (default) | fewest Mandatory fails → higher score → fewer not stated |
| Score first | higher score → fewest Mandatory fails → fewer not stated |

The top N go into the client report. **Status**, first that applies:

| Status | Means |
|---|---|
| `LIBRARY NOT REVIEWED` | the Library isn't marked reviewed |
| `UNREVIEWED SPECS (n)` | n of the product's values are still Pending |
| `BEST AVAILABLE – MISSES n MANDATORY` | misses n Mandatory items, and no product compared misses fewer |
| `PARTIAL – MISSES n MANDATORY` | misses n; another product misses fewer |
| `REVIEW n ROWS` | n results need a person (Override) |
| `COMPLIANT – n TO CONFIRM` | meets every stated Mandatory item; n aren't stated in its datasheet |
| `FULLY COMPLIANT` | meets every Mandatory item, all stated |

## Redaction

Before a client PDF goes to a cloud AI, the program removes on this laptop:

- emails, websites, phone numbers, IC and reference numbers, addresses, postcodes;
- company and agency names, titled names (Encik, Dr., bin / binti);
- the names listed in `config.toml` → `[redact] names`; optionally names a **local** AI finds;
- every image, the metadata, links, comments and attachments.

Product names and brands are never removed. You see a preview with every removal boxed and answer Yes only if
every client detail is covered. The redacted file is checked again before it is written; if anything is left, it
isn't written. The AI never sees the file name.

## Measuring the AI

- **Compare** (Advanced): one product's replies from several models side by side, with each model's time and how
  close it came to the cloud model's reply: the same, missed, different, found where the cloud found nothing, and how
  many of those differences would have gone in as Auto. The cloud model can be wrong too – a guide, not the truth.
- **Local models write short rows:** every attribute still, but a Not stated one is just its ID, and a found value has
  only the page number (Source shows *Page 2*, not the section) and its quote. About a fifth faster, and on the test
  datasheet also more accurate than the full rows. Cloud models write the full rows.
- **Accuracy (eval):** type the right values for a few datasheets once (a *golden file*), then score every model
  against them: correct, wrong, missed, invented – and how many wrong values slipped through as Auto.
  3–4 datasheets per category is enough to start. Score again after changing the model or the prompts.

## Files and folders

```
inputs\datasheets\<category>\     product datasheets (brand subfolders allowed)
inputs\client_docs\<category>\    redacted client PDFs; originals in incoming\
inputs\golden\<category>\         hand-checked values for accuracy
masters\                           one master per category; history\, template\
outputs\clients\<category>\       client copies and reports, one folder per project
outputs\logs\                      one folder per run (review files), usage.csv (AI cost)
outputs\_deleted\                  the bin
cache\                             saved AI replies – running a step again is free
```
