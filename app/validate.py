"""Validation of the AI output – a Python port of the rules in AddProductSpecs.ts, tightened.

Additions to the Office Script (nothing was relaxed):
  - a stated value with an empty Source, or a Source that says "not stated", is flagged;
  - a Source that sounds like a guess (infer / imply / likely / typical / presume / guess /
    probably / deduce) is flagged;
  - a WEB: source with no URL, or a WEB: source when web search was off, is flagged;
  - quote check: every stated value must come with a short verbatim quote, and the quote must be
    found in the PDF text (DocText). For a MIN/MAX/RANGE value the number must be in the quote.
    A model that invents a value has no real text to quote, so this catches most made-up values.
    It can't catch a real quote used for the wrong attribute.
  - reasons are returned per row so they can go in the review report.

DocText and number_in() are written to be reused by round 2 (client-spec mapping).
"""
import json
import re
import unicodedata
from collections import defaultdict
from dataclasses import dataclass, field

from prompts import Attribute

NUMBER_RE = re.compile(r"^-?\d+(\.\d+)?$")
NUMERIC_CHECKS = ("MIN", "MAX", "RANGE", "COVERS")

# 10 Nov: "5000:1", "<0.5", "≥ 50,000" are numbers for a MIN/MAX/RANGE check – the bound sign or the
# ":1" of a ratio is dropped. Only when what is left is a plain number.
_BOUND_RE = re.compile(r"^\s*(?:[<>≤≥]=?|up to|max\.?|min\.?)\s*", re.I)  # ＜＞ become <> (NFKC)
_RATIO_RE = re.compile(r"\s*:\s*1\s*$")


def plain_number_text(t: str) -> str:
    """"5000:1" → "5000", "<0.5" → "0.5", "＞50000" → "50000"; anything else unchanged."""
    s = unicodedata.normalize("NFKC", t or "").strip()
    s = _RATIO_RE.sub("", _BOUND_RE.sub("", s))
    s = re.sub(r"(?<=\d),(?=\d{3}(?!\d))", "", s)
    return s if NUMBER_RE.match(s) else t


# 13 Nov: write a number the way Excel can compare it, for spec values and client requirements alike, so the
# Compliance sheet decides instead of a person ("expected a number" was the commonest client CHECK).
#   3840 × 2160 / 4K / UHD → 2160 (vertical lines; a camera row in MP → 8.3 MP), "≥ 50,000 hours" → 50000,
#   "3000:1" → 3000, "450 cd/m²" → 450, "≤ 9.5 ms" → 9.5.
_RES_PAIR_RE = re.compile(r"^\s*(\d{3,5})\s*[x×*]\s*(\d{3,5})(?!\s*[x×*]\s*\d)(?:\s*(?:pixels?|px|p))?\b", re.I)
_RES_WORDS = [("8k", 4320), ("4320p", 4320), ("4k", 2160), ("2160p", 2160), ("ultra hd", 2160), ("uhd", 2160),
              ("wqhd", 1440), ("qhd", 1440), ("1440p", 1440), ("2k", 1440), ("full hd", 1080), ("fhd", 1080),
              ("1080p", 1080), ("720p", 720), ("hd ready", 720)]
_RES_NAME_RE = re.compile(r"resolution|pixel|lines", re.I)
_MP_RE = re.compile(r"\bmp\b|mega\s*pixel", re.I)
_UNIT_TAIL_RE = re.compile(r"^\s*([+-]?\d+(?:\.\d+)?)\s*(?:[a-zA-Z°%/\"'.µΩ()\s-]*)$")


def normalise_number(text, unit: str = "", name: str = "") -> "tuple[int | float | None, str]":
    """(number, note) for a MIN/MAX/RANGE value written with units, a bound sign, a ratio or a resolution;
    (None, "") when it isn't one number. The note says what was converted (resolutions only)."""
    if isinstance(text, (int, float)) and not isinstance(text, bool):
        return text, ""
    raw = str(text or "").strip()
    if not raw:
        return None, ""
    t = unicodedata.normalize("NFKC", raw.replace("²", "").replace("³", ""))
    mp = bool(_MP_RE.search(unit or ""))
    m = _RES_PAIR_RE.match(t)
    if m:
        w, h = int(m.group(1)), int(m.group(2))
        if min(w, h) >= 240:
            if mp:
                n = round(w * h / 1e6, 1)
                return n, f"{w} × {h} = {n:g} MP"
            return h, f"{w} × {h} → {h} (vertical lines)"
    if not mp and (_RES_NAME_RE.search(name or "") or _RES_NAME_RE.search(unit or "")):
        low = " " + re.sub(r"[^a-z0-9]+", " ", t.casefold()) + " "
        for word, n in _RES_WORDS:
            if f" {word} " in low and not re.search(r"\d{3,5}\s*[x×*]", t):
                return n, f"{word.upper()} → {n} (vertical lines)"
    s = plain_number_text(t)
    if NUMBER_RE.match(s):
        return to_cell_value(s), ""
    s = _BOUND_RE.sub("", s)
    s = re.sub(r"(?<=\d),(?=\d{3}(?!\d))", "", s)
    m = _UNIT_TAIL_RE.match(s)
    if m and len(re.findall(r"\d+(?:\.\d+)?", s)) == 1 and _same_unit(s[m.end(1):], unit):
        return to_cell_value(m.group(1).lstrip("+")), ""
    return None, ""


_UNIT_GROUPS = [{"nit", "nits", "cdm"}, {"in", "inch", "inches"}, {"h", "hr", "hrs", "hour", "hours"},
                {"w", "watt", "watts"}, {"bit", "bits"}, {"y", "yr", "yrs", "year", "years"}, {"mp", "megapixel", "megapixels"},
                {"deg", "degree", "degrees"}]
_SCALE_RE = re.compile(r"\b(thousand|million|billion|trillion|bn)\b", re.I)


