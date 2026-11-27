"""27 Nov: publishing on GitHub (docs\\dev-notes\\HANDOFF_GitHub.md) – the files that make a fresh clone work and keep client
data out of the repository.

  config.example.toml: parses, no categories, no client names, the three profiles; a first start without
  config.toml copies it (common.load_config). tools\\sync_repo.py: copies only the allow-list (never inputs\\,
  outputs\\, cache\\, config.toml, a real master), refuses the working folder itself, finds a planted API key,
  client name, e-mail and local path, lets the known fictional test data through. .gitignore names the data folders.

  python tests\\test_publish.py
"""
import shutil
import sys
import tempfile
import tomllib
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from helpers import Checks  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))


def part_example(ok):
    ex = ROOT / "config.example.toml"
    ok("config.example.toml exists", ex.is_file())
    d = tomllib.loads(ex.read_text(encoding="utf-8"))
    ok("example: no categories, no default category (New category sets them)",
       "categories" not in d and "default_category" not in d)
    ok("example: no client names to redact, nothing kept", d["redact"]["names"] == [] and d["redact"]["keep"] == [])
    ok("example: the openai, local and mock profiles", {"openai", "local", "mock"} <= set(d["profiles"]))
    ok("example: no API key in it", "sk-" not in ex.read_text(encoding="utf-8"))
    from common import load_config
    with tempfile.TemporaryDirectory() as td:
        td = Path(td)
        shutil.copyfile(ex, td / "config.example.toml")
        cfg = load_config(td / "config.toml")
        ok("first start: config.toml is copied from the example", (td / "config.toml").is_file()
           and cfg["redact"]["names"] == [])
        (td / "config.toml").write_text('default_profile = "openai"\n', encoding="utf-8")
        ok("an existing config.toml is never replaced", load_config(td / "config.toml").get("redact") is None)
    from ui import UserError
    with tempfile.TemporaryDirectory() as td:
        try:
            load_config(Path(td) / "config.toml")
            ok("no config.toml and no example: a clear message", False)
        except UserError as e:
            ok("no config.toml and no example: a clear message", "config.example.toml" in str(e), str(e))


def part_gitignore(ok):
    gi = (ROOT / ".gitignore").read_text(encoding="utf-8").splitlines()
    need = ["inputs/", "outputs/", "cache/", "backups/", "_archive/", "config.toml", ".venv/", "masters/*"]
    ok(".gitignore: the data folders, config.toml and the masters", all(n in gi for n in need),
       [n for n in need if n not in gi])
    ok(".gitignore: the template stays", "!masters/template/Compliance_Master_Template.xlsx" in gi)


def make_working(td: Path) -> Path:
    """A small working folder: code, docs, a template – and client data that must not be copied."""
    w = td / "work"
    for rel, text in {
        "run.py": "print('hi')\n", "README.md": "# Compliance Agent\n", "requirements.txt": "openpyxl\n",
        "config.example.toml": "[redact]\nnames = []\n", ".gitignore": "inputs/\n",
        "app/x.py": "X = 1\n", "app/__pycache__/x.cpython-314.pyc": "", "tests/test_x.py": "# test\n",
        "tools/sync_repo.py": "# copy\n", "docs/setup.md": "Setup\n", "docs/dev-notes/HANDOFF_Current.md": "notes\n",
        "docs/history/old_notes.md": "old\n",
        "config.toml": '[redact]\nnames = ["Jabatan Rahsia"]\n',
        "inputs/client_docs/smartboard/Tender Kampung Baru 2026.pdf": "%PDF",
        "outputs/clients/smartboard/Sekolah Bukit Indah/x.txt": "", "cache/openai/specs/a.json": "{}",
        "masters/Smartboard_Compliance_Master.xlsx": "", "masters/template/Compliance_Master_Template.xlsx": "",
    }.items():
        p = w / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")
    (w / "outputs/clients/smartboard/Sekolah Bukit Indah").mkdir(parents=True, exist_ok=True)
    return w


