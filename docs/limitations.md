# Limitations – what the program is not for

Read this before relying on a result. The program saves time in preparing a compliance sheet. A person still
decides, checks and signs off.

## It is not a decision maker

- **The ranking is not a recommendation to buy.** It counts how well each product meets the client's written
  requirements, using the scores and weights in the client copy's Settings sheet. Price, delivery time,
  availability, support quality and the relationship with the vendor are **not part of it**.
- **A person must review every result** before it goes to a client. Review → Product specs (Pending values),
  Review → Client requirements (CHECK rows) and the Library check exist because the AI can be wrong. The program
  reduces the number of rows to check; it never makes them unnecessary.
- **It does not certify compliance.** "FULLY COMPLIANT" means every Mandatory requirement is met by what the
  datasheet states. It is not a legal or regulatory statement, and not a guarantee about the product itself.

## Where the AI can be wrong

- **Wrong or invented values.** The AI may misread a datasheet, take a value from the wrong line, or (worst) make
  one up. Every value must come with a quote that is found in the PDF, which catches most made-up values – but
  not all wrong ones. A local model (qwen3.5:4b, October 2026) invented about 55 values in three datasheets.
- **Wrong attribute.** A real value can be put under the wrong Library row (e.g. a USB-C count under USB-A). The
  keyword checks catch this only as well as the Library's keywords are written.
- **Local models are "not validated".** Use them for testing. Trust one only after Advanced → Accuracy (eval) shows it
  works for your category.
- **Client requirements can be misread.** Each mapped requirement keeps the client's exact words, which must be found
  in the document. Mapping to the wrong attribute or an unclear number is marked CHECK – but a confident wrong
  mapping is possible. Read the requirements on step 1 before ranking.

- **Compare and eval check product data only.** They measure how well a model reads datasheets. Nothing measures
  how well a model maps a client's requirements – if Settings → AI model per task gives *Client requirements* a
  local model, check every CHECK row and a sample of the others by hand.

## What it can only read

- **Text PDFs only.** Scanned pages (pictures of text) have nothing to read: their requirements or specs are missed.
  The program warns about pages with almost no text; scan them through OCR first, or type the requirements.
- **One product per datasheet, the file name is the model name.** Brochures covering a whole range, or a datasheet
  that only says "see the full manual", give few values. A product sold in several versions is compared at its best
  configuration unless the file name names one.
- **Only what the datasheet says.** "Not stated" means the datasheet doesn't give it – not that the product lacks it.
  The program never fills a value from the AI's general knowledge.
- **Numbers it leaves to a person:** values with a scale word ("1.07 billion colours"), a unit other than the
  Library's ("95,000 g" where the Library uses kg), comma lists ("64,128 GB"), and several ranges in one line.

## Privacy and redaction

- **Redaction looks for patterns** (names with titles, addresses, phone numbers, e-mails, reference numbers, the
  names in `config.toml`). It can miss a name written in an unusual way. **The preview is the safeguard: answer
  Yes only when every client detail is boxed.**
- Requirements you **type** are sent as typed – never type the client's name, address or contacts.
- Whether redacted client documents may go to a cloud AI at all is your company's decision. Export redacted PDF keeps
  a record of what was sent, when and to which model.

## Practical limits

- **Windows only** for the window; Excel must be closed while a step writes to a workbook; one run at a time.
- **Per category:** at most 150 Library attributes and 200 client requirement rows; up to 10 products in one
  compliance sheet (the ranking itself compares every ticked product).
- **A Library attribute added after products were imported** has no value for those products (they can't be
  imported again without deleting them first).
- **Local models on this laptop (16 GB RAM)** are limited to about 8B parameters; bigger ones are marked "may not
  fit" and may be very slow.
- **Costs** are worked out from the prices in `config.toml` – check them against the provider's price list.
- **Not meant for:** services or software licences (the Library describes devices), tenders that are only drawings
  or scanned forms, or sending anything to a client without a person's review.
