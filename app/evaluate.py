"""Golden-set scoring (`run.py eval`): how often is each profile's extraction right, measured against
values a person checked by hand – not against another model.

  python run.py eval --init "<model>"      # writes golden\\<category>\\<model>.csv from the cached reply
  (open it in Excel, type the datasheet's value in Expected, type Y in Checked, save as CSV UTF-8)
  python run.py eval --verify              # also score with the verifier's cached verdicts (specs --dry-run --verify first)
  python run.py eval                       # scores every profile's latest cached reply for every golden file

Uses the reply cache only – no model call. To score a new prompt or model, run
`specs --dry-run` (and `--profile …`) first; that caches the replies.

Outcomes per checked row:
  correct   – same value (numbers within 0.1 %; text compared word by word), or both Not stated
  wrong     – both stated, different values
  missed    – the datasheet states it (Expected) but the reply says Not stated
  invented  – Expected is Not stated but the reply gives a value
  text diff – CONTAINS / MANUAL text that isn't word-for-word the same: look at it, not counted as wrong
The column that matters most is "slipped through": wrong or invented values the review rules left
Auto – those reach the Compliance sheet without anyone looking at them.
"""
import csv
import json
from pathlib import Path

from ui import UserError, output_file, say
from common import cpath, glob_escape, now_stamp, resolve_category, resolve_profile, write_csv, folder
from validate import BadOutput, NUMBER_RE, datasheet_text, parse_ai_json, parse_span, tokens, validate

GOLD_HDR = ["ID", "Attribute", "Check", "Expected", "Checked", "Note", "Reply value", "Reply quote"]


def _latest_cache(cfg, profile: str, model: str) -> Path | None:
    files = list((folder(cfg, "cache") / profile / "specs").glob(f"{glob_escape(model)}__*.json"))
    files = [f for f in files if not f.name.endswith(".bad.json")]
    return max(files, key=lambda f: f.stat().st_mtime) if files else None


def _latest_caches(cfg, profile: str, model: str) -> dict:
    """{AI model id: newest cached specs reply for this product} – one per AI model, so two local models of one
    profile are scored separately (6b)."""
    out = {}
    for f in (folder(cfg, "cache") / profile / "specs").glob(f"{glob_escape(model)}__*.json"):
        if f.name.endswith(".bad.json"):
            continue
        try:
            ai = json.loads(f.read_text(encoding="utf-8")).get("model") or "?"
        except (OSError, ValueError):
            continue
        if ai not in out or f.stat().st_mtime > out[ai].stat().st_mtime:
            out[ai] = f
    return out


def _library(cat):
    import openpyxl
    from prompts import read_library
    wb = openpyxl.load_workbook(cat["workbook"], read_only=True)
    try:
        return read_library(wb)[1]
    finally:
        wb.close()


def _doc(cat, model: str):
    """(DocText or None, PDF path or None)."""
    from common import find_datasheet
    pdf = find_datasheet(cat, model)  # brand subfolders included
    return datasheet_text(pdf), pdf


def _same_value(expected: str, got: str, check: str) -> str:
    e, g = expected.strip(), got.strip()
    ens, gns = e.lower() in ("", "not stated"), g.lower() in ("", "not stated")
    if ens and gns:
        return "correct"
    if ens:
        return "invented"
    if gns:
        return "missed"
    if NUMBER_RE.match(e) and NUMBER_RE.match(g):
        a, b = float(e), float(g)
        return "correct" if abs(a - b) <= 1e-3 * max(1.0, abs(a)) else "wrong"
    if check == "COVERS":  # "100-240" typed by hand = "100 to 240" from the script
        se, sg = parse_span(e), parse_span(g)
        if se and sg:
            return "correct" if all(abs(x - y) <= 1e-3 * max(1.0, abs(x)) for x, y in zip(se, sg)) else "wrong"
    if tokens(e) == tokens(g):
        return "correct"
    if check in ("CONTAINS", "MANUAL"):
        return "text diff"
    return "wrong"


def cmd_eval_init(args, cfg):
    cat = resolve_category(cfg, args.category)
    profile, _ = resolve_profile(cfg, args.profile)
    library = _library(cat)
    gold = cpath(cfg, cfg.get("eval", {}).get("dir", "inputs/golden")) / cat["name"] / f"{args.init}.csv"
    if gold.exists():
        raise UserError(f"{gold} already exists – edit it, or delete it to start again.")
    cf = _latest_cache(cfg, profile, args.init)
    reply = {}
    if cf:
        try:
            data = parse_ai_json(json.loads(cf.read_text(encoding="utf-8"))["raw"])
            reply = {str(r.get("id", "")).upper(): r for r in data.get("rows") or [] if isinstance(r, dict)}
        except (BadOutput, KeyError) as e:
            say(f"Cached reply unusable ({e}) – Expected is left empty.")
    else:
        say(f"No cached {profile} reply for {args.init!r} – Expected is left empty. "
              f"(Run `specs --dry-run` first to prefill it.)")
    rows = []
    for a in library:
        r = reply.get(a.id, {})
        v = str(r.get("value", "") or "Not stated")
        # Expected starts empty so the hand check isn't anchored on the model's answer (finding 20)
        rows.append([a.id, a.name, a.check, "", "", "", v, str(r.get("quote", ""))])
    write_csv(gold, GOLD_HDR, rows)
    say(f"Written {output_file('golden', gold)}\n"
          "Open it in Excel. For each row, type in Expected what the datasheet says (Not stated if it doesn't "
          "give it) – look it up yourself rather than copying Reply value – then type Y in Checked. Rows without "
          "Y aren't scored. Save as CSV UTF-8 (File > Save As > 'CSV UTF-8').")