def _same_unit(tail: str, unit: str) -> bool:
    """The unit written after the number is the Library's unit (or there is none): "9.5 ms" for ms, "450 cd/m²"
    for nits. A scale word ("16.7 billion") or a different unit leaves the value for a person."""
    if _SCALE_RE.search(tail):
        return False
    a = re.sub(r"\(.*?\)|typ\.?|approx\.?|[^a-z]", "", tail.casefold())
    b = re.sub(r"\(.*?\)|[^a-z]", "", (unit or "").casefold())
    if not a or not b:
        return True
    if a == b or (len(min(a, b, key=len)) >= 2 and (a.startswith(b) or b.startswith(a))):
        return True
    return any(a in g and b in g for g in _UNIT_GROUPS)


def _products_of_pairs(text: str) -> list[float]:
    """"2 × 20 W" → [40]: a count times a value, written the way speaker power often is."""
    t = unicodedata.normalize("NFKC", text or "")
    return [float(a) * float(b) for a, b in re.findall(r"(?<![\d.])(\d{1,2})\s*[x×*]\s*(\d+(?:\.\d+)?)", t)]


# The options a client lists for one requirement ("8 GB / 16 GB", "20 / 40 touch points"): for a minimum the
# lowest is the requirement – the model picks it and says so with confidence Medium, which needs no person.
_OPTIONS_RE = re.compile(r"^\s*(?:[^:]*:)?\s*((?:\d+(?:\.\d+)?\s*[A-Za-z]*\s*(?:/|\bor\b)\s*)+\d+(?:\.\d+)?)"
                         r"\s*[A-Za-z ]*$", re.I)


def lowest_listed_option(wording: str):
    """The smallest number of a list of options in the wording, or None if the wording isn't such a list."""
    m = _OPTIONS_RE.match(unicodedata.normalize("NFKC", wording or ""))
    if not m:
        return None
    nums = [float(x) for x in re.findall(r"\d+(?:\.\d+)?", m.group(1))]
    return min(nums) if len(nums) >= 2 else None


# COVERS (10 Nov): an operating range the product must span – the product's lower limit must be at or
# below the client's and its upper limit at or above it (input voltage 100–240 V, temperature 0–40 °C).
# The product value is stored as one cell "<lower> to <upper>" (or a single number); the Compliance
# formula reads both numbers from it. The client's limits go in Requirement value and Value 2.
_SPAN_NUM_RE = re.compile(r"(?<![\d.])[-−]?\d+(?:\.\d+)?")


def parse_span(t) -> "tuple[float, float] | None":
    """"100 to 240", "100-240V", "0℃～40℃", "-20 ~ 60", "50/60 Hz" → (lower, upper); one number → (n, n).
    None if there is no number or more than two."""
    if isinstance(t, (int, float)) and not isinstance(t, bool):
        return float(t), float(t)
    s = unicodedata.normalize("NFKC", str(t or ""))
    s = re.sub(r"(?<=\d),(?=\d{3}(?!\d))", "", s)
    nums = [float(m.group(0).replace("−", "-")) for m in _SPAN_NUM_RE.finditer(s)]
    if len(nums) == 1:
        return nums[0], nums[0]
    if len(nums) == 2:
        return min(nums), max(nums)
    return None


def _fmt_num(n: float) -> str:
    return str(int(n)) if float(n).is_integer() else f"{n:g}"


def span_text(lo: float, hi: float) -> str:
    """The Product Specs cell for a COVERS value: "100 to 240" (the formula splits on ' to ')."""
    return _fmt_num(lo) if lo == hi else f"{_fmt_num(lo)} to {_fmt_num(hi)}"
# 26 Nov: a quote in which the model itself says the value isn't there ("implied by management features", "not
# explicitly stated") – local models write these to fill a row
HEDGE_RE = re.compile(r"\b(implied|implies|not explicitly|not stated|not mentioned|not specified|not listed|assumed|"
                      r"inferred|presumably)\b", re.I)
HEDGED_SOURCE = "AI value dropped – its own quote said it isn't stated"
INTERPRET_RE = re.compile(r"convert|interpret|diameter|conflict|assum|estimat|approx", re.I)
# Configurable products (rule 9): a value picked as the best of several options is Auto (config), not
# Pending – but only when no other rule flags it. ("option" used to be in INTERPRET_RE, which made
# every multi-configuration value Pending.)
CONFIG_RE = re.compile(r"\boptions?\b|best of|configuration", re.I)
REVIEW_CONFIG = "Auto (config)"
ABSENT_RE = re.compile(r"\bN/?A\b|\bnone\b|\bw/o\b|\bwithout\b|\bnot (?:available|supported|included)\b", re.I)
GUESS_RE = re.compile(
    r"infer|\bimpl(y|ied|ies|icit|icitly)\b|\blikely\b|typical|presum|guess|probabl|deduc", re.I)
WEB_RE = re.compile(r"\bWEB\s*:", re.I)
URL_RE = re.compile(r"https?://\S+", re.I)

# ---------------------------------------------------------------- quote check
TOKEN_RE = re.compile(r"\d+(?:\.\d+)?|[^\W\d_]+")
UNCHECKABLE_WORDS = {"yes", "no", "not", "none", "na", "n", "a", "the", "and", "or", "with", "up", "to"}


def tokens(text: str) -> list[str]:
    """Lower-case words and numbers. Punctuation, symbols (√ ® ™ •) and units glued to numbers are
    split off, so "Up to 30m/100ft" → up, to, 30, m, 100, ft. Ligatures (ﬁ) are unfolded."""
    # ™ / ℠ first: NFKC would turn "Android™" into "androidtm"
    t = unicodedata.normalize("NFKC", re.sub("[\u2122\u2120]", " ", text or "")).lower()
    t = re.sub(r"(?<=\d),(?=\d{3}(?!\d))", "", t)   # 1,000 → 1000
    t = re.sub(r"(?<=\d),(?=\d)", ".", t)            # decimal comma 2,5 → 2.5
    return TOKEN_RE.findall(t)


def quote_too_short(quote: str) -> bool:
    """A one-word quote is accepted if it's a real word of 3+ letters ("Zoom", "Bluetooth").
    A lone number, Yes/No or a filler word would match almost any document, so it isn't."""
    toks = tokens(quote)
    if len(toks) >= 2:
        return False
    if not toks:
        return True
    t = toks[0]
    return t[0].isdigit() or len(t) < 3 or t in UNCHECKABLE_WORDS


