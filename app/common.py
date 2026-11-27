"""Shared helpers for the `specs` and `client` commands: config, categories, reply cache, usage log,
CSV reports, and one model call with caching."""
import csv
import datetime as dt
import hashlib
import re
import json
import os
import tomllib
from pathlib import Path

from ui import UserError, say
from providers import Doc, ProviderError, Reply, make_provider

HERE = Path(__file__).resolve().parent      # app\
ROOT = HERE.parent                          # the project folder
CLOUD_PROVIDERS = ("openai",)


# ---------------------------------------------------------------- config & small helpers
def load_config(path: Path) -> dict:
    """config.toml as a dict. First start after a fresh install (27 Nov, GitHub): no config.toml yet but
    config.example.toml next to it → copy the example (the repository never holds anyone's config.toml)."""
    example = path.with_name("config.example.toml")
    if not path.exists() and example.is_file():
        import shutil
        shutil.copyfile(example, path)
    if not path.exists():
        raise UserError(f"{path.name} not found in {path.parent} – copy config.example.toml to config.toml "
                        "(docs\\setup.md).")
    with open(path, "rb") as f:
        cfg = tomllib.load(f)
    cfg["_dir"] = path.parent
    cfg["_path"] = path  # the file itself – read again after New category (stage 7)
    return cfg


def cpath(cfg: dict, p: str) -> Path:
    p = Path(p)
    return p if p.is_absolute() else cfg["_dir"] / p


FOLDER_DEFAULTS = {"inputs": "inputs", "masters": "masters", "logs": "outputs/logs", "cache": "cache"}


def folder(cfg: dict, key: str) -> Path:
    """A project folder from config.toml [folders] (11 Nov layout: inputs/, masters/, outputs/logs/, cache/)."""
    return cpath(cfg, cfg.get("folders", {}).get(key, FOLDER_DEFAULTS[key]))


def sha(data: bytes | str, n: int = 12) -> str:
    if isinstance(data, str):
        data = data.encode()
    return hashlib.sha256(data).hexdigest()[:n]


def now_stamp() -> str:
    return dt.datetime.now().strftime("%Y%m%d-%H%M%S")


def run_folder(cfg: dict, command: str, run_tag: str) -> Path:
    """11 Nov: one folder per run – logs\\<command>\\<YYYY-MM>\\<run tag>\\ – so the logs folder stays
    navigable. The files inside keep the run tag in their names, so an attached file still says which
    run it came from. usage.csv stays in logs\\. Created when the first file is written."""
    month = f"{run_tag[:4]}-{run_tag[4:6]}" if re.match(r"\d{8}-", run_tag) else "other"
    return folder(cfg, "logs") / command / month / run_tag


def write_csv(path: Path, header: list[str], rows: list[list]):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8-sig") as f:  # utf-8-sig so Excel shows – and → correctly
        w = csv.writer(f)
        w.writerow(header)
        w.writerows(rows)


def append_usage(path: Path, row: dict):
    new = not path.exists()
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "a", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=list(row))
        if new:
            w.writeheader()
        w.writerow(row)


def glob_escape(s: str) -> str:
    return "".join(f"[{c}]" if c in "[]*?" else c for c in s)


# ---------------------------------------------------------------- profiles & categories
def resolve_profile(cfg: dict, name: str | None, model: str | None = None) -> tuple[str, dict]:
    """(profile name, its settings). model (--model / the window's choice, 6b) replaces the profile's `model` for
    this run only – e.g. another installed Ollama model. The model id is part of every cache key (Caller.get), so
    two models of one profile never share cached replies."""
    profile = name or cfg.get("default_profile", "local")
    if profile not in cfg["profiles"]:
        raise UserError(f"Profile {profile!r} is not in config.toml. Choices: {', '.join(cfg['profiles'])}")
    pcfg = cfg["profiles"][profile]
    model = (model or "").strip()
    if model and model != pcfg.get("model"):
        if pcfg.get("provider") == "mock":
            raise UserError("The mock profile has no model to choose.")
        pcfg = {**pcfg, "model": model}
    return profile, pcfg


def compact_output(pcfg: dict) -> bool:
    """Short `specs` replies (prompts.COMPACT_RULES): on for local models unless the profile says compact = false."""
    return bool(pcfg.get("compact", pcfg.get("provider") == "ollama"))


