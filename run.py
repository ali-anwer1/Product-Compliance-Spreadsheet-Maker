r"""Compliance agent – command line. The code is in app\ (app\api.py runs the same commands from Python).

  python run.py new-category <name>         # new device category: folders, master, Library draft, config block
  python run.py library [--apply] [--suggest-keywords]  # re-check the master's Library; --apply the approved fixes
  python run.py specs                       # datasheet PDFs → products added to the category's master
  python run.py specs --dry-run             # call the model and write the CSV reports, don't touch the workbook
  python run.py compare "<model>"           # side-by-side CSV of the cached replies from every profile
  python run.py redact                      # inputs/client_docs/<category>/incoming → redacted copy one folder up
  python run.py client                      # redacted client PDFs without a client copy yet → Client Input
  python run.py client "<PDF name>"         # only that PDF (again)
  python run.py rank [--top N]              # rank every product against the newest client copy; top N into Compliance
  python run.py eval --init "<model>"       # start a golden file (hand-checked values) for one datasheet
  python run.py eval [--verify]             # score each profile's cached replies against the golden files
  python run.py test                        # every test in tests\

Each device category has its own master (a copy of masters/template/Compliance_Master_Template.xlsx) and
input folders – see [categories] and [folders] in config.toml and README.md.
"""
import sys
from pathlib import Path

if sys.version_info < (3, 11):
    sys.exit(f"Python 3.11 or newer is needed (this is {sys.version.split()[0]}). Activate the venv:  .venv\\Scripts\\activate")

sys.path.insert(0, str(Path(__file__).resolve().parent / "app"))  # the modules live in app\

from cli import main  # noqa: E402

if __name__ == "__main__":
    main()
