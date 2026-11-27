# Every screen

What each screen is for and what its buttons do. The step-by-step guide with pictures is the
[README](../README.md).

## Everywhere

- **Top bar:** the **category** (type of device) and the **AI model**. *openai* is the normal choice. *local* models
  run on this laptop and are **not validated** – check them in Advanced before trusting them. ↻ refreshes the list
  after installing a model. The green tags show the Library state, the number of products and the rows to review.
- **Double-click a row** (or *Edit…*) for a form. Nothing is written until you press the tab's **Save** button.
- **Yellow** = changed, not saved. *Discard changes* drops it.
- Hover a **column heading** for what it means; drag the line under a table for more room.
- **Close the workbook in Excel** before a step writes to it. The window says so, with Retry.
- **Run log** (bottom): what is happening. **Stop** stops between PDFs.

## Projects

The start screen.

- **Product categories:** each category's Library state, products and rows to review. *Open master in Excel* opens
  its master (products and Library). *New category…* starts a new type of device.
- **Open a previous project:** search, sort by clicking a heading. *Open* (or double-click) makes it the current
  project. *Open in Excel*, *Open client report*, *Open folder*.
- **Export redacted PDF…** saves the redacted PDF that went to the AI, with a record of when and to which model.
- **Delete…** moves the project to the bin (`outputs\_deleted\`), with its client PDFs and the AI's saved replies.
  Nothing is deleted for good; `deleted.json` in the bin says where each file came from.

## New category

For a new type of device.

- **A. Name:** the short name and ID prefix are filled in from it.
- **B. Client's requirements:** a PDF (redacted on this laptop first – answer Yes only if every client detail is
  boxed) or typed lines, one requirement per line.
- **C. Product datasheets:** one PDF per model, named after it (`BenQ RE7505A.pdf`).
- **D. Old compliance sheet** (optional): only read on this laptop, to compare names.
- **Create category and draft the Library:** one AI call. The window then opens Review → Library.

## 1 Project & requirements

**New project:** type the project name and Prepared by, then either

- **Choose PDF…** – redacted on this laptop (the preview opens; Yes only if every client detail is boxed), then the
  AI maps the requirements to the Library; or
- **Type the requirements myself (no AI)** – *+ Add requirement*, pick the attribute (type a few letters to narrow
  the list), type the requirement. The text under the table shows the rule, unit and an example.

**With a project open:** its requirements. *Export requirements…* saves them as a plain Excel file. A typed project
can be edited here (*Edit requirements*); a PDF project is corrected on Review → Client requirements.

## 2 Products

- **Tick** the products to compare – Rank uses only these. The ticks are kept per project.
- **Filters:** model, brand, or any Library attribute (e.g. *Screen size at least 75*).
- **Add datasheets…** copies PDFs into the category's folder; **Import new datasheets** reads them with the AI
  (a Yes/No shows the time and cost first).
- **Delete selected…** – select rows with Ctrl / Shift-click (not the tick). Their rows leave the master (a copy is
  kept in `masters\history\`) and their datasheets go to the bin.
- Double-click a product to open its datasheet. **Open master in Excel** opens the category's master.

## 3 Review

Three tabs. Each saves with its own button.

**Product specs** – values the AI read but the script couldn't confirm. Pick a reason group, then decide each row:
**OK** (right), **Fix** (type the right value) or **Not stated** (the datasheet doesn't give it). Select several
rows for *OK* / *Not stated* at once. *Open datasheet* shows the PDF. *Save decisions to the master*.

**Client requirements** – the open project's rows marked CHECK. The form corrects the requirement, *Up to*
(ranges only), the priority, or maps the row to another attribute. Tick **Done** for a row that is right.
*Save to the client copy*, then rank again.

**Library** – the checklist everything is compared on.
- The strip at the top says whether it is reviewed. **Mark Library reviewed…** once every row is checked (flagged
  ones here, the rest in Excel). Client documents can't be mapped before that.
- Flagged rows: tick **Apply** to use the suggested fix, double-click to edit the row, or **No change needed** if
  it is right (the row is then hidden while its flag stays the same).
- *Apply ticked fixes* writes them (no AI call). *Check the Library again* re-runs the checks.

## 4 Rank

- **Top** (how many go into the client report, 2–10) and **Rank order** (*Mandatory first* or *Score first*).
- **Rank n selected products.** If the master changed since the copy was made, the copy is refreshed first
  (a tick box says so; your requirements, picks and settings are kept).
- The table: score, status, Mandatory misses, values not stated. ★ = in the client report.
- **Why?** for the selected product: what it misses and what its datasheet doesn't say. *Copy not-stated list*
  for asking the vendor.
- *Open in Excel*, *Open client report* (the file you send), *Open full ranking (CSV)*.

## Advanced

Not needed for normal work.

- **A. Compare AI models:** *Compare* puts every saved reply for a product side by side in an Excel workbook
  (differences first, in orange). **Add a model** reads the datasheet with one more model first (an AI call,
  nothing written to the master). The table lists the saved replies (✓ = the master's values came from it):
  **Use for the master…** puts that reply's values into the master instead (no AI call; a copy of the master is
  kept first; rows you set to OK stay OK where the value is the same, changed values need checking again).
  **Delete reply…** moves that model's saved reply to the bin – the master is not touched.
- **B. Accuracy:** *Start golden file* (type the right values in Excel), then *Score every model* –
  see [measuring the AI](how-it-works.md#measuring-the-ai).
- **C. AI cost:** calls and cost per month and model.
- **D. Tools:** *Run the tests*; show the test (mock) model; open the logs, `config.toml` or the project folder;
  move old run logs to the bin; *Open the bin*.

## Menus

- **Settings → Set API key…** – the OpenAI key, kept in Windows Credential Manager (not in any file).
- **Settings → AI model per task…** – leave on "Same as the top bar" unless one task needs another model:
  product data, client requirements, Library draft; and an optional **local** model that helps redaction find names.
- **Help** – these pages in your browser.