def profile_tag(cfg: dict, profile: str, pcfg: dict) -> str:
    """The profile in run tags and log folders: 'openai', or 'local-qwen3-8b' when the run's model isn't the
    profile's configured one (6b: several installed local models)."""
    configured = cfg.get("profiles", {}).get(profile, {}).get("model")
    model = pcfg.get("model")
    if not model or model == configured:
        return profile
    return f"{profile}-" + re.sub(r"[^A-Za-z0-9.]+", "-", str(model)).strip("-")


def resolve_category(cfg: dict, name: str | None) -> dict:
    """Workbook and folders for one device category ([categories.<name>] in config.toml)."""
    cats = cfg.get("categories") or {}
    if not cats:
        raise UserError((f"Category {name!r} isn't set up. " if name else "") +
                 "No device category is set up yet – config.toml has no [categories.<name>] block.\n"
                 "Use New category in the window, or run.py new-category (Help → Terminal commands).")
    name = name or cfg.get("default_category")
    if not name:
        raise UserError(f"Choose a category with --category. Set up: {', '.join(cats)}")
    if name not in cats:
        raise UserError(f"Category {name!r} is not in config.toml. Set up: {', '.join(cats)}  (use --category)")
    c = cats[name]
    ds = cpath(cfg, c["datasheets"])
    inputs = folder(cfg, "inputs")
    return {"name": name, "workbook": cpath(cfg, c["workbook"]), "datasheets": ds,
            "processed": cpath(cfg, c.get("processed", str(ds / "processed"))),
            "client_docs": cpath(cfg, c["client_docs"]) if c.get("client_docs") else inputs / "client_docs" / name,
            "reference": cpath(cfg, c["reference"]) if c.get("reference") else inputs / "reference" / name}


def _skipped_dir(p: Path, root: Path, processed: Path | None) -> bool:
    if processed is not None:
        try:
            p.relative_to(processed)
            return True
        except ValueError:
            pass
    return any(part.casefold() in ("processed", "review") for part in p.relative_to(root).parts[:-1])


def datasheet_pdfs(folder: Path, processed: Path | None = None) -> list[Path]:
    """Every datasheet PDF in folder and its brand subfolders (any depth), not the processed folder.
    The file name is the product key, so the same name in two subfolders stops the run."""
    if not folder.exists():
        return []
    pdfs = [p for p in folder.rglob("*") if p.is_file() and p.suffix.lower() == ".pdf"
            and not _skipped_dir(p, folder, processed)]
    pdfs.sort(key=lambda p: str(p.relative_to(folder)).casefold())
    seen: dict[str, list[Path]] = {}
    for p in pdfs:
        seen.setdefault(p.stem.strip().casefold(), []).append(p)
    dups = {k: v for k, v in seen.items() if len(v) > 1}
    if dups:
        lines = [f"  {v[0].stem}: " + ", ".join(str(x.relative_to(folder)) for x in v) for v in dups.values()]
        raise UserError("The same datasheet name is in more than one folder. The file name is the model name, so it must\n"
                 "be unique – rename or remove one of each:\n" + "\n".join(lines))
    return pdfs


def find_datasheet(cat: dict, model: str) -> Path | None:
    """<model>.pdf anywhere under the category's datasheets folder (brand subfolders included) or processed."""
    want = model.strip().casefold()
    for root in (cat["datasheets"], cat["processed"]):
        if root.exists():
            for p in sorted(root.rglob("*")):
                if p.is_file() and p.suffix.lower() == ".pdf" and p.stem.strip().casefold() == want:
                    return p
    return None


def template_path(cfg: dict) -> Path:
    return cpath(cfg, cfg.get("template", {}).get("path", "masters/template/Compliance_Master_Template.xlsx"))


def send_as_text(pcfg: dict, pdf: Path) -> tuple[bool, str]:
    """(text_mode, warning). A cloud profile in file mode switches to extracted text for a PDF
    larger than max_file_mb – big image-heavy PDFs are slow, costly or rejected as file input."""
    if pcfg.get("pdf_mode", "text") == "text":
        return True, ""
    limit = float(pcfg.get("max_file_mb", 20))
    mb = pdf.stat().st_size / 1e6
    if mb > limit:
        return True, (f"{pdf.name} is {mb:.0f} MB (over max_file_mb = {limit:g}) – sending the extracted "
                      "text instead of the file.")
    return False, ""


# ---------------------------------------------------------------- cache of model replies
def cache_file(cfg, profile, task, pdf: Path, pdf_hash, prompt_hash) -> Path:
    return folder(cfg, "cache") / profile / task / f"{pdf.stem}__{pdf_hash}__{prompt_hash}.json"


