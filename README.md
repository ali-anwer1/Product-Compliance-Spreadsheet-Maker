# Compliance Agent

Compares candidate products with a client's requirements and writes the compliance sheet for the sales team.
An AI reads the product datasheets and the client's requirement document; Excel formulas decide what passes; a
person checks what the AI wasn't sure about. Client documents are redacted on this laptop before any cloud AI
sees them.

This page is for **using the window**. More: [setup](docs/setup.md) · [every screen](docs/window-reference.md)
· [limitations – read once](docs/limitations.md) · [troubleshooting](docs/troubleshooting.md) ·
[terminal commands](docs/commands.md) · [how it works](docs/how-it-works.md) · [local AI models](docs/local-models.md) ·
[for developers](docs/developers.md).
All of these are also in the window's **Help** menu.

## The workflow

![Workflow](docs/images/workflow.png)

The numbers are the steps in the window's left-hand list. Most days start at **New project**: the category and its
products are already there.

## Before the first use

1. **Start** the window with the desktop shortcut *Compliance Agent* (installing it once: [setup](docs/setup.md)).
2. **Settings → Set API key…** – paste the OpenAI key once. It is kept in Windows Credential Manager.
3. **Top bar:** the **category** (the type of device) and the **AI model**. *openai* is the normal one. A *local*
   model runs on this laptop and is marked **not validated** – check its results before trusting them.
   Leave **Settings → AI model per task…** alone unless one step needs another model.

## Step by step

### Projects – where every session starts

![Projects](docs/images/01-projects.jpg)

*New project…* for a client request, *Open* (or double-click) to continue one, *New category…* for a new type
of device. The categories table shows whether each Library is reviewed and how many products it has.

### New category – once per type of device

![New category](docs/images/02-new-category.jpg)

Name it, give the client's requirements (a PDF – redacted first – or typed lines) and a few datasheets, then
*Create category and draft the Library*. One AI call drafts the **Library**, the checklist everything is compared on.

### Review → Library – check the draft

![Library](docs/images/03-library.jpg)

The strip at the top says whether the Library is reviewed. Look at the flagged rows: tick **Apply** for a suggested
fix, double-click a row to change it, or **No change needed** if it is right. Check the other rows in Excel (*Open
the Library in Excel*), then **Mark Library reviewed…** – until then no client document can be mapped. The window then
offers a project from the requirements you gave.

### 2 Products – the candidates

![Products](docs/images/04-products.jpg)

*Add datasheets…* (one PDF per model, named after the model, e.g. `BenQ RE7505A.pdf`), then *Import new datasheets*.
Tick **Compare** for the products to rank; filters narrow the list.

### 3 Review → Product specs – values the AI wasn't sure about

![Product specs](docs/images/05-product-specs.jpg)

(In the picture nothing is left to check, so the tables are empty.) Pick a reason group, then double-click a row: **OK** (the value is right), **Fix** (type the right one) or **Not
stated** (the datasheet doesn't give it). The bar at the bottom says what isn't saved yet – *Save decisions to the
master*.

### 1 New project – the client's requirements

![New project](docs/images/06-new-project.jpg)

Project name and Prepared by, then *Choose PDF…* or *Type the requirements myself (no AI)*. A PDF is **redacted on this laptop first**: the
preview opens – answer **Yes only if every client detail is boxed**. The AI then maps the requirements to the Library.

### 3 Review → Client requirements – rows marked CHECK

![Client requirements](docs/images/07-client-requirements.jpg)

(Empty in the picture – no CHECK rows left.) Double-click a row for the form: correct the requirement, the priority, or map it to another attribute. Tick **Done**
for a row that is right as it is. *Save to the client copy*.

### 4 Rank – the result

![Rank](docs/images/08-rank.jpg)

*Rank n selected products*. **Why?** lists each product's misses and the values its datasheet doesn't give (*Copy
not-stated list* – for asking the vendor). *Open client report* is the file you send.

## Everywhere in the window

- **Double-click a row** for a form; clicking a ✎ cell edits it directly.
- **Yellow** = changed, not saved yet. The bar at the bottom of a tab saves or discards.
- Hover a **column heading** for what it means; drag the line between a table and the text below it.
- **Close the workbook in Excel** before a step writes to it – the window says so if you forget.
- The **run log** at the bottom shows what is happening; *Stop* stops between PDFs.
- **Help** (menu bar) opens this guide and the other pages in your browser.
- **Delete…** (Projects) and **Delete selected…** (Products) move things to a bin folder, `outputs\_deleted\` –
  nothing is deleted for good until you empty it.

## Words you will see

| Word | Means |
|---|---|
| Category | One type of device (smartboards, video conferencing …), with its own master workbook and Library. |
| Library | The category's checklist of attributes: how each is compared (*at least*, *at most*, *between*, *must cover*, *Yes / No*, *contains*, *free text*), its unit and default priority. |
| Master | The category's workbook in `masters\`: its products and Library – never a client's requirements. |
| Project / client copy | One client request: a copy of the master with that client's requirements, ranked. |
| Pending | A product value the AI read but the script couldn't confirm – Review → Product specs. |
| CHECK | A client requirement the AI wasn't sure about – Review → Client requirements. |
| Mandatory / Important / Optional | How much a requirement counts. Fewest Mandatory misses rank first. |
| Status | FULLY COMPLIANT · COMPLIANT – n TO CONFIRM · BEST AVAILABLE / PARTIAL – MISSES n MANDATORY · REVIEW n ROWS ([details](docs/how-it-works.md#ranking)). |
| Redacted | The client's PDF with names, addresses and contacts removed on this laptop – the only version a cloud AI sees. |
| No change needed | A Library flag you looked at where the row is right as it is. |

## Advanced

The last item of the step list: compare AI models (read a datasheet with one more model, use another model's
reply for a product, delete a reply), measure their accuracy, see the AI cost, run the tests. Nothing
there is needed for normal work – see [every screen](docs/window-reference.md#advanced).

## How this project was built

This project was developed with the help of an AI coding assistant (Claude, by Anthropic). The author set the
requirements and made the design decisions, and the assistant wrote most of the code, tests and documentation
under that direction. Each change was checked with the automated tests and tried in the window before it was
kept. The reasons behind each decision are recorded in [the changelog](docs/dev-notes/CHANGELOG.md) and the
[handoff notes](docs/dev-notes/HANDOFF_Current.md).

This is separate from the AI the program itself uses to read documents (OpenAI or a local Ollama model, see
[local AI models](docs/local-models.md)).
