"""Review screen: Product specs, Client requirements and Library tabs, their Edit forms and the Library fix form."""
from gui.model.common import NO_CHANGE, fmt_value, one_line
from gui.model.new_project import CHECK_HINTS, attribute_hint, rule_for


# ---- Readability (stage 7b, 23 Nov): Edit forms, heading tips, plain names
DECISION_LABELS = {"": "(not decided – stays Pending)", "OK": "OK – the value is right",
                   "Fix": "Fix – type the right value below", "Not stated": "Not stated – the datasheet doesn't give it"}


SPEC_TIPS = {"model": "The product (its datasheet's file name). Double-click a row for the Edit form.",
             "attribute": "The Library attribute this value is for.",
             "value": "The value the AI read from the datasheet.",
             "decision": "Your decision: OK, Fix (with a new value) or Not stated. Empty = not decided yet.",
             "new_value": "The right value, for Fix."}
CHECK_TIPS = {"attr": "The Library attribute the client's requirement was mapped to. Double-click a row for the "
                      "Edit form (also to map it to another attribute).",
              "rule": "How a product is compared: at least, at most, between, must cover, Yes / No, contains.",
              "value": "The client's value for this rule.",
              "value2": "Only for ranges (between / must cover): the upper limit. Empty otherwise.",
              "unit": "The Library's unit for this attribute.",
              "priority": "Mandatory / Important / Optional – how much it counts (Mandatory misses rank first).",
              "flags": "Why the script wasn't sure (it marked the row CHECK)."}
LIB_TIPS = {"req": "The Library row (ID and attribute). Double-click for the form with every field.",
            "flags": "What the last Library check found suspicious.",
            "fix": "The script's suggested change, if it has one. Tick Apply to use it.",
            "kept": f"{NO_CHANGE}: you looked at the flag and the row is right as it is – hidden until the flag changes."}


def spec_form(r: dict, d: dict | None) -> tuple[str, str, list[dict]]:
    """Edit form of a Product specs row: (title, note, fields)."""
    d = d or {}
    note = spec_detail(r) + "\n\nOK = the value is right · Fix = type the right value · Not stated = the datasheet " \
                            "doesn't give it (double-click the model in the table to open the datasheet)."
    unit = f" ({r['unit']})" if r.get("unit") else ""
    fields = [{"key": "decision", "label": "Decision", "value": DECISION_LABELS.get(d.get("decision", ""), ""),
               "choices": list(DECISION_LABELS.values())},
              {"key": "new_value", "label": f"New value{unit}", "value": d.get("value", ""),
               "hint": f"Only for Fix. Rule: {rule_for(r.get('check'))}" + (f", unit {r['unit']}" if r.get("unit") else "")
                       + " – a number for at least / at most, Yes or No for Yes / No."}]
    return f"Check {r['model']} – {r['attribute']}", note, fields


def spec_form_result(r: dict, out: dict, decisions: dict):
    """The form's changed fields → the decision (a typed value means Fix)."""
    label_to = {v: k for k, v in DECISION_LABELS.items()}
    cur = decisions.get(spec_key(r), {})
    dec = label_to.get(out.get("decision"), cur.get("decision", "")) if "decision" in out else cur.get("decision", "")
    val = out.get("new_value", cur.get("value"))
    if val is not None and str(val).strip():
        dec = "Fix" if dec in ("", "OK") else dec
    set_spec_decision(decisions, r, dec, val if dec == "Fix" else None)


def check_form(r: dict, e: dict | None, choices: list[dict] | None, examples: dict | None
               ) -> tuple[str, str, list[dict]]:
    """Edit form of a Client requirements CHECK row: (title, note, fields). Up to is read-only unless the rule is
    a range; Other attribute = the Library drop-down (type to narrow)."""
    e = e or {}
    by_id = {c["id"]: c for c in (choices or [])}
    t = check_target(r, e, by_id)
    rng = t["check"] in RANGE_CHECKS
    unit = f" ({t['unit']})" if t.get("unit") else ""
    new = (e.get("new_id") or "").upper()
    fields = [{"key": "value", "label": f"Requirement{unit}", "value": e.get("value", fmt_value(r["value"])),
               "hint": CHECK_HINTS.get(t["check"], "") if t.get("check") else ""},
              {"key": "value2", "label": f"Up to{unit}", "value": e.get("value2", fmt_value(r["value2"])),
               "readonly": not rng and not str(e.get("value2", fmt_value(r["value2"]))).strip(),
               "hint": "The upper limit of the range." if rng else
               f"Not used for “{rule_for(t['check'])}” – leave it empty" +
               (" (it holds a value now: clear it)." if str(e.get("value2", fmt_value(r["value2"]))).strip() else ".")},
              {"key": "priority", "label": "Priority", "value": e.get("priority") or r["priority"],
               "choices": [p for p in PRIORITIES if p]},
              {"key": "new_id", "label": "Map to another attribute",
               "value": by_id[new]["label"] if new in by_id else KEEP_ATTRIBUTE,
               "choices": other_id_choices(choices), "filter": True,
               "hint": "Only if the AI chose the wrong attribute – type a few letters to narrow the list."}]
    note = check_detail(r, e, choices, examples) + "\n\nOK keeps your changes and ticks the row Done; Save writes " \
                                                    "the Done rows into the client copy and clears their CHECK mark."
    return f"Check {r['id']} {r['attribute']}", note, fields


