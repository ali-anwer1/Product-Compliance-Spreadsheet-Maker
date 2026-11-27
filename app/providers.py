"""LLM backends behind one function: call(prompt, schema, doc) -> Reply.

Add a backend by writing a class with the same .call() signature and registering it in make_provider().
"""
import base64
import json
import os
import time
from dataclasses import dataclass, field
from pathlib import Path

import requests


@dataclass
class Doc:
    """What the model gets: always the PDF path; text is set when pdf_mode = "text".
    text = "" sends the prompt alone (no document) – used by the verifier pass (verify.py).
    tag picks the mock reply file: mock/<PDF name>.<tag>.json (empty = mock/<PDF name>.json)."""
    pdf: Path
    text: str | None = None
    tag: str = ""


@dataclass
class Reply:
    raw: str
    input_tokens: int = 0
    cached_tokens: int = 0
    output_tokens: int = 0
    web_calls: int = 0
    seconds: float = 0.0
    cost_usd: float = 0.0
    warnings: list[str] = field(default_factory=list)
    incomplete: bool = False  # cut off (token / context limit) – not cached, see common.Caller
    # Ollama's own split of the time (27 Nov): {"load": s, "read": s, "write": s} – loading the model, reading the
    # prompt, writing the reply. Tells whether a shorter prompt or a shorter reply would save time. {} = not known.
    timing: dict = field(default_factory=dict)


class ProviderError(Exception):
    def __init__(self, msg: str, fatal: bool = False):
        super().__init__(msg)
        self.fatal = fatal  # True = settings/connection problem, stop the whole run


# The name the model sees for the document. Never the real file name: client files are often named
# after the client or tender, and redaction only cleans the content (review finding 1).
SENT_NAME = "document.pdf"


def _user_text(prompt: str, doc: Doc) -> str:
    if not doc.text:  # None = the PDF is attached as a file; "" = no document at all
        return prompt
    return f"{prompt}\n\nDOCUMENT TEXT:\n{doc.text}"


# ---------------------------------------------------------------- Ollama (local)
def is_embedding_model(name: str, family: str = "") -> bool:
    """An embedding model (bge-m3, nomic-embed-text, embeddinggemma …) only turns text into numbers – it can't
    write the JSON a reading needs, so the window doesn't offer it (24 Nov). Ollama's /api/tags has no capability
    field, so this goes by the name and the BERT family – a guess; `run.py models` still lists every model."""
    n = name.casefold()
    return "embed" in n or n.startswith("bge") or "bert" in family.casefold()


def ollama_models(pcfg: dict, timeout: float = 3.0) -> tuple[list[dict], str]:
    """The models installed in Ollama (GET {host}/api/tags) – ([{"name", "size" (bytes), "params" ("4B"),
    "quant"}], "") or ([], why) when Ollama can't be reached. Sorted by name."""
    host = str(pcfg.get("host", "http://localhost:11434")).rstrip("/")
    try:
        r = requests.get(f"{host}/api/tags", timeout=timeout)
    except requests.RequestException:
        return [], f"Ollama not running ({host})"
    if r.status_code != 200:
        return [], f"Ollama answered HTTP {r.status_code}"
    try:
        items = r.json().get("models") or []
    except ValueError:
        return [], "Ollama's answer wasn't readable"
    out = []
    for m in items:
        d = m.get("details") or {}
        name = m.get("name") or m.get("model")
        if name:
            out.append({"name": name, "size": int(m.get("size") or 0), "params": d.get("parameter_size") or "",
                        "quant": d.get("quantization_level") or "",
                        "embedding": is_embedding_model(name, d.get("family") or "")})
    return sorted(out, key=lambda m: m["name"].casefold()), ""
def ollama_timing(data: dict) -> dict:
    """Ollama's durations (nanoseconds in /api/chat's reply) as seconds: load, read (the prompt), write (the reply)."""
    out = {}
    for key, field_ in (("load", "load_duration"), ("read", "prompt_eval_duration"), ("write", "eval_duration")):
        if data.get(field_):
            out[key] = round(int(data[field_]) / 1e9, 1)
    return out