def _numbers(toks: list[str]) -> list[float]:
    return [float(t) for t in toks if t[0].isdigit()]


# Count words that stand for a number in specs ("Octa-core" = 8, "Dual SIM" = 2)
NUMBER_WORDS = {"single": 1, "one": 1, "dual": 2, "two": 2, "double": 2, "twin": 2, "triple": 3, "three": 3,
                "quad": 4, "four": 4, "five": 5, "hexa": 6, "six": 6, "seven": 7, "octa": 8, "eight": 8,
                "nine": 9, "ten": 10, "eleven": 11, "twelve": 12, "sixteen": 16}


def number_in(value, quote: str) -> bool:
    """True if the number `value` appears in the quote (2.5 matches 2.50; 30 does not match 300).
    A negative value must appear with its minus sign. Count words count: 8 matches "Octa-Core",
    2 matches "Dual SIM"."""
    try:
        v = float(value)
    except (TypeError, ValueError):
        return False
    if v < 0:  # finding 14: a negative value needs the minus sign in the quote ("-20°C", "−20 °C", "minus 20")
        return any(_same(-n, v) for n in _negative_numbers(quote))
    toks = tokens(quote)
    nums = _numbers(toks) + [float(NUMBER_WORDS[t]) for t in toks if t in NUMBER_WORDS]
    return any(_same(n, v) for n in nums)


NEG_RE = re.compile(r"(?:(?<![\w.])[-−–]|\bminus\s*)\s?(\d+(?:[.,]\d+)?)", re.I)


def _negative_numbers(quote: str) -> list[float]:
    t = unicodedata.normalize("NFKC", quote or "")
    return [float(m.group(1).replace(",", ".")) for m in NEG_RE.finditer(t)]


def _same(a: float, b: float) -> bool:
    return abs(a - b) <= 1e-9 * max(1.0, abs(b))


# ---------------------------------------------------------------- Library columns H–J (keywords, exclude, mapping)
# A term is matched on word tokens (same tokeniser as the quote check), so "Wi-Fi 6E" matches
# "Wi-Fi® 6E" and "WiFi 6E" doesn't. A * at the end of a term's last word matches any ending:
# "mic*" = mic, mics, microphone, microphones. Terms are separated by ; (or new lines).
def parse_terms(cell: str) -> list[tuple[list[str], bool]]:
    out = []
    for raw in re.split(r"[;\n]", cell or ""):
        raw = raw.strip()
        if not raw:
            continue
        prefix = raw.endswith("*")
        toks = tokens(raw.rstrip("*"))
        if toks:
            out.append((toks, prefix))
    return out


def _term_spans(term: list[str], prefix: bool, toks: list[str]) -> list[tuple[int, int]]:
    n, spans = len(term), []
    for i in range(len(toks) - n + 1):
        if toks[i:i + n - 1] != term[:-1]:
            continue
        last = toks[i + n - 1]
        if last == term[-1] or (prefix and last.startswith(term[-1])):
            spans.append((i, i + n))
    return spans


def found_terms(cell: str, text: str) -> list[str]:
    """The terms of a Library H/I cell that occur in the text (as written in the cell)."""
    toks = tokens(text)
    return [" ".join(t) + ("*" if p else "") for t, p in parse_terms(cell) if _term_spans(t, p, toks)]


def parse_mapping(cell: str) -> list[tuple[list[str], bool, float]]:
    """'Wi-Fi 6E=6.5; stereo=2' → [(['wi','fi','6','e'], False, 6.5), (['stereo'], False, 2.0)].
    Entries without '=<number>' are ignored."""
    out = []
    for raw in re.split(r"[;\n]", cell or ""):
        term, sep, num = raw.rpartition("=")
        if not sep:
            continue
        try:
            n = float(num.strip().replace(",", "."))
        except ValueError:
            continue
        parsed = parse_terms(term)
        if parsed:
            out.append((parsed[0][0], parsed[0][1], n))
    return out


def mapped_values(cell: str, text: str) -> list[float]:
    """Numbers that the mapping gives for the terms in the text. Only the longest match at a place
    counts: in "Wi-Fi 6E", "Wi-Fi 6E=6.5" wins over "Wi-Fi 6=6"."""
    toks = tokens(text)
    hits = []  # (start, end, number)
    for term, prefix, n in parse_mapping(cell):
        hits += [(a, b, n) for a, b in _term_spans(term, prefix, toks)]
    keep = [h for h in hits if not any(o is not h and o[0] <= h[0] and h[1] <= o[1] and (o[1] - o[0]) > (h[1] - h[0])
                                       for o in hits)]
    return [n for _, _, n in keep]


def value_supported(value, text: str, mapping: str = "") -> bool:
    """number_in(), or the value is what the Library mapping (column J) gives for a term in the text."""
    if number_in(value, text):
        return True
    try:
        v = float(value)
    except (TypeError, ValueError):
        return False
    if v == 0 and ABSENT_RE.search(text or ""):  # 11 Nov: "Microphone N/A" → 0 microphones
        return True
    if any(_same(n, v) for n in _products_of_pairs(text)):  # 13 Nov: "2 × 20 W" supports 40
        return True
    return any(_same(n, v) for n in mapped_values(mapping, text))


WRONG_ATTR = "wrong attribute?"


def keyword_reasons(attr, text: str, what: str = "quote") -> list[str]:
    """Wrong-attribute check from Library columns H (keywords) and I (exclude). Empty cells = no check.
    Catches a real quote used for the wrong attribute, e.g. a speaker's 'Wireless range: Up to 30m' as
    the microphone pickup range (keywords pick*/mic*/voice missing, exclude 'wireless' present)."""
    if attr is None or not any(len(t) >= 2 and t[0].isalpha() for t in tokens(text)):
        return []  # nothing to check against: no attribute, or a quote with no words ("1200*1920", "20W x 2")
    reasons = []
    if attr.keywords and not found_terms(attr.keywords, text):
        reasons.append(f"{WRONG_ATTR} the {what} has none of the keywords ({attr.keywords})")
    bad = found_terms(attr.exclude, text) if attr.exclude else []
    if bad:
        reasons.append(f"{WRONG_ATTR} the {what} mentions {', '.join(bad)}")
    return reasons