def _read_gold(path: Path) -> dict:
    try:
        with open(path, encoding="utf-8-sig", newline="") as f:
            rows = list(csv.DictReader(f))
    except UnicodeDecodeError:
        raise UserError(f"{path.name} isn't UTF-8 – in Excel use File > Save As > 'CSV UTF-8 (Comma delimited)'.")
    return {r["ID"].strip().upper(): r for r in rows
            if r.get("ID") and str(r.get("Checked", "")).strip().lower() in ("y", "yes", "x", "1", "ok")}


def cmd_eval(args, cfg):
    if args.init:
        return cmd_eval_init(args, cfg)
    cat = resolve_category(cfg, args.category)
    library = _library(cat)
    check = {a.id: a.check for a in library}
    gold_dir = cpath(cfg, cfg.get("eval", {}).get("dir", "inputs/golden")) / cat["name"]
    golds = sorted(gold_dir.glob("*.csv"))
    if not golds:
        raise UserError(f"No golden files in {gold_dir}. Create one with:  python run.py eval --init \"<model>\"")
    profiles = [args.profile] if args.profile else list(cfg["profiles"])
    out_rows, totals = [], {}
    keys = ["correct", "wrong", "missed", "invented", "text diff"]
    use_v = bool(args.verify)
    say(f"Category {cat['name']}: {len(golds)} golden file(s){' – with the verifier (cached verdicts only)' if use_v else ''}\n")
    say(f"{'model':32} {'profile and AI model':24} {'scored':>6} " + " ".join(f"{k:>9}" for k in keys) + f" {'slipped':>8}"
          + (f" {'+verify':>8}" if use_v else ""))
    for g in golds:
        model = g.stem
        gold = _read_gold(g)
        if not gold:
            say(f"{model:32} – no rows marked Checked = Y yet")
            continue
        doc, pdf = _doc(cat, model)
        for prof, ai, cf in [(pr, ai, f) for pr in profiles for ai, f in sorted(_latest_caches(cfg, pr, model).items())]:
            run = f"{prof} {ai}"  # profile + AI model (6b: several models per profile)
            d = json.loads(cf.read_text(encoding="utf-8"))
            try:
                res = validate(model, parse_ai_json(d["raw"]), library, doc=doc, web=bool(d.get("web", False)),
                               allow_no_quotes=True)
            except BadOutput as e:
                say(f"{model:32} {run:24} reply unusable – {e}")
                continue
            before = {r.id: r.review for r in res.rows}   # review status without the verifier
            v_note = ""
            if use_v:  # finding 5: measure whether the verifier catches what the rules let through
                if pdf is None:
                    v_note = "verifier: datasheet PDF not found"
                else:
                    from verify import Verifier
                    _, v_note = Verifier(cfg, prof, cache_only=True, run_model=ai).check_specs(res, library, pdf,
                                                                                               f"[{model}]")
            got = {r.id: r for r in res.rows}
            n = {k: 0 for k in keys}
            slipped = slipped_v = 0
            for id_, gr in gold.items():
                r = got.get(id_)
                if r is None:
                    continue
                outcome = _same_value(gr.get("Expected", ""), str(r.value), check.get(id_, ""))
                n[outcome] += 1
                bad = outcome in ("wrong", "invented")
                slip = bad and before.get(id_) != "Pending"
                slip_v = bad and r.review != "Pending"
                slipped += slip
                slipped_v += slip_v
                out_rows.append([model, run, id_, gr.get("Attribute", ""), gr.get("Expected", ""), r.value,
                                 outcome, before.get(id_, r.review), "YES" if slip else "",
                                 (r.review if use_v else ""), ("YES" if slip_v else "") if use_v else "",
                                 r.quote, "; ".join(r.reasons), cf.name])
            scored = sum(n.values())
            t = totals.setdefault(run, {**{k: 0 for k in keys}, "slipped": 0, "slipped_v": 0, "scored": 0})
            for k in keys:
                t[k] += n[k]
            t["slipped"] += slipped
            t["slipped_v"] += slipped_v
            t["scored"] += scored
            say(f"{model[:32]:32} {run[:24]:24} {scored:>6} " + " ".join(f"{n[k]:>9}" for k in keys) + f" {slipped:>8}"
                  + (f" {slipped_v:>8}" if use_v else "") + (f"   ({v_note})" if v_note else ""))
    say()
    for run, t in totals.items():
        acc = t["correct"] / t["scored"] * 100 if t["scored"] else 0
        say(f"TOTAL {run:24} {t['scored']} scored, {acc:.0f}% correct, {t['wrong']} wrong, {t['missed']} missed, "
              f"{t['invented']} invented, {t['slipped']} slipped through as Auto"
              + (f" ({t['slipped_v']} with the verifier)" if use_v else ""))
    stamp = now_stamp()
    out = folder(cfg, "logs") / "eval" / f"{stamp[:4]}-{stamp[4:6]}" / f"eval_{cat['name']}_{stamp}.csv"
    write_csv(out, ["Model", "Profile and AI model", "ID", "Attribute", "Expected", "Reply value", "Outcome", "Review",
                    "Slipped through", "Review with verifier", "Slipped with verifier", "Quote", "Reasons",
                    "Cache file"], out_rows)
    say(f"\nDetails: {output_file('eval', out)}")