def cache_load(f: Path) -> Reply | None:
    if not f.exists():
        return None
    try:
        d = json.loads(f.read_text(encoding="utf-8"))
        raw = d["raw"]
    except (ValueError, KeyError):  # half-written file (run killed mid-save): move it aside (finding 18)
        quarantine(f)
        return None
    return Reply(raw=raw, input_tokens=d.get("input_tokens", 0), cached_tokens=d.get("cached_tokens", 0),
                 output_tokens=d.get("output_tokens", 0), web_calls=d.get("web_calls", 0),
                 seconds=d.get("seconds", 0), cost_usd=d.get("cost_usd", 0), timing=d.get("timing") or {},
                 warnings=[f"(cached reply) {w}" for w in d.get("warnings") or []])  # finding 6


def cache_save(f: Path, rep: Reply, meta: dict):
    f.parent.mkdir(parents=True, exist_ok=True)
    d = {**meta, "raw": rep.raw, "input_tokens": rep.input_tokens, "cached_tokens": rep.cached_tokens,
         "output_tokens": rep.output_tokens, "web_calls": rep.web_calls, "seconds": rep.seconds,
         "cost_usd": rep.cost_usd, "warnings": rep.warnings, **({"timing": rep.timing} if rep.timing else {})}
    tmp = f.with_name(f.name + ".tmp")
    tmp.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
    os.replace(tmp, f)  # never leaves a half-written cache file


def quarantine(cf: Path) -> Path:
    """Move an unusable cached reply aside so the next run calls the model again."""
    bad = cf.with_name(cf.stem + ".bad.json")
    if cf.exists():
        cf.replace(bad)
    return bad


class Caller:
    """One model call per PDF, through the reply cache, logging usage for real calls."""

    def __init__(self, cfg: dict, profile: str, pcfg: dict, task: str, refresh: bool, web: bool = False,
                 cache_only: bool = False):
        self.cfg, self.profile, self.pcfg, self.task = cfg, profile, pcfg, task
        self.refresh, self.web, self.cache_only = refresh, web, cache_only
        self.provider = None
        self.logs = folder(cfg, "logs")

    def get(self, pdf: Path, prompt: str, schema: dict, doc: Doc, text_mode: bool, tag: str
            ) -> tuple[Reply, bool, Path]:
        """Returns (reply, from_cache, cache file). Raises ProviderError."""
        variant = f"{self.pcfg.get('model')}|{'text' if text_mode else 'file'}|web={self.web}"
        cf = cache_file(self.cfg, self.profile, self.task, pdf, sha(pdf.read_bytes()),
                        sha(json.dumps(schema) + prompt + variant, 8))
        rep = None if self.refresh else cache_load(cf)
        if rep is not None:
            return rep, True, cf
        if self.cache_only:
            raise ProviderError(f"no cached {self.task} reply for {pdf.name} (cache-only run)")
        if self.provider is None:
            self.provider = make_provider({**self.pcfg, "dir": str(cpath(self.cfg, self.pcfg.get("dir", "mock")))})
        say(tag, "calling model…", flush=True)
        rep = self.provider.call(prompt, schema, doc, web=self.web)
        if rep.incomplete:  # finding 6: a cut-off reply must not be reused silently on every later run
            rep.warnings.append("this reply was NOT cached – the next run calls the model again.")
        else:
            cache_save(cf, rep, {"profile": self.profile, "model": self.pcfg.get("model"), "pdf": pdf.name,
                                 "web": self.web, "created": dt.datetime.now().isoformat(timespec="seconds")})
        append_usage(self.logs / "usage.csv", {
            "time": dt.datetime.now().isoformat(timespec="seconds"), "task": self.task, "profile": self.profile,
            "model": self.pcfg.get("model"), "file": pdf.name, "input_tokens": rep.input_tokens,
            "cached_tokens": rep.cached_tokens, "output_tokens": rep.output_tokens, "web_calls": rep.web_calls,
            "seconds": rep.seconds, "cost_usd": rep.cost_usd})
        return rep, False, cf


__all__ = ["HERE", "ROOT", "CLOUD_PROVIDERS", "load_config", "cpath", "folder", "sha", "now_stamp", "run_folder", "write_csv", "append_usage",
           "glob_escape", "resolve_profile", "profile_tag", "resolve_category", "datasheet_pdfs", "find_datasheet", "template_path", "send_as_text", "cache_file", "cache_load",
           "cache_save", "quarantine", "Caller", "Doc", "ProviderError"]
