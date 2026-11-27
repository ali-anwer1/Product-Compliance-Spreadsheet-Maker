"""Verifier pass (`--verify`): a second, small model call that checks each extracted value against
its own quote and the Library definition – nothing else.

Why: the quote check proves a quote is real, not that it belongs to the attribute. A real quote
under the wrong ID ("Wireless range: Up to 30m" given as the microphone pickup range) passes every
other check. The keyword check (Library columns H–I) catches the obvious cases; this catches the
rest, at the cost of one extra call per PDF.

What the verifier sees: for each row, the attribute name, unit, check type and "What to look for",
the value and the quote / client wording. No PDF, no other rows' context – so the call is small
(roughly 60 tokens per row) and the model can't "fix" a value from memory. It only answers
match / mismatch / unsure; it never changes a value. A mismatch or unsure makes the row Pending
(specs) or adds a CHECK: flag (client). Workbook formulas still decide compliance (decision 1).

Which rows: only rows that would otherwise need no review – Auto / Auto (config) for specs, rows
with no flag for client. Rows already flagged get a person's eyes anyway.
"""
import json
from pathlib import Path

from common import Caller, Doc, resolve_profile

VERDICTS = ["match", "mismatch", "unsure"]

SPECS_TASK = (
    "You are checking data extracted from a product datasheet. You get rows, each with an attribute "
    "definition, the extracted VALUE and the QUOTE (the words copied from the datasheet as evidence).\n"
    "For each row decide:\n"
    "- match: the quote is about this attribute (not a different feature of the product), and the value "
    "follows from the quote using the unit and the guidance;\n"
    "- mismatch: the quote is about a different feature (e.g. Bluetooth range given as microphone pickup "
    "range, packaging size as device size, standby time as talk time), or the value does not follow from it;\n"
    "- unsure: the quote is too vague to tell.\n"
    "Judge only from the quote and the definition. Do not use your own knowledge of the product. "
    "Reason: under 15 words, say what is wrong for mismatch / unsure, empty for match. "
    "Return one object per row, with the row's id."
)
CLIENT_TASK = (
    "You are checking how a client's requirement document was mapped to a product checklist. You get "
    "rows, each with a checklist attribute definition, the required VALUE and the CLIENT WORDING "
    "(the client's words copied from the document).\n"
    "For each row decide:\n"
    "- match: the wording states a requirement for this attribute, and the value is that requirement's "
    "threshold or answer, using the unit and the guidance;\n"
    "- mismatch: the wording is about a different attribute, or the value does not follow from it "
    "(e.g. a maximum taken as a minimum, the wrong number of two);\n"
    "- unsure: the wording is too vague to tell.\n"
    "Judge only from the wording and the definition. Reason: under 15 words, say what is wrong for "
    "mismatch / unsure, empty for match. Return one object per row, with the row's id."
)


def _schema(ids: list[str]) -> dict:
    return {
        "type": "object",
        "properties": {"rows": {"type": "array", "items": {
            "type": "object",
            "properties": {"id": {"type": "string", "enum": ids},
                           "verdict": {"type": "string", "enum": VERDICTS},
                           "reason": {"type": "string"}},
            "required": ["id", "verdict", "reason"], "additionalProperties": False}}},
        "required": ["rows"], "additionalProperties": False,
    }


def _prompt(task: str, items: list[dict]) -> str:
    lines = [task, "", "ROWS (one JSON object per line):"]
    lines += [json.dumps(i, ensure_ascii=False) for i in items]
    return "\n".join(lines)


