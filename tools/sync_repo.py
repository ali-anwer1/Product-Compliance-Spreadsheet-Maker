"""Copy the shareable files of compliance-filler into the repository folder – and nothing else.

The working folder holds client data (inputs\\, outputs\\, cache\\, masters with real products, config.toml with the
client names to redact). It must never become the repository. This script copies an ALLOW-LIST of files from the
working folder into a separate repository folder, then searches every file it would publish for client names,
API keys, e-mail addresses, IC / phone numbers and local paths (docs\\dev-notes\\HANDOFF_GitHub.md sections 2 and 5).

    python tools\\sync_repo.py --check                                    # check only (publish_repo.ps1 runs this)
    python tools\\sync_repo.py --list                                     # the allow-list, one path per line
    python tools\\sync_repo.py "<repo folder>"                            # copy + check (without robocopy)

The normal way (user, 27 Nov): tools\\publish_repo.ps1 -Dest "<repo folder>" – runs the check, then robocopies
exactly the files --list names. Neither ever deletes anything in the repository folder: files there that are not
on the allow-list are listed so you can remove them yourself (git rm). Exit code 1 when the check finds something –
fix it in the working folder before publishing.
"""
import argparse
import fnmatch
import re
import shutil
import sys
import tomllib
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent  # the working folder

# What may be published. Folders are copied recursively, minus SKIP. Add here – never copy by hand.
ALLOW_DIRS = ["app", "tests", "tools", "docs/images"]  # docs\history\ stays private (user, 27 Nov)
ALLOW_FILES = [
    "run.py", "Compliance Agent.pyw", "requirements.txt", "README.md", "config.example.toml", ".gitignore",
    "LICENSE",
    "docs/setup.md", "docs/window-reference.md", "docs/how-it-works.md", "docs/commands.md", "docs/developers.md",
    "docs/limitations.md", "docs/troubleshooting.md", "docs/local-models.md",
    # developer notes – the project's context (user, 27 Nov: prompts and handoffs are fine, nothing private)
    # in docs\dev-notes\, apart from the user pages (27 Nov)
    "docs/dev-notes/HANDOFF_Current.md", "docs/dev-notes/HANDOFF_GitHub.md", "docs/dev-notes/CHANGELOG.md",
    "docs/dev-notes/REVIEW_2026-11-05.md",
    "masters/template/Compliance_Master_Template.xlsx",
]
SKIP = ["__pycache__", "*.pyc", "~$*", "*.tmp", "*.bad.json", "tests/mock/*", "state.json"]
TEXT = {".py", ".pyw", ".md", ".toml", ".txt", ".ps1", ".dot", ".csv", ".json", ".ts", ".gitignore", ""}

# Always an error in a published file
PATTERNS = [
    ("API key", re.compile(r"\bsk-[A-Za-z0-9_-]{20,}")),
    ("local Windows path", re.compile(r"[A-Za-z]:\\+Users\\+[^\\\s\"']+", re.I)),
    ("e-mail address", re.compile(r"\b[\w.+-]+@[\w-]+\.[\w.-]+\b")),
    ("IC number", re.compile(r"\b\d{6}-\d{2}-\d{4}\b")),
    ("phone number", re.compile(r"(?<![\d.])(?:\+?60|0)1\d[- ]?\d{3,4}[- ]?\d{4}(?![\d.])")),
    # Excel saves the author's name in the file's properties (found 27 Nov in the template)
    ("document author", re.compile(r"<(?:dc:creator|cp:lastModifiedBy)>(?!openpyxl<)[^<]+<")),
]
# Shown for a look, not an error: agency-style words (the dummy tender's fictional buyer uses one)
WARN_WORDS = ["Lembaga", "Jabatan", "Kementerian", "Majlis", "Agensi", "Universiti"]
# Matches that are known to be made up (test data, the dummy tender) – add a new fictional one here, never a real one
FICTIONAL = ["@example.com", "@example.org", "noreply@", "@contoh.gov.my", "@mdtk-khayalan.gov.my", "019-555 7781"]
# Test projects and dummy tenders in outputs\clients / inputs\client_docs that the tests and tools name on purpose
FICTIONAL_NAMES = ["Dummy Tender", "XYZ Corp", "Tester Project", "Contoh"]


def skipped(rel: str) -> bool:
    parts = rel.split("/")
    return any(fnmatch.fnmatch(p, pat) for p in parts for pat in SKIP) or any(fnmatch.fnmatch(rel, pat)
                                                                              for pat in SKIP)


def allowed_files(root: Path) -> list[str]:
    """Relative paths (with /) of every file on the allow-list that exists in the working folder."""
    out = []
    for d in ALLOW_DIRS:
        for f in sorted((root / d).rglob("*")):
            rel = f.relative_to(root).as_posix()
            if f.is_file() and not skipped(rel):
                out.append(rel)
    out += [f for f in ALLOW_FILES if (root / f).is_file()]
    return out


