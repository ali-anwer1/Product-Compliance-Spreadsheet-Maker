"""Run every tests\\test_*.py in one go:  python run.py test   (or  python tests\\run_all.py).

Each test file runs in its own Python process, as when started by hand. One line per file, then the
FAIL lines of any file that failed. -v shows every file's full output. Exit code 1 if anything failed.
No model calls; test_redact_pdf.py reports "skipped" where PyMuPDF isn't installed."""
import os
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent


def main(argv: list[str]) -> int:
    verbose = "-v" in argv
    files = sorted(HERE.glob("test_*.py"))
    env = dict(os.environ, PYTHONIOENCODING="utf-8")
    failed, results, t0 = [], [], time.time()
    for f in files:
        t = time.time()
        print(f"{f.name:24} … ", end="", flush=True)
        p = subprocess.run([sys.executable, str(f)], cwd=HERE.parent, env=env, capture_output=True,
                           text=True, encoding="utf-8", errors="replace")
        out = (p.stdout or "") + (p.stderr or "")
        lines = out.splitlines()
        n_ok = sum(1 for line in lines if line.startswith("ok "))
        fails = [line for line in lines if line.startswith("FAIL")]
        if p.returncode == 0 and lines and lines[0].lower().startswith("skipped"):
            status = f"skipped ({lines[0].split('–', 1)[-1].strip()})"
        elif p.returncode == 0:
            status = f"ok      {n_ok} checks"
        else:
            status = f"FAILED  {len(fails) or '?'} of {n_ok + len(fails)} checks"
            failed.append((f.name, fails, lines))
        print(f"{status}  [{time.time() - t:.0f}s]")
        if verbose:
            print("\n".join("    " + line for line in lines))
    for name, fails, lines in failed:
        print(f"\n--- {name}")
        print("\n".join(fails) if fails else "\n".join(lines[-25:]))  # a crash: show the end of the output
    print(f"\n{len(files)} test files, {len(failed)} failed, {time.time() - t0:.0f}s")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
