"""Command line: `python run.py <command> …` – parses the options and hands them to api.dispatch()."""
import argparse
import sys
from pathlib import Path

from common import ROOT, load_config
from ui import UserError


def build_parser():
    """The command-line options – also the source of every option's default for api.options()."""
    ap = argparse.ArgumentParser(description="Fill the compliance workbook from PDFs using an LLM.")
    ap.add_argument("--config", default=str(ROOT / "config.toml"))
    sub = ap.add_subparsers(dest="cmd", required=True)

    def common_opts(p, folder_help):
        p.add_argument("--category", help="category from config.toml (default: default_category)")
        p.add_argument("--profile", help="profile name from config.toml (default: default_profile)")
        p.add_argument("--model", help="AI model for this run (default: the profile's model) – e.g. another installed Ollama model; see run.py models")
        p.add_argument("--in", dest="input", help=folder_help)
        p.add_argument("--workbook", help="workbook to read (default: the category's workbook)")
        p.add_argument("--dry-run", action="store_true", help="write the CSV reports only, don't save a workbook")
        p.add_argument("--refresh", action="store_true", help="ignore cached replies and call the model again")
        p.add_argument("--verify", action="store_true",
                       help="second model call per PDF that checks each unflagged row against its quote ([verify] in config.toml)")

    n = sub.add_parser("new-category", help="set up a new device category (master from the template + Library draft)")
    n.add_argument("name", help="short name, e.g. smartboard (used for the folders and --category)")
    n.add_argument("--label", help="name shown in the workbook (default: the name, capitalised)")
    n.add_argument("--prefix", help="2–3 letter ID prefix, e.g. SB → SB-A01 (default: from the name)")
    n.add_argument("--profile", help="profile for the Library draft (default: default_profile)")
    n.add_argument("--model", help="AI model for this run (default: the profile's model) – e.g. another installed Ollama model; see run.py models")
    n.add_argument("--spec-text", help="a UTF-8 text file of requirements typed by you – instead of (or besides) the "
                                       "client PDF; not redacted, so no client details in it")
    n.add_argument("--max-datasheets", type=int, default=4, help="brands to send (one datasheet each, default 4)")
    n.add_argument("--llm", action="store_true", help="redaction: also ask a LOCAL model to find names")
    n.add_argument("--llm-profile", help="the local profile for --llm (default: [redact] llm_profile)")
    n.add_argument("--llm-model", help="another installed local model for --llm")
    n.add_argument("--dry-run", action="store_true", help="draft and check only – no workbook, config.toml unchanged")
    n.add_argument("--refresh", action="store_true", help="ignore the cached draft and call the model again")

    lb = sub.add_parser("library", help="re-check a Library: flags, suggested fixes; --apply the approved ones")
    lb.add_argument("--category")
    lb.add_argument("--workbook", help="workbook to check / apply (default: the master; --apply: newest library copy)")
    lb.add_argument("--apply", action="store_true", help="apply column M where column N = Yes, then re-check")
    lb.add_argument("--suggest-keywords", action="store_true",
                    help="one model call: datasheet wording for rows with weak keywords (kept only if found in a datasheet)")
    lb.add_argument("--profile", help="profile for --suggest-keywords (default: default_profile)")
    lb.add_argument("--model", help="AI model for this run (default: the profile's model) – e.g. another installed Ollama model; see run.py models")
    lb.add_argument("--refresh", action="store_true", help="ignore the cached keyword reply and call again")

    s = sub.add_parser("specs", help="import datasheet PDFs into Product Specs / Products")
    common_opts(s, "folder of PDFs (default: the category's datasheets folder)")
    s.add_argument("--web", action="store_true", help="allow web search (cloud profiles only, costs extra)")
    s.add_argument("--move-processed", action="store_true", help="move imported PDFs to the processed folder")
    s.add_argument("--only", help='only these datasheets (file names without .pdf, "A; B")')
    s.add_argument("--reread", action="store_true",
                   help="with --dry-run: read products already in the master too (to get another AI model's reply "
                        "for compare – nothing is written)")

    c = sub.add_parser("compare", help="compare cached replies from different profiles for one model")
    c.add_argument("model", help="model name = PDF file name without .pdf")
    c.add_argument("--category")
    c.add_argument("--workbook")
    c.add_argument("--with", dest="with_models", help='only these AI models: "profile/model; profile/model" '
                                                      '(default: every model with a saved reply)')

    k = sub.add_parser("client", help="map a client requirement PDF to Client Input (one copy per PDF)")
    common_opts(k, "folder of client PDFs (default: the category's client_docs folder)")
    k.add_argument("names", nargs="*", metavar="PDF",
                   help="only these PDFs (name without .pdf); default: PDFs that have no client copy yet")
    k.add_argument("--all", action="store_true", help="map every PDF in the folder again")

    rk = sub.add_parser("rank", help="rank every product against a client copy; the best go into Compliance row 3")
    rk.add_argument("names", nargs="?", metavar="PDF", help="the client document (default: the newest client copy)")
    rk.add_argument("--top", type=int, default=5, help="how many products go into Compliance row 3 (2–10, default 5)")
    rk.add_argument("--workbook", help="a client copy to rank (default: the newest one of the PDF)")
    rk.add_argument("--models", help='rank only these products, separated by ";" (default: every product in Products)')
    rk.add_argument("--category")

    rp = sub.add_parser("report", help="the file to send to the client: values only (Summary, Compliance, How it was evaluated)")
    rp.add_argument("names", nargs="?", metavar="PDF", help="the client document (default: the newest client copy)")
    rp.add_argument("--workbook", help="a client copy (default: the newest one of the PDF)")
    rp.add_argument("--category")

    r = sub.add_parser("redact", help="remove client-identifying text, images and metadata from client PDFs")
    r.add_argument("names", nargs="*", metavar="PDF",
                   help="only these PDFs (name without .pdf); default: every PDF in the incoming folder")
    r.add_argument("--category")
    r.add_argument("--in", dest="input", help="folder of original PDFs (default: <client_docs>\\incoming)")
    r.add_argument("--llm", action="store_true", help="also ask a LOCAL model to find names (never a cloud one)")
    r.add_argument("--profile", help="local profile for --llm (default: [redact] llm_profile)")
    r.add_argument("--model", help="another installed LOCAL model for --llm (see run.py models)")
    r.add_argument("--refresh", action="store_true", help="ignore cached local-model replies")

    e = sub.add_parser("eval", help="score cached replies against hand-checked golden files")
    e.add_argument("--category")
    e.add_argument("--profile", help="only this profile (default: every profile with cached replies)")
    e.add_argument("--init", metavar="MODEL", help="create golden\\<category>\\<MODEL>.csv from the cached reply")
    e.add_argument("--verify", action="store_true",
                   help="also apply the verifier's cached verdicts (run specs --dry-run --verify first)")

    m = sub.add_parser("models", help="the AI models you can choose: installed local (Ollama) models and cloud profiles")
    m.add_argument("--all", action="store_true", help="also the test (mock) profile")

    t = sub.add_parser("test", help="run every test in tests\\ (no model calls)")
    t.add_argument("-v", "--verbose", action="store_true", help="show each test file's full output")

    return ap, {"new-category": n, "library": lb, "specs": s, "compare": c, "client": k, "rank": rk, "report": rp, "redact": r, "eval": e, "models": m, "test": t}


def main(argv: list[str] | None = None):
    ap, _ = build_parser()
    args = ap.parse_args(argv)
    if args.cmd == "test":  # needs no config
        import subprocess
        sys.exit(subprocess.call([sys.executable, str(ROOT / "tests" / "run_all.py")] + (["-v"] if args.verbose else [])))
    # Windows: when output is redirected to a file, characters like → would otherwise crash print()
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(errors="replace")
    import api
    try:
        cfg = load_config(Path(args.config))
        api.dispatch(args, cfg)
    except UserError as e:  # a stop the person can act on: the message, exit code 1 (as sys.exit("…") did)
        print(e, file=sys.stderr)
        sys.exit(1)