def check_form_result(r: dict, out: dict, edits: dict, choices: list[dict] | None):
    for key, v in out.items():
        if key == "new_id":
            v = other_id_from_label(v, choices)
        set_check_edit(edits, r, key, v)
    if not out:  # OK without changes = the row is right as it is
        set_check_edit(edits, r, "done", True)


# ---------------------------------------------------------------- Review screen (stage 4, 18 Nov)
DECISIONS = ["", "OK", "Fix", "Not stated"]  # "" = not decided (the row stays Pending)
ALL_GROUPS = "(all reasons)"
ALL_MODELS = "(all products)"
PRIORITIES = ["", "Mandatory", "Important", "Optional"]  # "" = leave as it is


def spec_key(row: dict) -> tuple[str, str]:
    """A decision belongs to model + ID (apply_spec_decisions changes the first row of that pair)."""
    return row["model"].casefold(), row["id"].casefold()


def spec_groups(rows: list[dict], model_filter: str = "") -> list[dict]:
    """The reason groups of pending_specs() rows – each row in its FIRST reason's group, so the counts add up.
    [{"id": group, "group", "rows": [row …], "count"}], biggest group first."""
    groups: dict[str, list] = {}
    for r in rows:
        if model_filter and model_filter != ALL_MODELS and r["model"] != model_filter:
            continue
        groups.setdefault(r["groups"][0] if r["groups"] else "(no reason recorded)", []).append(r)
    out = [{"id": g, "group": g, "rows": rs, "count": len(rs)} for g, rs in groups.items()]
    return sorted(out, key=lambda g: (-g["count"], g["group"].casefold()))


def spec_group_rows(groups: list[dict], decisions: dict) -> list[dict]:
    """Rows of the groups table: reason, rows, decided."""
    out = [{"id": ALL_GROUPS, "group": ALL_GROUPS, "count": sum(g["count"] for g in groups),
            "decided": sum(1 for g in groups for r in g["rows"] if decisions.get(spec_key(r), {}).get("decision"))}]
    for g in groups:
        out.append({"id": g["id"], "group": g["group"], "count": g["count"],
                    "decided": sum(1 for r in g["rows"] if decisions.get(spec_key(r), {}).get("decision"))})
    return out


def spec_table_row(r: dict, d: dict | None) -> dict:
    d = d or {}
    return {"id": str(r["row"]), "model": r["model"], "attribute": f"{r['id']}  {r['attribute']}",
            "value": fmt_value(r["value"]) + (f" {r['unit']}" if r.get("unit") and r["value"] not in (None, "", "Not stated") else ""),
            "quote": one_line(r["quote"]) or "(no quote)", "decision": d.get("decision", ""),
            "new_value": d.get("value", ""), "_row": r}


def spec_detail(r: dict | None) -> str:
    """The text under the table for the selected row: every reason, the source, the whole quote."""
    if not r:
        return "Select a row to see why it needs checking. Double-click it for the form; Open datasheet opens the PDF."
    lines = [f"{r['model']} – {r['id']} {r['attribute']} ({r['check'] or '?'}" + (f", {r['unit']}" if r["unit"] else "") +
             f"): {fmt_value(r['value'])}"]
    lines.append("Why: " + ("; ".join(r["reasons"]) or "(no reason recorded)"))
    if r["quote"]:
        lines.append(f"Quote: “{one_line(r['quote'])}”")
    if r["source"]:
        lines.append(f"Source: {one_line(r['source'], 300)}")
    return "\n".join(lines)


