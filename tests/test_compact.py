"""26 Nov: short replies for local models and the "matches the cloud" score.

  prompts: the compact prompt replaces the JSON shape and adds the SHORT ROWS rules (still a row for every
  attribute – 26 Nov 15:44); the compact schema: id + value required, page (a number), quote and options optional. common.compact_output: on
  for Ollama profiles, off for cloud ones, `compact = false` turns it off. validate: a compact reply's missing
  attributes are Not stated (checked like any Not stated – no "not returned by AI"), page → "Page N", quotes
  still checked. specs with a compact mock reply end to end. compare: time, tokens written and the agreement
  with the cloud model's reply (same / missed / different / extra / unchecked) in the log and the workbook.

  python tests\\test_compact.py
"""
import json
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from helpers import ALPHA_REPLY, Checks, make_category  # noqa: E402

import api  # noqa: E402
from test_stage7c import QuietUI  # noqa: E402

ALPHA = "TEST Alpha 100"
# what a local model writes in short form: page numbers; Not stated as id + value only (TS-B01); TS-E01 left out
COMPACT_ALPHA = json.dumps({"model": ALPHA, "brand": "TEST", "configuration": "", "rows": [
    {"id": "TS-A01", "value": "10.1", "page": 1, "quote": "Display: 10.1 inch"},
    {"id": "TS-A02", "value": "1.2", "page": 1, "quote": "Weight: 1.2 kg"},
    {"id": "TS-B01", "value": "Not stated"},
    {"id": "TS-C01", "value": "-20", "page": 1, "quote": "Operating temperature: -20 °C to 60 °C"},
    {"id": "TS-D01", "value": "Android 15", "page": 1, "quote": "Android 15"},   # wrong – and its quote isn't there
]})


def part_prompt(ok, p):
    import openpyxl
    from common import compact_output
    from prompts import COMPACT_RULES, build_specs_prompt, specs_schema
    wb = openpyxl.load_workbook(p["master"])
    full, short = build_specs_prompt(wb, ALPHA, True), build_specs_prompt(wb, ALPHA, True, compact=True)
    ok("full prompt unchanged: a row for every attribute, no short-output rules",
       "SHORT ROWS" not in full and '"source"' in full)
    ok("short prompt: the SHORT ROWS rules before the attribute list; still a row for every attribute",
       COMPACT_RULES[1] in short and short.index("SHORT ROWS") < short.index("ATTRIBUTE LIST")
       and "one row for EVERY attribute" in short)
    ok("short prompt: the JSON shape has page, not source", '"page": <page number>' in short and '"source"' not in short)
    ok("short prompt: the attribute list is still all there",
       all(a in short for a in ("TS-A01", "TS-B01", "TS-E01")))
    s = specs_schema(["TS-A01"], compact=True)["properties"]["rows"]["items"]
    ok("short schema: id and value required; page (a number), quote, options optional",
       s["required"] == ["id", "value"] and s["properties"]["page"]["type"] == "integer"
       and "options" in s["properties"] and "source" not in s["properties"])
    ok("short output: on for Ollama, off for cloud, `compact = false` turns it off",
       compact_output({"provider": "ollama"}) and not compact_output({"provider": "openai"})
       and not compact_output({"provider": "ollama", "compact": False}) and compact_output({"provider": "mock",
                                                                                            "compact": True}))