def private_terms(root: Path) -> list[str]:
    """Words that must not appear in a published file: the [redact] names in the working config.toml, the client
    documents' file names (inputs\\client_docs) and the client projects' folder names (outputs\\clients)."""
    terms = []
    cfg = root / "config.toml"
    if cfg.is_file():
        try:
            terms += tomllib.loads(cfg.read_text(encoding="utf-8")).get("redact", {}).get("names", [])
        except (tomllib.TOMLDecodeError, OSError):
            pass
    for sub, depth in (("inputs/client_docs", None), ("outputs/clients", 2)):
        base = root / sub
        if not base.is_dir():
            continue
        items = base.rglob("*.pdf") if depth is None else (p for p in base.glob("*/*") if p.is_dir())
        terms += [p.stem for p in items]
    terms = [t for t in terms if not any(f.casefold() in t.casefold() for f in FICTIONAL_NAMES)]
    terms = [t.strip() for t in terms if len(t.strip()) >= 4]
    # 27 Nov (user: no names or personal details): this person's own names – the Windows account name and the
    # "Prepared by" the window remembers (outputs\logs\gui\state.json) – matched as whole words
    import json
    import os
    own = [os.environ.get("USERNAME", ""), os.environ.get("USER", "")]
    state = root / "outputs" / "logs" / "gui" / "state.json"
    if state.is_file():
        try:
            own.append(str(json.loads(state.read_text(encoding="utf-8")).get("prepared_by") or ""))
        except (ValueError, OSError):
            pass
    terms += [t.strip() for t in own if len(t.strip()) >= 3 and t.strip().casefold() not in ("root", "user")]
    return sorted(set(terms), key=str.casefold)


def text_of(path: Path) -> str | None:
    if path.suffix.lower() == ".xlsx":  # the template: its cell text lives in xl/sharedStrings.xml
        try:
            with zipfile.ZipFile(path) as z:
                return " ".join(z.read(n).decode("utf-8", "replace") for n in z.namelist()
                                if n.endswith(".xml") and ("sharedStrings" in n or "/worksheets/" in n
                                                           or n.startswith("docProps/") or "comments" in n))
        except (zipfile.BadZipFile, OSError):
            return None
    if path.suffix.lower() not in TEXT:
        return None  # images: look at them yourself
    try:
        return path.read_text(encoding="utf-8")
    except (UnicodeDecodeError, OSError):
        return None


def check(root: Path, files: list[str], terms: list[str]) -> tuple[list[str], list[str]]:
    """(errors, warnings) as 'file:line: what' lines."""
    errors, warnings = [], []
    term_res = [(t, re.compile(rf"(?<!\w){re.escape(t)}(?!\w)", re.I)) for t in terms]
    warn_res = [(w, re.compile(rf"\b{w}\b", re.I)) for w in WARN_WORDS]
    for rel in files:
        text = text_of(root / rel)
        if text is None:
            if not rel.lower().endswith((".png", ".jpg", ".jpeg", ".ico")):
                warnings.append(f"{rel}: not searched (not text) – look at it yourself")
            continue
        for n, line in enumerate(text.splitlines() or [text], 1):
            for what, rx in PATTERNS:
                for m in rx.finditer(line):
                    if any(f.casefold() in m.group(0).casefold() for f in FICTIONAL):
                        continue
                    errors.append(f"{rel}:{n}: {what}: {m.group(0)[:60]}")
            for t, rx in term_res:
                if rx.search(line):
                    errors.append(f"{rel}:{n}: private name: {t}")
            for w, rx in warn_res:
                if rel.endswith((".md", ".toml", ".txt", ".csv")) and rx.search(line):  # code lists them on purpose
                    warnings.append(f"{rel}:{n}: '{w}' – check it is fictional: {line.strip()[:90]}")
    return errors, warnings


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("repo", nargs="?", help="the repository folder (not the working folder) – to copy without robocopy")
    ap.add_argument("--check", action="store_true", help="check only – copy nothing")
    ap.add_argument("--list", action="store_true", help="print the allow-list (Windows paths), nothing else")
    args = ap.parse_args(argv)
    if args.list:
        for rel in allowed_files(ROOT):
            print(rel.replace("/", "\\"))
        return 0
    if args.repo is None:
        if not args.check:
            ap.error("give the repository folder, or --check / --list")
        args.repo = str(ROOT.parent / "_no_repo_")  # --check alone: nothing is copied
    repo = Path(args.repo).resolve()
    if repo == ROOT or ROOT in repo.parents or repo in ROOT.parents:
        print(f"Refused: {repo} is the working folder, inside it or above it. Use a separate folder.")
        return 2
    if not args.check and not repo.is_dir():
        print(f"Refused: {repo} doesn't exist – create the folder (or clone the repository there) first.")
        return 2

    files = allowed_files(ROOT)
    copied = []
    if not args.check:
        for rel in files:
            src, dst = ROOT / rel, repo / rel
            if dst.is_file() and dst.read_bytes() == src.read_bytes():
                continue
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dst)
            copied.append(rel)
        print(f"Copied {len(copied)} of {len(files)} allowed files (the rest were unchanged).")
        for rel in copied:
            print("  +", rel)
        listed = set(files)
        extra = [f.relative_to(repo).as_posix() for f in repo.rglob("*")
                 if f.is_file() and ".git" not in f.relative_to(repo).parts
                 and f.relative_to(repo).as_posix() not in listed]
        if extra:
            print(f"\nIn the repository folder but NOT on the allow-list ({len(extra)}) – remove them (git rm) "
                  "unless you added them on purpose:")
            for rel in sorted(extra):
                print("  ?", rel)

    terms = private_terms(ROOT)
    errors, warnings = check(ROOT, files, terms)
    print(f"\nChecked {len(files)} files against {len(terms)} private names (client names and documents, your own "
          "names) and the key, e-mail, IC, phone, path and document-author patterns.")
    for w in warnings:
        print("  look:", w)
    if errors:
        print(f"\nFOUND {len(errors)} problem(s) – fix them in the working folder, run this again, and don't "
              "commit until it says OK:")
        for e in errors:
            print("  !", e)
        return 1
    print("OK – nothing private found. Images (docs\\images) still need a look by eye.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