def set_spec_decision(decisions: dict, r: dict, decision: str, value=None):
    """Fix with a new value; typing a new value means Fix; an empty decision removes it."""
    k = spec_key(r)
    if value is not None and str(value).strip() and decision in ("", "OK"):
        decision = "Fix"
    if not decision:
        decisions.pop(k, None)
        return
    d = {"decision": decision}
    if decision == "Fix":
        d["value"] = str(value if value is not None else decisions.get(k, {}).get("value", "")).strip()
    decisions[k] = d


def spec_decisions(rows: list[dict], decisions: dict) -> tuple[list[dict], list[str]]:
    """decisions → the list apply_spec_decisions takes, and problems found before saving (a Fix without a
    value, or a value the attribute's check can't take – the same test apply uses)."""
    from apply import cell_value
    out, problems, seen = [], [], set()
    for r in rows:
        k = spec_key(r)
        d = decisions.get(k)
        if not d or k in seen:
            continue
        seen.add(k)
        item = {"model": r["model"], "id": r["id"], "decision": d["decision"]}
        if d["decision"] == "Fix":
            _, why = cell_value(d.get("value"), r["check"], r["unit"], r["attribute"])
            if why:
                problems.append(f"{r['model']} {r['id']} {r['attribute']}: {why}")
            item["value"] = d.get("value", "")
        out.append(item)
    return out, problems


def decided_text(n_decided: int, n_rows: int, what: str = "rows") -> str:
    if not n_rows:
        return ""
    return f"Decided {n_decided} of {n_rows} {what} · undecided rows stay as they are"


# ---- Client requirements tab
KEEP_ATTRIBUTE = "(keep this attribute)"  # first entry of the Other ID drop-down: undoes a re-map (21 Nov)
RANGE_CHECKS = ("RANGE", "COVERS")      # the only rules that use Up to (Value 2)


def other_id_choices(choices: list[dict] | None) -> list[str]:
    """The Other ID drop-down: keep, then the Library's labels "Name (unit)  [ID]" (as in the typed table)."""
    return [KEEP_ATTRIBUTE] + [c["label"] for c in (choices or [])]


def other_id_from_label(label: str, choices: list[dict] | None) -> str:
    """A picked Other ID label → the Library ID to store ("" = keep the row's own attribute)."""
    c = next((c for c in (choices or []) if c["label"] == label), None)
    return c["id"] if c else ""


def check_target(r: dict, e: dict | None, by_id: dict | None = None) -> dict:
    """The attribute a CHECK row will be saved as – its own, or the one picked in Other ID – with the fields
    attribute_hint() reads (id, name, check, unit, look_for)."""
    by_id = by_id or {}
    new = ((e or {}).get("new_id") or "").upper()
    if new and new != r["id"] and new in by_id:
        c = by_id[new]
        return {**c, "remapped": True}
    c = by_id.get(r["id"]) or {}
    return {"id": r["id"], "name": r["attribute"] or c.get("name", ""), "check": (r["check"] or c.get("check", "")).upper(),
            "unit": r["unit"] or c.get("unit", ""), "look_for": c.get("look_for", ""), "remapped": False}


def check_table_row(r: dict, e: dict | None, choices: list[dict] | None = None) -> dict:
    """A CHECK row of check_rows() with the person's edits e ({"value", "value2", "priority", "new_id", "done"}).
    Columns as in the typed table (21 Nov): Attribute · Rule · Requirement · Up to · Unit, then Priority, Other ID,
    the client's wording and the flags. Rule and Unit follow a re-mapped attribute."""
    e = e or {}
    by_id = {c["id"]: c for c in (choices or [])}
    t = check_target(r, e, by_id)

    def shown(key, cur):
        return e[key] if key in e else fmt_value(cur)
    new = (e.get("new_id") or "").upper()
    attr = f"{r['id']}  {r['attribute']}".strip()
    if t.get("remapped"):  # 7b: no Other ID column any more – the row says where it goes
        attr = f"{r['id']} → {t['id']}  {t['name']}"
    return {"id": r["id"], "attr": attr, "rule": rule_for(t["check"]),
            "value": shown("value", r["value"]), "value2": shown("value2", r["value2"]), "unit": t["unit"] or "",
            "priority": e.get("priority") or r["priority"],
            "new_id": by_id[new]["label"] if new in by_id else new,
            "wording": one_line(r["wording"]), "flags": one_line("; ".join(r["flags"])),
            "_tick": bool(e.get("done")), "_row": r}


