"""`run.py models` (6b, 23 Nov): the AI models the program can use – every model installed in Ollama for each
local profile, and each cloud profile's model. The window's AI model drop-down shows the same list.

A local model is "not validated" until `eval` / `compare` show it works (D10): qwen3.5:4b invented values on
16 Oct. The laptop's 16 GB RAM fits models up to about 8B; bigger files are marked "may not fit".
"""
from ui import say

LOCAL_PROVIDERS = ("ollama",)
FIT_BYTES = 10 * 1024 ** 3  # above this a model file is marked "may not fit" (16 GB RAM, D10)


def where(pcfg: dict) -> str:
    prov = str(pcfg.get("provider", "")).casefold()
    return "local" if prov in LOCAL_PROVIDERS else ("test" if prov == "mock" else "cloud")


def ai_models(cfg: dict, include_mock: bool = False, check_local: bool = True) -> list[dict]:
    """One entry per profile: {"profile", "provider", "where" (local / cloud / test), "configured" (config.toml's
    model), "models" (installed local models: [{"name", "size", "params", "quant"}]; [] for cloud), "error"
    (why the local list is missing, e.g. Ollama not running), "checked" (the local list was asked for)}."""
    from providers import ollama_models
    out = []
    for name, pcfg in cfg.get("profiles", {}).items():
        w = where(pcfg)
        if w == "test" and not include_mock:
            continue
        e = {"profile": name, "provider": pcfg.get("provider", ""), "where": w, "configured": pcfg.get("model") or "",
             "models": [], "error": "", "checked": False}
        if w == "local" and check_local:
            e["models"], e["error"] = ollama_models(pcfg)
            e["checked"] = True
        out.append(e)
    return out


def size_text(n: int) -> str:
    return f"{n / 1024 ** 3:.1f} GB" if n else ""


def cmd_models(args, cfg):
    entries = ai_models(cfg, include_mock=args.all)
    for e in entries:
        if e["where"] == "local":
            say(f"{e['profile']} (local, Ollama) – configured: {e['configured'] or '–'}")
            if e["error"]:
                say(f"    {e['error']} – start Ollama to list its models")
            for m in e["models"]:
                notes = [x for x in (m["params"], size_text(m["size"]), m["quant"]) if x]
                fit = "  – may not fit in 16 GB RAM" if m["size"] > FIT_BYTES else ""
                star = "  (configured)" if m["name"] == e["configured"] else ""
                star += "  – embedding model, can't read datasheets" if m.get("embedding") else ""
                say(f"    {m['name']:32} {', '.join(notes)}{star}{fit}")
            if e["models"] and e["configured"] and e["configured"] not in [m["name"] for m in e["models"]]:
                say(f"    {e['configured']} is configured but not installed (ollama pull {e['configured']})")
        else:
            say(f"{e['profile']} ({e['where']}) – {e['configured'] or '–'}")
    say("\nUse one for a run with  --profile <profile> --model <name>  (specs, client, new-category, library "
        "--suggest-keywords, redact --llm). Local models are not validated until eval / compare show they work.")
    return entries