class DocText:
    """The document's text as a token list, for checking that a quote really comes from it.

    find(quote) returns
      "exact" – the quote's words appear in the document in the same order, side by side;
      "near"  – they appear in the same order within a short span (table layouts put labels and
                values apart, and text extraction can insert headings or bullets in between);
      ""      – not found.
    """

    def __init__(self, text: "str | list[str]"):
        """text = one extraction, or several (extract.pdf_texts) – a quote found in any one counts."""
        self.versions = []
        for t in ([text] if isinstance(text, str) else text):
            toks = tokens(t)
            pos = defaultdict(list)
            for i, tok in enumerate(toks):
                pos[tok].append(i)
            self.versions.append((toks, pos))

    def find(self, quote: str) -> str:
        q = tokens(quote)
        if not q:
            return ""
        found = [self._find(q, toks, pos) for toks, pos in self.versions]
        return "exact" if "exact" in found else "near" if "near" in found else ""

    @staticmethod
    def _find(q: list[str], toks: list[str], pos: dict) -> str:
        n = len(q)
        starts = pos.get(q[0], [])
        for p in starts:
            if toks[p:p + n] == q:
                return "exact"
        span = n + max(4, n)  # e.g. a 4-word quote may spread over 8 document words
        for p in starts:
            i, end = 1, min(len(toks), p + span)
            for j in range(p + 1, end):
                if i < n and toks[j] == q[i]:
                    i += 1
            if i == n:
                return "near"
        return ""

    def contains(self, quote: str) -> bool:
        return bool(self.find(quote))


def datasheet_text(pdf) -> "DocText | None":
    """A datasheet's text for the quote check – None when there is no PDF or it has no text layer (scanned)."""
    if pdf is None:
        return None
    from extract import NoTextLayer, pdf_texts, pdf_to_text
    try:
        pdf_to_text(pdf)  # raises NoTextLayer for an image-only PDF
        return DocText(pdf_texts(pdf))
    except NoTextLayer:
        return None


def quote_reasons(value_text: str, quote: str, source: str, check: str, doc: "DocText | None",
                  attr=None) -> list[str]:
    """Review reasons from the quote check, for one stated value. attr (a Library Attribute) adds
    the keyword / exclude check and the column J mapping for the number check."""
    if value_text.lower() == "not stated" or WEB_RE.search(source):
        return []  # nothing to check / a web value is quoted from the web page, not the PDF
    if doc is None:
        return ["quote not checked – no text could be extracted from the PDF"]
    if not quote.strip():
        return ["no quote given"]
    if quote_too_short(quote):
        return ["quote too short to check"]
    if not doc.contains(quote):
        # 10 Nov: the model joins quotes from two places with ';' ("USB-C 1 × 3.0; USB-A 4 × 3.0") –
        # each part must be in the document.
        parts = [p for p in re.split(r"\s*;\s*", quote) if p.strip()]
        if len(parts) < 2 or not all(doc.contains(p) for p in parts if not quote_too_short(p)) \
                or all(quote_too_short(p) for p in parts):
            return ["quote not found in the PDF text"]
    reasons = keyword_reasons(attr, quote)
    if check in ("MIN", "MAX", "RANGE") and NUMBER_RE.match(value_text) and not INTERPRET_RE.search(source):
        if not value_supported(value_text, quote, attr.mapping if attr else ""):
            reasons.append("number not in the quote")
    if check == "COVERS" and not INTERPRET_RE.search(source):
        span = parse_span(value_text)
        if span and not all(number_in(n, quote) for n in set(span)):
            reasons.append("number not in the quote")
    return reasons


# ---------------------------------------------------------------- results
@dataclass
class SpecRow:
    model: str
    id: str
    value: str | int | float
    source: str
    review: str            # "Pending" or "Auto"
    reasons: list[str] = field(default_factory=list)
    quote: str = ""
    options: str = ""      # the other options the document offers for this attribute (rule 9)


@dataclass
class Result:
    model: str
    brand: str = ""
    ai_model_name: str = ""
    rows: list[SpecRow] = field(default_factory=list)
    dropped: list[str] = field(default_factory=list)   # IDs not in the Library
    missing: list[str] = field(default_factory=list)   # Library IDs the AI didn't return
    quote_checked: bool = True                         # False = reply predates the quote check
    configuration: str = ""                            # the configuration the values were taken from

    @property
    def pending(self) -> list[SpecRow]:
        return [r for r in self.rows if r.review == "Pending"]

    @property
    def config_rows(self) -> list[SpecRow]:
        return [r for r in self.rows if r.review == REVIEW_CONFIG]

    @property
    def quote_failures(self) -> list[SpecRow]:
        return [r for r in self.rows if any("quote" in x and not x.startswith(WRONG_ATTR) for x in r.reasons)]

    @property
    def attribute_flags(self) -> list[SpecRow]:
        """Rows flagged by the keyword / exclude check (Library columns H–I) or by the verifier."""
        return [r for r in self.rows if any(x.startswith((WRONG_ATTR, "verifier:")) for x in r.reasons)]


class BadOutput(Exception):
    pass


def _t(v) -> str:
    return "" if v is None else str(v).strip()


def value_to_text(v) -> str:
    if isinstance(v, bool):
        return "Yes" if v else "No"
    return _t(v)


def to_cell_value(t: str):
    """Plain numbers become real numbers so the MIN/MAX checks work; everything else stays text
    (a COVERS range is the text "100 to 240")."""
    if NUMBER_RE.match(t):
        n = float(t)
        return int(n) if n.is_integer() and "." not in t else n
    return t