def check_detail(r: dict | None, e: dict | None = None, choices: list[dict] | None = None,
                 examples: dict | None = None) -> str:
    """The text under the Client requirements table: rule, unit, what to type and an example (as the typed
    table, 21 Nov), whether Up to applies, then the client's wording, the flags and the model's note."""
    if not r:
        return ("Select a row to see the client's wording, why it was flagged and what to type. Double-click it for "
                "the form (Requirement, Up to, Priority, Map to another attribute); tick Done if it is right as it is.")
    by_id = {c["id"]: c for c in (choices or [])}
    t = check_target(r, e, by_id)
    lines = []
    if t["remapped"]:
        lines.append(f"Re-mapped: {r['id']} {r['attribute']} → {t['id']} {t['name']} (saved under {t['id']}).")
    if t["name"] and t["check"]:
        lines += attribute_hint({**t, "name": f"{t['id']} {t['name']}"}, examples).split("\n")
    else:  # NEW-xx: not in the Library
        lines.append(f"{r['id']} is not in the Library – pick the attribute it belongs to (Edit… → Map to another "
                     "attribute), or tick Done to keep it as a new requirement (it isn't scored).")
    v2 = (e or {}).get("value2", fmt_value(r["value2"]))
    if t["check"] and t["check"] not in RANGE_CHECKS:
        lines.append(f"Up to: not used for “{rule_for(t['check'])}” – leave it empty" +
                     (f" (it holds {v2} now: clear it)." if str(v2).strip() else "."))
    lines += [f"Client's wording: “{one_line(r['wording'])}”", "Flagged: " + "; ".join(r["flags"])]
    if r["note"]:
        lines.append(f"Model's note: {one_line(r['note'], 300)}")
    return "\n".join(lines)


def set_check_edit(edits: dict, r: dict, key: str, value):
    """An edit marks the row done (✓): it will be saved, and its CHECK note cleared. Other ID = the row's own ID
    (or empty) removes the re-map."""
    e = edits.setdefault(r["id"], {})
    if key == "done":
        e["done"] = bool(value)
        if not e["done"] and len(e) == 1:
            edits.pop(r["id"])
        return
    v = str(value).strip() if value is not None else ""
    if key == "new_id" and v.upper() in ("", r["id"]):
        e.pop("new_id", None)
    else:
        e[key] = v
    e["done"] = True


def check_fixes(rows: list[dict], edits: dict) -> list[dict]:
    """edits → the list apply_check_fixes takes (only rows ticked ✓; unchanged fields left out)."""
    out = []
    for r in rows:
        e = edits.get(r["id"])
        if not e or not e.get("done"):
            continue
        f = {"id": r["id"]}
        for key in ("value", "value2"):
            if key in e and e[key] != fmt_value(r[key]):
                f[key] = e[key]
        if e.get("priority") and e["priority"] != r["priority"]:
            f["priority"] = e["priority"]
        if e.get("new_id") and e["new_id"].upper() != r["id"]:
            f["new_id"] = e["new_id"].upper()
        out.append(f)
    return out


# ---- Library tab
FIX_SEP = "  ⏎  "  # the fix's lines on one line in the table


def library_table_row(r: dict, e: dict | None) -> dict:
    e = e or {}
    fix = e.get("fix", r["fix"])
    return {"id": r["id"], "req": f"{r['id']}  {r['attribute']}", "check": r["check"],
            "flags": one_line(" | ".join(r["flags"])) or "(no flag – a fix is waiting)",
            "fix": FIX_SEP.join(x.strip() for x in str(fix or "").splitlines() if x.strip()) or "(no suggested fix)",
            "_tick": e.get("apply", r["apply"]), "kept": "kept" if e.get("keep", r.get("keep")) else "", "_row": r}


def library_detail(r: dict | None, e: dict | None = None) -> str:
    if not r:
        return ("Select a row to see the script's flags and its suggested fix. Double-click the row to edit the fix; "
                "tick Apply to use it.")
    e = e or {}
    fix = e.get("fix", r["fix"])
    lines = [f"{r['id']} {r['attribute']} – {r['check']}" + (f", {r['unit']}" if r["unit"] else "") +
             (f", {r['priority']}" if r["priority"] else ""), f"Keywords: {r['keywords'] or '(none)'}"
             + (f"   Exclude: {r['exclude']}" if r["exclude"] else "")]
    lines += ["Flags: " + (" | ".join(r["flags"]) or "(none)"), "Suggested fix: " + (one_line(fix.replace("\n", " ; "))
                                                                                     if fix else "(none)")]
    return "\n".join(lines)