def part_validate(ok, p):
    import openpyxl
    from extract import pdf_texts
    from prompts import read_library
    from validate import DocText, validate
    wb = openpyxl.load_workbook(p["master"])
    _, lib = read_library(wb)
    doc = DocText(pdf_texts(p["datasheets"] / f"{ALPHA}.pdf"))
    res = validate(ALPHA, json.loads(COMPACT_ALPHA), lib, doc=doc)
    rows = {r.id: r for r in res.rows}
    ok("every Library attribute gets a row", len(res.rows) == len(lib) and not res.missing, (len(res.rows), res.missing))
    ok("page → Source 'Page 1'", rows["TS-A01"].source == "Page 1" and rows["TS-A01"].review == "Auto",
       (rows["TS-A01"].source, rows["TS-A01"].review))
    e = rows["TS-E01"]
    ok("left out = Not stated, checked like any Not stated (the datasheet mentions battery → a hint, Pending)",
       e.value == "Not stated" and e.review == "Pending" and any("mentions" in x for x in e.reasons)
       and not any("not returned" in x for x in e.reasons), (e.value, e.review, e.reasons))
    b = rows["TS-B01"]
    ok("a slim Not stated row (id + value): Not stated, no source", b.value == "Not stated" and b.source == ""
       and not any("not returned" in x for x in b.reasons), (b.value, b.source, b.reasons))
    ok("quotes still checked: an invented one goes to Pending", rows["TS-D01"].review == "Pending"
       and any("quote" in x for x in rows["TS-D01"].reasons), rows["TS-D01"].reasons)
    from validate import HEDGED_SOURCE
    hedged = json.dumps({"model": ALPHA, "brand": "TEST", "configuration": "", "rows": [
        {"id": "TS-B01", "value": "Yes", "page": 1, "quote": "Wi-Fi implied by the wireless module"},
        {"id": "TS-A02", "value": "1.2", "page": 1, "quote": "Weight: 1.2 kg"}]})
    h = {r.id: r for r in validate(ALPHA, json.loads(hedged), lib, doc=doc).rows}
    ok("a value whose own quote says 'implied' (and isn't in the PDF) is read as Not stated, with a note",
       h["TS-B01"].value == "Not stated" and h["TS-B01"].source == HEDGED_SOURCE
       and not any("quote not found" in x for x in h["TS-B01"].reasons), (h["TS-B01"].value, h["TS-B01"].reasons))
    ok("…an ordinary value next to it is untouched", h["TS-A02"].value in (1.2, "1.2") and h["TS-A02"].review == "Auto",
       (h["TS-A02"].value, h["TS-A02"].review))
    full = validate(ALPHA, json.loads(ALPHA_REPLY), lib, doc=doc)
    ok("a full reply is read as before", all(r.source == "p.1" for r in full.rows if r.value != "Not stated"))


def part_specs_and_compare(ok, p, cfg):
    from common import folder
    (p["mock"] / f"{ALPHA}.json").write_text(COMPACT_ALPHA, encoding="utf-8")
    ui = QuietUI()
    api.run("specs", ui=ui, cfg=cfg)
    text = "\n".join(ui.msgs)
    ok("specs: the log says short output", "short output" in text, text[:400])
    ex = next((folder(cfg, "logs")).rglob("*_prompt_example.txt"), None)
    ok("specs: the prompt sent had the short-rows rules", ex and "SHORT ROWS" in ex.read_text(encoding="utf-8"))
    from workbook import SpecDB
    db = SpecDB(p["master"])
    got = {(m, i): (v, s) for m, i, v, s in zip(db.specs.values("Model"), db.specs.values("ID"),
                                                db.specs.values("Value"), db.specs.values("Source")) if m == ALPHA}
    ok("specs: every attribute in the master, the left-out one Not stated", len(got) == 6
       and got[(ALPHA, "TS-E01")][0] == "Not stated" and got[(ALPHA, "TS-A01")][1] == "Page 1", got)

    # the cloud's reply for the same datasheet (a cache file – no call), then compare
    cf = folder(cfg, "cache") / "cloudtest" / "specs" / f"{ALPHA}__000000000000__cloud001.json"
    cf.parent.mkdir(parents=True, exist_ok=True)
    cf.write_text(json.dumps({"profile": "cloudtest", "model": "cloud-x", "raw": ALPHA_REPLY, "seconds": 30,
                              "output_tokens": 900}), encoding="utf-8")
    for f in (folder(cfg, "cache") / "mock" / "specs").glob(f"{ALPHA}__*.json"):
        d = json.loads(f.read_text(encoding="utf-8"))
        f.write_text(json.dumps({**d, "seconds": 120.4, "output_tokens": 400}), encoding="utf-8")
    ui = QuietUI()
    res = api.run("compare", ui=ui, cfg=cfg, model=ALPHA)
    text = "\n".join(ui.msgs)
    st = res.value["stats"]
    loc = next(v for k, v in st.items() if k.startswith("mock"))
    ok("compare: the cloud reply is the reference", res.value["reference"] == "cloudtest cloud-x", res.value["reference"])
    ok("compare: same 3 of 6, 2 missed (Wi-Fi, battery), 1 different (Android 15 – Pending, so 0 unchecked)",
       (loc["cloud_found"], loc["same"], loc["missed"], loc["different"], loc["extra"], loc["unchecked"])
       == (6, 3, 2, 1, 0, 0), loc)
    ok("compare: the log line per model – time, tokens, agreement",
       "120 s, 400 tokens written" in text and "3 of 6 the same" in text, text)
    import openpyxl
    wb = openpyxl.load_workbook(res.file("compare"), read_only=True)
    head = [v for row in wb["Compare"].iter_rows(min_row=5, max_row=5, values_only=True) for v in row if v]
    ok("compare workbook: the new columns", "Seconds" in head and "Same as cloudtest cloud-x" in head
       and "Differences that would go in as Auto" in head, head)
    wb.close()