def review_reasons(value_text: str, source: str, check: str, web: bool = False) -> list[str]:
    reasons = []
    v = value_text.lower()
    stated = v != "not stated"
    is_number = bool(NUMBER_RE.match(value_text))
    if v == "no":
        reasons.append("value No – confirm the feature is really absent")
    if WEB_RE.search(source):
        reasons.append("web source – open the link")
        if not URL_RE.search(source):
            reasons.append("web source without a URL")
        if not web:
            reasons.append("web source but web search was off")
    if INTERPRET_RE.search(source):
        reasons.append("conversion / interpretation")
    if stated and GUESS_RE.search(source):
        reasons.append(GUESS_FLAG)
    if stated and "not stated" in source.lower():
        reasons.append("source says not stated")
    if check in ("MIN", "MAX", "RANGE") and not is_number and stated:
        reasons.append("expected a number")
    if check == "COVERS" and stated and parse_span(value_text) is None:
        reasons.append("expected a range (lower to upper) or one number")
    if check == "YESNO" and v not in ("yes", "no", "not stated"):
        reasons.append("expected Yes or No")
    if stated and source == "":
        reasons.append("no source given")
    return reasons


CONVERT_RE = re.compile(r"convert\w*", re.I)
CONVERSION = "conversion / interpretation"
GUESS_FLAG = "source suggests the value was inferred"
CONVERSION_UNCHANGED = "source says converted, but the number is unchanged from the datasheet – check the unit"


_RISKY_RE = re.compile(r"diameter|conflict|assum|estimat|approx", re.I)


def _numbers_in_quote(value_text: str, quote: str, check: str) -> bool:
    if check == "COVERS":
        span = parse_span(value_text)
        return bool(span) and all(number_in(n, quote) for n in set(span))
    return bool(NUMBER_RE.match(value_text)) and number_in(value_text, quote)


def _split_conversion_flag(reasons: list[str], value_text: str, quote: str, source: str,
                           check: str = "") -> list[str]:
    """Called only when the quote check passed. The model wrote "converted" / "interpreted" while the
    number is the one in the quote:
      - COVERS: "100-240V" written as "100 to 240" – formatting, not a conversion → no flag (11 Nov);
      - only "interpret…" ("±1mm interpreted as 1", "Octa-Core interpreted as 8") → no flag (11 Nov);
      - nits → cd/m² → no flag (same unit, 10 Nov);
      - "convert…" with the number unchanged → its own reason: the reviewer only confirms the unit
        ("Up to 2.5m" → 2.5, "converted from metres as stated").
    "typical" alone in the source (a typ. value from the datasheet) is not a guess when the number
    is in the quote. Estimate / approx / assume / conflict / diameter always stay flagged."""
    if not _numbers_in_quote(value_text, quote, check):
        return reasons
    if GUESS_FLAG in reasons and not GUESS_RE.search(re.sub(r"typical", "", source, flags=re.I)):
        reasons = [r for r in reasons if r != GUESS_FLAG]
    if CONVERSION not in reasons or _RISKY_RE.search(source):
        return reasons
    if check == "COVERS" or not CONVERT_RE.search(source):
        return [r for r in reasons if r != CONVERSION]
    if re.search(r"\bnits?\b", source + " " + quote, re.I) and re.search(r"cd\s*/\s*m", source, re.I):
        return [r for r in reasons if r != CONVERSION]  # nits and cd/m² are the same unit (10 Nov)
    return [CONVERSION_UNCHANGED if r == CONVERSION else r for r in reasons]


def parse_ai_json(raw: str) -> dict:
    """Tolerates code fences or text around the JSON (same as the Office Script)."""
    start, end = raw.find("{"), raw.rfind("}")
    if start < 0 or end <= start:
        raise BadOutput(f"no JSON object in the output. Start of output: {raw[:300]!r}")
    try:
        return json.loads(raw[start:end + 1])
    except json.JSONDecodeError as e:
        raise BadOutput(f"output is not valid JSON ({e}). Start of output: {raw[:300]!r}")


HINT_PREFIX = "Not stated, but the datasheet mentions"


def _hint_hits(attr, doc: "DocText") -> list[tuple[list[str], bool]]:
    if attr is None or not attr.keywords:
        return []
    for toks, _ in doc.versions:
        hits = [(t, p) for t, p in parse_terms(attr.keywords) if _term_spans(t, p, toks)]
        if hits:
            return hits
    return []


def not_stated_hint(attr, doc: "DocText") -> str:
    """Finding 11: the review rules only catch invented values; a value the model MISSED went straight
    to Auto. If the datasheet contains one of the attribute's keywords (Library column H), the row is
    worth a look. Empty keywords = no check. Generic keywords make this noisy – keep them specific."""
    hits = _hint_hits(attr, doc)
    if not hits:
        return ""
    shown = ", ".join(" ".join(t) for t, _ in hits[:3])
    return f"{HINT_PREFIX} {shown} – check it isn't there"


def _explained_hints(rows: list, hits_by_id: dict) -> None:
    """10 Nov: drop the "Not stated, but …" hint when every keyword it found is in the quote of
    another attribute this datasheet does state – the word is accounted for ("CPU" in the Android
    processor's quote explains "CPU" for the Windows processor). Measured on the 15 smartboard
    datasheets: 119 of 324 hints were of this kind."""
    quotes = [tokens(r.quote) for r in rows if r.quote and str(r.value).lower() != "not stated"]
    for r in rows:
        hits = hits_by_id.get(r.id)
        if not hits or not any(x.startswith(HINT_PREFIX) for x in r.reasons):
            continue
        if all(any(_term_spans(t, p, q) for q in quotes) for t, p in hits):
            r.reasons = [x for x in r.reasons if not x.startswith(HINT_PREFIX)]
            if not r.reasons:
                r.review = "Auto"


