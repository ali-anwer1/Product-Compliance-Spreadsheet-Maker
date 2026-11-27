"""AI models: the top bar's drop-down, the model per task, Advanced → Compare and a product's saved replies."""

def profile_label(name: str, pcfg: dict) -> str:
    """'openai – gpt-6-luna (cloud)' for the AI model drop-down."""
    provider = str(pcfg.get("provider", "")).casefold()
    where = "local" if provider in ("ollama", "local") else ("test" if provider == "mock" else "cloud")
    model = pcfg.get("model") or ""
    return f"{name} – {model} ({where})" if model else f"{name} ({where})"


# ---- AI model drop-down (6b, 23 Nov): every installed local model, and the cloud profiles
NOT_VALIDATED = "not validated"


def _local_label(profile: str, name: str, parts: list[str]) -> str:
    return f"{profile} – {name} ({', '.join(p for p in parts if p) or 'local'}) – {NOT_VALIDATED}"


def ai_model_choices(entries: list[dict]) -> list[dict]:
    """models_cmd.ai_models() → the drop-down's entries [{"label", "profile", "model", "configured", "local"}].
    Local: one per installed model ("local – qwen3:8b (8.2B, 5.2 GB) – not validated", "may not fit" above
    ~10 GB); Ollama not running / not asked yet → the configured model only, saying so. Test profiles are left out."""
    from models_cmd import FIT_BYTES, size_text
    out = []
    for e in entries:
        prof, conf = e["profile"], e["configured"]
        if e["where"] == "test":  # only when the Advanced tab asks for it (ai_models(include_mock=True))
            out.append({"label": f"{prof} – test replies from tests\\mock (no AI)", "profile": prof, "model": conf,
                        "configured": conf, "local": False, "test": True})
            continue
        if e["where"] != "local":
            out.append({"label": profile_label(prof, {"provider": e["provider"], "model": conf}), "profile": prof,
                        "model": conf, "configured": conf, "local": False})
            continue
        if e["models"]:
            for m in e["models"]:
                if m.get("embedding") and m["name"] != conf:  # can't read a datasheet (24 Nov)
                    continue
                parts = [m["params"], size_text(m["size"]), "may not fit" if m["size"] > FIT_BYTES else ""]
                out.append({"label": _local_label(prof, m["name"], parts), "profile": prof, "model": m["name"],
                            "configured": conf, "local": True})
            if conf and conf not in [m["name"] for m in e["models"]]:
                out.append({"label": _local_label(prof, conf, ["not installed"]), "profile": prof, "model": conf,
                            "configured": conf, "local": True})
        elif conf:
            note = ("Ollama not running" if e["error"].startswith("Ollama not running") else e["error"]) if e["error"] \
                else ("no models installed" if e["checked"] else "")
            out.append({"label": _local_label(prof, conf, [note]), "profile": prof, "model": conf, "configured": conf,
                        "local": True})
    return out


# ---- AI model per task (24 Nov, user): the top bar's choice stays the default for every task
TASKS = (("product", "Product data", "reading datasheets on Products → Import"),
         ("client", "Client requirements", "mapping a client's PDF or typed requirements (New project)"),
         ("library", "Library draft", "drafting a new category's Library (New category)"),
         ("redaction", "Redaction helper", "a LOCAL model that also looks for names when a PDF is redacted"))
SAME_AS_TOP = "Same as the top bar"
NO_REDACTION_AI = "None – patterns and the names list only"


def task_labels(task: str, choices: list[dict]) -> list[str]:
    """The task's drop-down: redaction only local models (never cloud – D19); the others every choice."""
    if task == "redaction":
        return [NO_REDACTION_AI] + [c["label"] for c in choices if c.get("local")]
    return [SAME_AS_TOP] + [c["label"] for c in choices]


def task_choice(task: str, overrides: dict | None, choices: list[dict], top: dict | None) -> dict | None:
    """The choice a task runs with: its override (stored as profile + model – labels change with Ollama's state)
    when that model is still listed, else the top bar's; redaction: its local model or None."""
    o = (overrides or {}).get(task) or {}
    hit = next((c for c in choices if o and c["profile"] == o.get("profile") and c["model"] == o.get("model")), None)
    if task == "redaction":
        return hit if hit and hit.get("local") else None
    return hit or top


def task_label_for(task: str, overrides: dict | None, choices: list[dict]) -> str:
    """What the task's drop-down shows now."""
    c = task_choice(task, overrides, choices, None)
    return c["label"] if c else (NO_REDACTION_AI if task == "redaction" else SAME_AS_TOP)