def timing_text(timing: dict, input_tokens: int = 0, output_tokens: int = 0) -> str:
    """'load 2 s, read 31 s (210 tokens/s), write 241 s (13.4 tokens/s)' – '' when not known."""
    parts = []
    for key, toks in (("load", 0), ("read", input_tokens), ("write", output_tokens)):
        secs = timing.get(key)
        if secs is None:
            continue
        rate = f" ({toks / secs:.1f} tokens/s)" if toks and secs > 0 else ""
        parts.append(f"{key} {secs:.0f} s{rate}")
    return ", ".join(parts)


class Ollama:
    def __init__(self, cfg: dict):
        self.cfg = cfg
        self.host = cfg.get("host", "http://localhost:11434").rstrip("/")
        self.model = cfg["model"]
        self.num_ctx = int(cfg.get("num_ctx", 16384))

    def call(self, prompt: str, schema: dict, doc: Doc, web: bool = False) -> Reply:
        if doc.text is None:
            raise ProviderError("Ollama needs extracted text – set pdf_mode = \"text\" for this profile.")
        if web:
            raise ProviderError("--web is not available for local models.")
        body = {
            "model": self.model,
            "messages": [{"role": "user", "content": _user_text(prompt, doc)}],
            "format": schema,
            "stream": False,
            "options": {"num_ctx": self.num_ctx, "temperature": self.cfg.get("temperature", 0)},
        }
        if "think" in self.cfg:
            body["think"] = bool(self.cfg["think"])

        t0 = time.time()
        r = self._post(body)
        if r.status_code == 400 and "think" in body and "think" in r.text.lower():
            body.pop("think")  # model doesn't support the think switch – retry without it
            r = self._post(body)
        if r.status_code != 200:
            raise ProviderError(f"Ollama returned HTTP {r.status_code}: {r.text[:500]}",
                                fatal=r.status_code == 404)  # 404 = model not pulled
        data = r.json()
        rep = Reply(
            raw=data.get("message", {}).get("content", ""),
            input_tokens=int(data.get("prompt_eval_count") or 0),
            output_tokens=int(data.get("eval_count") or 0),
            seconds=round(time.time() - t0, 1),
            timing=ollama_timing(data),
        )
        if rep.input_tokens >= self.num_ctx - 64:
            rep.incomplete = True
            rep.warnings.append(
                f"prompt used {rep.input_tokens} of {self.num_ctx} context tokens – the end of the "
                "input was probably cut off. Raise num_ctx in config.toml."
            )
        if data.get("done_reason") == "length":
            rep.incomplete = True
            rep.warnings.append("the model stopped because it ran out of context – output is probably incomplete.")
        return rep

    def _post(self, body):
        try:
            return requests.post(f"{self.host}/api/chat", json=body, timeout=self.cfg.get("timeout_s", 1800))
        except requests.ConnectionError:
            raise ProviderError(f"Could not reach Ollama at {self.host}. Is it running? (try: ollama list)", fatal=True)


# ---------------------------------------------------------------- OpenAI (Responses API)
def api_key(cfg: dict) -> str | None:
    """The key for a cloud profile: the one saved in Windows Credential Manager (the window's Set API key…)
    first, then the environment variable named by api_key_env (18 Nov). The saved one wins, so an old expired
    environment variable can't override a key the person has just set."""
    import credentials
    name = cfg.get("api_key_env", "OPENAI_API_KEY")
    return credentials.get(name) or os.environ.get(name) or None


def key_source(cfg: dict) -> str:
    """Where api_key() finds the key: "saved", "environment" or "" (none)."""
    import credentials
    name = cfg.get("api_key_env", "OPENAI_API_KEY")
    return "saved" if credentials.get(name) else "environment" if os.environ.get(name) else ""


def check_key(cfg: dict) -> str:
    """Ask OpenAI whether the key works and may use the profile's model – one free request (no tokens).
    Returns a sentence for the log; raises ProviderError when it doesn't work."""
    prov = OpenAIResponses(cfg)
    import openai
    try:
        prov.client.models.retrieve(prov.model)
    except openai.AuthenticationError as e:
        raise ProviderError(f"OpenAI refused the API key (expired, revoked or mistyped). ({e})", fatal=True)
    except (openai.PermissionDeniedError, openai.NotFoundError) as e:
        raise ProviderError(f"The key works, but not for model {prov.model!r} – check the model id in config.toml "
                            f"and the key's project. ({e})", fatal=True)
    except Exception as e:
        raise ProviderError(f"Couldn't reach OpenAI to check the key: {e}")
    return f"OpenAI accepted the API key for model {prov.model}."