def validate(model: str, data: dict, library: list[Attribute], doc: DocText | None = None,
             web: bool = False, allow_no_quotes: bool = False) -> Result:
    """doc = the PDF text (None if none could be extracted – stated values then go Pending).
    allow_no_quotes = True skips the quote check for replies without any quote field (cached before
    the quote check existed). Used by `compare` only."""
    check_type = {a.id: a.check for a in library}
    attr_by_id = {a.id: a for a in library}
    lib_ids = [a.id for a in library]

    ai_rows = data.get("rows") or []
    if not isinstance(ai_rows, list) or not ai_rows:
        raise BadOutput("the output contains no rows.")
    # A short (compact) reply – local models, 26 Nov: "page" instead of "source", Not stated rows as just id + value.
    # An attribute it leaves out is Not stated, checked like one the model wrote as Not stated.
    compact = any(isinstance(r, dict) and "page" in r and "source" not in r for r in ai_rows)
    if compact:
        given = {_t(r.get("id")).upper() for r in ai_rows if isinstance(r, dict)}
        ai_rows = [{**r, "source": f"Page {r['page']}" if _t(r.get("page")) else ""} if isinstance(r, dict) else r
                   for r in ai_rows] + [{"id": i, "value": "Not stated", "source": "", "quote": ""}
                                        for i in lib_ids if i not in given]

    has_quotes = any(isinstance(r, dict) and "quote" in r for r in ai_rows)
    res = Result(model=model, brand=_t(data.get("brand")), ai_model_name=_t(data.get("model")),
                 quote_checked=has_quotes or not allow_no_quotes, configuration=_t(data.get("configuration")))
    seen, dups, hint_hits = set(), {}, {}
    for r in ai_rows:
        if not isinstance(r, dict):
            res.dropped.append("(row is not an object)")
            continue
        id_ = _t(r.get("id")).upper()
        if id_ not in check_type:
            res.dropped.append(id_ or "(blank ID)")
            continue
        if id_ in seen:  # keep the first value, but say so (finding 9): the second is often another option
            dups.setdefault(id_, []).append(value_to_text(r.get("value")) or "Not stated")
            continue
        seen.add(id_)

        value_text = value_to_text(r.get("value"))
        if value_text == "" or value_text.lower() == "not stated":
            value_text = "Not stated"
        if check_type[id_] in NUMERIC_CHECKS:  # finding 10: "10,000" → 10000, as in client mapping
            value_text = re.sub(r"(?<=\d),(?=\d{3}(?!\d))", "", value_text)
        source = _t(r.get("source"))
        if check_type[id_] in ("MIN", "MAX", "RANGE"):
            value_text = plain_number_text(value_text)
            if value_text != "Not stated" and not NUMBER_RE.match(value_text):  # 13 Nov: 3840 × 2160 → 2160
                n, conv = normalise_number(value_text, attr_by_id[id_].unit, attr_by_id[id_].name)
                if n is not None:
                    value_text = str(n)
                    if conv:
                        source = f"{source} ({conv})" if source else conv
        quote = _t(r.get("quote"))
        options = _t(r.get("options"))
        # 26 Nov: such a quote that isn't in the document is no evidence – the row is read as Not stated and checked
        # like any Not stated (the "datasheet mentions …" hint still sends it to Pending when it applies)
        if value_text != "Not stated" and doc is not None and HEDGE_RE.search(quote) and not doc.contains(quote):
            value_text, quote, options, source = "Not stated", "", "", HEDGED_SOURCE
        if options and options.lower() not in source.lower():
            source = f"{source}; options: {options}" if source else f"options: {options}"
        reasons = review_reasons(value_text, source, check_type[id_], web)
        has_options = bool(options) or bool(CONFIG_RE.search(source))
        if value_text == "Not stated" and has_options:
            reasons.append("options listed but none chosen – rule 9 says use the best one")
        if res.quote_checked:
            q_reasons = quote_reasons(value_text, quote, source, check_type[id_], doc, attr_by_id[id_])
            reasons += q_reasons
            if not q_reasons:
                reasons = _split_conversion_flag(reasons, value_text, quote, source, check_type[id_])
        if value_text == "Not stated" and not reasons and doc is not None:
            hint = not_stated_hint(attr_by_id[id_], doc)
            if hint:
                reasons.append(hint)
                hint_hits[id_] = _hint_hits(attr_by_id[id_], doc)
        review = "Pending" if reasons else (REVIEW_CONFIG if has_options else "Auto")
        cell = to_cell_value(value_text)
        if check_type[id_] == "COVERS" and value_text != "Not stated":
            span = parse_span(value_text)
            if span:
                cell = to_cell_value(span_text(*span))
        res.rows.append(SpecRow(
            model=model, id=id_, value=cell, source=source,
            review=review, reasons=reasons, quote=quote, options=options,
        ))

    _explained_hints(res.rows, hint_hits)
    for row in res.rows:
        if row.id in dups:
            others = dups[row.id]
            row.reasons.append(f"the AI returned {len(others) + 1} values for this ID – first kept; "
                               f"other(s): {', '.join(others)}")
            row.review = "Pending"
            res.dropped.append(f"{row.id} (duplicate, first value kept)")

    for id_ in lib_ids:
        if id_ not in seen:
            res.missing.append(id_)
            res.rows.append(SpecRow(
                model=model, id=id_, value="Not stated", source="Not returned by AI",
                review="Pending", reasons=["not returned by AI"],
            ))

    # Keep Library order so the sheet reads the same way as the Library
    order = {id_: i for i, id_ in enumerate(lib_ids)}
    res.rows.sort(key=lambda row: order[row.id])
    return res


# ================================================================ round 2: client requirements
import difflib  # noqa: E402

NEW_ID_RE = re.compile(r"^NEW-(0[1-9]|1\d|20)$")
MAX_CLIENT_ROWS = 200      # Client Input A9:G208
PRIORITY_SET = {"mandatory": "Mandatory", "important": "Important", "optional": "Optional"}
CONFIDENCE_SET = {"high": "High", "medium": "Medium", "low": "Low"}


@dataclass
class ClientRow:
    id: str
    check: str                 # Library check type; MANUAL for NEW-xx
    attribute: str
    value: str | int | float | None
    value2: str | int | float | None
    priority: str
    wording: str
    confidence: str
    note: str
    flags: list[str] = field(default_factory=list)

    def note_cell(self) -> str:
        """Column G: the review flags first (Client Input has no Review column), then the model's note."""
        if not self.flags:
            return self.note
        return "CHECK: " + "; ".join(self.flags) + (f" | {self.note}" if self.note else "")