def part_sync(ok):
    import sync_repo
    with tempfile.TemporaryDirectory() as td:
        td = Path(td)
        w = make_working(td)
        files = sync_repo.allowed_files(w)
        ok("allow-list: code, tests, tools, the user docs and the template",
           {"run.py", "README.md", "app/x.py", "tests/test_x.py", "docs/setup.md",
            "masters/template/Compliance_Master_Template.xlsx", "config.example.toml", ".gitignore"} <= set(files),
           files)
        bad = [f for f in files if f.startswith(("inputs/", "outputs/", "cache/")) or f in (
            "config.toml", "masters/Smartboard_Compliance_Master.xlsx") or "__pycache__" in f]
        ok("allow-list: never client data, config.toml, a real master or __pycache__", not bad, bad)
        ok("allow-list: the developer notes are in (docs\\dev-notes), docs\\history isn't (user, 27 Nov)",
           "docs/dev-notes/HANDOFF_Current.md" in files and not any(f.startswith("docs/history/") for f in files))
        (w / "outputs/clients/smartboard/Dummy Tender 3").mkdir(parents=True)
        terms = sync_repo.private_terms(w)
        ok("private terms: [redact] names, client PDF names and client project folders",
           {"Jabatan Rahsia", "Tender Kampung Baru 2026", "Sekolah Bukit Indah"} <= set(terms), terms)
        ok("private terms: the dummy tenders and test projects are left out", "Dummy Tender 3" not in terms, terms)
        # built at run time, so this test file itself passes the check it tests
        path, key, mail = "C:" + "\\Users\\someone\\x", "sk" + "-abcdefghijklmnopqrstuvwxyz123", "someone.real" + "@company.com.my"
        (w / "docs/setup.md").write_text(f"cd {path}\nkey {key}\nmail {mail}\nfor Sekolah Bukit Indah\n"
                                         "test pegawai@contoh.gov.my\n", encoding="utf-8")
        errors, _ = sync_repo.check(w, files, terms)
        text = "\n".join(errors)
        ok("check: a local path, an API key, an e-mail and a client name are found",
           all(k in text for k in ("local Windows path", "API key", mail, "Sekolah Bukit Indah")),
           errors)
        ok("check: known fictional test data passes", "contoh.gov.my" not in text)
        # 27 Nov: the person's own name (state.json "Prepared by") as a whole word; an author in a workbook's properties
        import json
        import zipfile
        state = w / "outputs/logs/gui/state.json"
        state.parent.mkdir(parents=True, exist_ok=True)
        state.write_text(json.dumps({"prepared_by": "Zed"}), encoding="utf-8")
        (w / "docs/setup.md").write_text("Prepared by Zed\nZedd is another word\n", encoding="utf-8")
        with zipfile.ZipFile(w / "masters/template/Compliance_Master_Template.xlsx", "w") as z:
            z.writestr("docProps/core.xml", "<cp:coreProperties><dc:creator>openpyxl</dc:creator>"
                                            "<cp:lastModified" + "By>Zed Person</cp:lastModifiedBy></cp:coreProperties>")
        errors, _ = sync_repo.check(w, files, sync_repo.private_terms(w))
        text = "\n".join(errors)
        ok("check: the remembered Prepared by name is found, as a whole word only",
           "docs/setup.md:1: private name: Zed" in text and "docs/setup.md:2" not in text, errors)
        ok("check: an author name in the template's properties is found (openpyxl as creator is fine)",
           "document author: <cp:lastModifiedBy>Zed Person" in text and "dc:creator" not in text, errors)
        state.unlink()
        (w / "masters/template/Compliance_Master_Template.xlsx").write_text("", encoding="utf-8")
        old_root = sync_repo.ROOT
        sync_repo.ROOT = w
        try:
            ok("refuses the working folder itself, or a folder inside it",
               sync_repo.main([str(w)]) == 2 and sync_repo.main([str(w / "repo")]) == 2)
            repo = td / "repo"
            repo.mkdir()
            (w / "docs/setup.md").write_text("Setup\n", encoding="utf-8")
            (repo / "old_file.txt").write_text("x", encoding="utf-8")
            code = sync_repo.main([str(repo)])
            ok("copy: allowed files land in the repository; the check passes", code == 0 and
               (repo / "app/x.py").is_file() and (repo / "masters/template/Compliance_Master_Template.xlsx").is_file(),
               code)
            ok("copy: nothing private is copied", not any((repo / p).exists() for p in (
                "config.toml", "inputs", "outputs", "cache", "masters/Smartboard_Compliance_Master.xlsx")))
            ok("copy: a file not on the list is left alone (listed, never deleted)", (repo / "old_file.txt").is_file())
            import contextlib
            import io
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                code = sync_repo.main(["--list"])
            listed = buf.getvalue().split()
            ok("--list: the allow-list with Windows separators (for publish_repo.ps1)",
               code == 0 and "app\\x.py" in listed and "run.py" in listed and not any("/" in x for x in listed), listed)
            with contextlib.redirect_stdout(io.StringIO()):
                ok("--check without a folder: checks, copies nothing", sync_repo.main(["--check"]) == 0)
        finally:
            sync_repo.ROOT = old_root


def main() -> int:
    ok = Checks()
    part_example(ok)
    part_gitignore(ok)
    part_sync(ok)
    return ok.done()


if __name__ == "__main__":
    sys.path.insert(0, str(ROOT / "app"))
    sys.exit(main())