def task_overrides_text(overrides: dict | None, choices: list[dict]) -> str:
    """"Per task: Client requirements → openai – gpt-6-luna (cloud)" lines (top bar tooltip); "" = none set."""
    names = {k: n for k, n, _ in TASKS}
    lines = [f"{names[t]} → {task_choice(t, overrides, choices, None)['label']}" for t, _, _ in TASKS
             if task_choice(t, overrides, choices, None)]
    return ("Per task (Settings → AI model per task…):\n" + "\n".join(lines)) if lines else ""


def pick_ai_choice(choices: list[dict], profile: str | None, model_id: str | None,
                   default_profile: str | None = None) -> dict | None:
    """The remembered choice (profile + model), else that profile's configured model, else the default profile's."""
    for test in (lambda c: c["profile"] == profile and c["model"] == model_id,
                 lambda c: c["profile"] == profile and c["model"] == c["configured"],
                 lambda c: c["profile"] == default_profile and c["model"] == c["configured"],
                 lambda c: True):
        hit = next((c for c in choices if test(c)), None)
        if hit:
            return hit
    return None


# ---- Advanced → Compare with chosen models (24 Nov, user)
def choice_key(c: dict) -> str:
    """"profile/model" – the same key readers.cached_models() gives a saved reply."""
    return f"{c['profile']}/{c.get('model') or '?'}"  # a reply without a model id (mock) is saved as "?"


def compare_options(choices: list[dict], saved: set[str]) -> tuple[list[str], list[dict]]:
    """(labels of the models with a saved reply, the choices without one – for "Add a model"). A saved reply
    from a model no longer listed keeps its "profile – model" name; test (mock) choices are never added."""
    by_key = {choice_key(c): c for c in choices}
    labels = [by_key[k]["label"] if k in by_key else k.replace("/", " – ", 1)
              for k in sorted(saved, key=lambda k: (k not in by_key, k))]
    others = [c for c in choices if choice_key(c) not in saved and not c.get("test")]
    return labels, others


def compare_question(product: str, to_read: list[dict], costs: list[dict | None]) -> str:
    """Yes/No before reading one datasheet with models that have no saved reply yet (nothing is written)."""
    lines = []
    for c, avg in zip(to_read, costs):
        extra = ""
        if avg and avg.get("calls"):
            extra = f" – about {avg['seconds']:.0f} s" + ("" if c.get("local") else f", US${avg['cost']:.3f}")
        lines.append(f"• {c['label']}{extra}")
    return (f"{product} has no saved reply from:\n" + "\n".join(lines) +
            f"\n\nRead its datasheet with {'this model' if len(to_read) == 1 else 'these models'} now? One AI call "
            "each. Nothing is written to the master – the replies are only saved for comparing.")


# ---- Advanced → Compare: a product's saved replies – use one for the master, delete one (26 Nov, user)
def reply_rows(choices: list[dict], replies: list[dict]) -> list[dict]:
    """The saved-replies table: AI model (the drop-down's label when still listed), when saved, ✓ = in the master."""
    by_key = {choice_key(c): c["label"] for c in choices}
    return [{"id": r["key"], "model": by_key.get(r["key"], r["key"].replace("/", " – ", 1)),
             "saved": str(r["created"])[:16].replace("T", " "), "master": "✓" if r["in_master"] else ""}
            for r in replies]


def use_reply_question(product: str, label: str, p: dict) -> str:
    return (f"Use the reply from {label} for {product}?\n\n"
            f"• Its {p['rows']} values replace the product's values in the master ({p['changed']} differ from now).\n"
            f"• {p['kept_ok']} row(s) you set to OK keep OK (same value)"
            + (f"; {p['lost_ok']} OK row(s) get a new value and need checking again." if p["lost_ok"] else ".") +
            f"\n• {p['pending']} value(s) will be Pending – Review → Product specs.\n\n"
            "No AI call. A copy of the master is kept in masters\\history\\ first. Client copies keep the old values "
            "until they are refreshed from the master.")


def delete_reply_question(product: str, label: str, n_files: int, in_master: bool, bin_dir) -> str:
    return (f"Delete the saved reply from {label} for {product}?\n\n{n_files} file(s) move to the bin ({bin_dir}).\n"
            + ("The master's values came from this reply – they stay as they are. " if in_master else
               "The master is not touched. ") +
            "Reading this datasheet with this model again would call the AI.")