def part_agreement(ok):
    from specs_cmd import cloud_agreement
    from validate import SpecRow

    def r(i, v, review="Auto"):
        return SpecRow(model="m", id=i, value=v, source="", review=review, reasons=[])
    ref = {"A": r("A", 75), "B": r("B", "Yes"), "C": r("C", "Not stated"), "D": r("D", 8)}
    mine = {"A": r("A", 75.0), "B": r("B", "Not stated"), "C": r("C", "Yes"), "D": r("D", 16, "Pending")}
    ok("agreement: 75 = 75.0; missed; extra (Auto → unchecked); a Pending difference isn't unchecked",
       cloud_agreement(mine, ref) == dict(cloud_found=3, same=1, missed=1, different=1, extra=1, unchecked=1),
       cloud_agreement(mine, ref))
    ok("agreement: a range with or without its unit letter counts as the same",
       cloud_agreement({"V": r("V", "100 to 240")}, {"V": r("V", "100 to 240 V")})["same"] == 1)


def part_timing(ok):
    """27 Nov: Ollama's split of the time (load / read the prompt / write) – read, shown, saved in the cache."""
    import tempfile as tf
    from common import cache_load, cache_save
    from providers import Reply, ollama_timing, timing_text
    t = ollama_timing({"load_duration": 2_100_000_000, "prompt_eval_duration": 30_000_000_000,
                       "eval_duration": 240_000_000_000})
    ok("timing: nanoseconds → seconds", t == {"load": 2.1, "read": 30.0, "write": 240.0}, t)
    ok("timing: none given → {}", ollama_timing({}) == {})
    txt = timing_text(t, 6000, 3000)
    ok("timing text: seconds and tokens per second",
       txt == "load 2 s, read 30 s (200.0 tokens/s), write 240 s (12.5 tokens/s)", txt)
    ok("timing text: nothing known → ''", timing_text({}) == "")
    with tf.TemporaryDirectory() as td:
        f = Path(td) / "x.json"
        cache_save(f, Reply(raw="{}", timing=t), {})
        ok("timing: saved in the cache and read back", cache_load(f).timing == t)
        cache_save(f, Reply(raw="{}"), {})
        ok("timing: a reply without it saves no timing key",
           "timing" not in json.loads(f.read_text(encoding="utf-8")) and cache_load(f).timing == {})


def main() -> int:
    ok = Checks()
    with tempfile.TemporaryDirectory() as td:
        p = make_category(Path(td), reviewed=True)
        conf = p["config"].read_text(encoding="utf-8")
        conf = conf.replace('pdf_mode = "text"\n', 'pdf_mode = "text"\ncompact = true\n', 1)
        conf += '[profiles.cloudtest]\nprovider = "openai"\nmodel = "cloud-x"\n'
        p["config"].write_text(conf, encoding="utf-8")
        cfg = api.config(p["config"])
        part_prompt(ok, p)
        part_validate(ok, p)
        part_specs_and_compare(ok, p, cfg)
        part_agreement(ok)
        part_timing(ok)
    return ok.done()


if __name__ == "__main__":
    sys.exit(main())