class Verifier:
    """One verifier call per PDF, through the reply cache (re-runs are free)."""

    def __init__(self, cfg: dict, run_profile: str, refresh: bool = False, cache_only: bool = False,
                 run_model: str | None = None):
        vcfg = cfg.get("verify", {})
        # [verify] profile wins; otherwise the run's own profile with the run's model (6b: a chosen local model)
        self.profile, self.pcfg = resolve_profile(cfg, vcfg.get("profile") or run_profile,
                                                  None if vcfg.get("profile") else run_model)
        self.cfg, self.refresh, self.cache_only = cfg, refresh, cache_only
        self.callers = {}

    def _call(self, task: str, pdf: Path, prompt: str, ids: list[str], tag: str) -> dict:
        caller = self.callers.setdefault(task, Caller(self.cfg, self.profile, self.pcfg, task, refresh=self.refresh,
                                                      cache_only=self.cache_only))
        doc = Doc(pdf=pdf, text="", tag=task)  # prompt only – the document is never sent
        rep, _, _ = caller.get(pdf, prompt, _schema(ids), doc, True, f"{tag} verify:")
        from validate import parse_ai_json
        data = parse_ai_json(rep.raw)
        out = {}
        for r in data.get("rows") or []:
            if isinstance(r, dict) and r.get("id") in ids and r.get("id") not in out:
                out[r["id"]] = (str(r.get("verdict", "")).lower(), str(r.get("reason", "")).strip())
        return out

    # ---- specs
    def check_specs(self, res, library, pdf: Path, tag: str) -> tuple[int, str]:
        """Marks rows Pending when the verifier says mismatch / unsure. Returns (flagged, warning)."""
        attr = {a.id: a for a in library}
        rows = [r for r in res.rows if r.review != "Pending" and str(r.value) != "Not stated" and r.quote]
        if not rows:
            return 0, ""
        items = [{"id": r.id, "attribute": attr[r.id].name, "unit": attr[r.id].unit or "-",
                  "check": attr[r.id].check, "guidance": attr[r.id].look_for, "value": str(r.value),
                  "quote": r.quote} for r in rows]
        try:
            verdicts = self._call("verify_specs", pdf, _prompt(SPECS_TASK, items), [r.id for r in rows], tag)
        except Exception as e:  # a failed verifier must not stop the import (ProviderError, bad JSON, …)
            return 0, f"verifier failed – rows not verified: {e}"
        flagged = 0
        for r in rows:
            verdict, why = verdicts.get(r.id, ("", ""))
            if verdict == "match":
                continue
            r.reasons.append(f"verifier: {verdict or 'no verdict'}" + (f" – {why}" if why else ""))
            r.review = "Pending"
            flagged += 1
        return flagged, ""

    # ---- client
    def check_client(self, res, library, pdf: Path, tag: str) -> tuple[int, str]:
        attr = {a.id: a for a in library}
        rows = [r for r in res.rows if not r.flags and r.id in attr and r.wording]
        if not rows:
            return 0, ""
        items = [{"id": r.id, "attribute": attr[r.id].name, "unit": attr[r.id].unit or "-",
                  "check": attr[r.id].check, "guidance": attr[r.id].look_for,
                  "value": "" if r.value is None else str(r.value),
                  **({"value2": str(r.value2)} if r.value2 not in (None, "") else {}),
                  "client_wording": r.wording} for r in rows]
        try:
            verdicts = self._call("verify_client", pdf, _prompt(CLIENT_TASK, items), [r.id for r in rows], tag)
        except Exception as e:
            return 0, f"verifier failed – rows not verified: {e}"
        flagged = 0
        for r in rows:
            verdict, why = verdicts.get(r.id, ("", ""))
            if verdict == "match":
                continue
            r.flags.append(f"verifier: {verdict or 'no verdict'}" + (f" – {why}" if why else ""))
            flagged += 1
        return flagged, ""


def verifier_for(cfg: dict, args, profile: str, pcfg: dict) -> "Verifier | None":
    """The --verify pass of a specs / client run (also when config.toml [verify] always = true), else None."""
    if args.verify or cfg.get("verify", {}).get("always", False):
        return Verifier(cfg, profile, refresh=args.refresh, run_model=pcfg.get("model"))
    return None