@dataclass
class ClientResult:
    rows: list[ClientRow] = field(default_factory=list)
    dropped: list[str] = field(default_factory=list)          # "ID – reason"
    reference_given: str = ""                                  # as the model wrote it
    reference_model: str = ""                                  # the Products model written to B7 ("" = none)
    reference_flags: list[str] = field(default_factory=list)
    no_requirements: bool = False
    warnings: list[str] = field(default_factory=list)

    @property
    def flagged(self) -> list[ClientRow]:
        return [r for r in self.rows if r.flags]


def _number_cell(t: str):
    """'10,000' / '10000' / '2.45' → number; anything else → None."""
    s = re.sub(r"(?<=\d),(?=\d{3}(?!\d))", "", t.strip())
    return to_cell_value(s) if NUMBER_RE.match(s) else None


def _norm_name(s: str) -> str:
    return " ".join(tokens(s))


def match_product(name: str, products: list[str]) -> tuple[str, str]:
    """(Products model, how) – how = "exact", "close" or "" (not found). Compares word tokens, so
    'Galaxy Tab Active 5 Pro' and 'Galaxy Tab Active5 Pro' are the same."""
    norm = {_norm_name(p): p for p in products if _t(p)}
    key = _norm_name(name)
    if key in norm:
        return norm[key], "exact"
    close = difflib.get_close_matches(key, list(norm), n=1, cutoff=0.8)
    if close:
        return norm[close[0]], "close"
    # the document may add or drop the brand ("X200 Pro" vs "Acme X200 Pro")
    hits = [p for k, p in norm.items() if key and (key in k or k in key)]
    if len(hits) == 1:
        return hits[0], "close"
    return "", ""


# ---- priority sanity check (suggestion 4): the wording's own words against the chosen priority
# English and Malay (government tenders): shall / must / wajib / mesti / hendaklah; optional / pilihan.
MUST_RE = re.compile(r"\b(shall|must|mandatory|compulsory|required|requirement is|wajib|mesti|hendaklah|diwajibkan)\b", re.I)
OPTIONAL_RE = re.compile(
    r"\b(optional|preferred|preferably|preferable|desirable|desired|nice to have|if available|where available|"
    r"advantage|advantageous|added value|not necessary|not required|not mandatory|not compulsory|"
    r"pilihan|digalakkan|tidak wajib|jika ada)\b", re.I)


def priority_flags(priority: str, wording: str) -> list[str]:
    """Flag a priority that disagrees with the client's own words. The document may set priority
    elsewhere (a column or a heading such as "all items are mandatory"), so this only flags."""
    if not priority or not wording:
        return []
    opt = OPTIONAL_RE.search(wording)
    if opt and priority == "Mandatory":
        return [f"priority Mandatory, but the wording says '{opt.group(0)}'"]
    must = MUST_RE.search(wording)
    if must and not opt and priority != "Mandatory":
        return [f"priority {priority}, but the wording says '{must.group(0)}'"]
    return []


# ---- coverage check (suggestion 3): requirement-like lines no row's client wording covers
REQ_HINT_RE = re.compile(r"\d|\b(shall|must|minimum|maximum|min|max|at least|not less than|not more than|"
                         r"required|requirement|mandatory|support|supports|include|includes|"
                         r"wajib|mesti|hendaklah|sekurang|minima|maksima)\b", re.I)
PAGE_LINE_RE = re.compile(r"^\s*(---\s*page\s+\d+\s*---|page\s+\d+(\s+of\s+\d+)?|\d+\s*/\s*\d+|\d+)\s*$", re.I)
COVER_STOP = {"the", "a", "an", "and", "or", "of", "to", "for", "in", "on", "with", "be", "is", "are", "shall",
              "must", "should", "will", "by", "at", "as", "all", "any", "minimum", "maximum", "min", "max",
              "least", "than", "not", "less", "more", "dan", "atau", "yang", "untuk", "dengan", "hendaklah"}


TABLE_HEADER_WORDS = {"no", "item", "items", "spec", "specification", "specifications", "category", "technical",
                      "requirement", "requirements", "description", "remark", "remarks", "compliance", "comply",
                      "quantity", "qty", "unit", "units", "bil", "perkara", "spesifikasi", "keterangan", "teknikal",
                      "keperluan", "catatan", "particulars", "details", "feature", "features", "value", "proposed",
                      "offered", "brand", "model"}


def _content_tokens(text: str) -> list[str]:
    return [t for t in tokens(text) if t not in COVER_STOP]


def uncovered_lines(pdf_text: str, wordings: list[str], min_tokens: int = 3,
                    covered_share: float = 0.6) -> list[tuple[int, str]]:
    """(page, line) for lines that look like requirements – a number or a requirement word – where no
    row's client wording contains at least 60 % of the line's words. Catches requirements the model
    skipped. Wrapped table cells give partial lines; those still count as covered when their words
    are inside one wording."""
    wsets = [set(_content_tokens(w)) for w in wordings if w]
    out, page = [], 1
    for line in pdf_text.splitlines():
        m = re.match(r"^---\s*Page\s+(\d+)\s*---$", line.strip())
        if m:
            page = int(m.group(1))
            continue
        s = line.strip()
        if not s or PAGE_LINE_RE.match(s) or not REQ_HINT_RE.search(s):
            continue
        ct = _content_tokens(s)
        if len(ct) < min_tokens:
            continue
        if not re.search(r"\d", s) and set(ct) <= TABLE_HEADER_WORDS:  # 13 Nov: "No  Specification  Minimum …"
            continue
        if re.match(r"^[A-Z]{1,2}[.)]\s+[^a-z\d]+$", s):  # a section heading: "G. CONTENT / MEDIA SUPPORT"
            continue
        need = covered_share * len(set(ct))
        if any(len(set(ct) & w) >= need for w in wsets):
            continue
        out.append((page, s))
    return out