class OpenAIResponses:
    def __init__(self, cfg: dict):
        import openai  # imported here so local-only use doesn't need the package

        self.cfg = cfg
        key_env = cfg.get("api_key_env", "OPENAI_API_KEY")
        key = api_key(cfg)
        if not key:
            raise ProviderError(f"No API key: set one in the window (Settings → Set API key…) or in the environment "
                                f"variable {key_env}.", fatal=True)
        timeout = cfg.get("timeout_s", 600)
        self.client = openai.OpenAI(api_key=key, timeout=timeout)
        self.model = cfg["model"]
        if self.model == "CHANGE-ME":
            raise ProviderError("Set the model id for this profile in config.toml.", fatal=True)

    def call(self, prompt: str, schema: dict, doc: Doc, web: bool = False) -> Reply:
        content = []
        if doc.text is None:
            b64 = base64.b64encode(doc.pdf.read_bytes()).decode()
            content.append({"type": "input_file", "filename": SENT_NAME,
                            "file_data": f"data:application/pdf;base64,{b64}"})
        content.append({"type": "input_text", "text": _user_text(prompt, doc)})

        kwargs = dict(
            model=self.model,
            input=[{"role": "user", "content": content}],
            text={"format": {"type": "json_schema", "name": "extraction", "schema": schema, "strict": True}},
        )
        if web:
            kwargs["tools"] = [{"type": self.cfg.get("web_search_tool", "web_search")}]

        t0 = time.time()
        import openai
        try:
            resp = self.client.responses.create(**kwargs)
        except openai.AuthenticationError as e:
            # expired, revoked or mistyped key: every other PDF would fail the same way
            raise ProviderError("OpenAI refused the API key (expired, revoked or mistyped). Create a new key at "
                                f"platform.openai.com and set it with Settings → Set API key… in the window. ({e})",
                                fatal=True)
        except (openai.PermissionDeniedError, openai.NotFoundError) as e:
            # no access or wrong model id: every other PDF would fail the same way
            raise ProviderError("API call failed – check the model id in config.toml and that this key may "
                                f"use it: {e}", fatal=True)
        except Exception as e:  # other errors (rate limit after retries, bad file …) affect this PDF only
            raise ProviderError(f"API call failed: {e}")

        u = resp.usage
        cached = getattr(getattr(u, "input_tokens_details", None), "cached_tokens", 0) or 0
        web_calls = sum(1 for o in (resp.output or []) if getattr(o, "type", "") == "web_search_call")
        rep = Reply(
            raw=resp.output_text or "",
            input_tokens=u.input_tokens, cached_tokens=cached, output_tokens=u.output_tokens,
            web_calls=web_calls, seconds=round(time.time() - t0, 1),
        )
        c = self.cfg
        rep.cost_usd = round(
            (rep.input_tokens - cached) / 1e6 * c.get("price_input_per_m", 0)
            + cached / 1e6 * c.get("price_cached_per_m", 0)
            + rep.output_tokens / 1e6 * c.get("price_output_per_m", 0)
            + web_calls * c.get("price_web_per_call", 0), 5)
        if getattr(resp, "status", "completed") != "completed":
            rep.incomplete = True
            rep.warnings.append(f"response status was {resp.status} – output may be incomplete.")
        return rep


# ---------------------------------------------------------------- test double
class Mock:
    """Returns a canned reply from mock/<model name>.json – for testing the workbook side without an LLM."""

    def __init__(self, cfg: dict):
        self.dir = Path(cfg.get("dir", "mock"))

    def call(self, prompt: str, schema: dict, doc: Doc, web: bool = False) -> Reply:
        f = self.dir / (f"{doc.pdf.stem}.{doc.tag}.json" if doc.tag else f"{doc.pdf.stem}.json")
        if not f.exists():
            raise ProviderError(f"mock reply {f} not found")
        return Reply(raw=f.read_text(encoding="utf-8"))


def make_provider(cfg: dict):
    kind = cfg.get("provider")
    if kind == "ollama":
        return Ollama(cfg)
    if kind == "openai":
        return OpenAIResponses(cfg)
    if kind == "mock":
        return Mock(cfg)
    raise ProviderError(f"Unknown provider {kind!r} in config.toml", fatal=True)