def library_marks(rows: list[dict], edits: dict) -> list[dict]:
    """edits ({id: {"apply", "keep", "fix"}}) → the marks apply_library_marks takes – only rows that changed."""
    out = []
    for r in rows:
        e = edits.get(r["id"])
        if not e:
            continue
        m = {"id": r["id"], "apply": e.get("apply", r["apply"]), "keep": bool(e.get("keep", r.get("keep", False)))}
        if "fix" in e and e["fix"] != r["fix"]:
            m["fix"] = e["fix"]
        if m["apply"] != r["apply"] or m["keep"] != bool(r.get("keep", False)) or "fix" in m:
            out.append(m)
    return out


# ---- Library fix form (19 Nov: fields instead of 'Field → value' text)
FIX_FIELDS = [("name", "Attribute"), ("unit", "Unit"), ("check", "Check"), ("priority", "Priority"),
              ("look_for", "What to look for"), ("keywords", "Keywords"), ("exclude", "Exclude"), ("mapping", "Mapping")]
FIX_EXAMPLE = ("Change only what's wrong and leave the rest. Example: Keywords  touch driver; driver-free  "
               "(separate keywords with ;). Empty a field to clear it.")


def fix_current(r: dict) -> dict:
    """A Library row's values as the form shows them (field key → text)."""
    return {"name": r.get("attribute", ""), "unit": r.get("unit", ""), "check": r.get("check", ""),
            "priority": r.get("priority", ""), "look_for": r.get("look_for", ""), "keywords": r.get("keywords", ""),
            "exclude": r.get("exclude", ""), "mapping": r.get("mapping", "")}


def fix_fields(r: dict, fix: str | None) -> tuple[dict, set, list]:
    """The form's starting values: the row's current values with the (suggested or edited) fix applied.
    Returns (values, fields the fix changes, lines of the fix the form can't show – problems)."""
    from library_cmd import parse_fix
    values = fix_current(r)
    edits, problems = parse_fix(fix or "")
    changed = set()
    for f, v in edits:
        if f in values:
            values[f] = v
            changed.add(f)
    return values, changed, problems


def fix_text(r: dict, values: dict) -> str:
    """Form values → the fix text kept in Library column M ('Field: value' lines, only what differs;
    an emptied field = '(none)')."""
    from library_cmd import FIELDS, NONE
    cur = fix_current(r)
    lines = []
    for f, _ in FIX_FIELDS:
        new = " ".join(str(values.get(f, "")).split()) if f != "look_for" else str(values.get(f, "")).strip()
        if new == (cur.get(f) or "").strip():
            continue
        if f == "check":
            new = new.upper()
        lines.append(f"{FIELDS[f]}: {new or NONE}")
    return "\n".join(lines)


def spec_changed(row: dict) -> bool:
    return bool(row.get("decision"))


def check_changed(r: dict, e: dict | None) -> bool:
    """A CHECK row is changed once it is ticked or a cell was edited."""
    return bool(e) and (bool(e.get("done")) or any(k in e for k in ("value", "value2", "priority", "new_id")))


def library_changed(r: dict, e: dict | None) -> bool:
    return bool(library_marks([r], {r["id"]: e} if e else {}))


# ---------------------------------------------------------------- 19 Nov fix 5: Library rows kept as they are
def library_shown(rows: list[dict], edits: dict, show_kept: bool) -> list[dict]:
    """The Library tab's rows: kept rows (N = Keep, or marked Keep and not saved yet) only with Show kept rows."""
    if show_kept:
        return list(rows)
    return [r for r in rows if not (edits.get(r["id"], {}).get("keep", r.get("keep", False)))]


def set_library_keep(edits: dict, r: dict, keep: bool):
    """Keep as is (or undo it) for one Library row: a kept row isn't applied."""
    e = edits.setdefault(r["id"], {})
    e["keep"] = keep
    if keep:
        e["apply"] = False
    if e.get("keep", False) == bool(r.get("keep", False)) and e.get("apply", r["apply"]) == r["apply"] and \
            ("fix" not in e or e["fix"] == r["fix"]):
        edits.pop(r["id"], None)


def still_flagged_text(value: dict | None) -> str:
    """After Apply ticked fixes: the rows a fix was applied to whose check is still true, and what to do."""
    v = value or {}
    lines = [f"{x['id']} {x.get('attribute', '')}: still {' | '.join(x['flags'])}" for x in v.get("still_flagged", [])]
    lines += [f"{x['id']}: not applied – {x['why']}" for x in v.get("not_applied", [])]
    if not lines:
        return ""
    return ("These rows are still flagged after the fix:\n\n" + "\n".join(lines) +
            f"\n\nIf there is nothing more to fix (e.g. the datasheets don't state it), select the row and press "
            f"{NO_CHANGE} – it is then hidden here and every Library check leaves it hidden while its flag stays the same.")