def validate_client(data: dict, library: list[Attribute], doc: DocText | None,
                    products: list[str]) -> ClientResult:
    """Port of the Client Input H–J checks, plus review flags. Nothing here decides compliance –
    the workbook formulas do; this only decides what a person must look at."""
    attr = {a.id: a for a in library}
    rows_in = data.get("rows") or []
    if not isinstance(rows_in, list):
        raise BadOutput("rows is not a list.")
    res = ClientResult(no_requirements=bool(data.get("no_requirements")))

    # ---- reference model (B7)
    ref = _t(data.get("reference_model"))
    res.reference_given = ref
    if ref:
        if doc is not None and not doc.contains(ref):
            res.reference_flags.append("the name isn't in the document text – check it was really named")
        model, how = match_product(ref, products)
        if how == "exact":
            res.reference_model = model
        elif how == "close":
            # Not written to B7: generations often differ by one character (ET60 / ET65), and a wrong B7
            # silently compares every reference requirement against the wrong product (review finding 3).
            res.reference_flags.append(f"not an exact match – did you mean {model!r}? B7 left empty; if it is "
                                       "the same product, pick it in B7")
        else:
            res.reference_flags.append("not in Products – import its datasheet with `specs`, then pick it in B7")

    if res.no_requirements and rows_in:
        res.warnings.append("no_requirements is true but rows were returned – rows were kept; check the document.")
    if not rows_in and not ref:
        res.warnings.append("no requirements and no reference model were found.")

    seen = set()
    for r in rows_in:
        if not isinstance(r, dict):
            res.dropped.append("(row is not an object)")
            continue
        id_ = _t(r.get("id")).upper()
        is_new = id_.startswith("NEW-")
        if is_new and not NEW_ID_RE.match(id_):
            res.dropped.append(f"{id_} – additional requirements use NEW-01 to NEW-20")
            continue
        if not is_new and id_ not in attr:
            res.dropped.append(f"{id_ or '(blank ID)'} – not in the Library")
            continue
        if id_ in seen:
            res.dropped.append(f"{id_} – duplicate, the first row for this ID was kept")
            continue
        seen.add(id_)

        check = "MANUAL" if is_new else attr[id_].check
        name = "(Additional requirement)" if is_new else attr[id_].name
        v_text, v2_text = value_to_text(r.get("value")), value_to_text(r.get("value2"))
        wording, note = _t(r.get("client_wording")), _t(r.get("note"))
        flags = []

        priority = PRIORITY_SET.get(_t(r.get("priority")).lower(), "")
        if not priority:
            flags.append("priority missing or not Mandatory / Important / Optional")
        confidence = CONFIDENCE_SET.get(_t(r.get("confidence")).lower(), "")
        if not confidence:
            flags.append("confidence missing")
        elif confidence != "High":
            flags.append(f"confidence {confidence}")

        value, value2 = (v_text or None), (v2_text or None)
        converted = False
        if check in NUMERIC_CHECKS:
            if v_text:
                n = _number_cell(v_text)
                if n is None and check != "COVERS":  # 13 Nov: "3000:1", "3840 × 2160", "≤ 9.5 ms" → a number
                    n, conv = normalise_number(v_text, "" if is_new else attr[id_].unit, name)
                    if n is not None:
                        converted = True
                        if conv:
                            note = f"{note} ({conv})".strip() if note else conv
                if n is None:
                    flags.append("expected a number")
                else:
                    value = n
            if check == "RANGE":
                n2 = _number_cell(v2_text) if v2_text else None
                if n2 is None:
                    flags.append("RANGE needs a number in Value 2")
                else:
                    value2 = n2
            if check == "COVERS" and v2_text:  # upper limit; empty = the product must include Value
                n2 = _number_cell(v2_text)
                if n2 is None:
                    flags.append("Value 2 (upper limit) must be a number")
                else:
                    value2 = n2
                    if isinstance(value, (int, float)) and n2 < value:
                        flags.append("Value 2 (upper limit) is below the requirement value (lower limit)")
        elif check == "YESNO" and v_text:
            if v_text.lower() in ("yes", "no"):
                value = v_text.capitalize()
            else:
                flags.append("expected Yes or No")
        if check not in ("RANGE", "COVERS") and v2_text:
            flags.append("Value 2 is only used for RANGE and COVERS")
        if not v_text and not ref:
            flags.append("no requirement value")

        # ---- the client's wording must really be in the document (main defence against invented rows)
        if not wording:
            flags.append("no client wording")
        elif doc is None:
            flags.append("wording not checked – no document text")
        elif quote_too_short(wording):
            flags.append("client wording too short to check")
        elif not doc.contains(wording):
            flags.append("client wording not found in the document")
        else:
            a = None if is_new else attr[id_]
            flags += keyword_reasons(a, wording, "client wording")
            if check in NUMERIC_CHECKS and confidence == "High" and not CONVERT_RE.search(note):
                for label, n in (("value", value), ("Value 2", value2)):
                    if label == "value" and converted:
                        continue  # converted by the script from the model's text, e.g. 4K → 2160
                    if isinstance(n, (int, float)) and not isinstance(n, bool) \
                            and not value_supported(n, wording, a.mapping if a else ""):
                        flags.append(f"{label} {n} not in the client wording")
            # 13 Nov: confidence Medium needs no person when the reason is plain – the lowest of the options the
            # client lists for a minimum, or a MANUAL row (the Compliance sheet asks a person for it anyway)
            if confidence == "Medium":
                low = lowest_listed_option(wording) if check == "MIN" else None
                if check == "MANUAL" or (low is not None and isinstance(value, (int, float))
                                         and not isinstance(value, bool) and _same(float(value), low)):
                    flags.remove("confidence Medium")
                    if check != "MANUAL":
                        note = f"{note} (lowest of the listed options)".strip() if note else "lowest of the listed options"
        flags += priority_flags(priority, wording)

        res.rows.append(ClientRow(id=id_, check=check, attribute=name, value=value, value2=value2,
                                  priority=priority, wording=wording, confidence=confidence, note=note,
                                  flags=flags))

    if len(res.rows) > MAX_CLIENT_ROWS:
        raise BadOutput(f"{len(res.rows)} requirement rows – Client Input holds {MAX_CLIENT_ROWS} (rows 9–208). "
                        "Split the document or extend the sheet.")
    return res
