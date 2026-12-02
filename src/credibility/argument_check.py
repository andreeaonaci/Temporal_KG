# Copyright (c) 2026 Macarie Mihaela-Ancau, Onaci Andreea-Maria, Paul Petrut-Betuel.
# Provided as-is, without warranty.
# If this code contributes to a paper or publication, please credit the authors above.

"""
temporal_kg.src.credibility.argument_check
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~
Argument-level contradiction check between two claim sentences.

Off-the-shelf NLI fails on news text (paper, Sec. IX-B): it scores
near-identical headlines that differ only in the appended site name, and
template-identical press releases about *different* meetings, as
contradictions, while missing a plain negation ("plays a role" vs. "rejects
partnering"). This module compares what the two sentences assert instead of
the sentences as a whole:

1. **conflict**: the texts share a subject and disagree on it: different
   numbers for the same unit ("12 people" vs. "two people"), a negation or
   failure cue next to a shared word on one side only ("confirmed" vs.
   "denied", "signed" vs. "collapsed without an agreement"), or an antonym
   pair ("high" vs. "low turnout").
2. **duplicate**: no conflict, and after stripping site attributions the two
   texts are (nearly) the same.
3. **different_event**: no conflict, and the texts carry different explicit
   dates or each names participants the other does not (same template,
   different meeting).
4. **no_conflict**: none of the above.

Rule-based and model-free, so every verdict comes with a readable reason.
shortcut: English-only cue lists tuned on the project's gold and mined pairs;
validate on the human-annotated pools before trusting them elsewhere.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

DUPLICATE = "duplicate"
CONFLICT = "conflict"
DIFFERENT_EVENT = "different_event"
NO_CONFLICT = "no_conflict"

_DUPLICATE_JACCARD = 0.8
_CUE_WINDOW = 4  # tokens between a polarity cue and a word both texts share

_STOPWORDS = frozenset(
    """a an the and or of to in on at for by with from as is are was were be been being
    it its this that these those has have had will would can could should may might
    after before during over under about into than then there their they them he she
    his her we our you your i also said says say according which who whom what when
    where while very just only such more most other some any all each both up down out
    off again further once here why how so too same per via""".split()
)

# One side only -> the two texts disagree about the shared subject.
_NEGATION_CUES = frozenset(
    """not no never none nobody nothing n't cannot denied denies deny denying rejected
    rejects reject rejecting refused refuses refuse refusing cancelled canceled cancels
    cancel collapsed collapses collapse halted halts suspended suspends failed fails
    postponed abandoned scrapped withdrew withdrawn dismissed false""".split()
)
# Left out on purpose: "without" (mostly "without mentioning"), and "banned"/"blocked",
# which in this domain usually *are* the reported event, not a negation of it.

_ANTONYMS = {
    "high": "low", "higher": "lower", "increase": "decrease", "increased": "decreased",
    "rise": "fall", "rose": "fell", "more": "fewer", "approved": "rejected",
    "confirmed": "denied", "opened": "closed", "won": "lost", "accepted": "rejected",
    "strengthen": "weaken", "expanded": "reduced", "ally": "rival",
}
_ANTONYMS.update({v: k for k, v in list(_ANTONYMS.items())})

_NUMBER_WORDS = {
    "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7,
    "eight": 8, "nine": 9, "ten": 10, "eleven": 11, "twelve": 12, "thirteen": 13,
    "fourteen": 14, "fifteen": 15, "sixteen": 16, "seventeen": 17, "eighteen": 18,
    "nineteen": 19, "twenty": 20, "thirty": 30, "forty": 40, "fifty": 50,
    "hundred": 100, "thousand": 1000, "dozen": 12,
}

_MONTHS = (
    "january february march april may june july august september october november december "
    "jan feb mar apr jun jul aug sep sept oct nov dec"
).split()
_MONTH_PREFIXES = frozenset(m[:3] for m in _MONTHS)
_WEEKDAYS = "monday tuesday wednesday thursday friday saturday sunday".split()
_DATE_RE = re.compile(
    r"\b(?:(?P<m1>" + "|".join(_MONTHS) + r")\.?\s+(?P<d1>\d{1,2})(?:st|nd|rd|th)?"
    r"|(?P<d2>\d{1,2})(?:st|nd|rd|th)?\s+(?P<m2>" + "|".join(_MONTHS) + r"))\b"
    r"|\b(?P<iso>\d{4}-\d{2}-\d{2})\b",
    re.IGNORECASE,
)

# Trailing " - Xinhua", " _ News Channel _ China.com", " | Reuters", " --- Party Building Network".
_SEPARATOR_RE = re.compile(r"\s+(?:-{1,3}|_|\||–|—)\s+")
_TOKEN_RE = re.compile(r"[A-Za-z][A-Za-z'’\-]*|\d[\d,\.]*")
_ENTITY_RE = re.compile(r"\b[A-Z][a-zA-Z\-]+(?:\s+[A-Z][a-zA-Z\-]+)*")


@dataclass(frozen=True)
class ArgumentVerdict:
    verdict: str
    reason: str

    @property
    def is_conflict(self) -> bool:
        return self.verdict == CONFLICT


_MARKUP_RE = re.compile(r"<[^>]*>?|https?://\S+|&[a-z]+;")


def strip_attribution(text: str) -> str:
    """Drop markup, links and the trailing site/section names outlets append to headlines."""
    lines = []
    for line in _MARKUP_RE.sub(" ", text or "").splitlines():
        parts = _SEPARATOR_RE.split(line.strip())
        while len(parts) > 1 and (len(parts[-1].split()) <= 5 or "." in parts[-1].split()[-1]):
            parts.pop()
        if line.strip():
            lines.append(" ".join(parts))
    return " ".join(lines)


def _tokens(text: str) -> list[str]:
    return [t.lower().replace("’", "'") for t in _TOKEN_RE.findall(text)]


def _content(tokens: list[str]) -> set[str]:
    return {_stem(t) for t in tokens if t not in _STOPWORDS and t not in _NEGATION_CUES and not t[0].isdigit()}


def _stem(token: str) -> str:
    token = token.removesuffix("'s")
    for suffix in ("ies", "es", "s"):
        if len(token) > 4 and token.endswith(suffix):
            return token[: -len(suffix)] + ("y" if suffix == "ies" else "")
    return token


def _dates(text: str) -> set[str]:
    out = set()
    for m in _DATE_RE.finditer(text):
        if m.group("iso"):
            out.add(m.group("iso"))
        else:
            month = (m.group("m1") or m.group("m2")).lower()[:3]
            out.add(f"{month}-{int(m.group('d1') or m.group('d2'))}")
    return out


def _numbers(tokens: list[str]) -> dict[str, set[float]]:
    """unit -> values, e.g. {"people": {12}, "megawatt": {500}}; years and day-of-month skipped."""
    found: dict[str, set[float]] = {}
    for i, tok in enumerate(tokens):
        if tok in _NUMBER_WORDS:
            value = float(_NUMBER_WORDS[tok])
        elif tok[0].isdigit():
            try:
                value = float(tok.replace(",", "").rstrip("."))
            except ValueError:
                continue
            if 1900 <= value <= 2100:
                continue
        else:
            continue
        prev = tokens[i - 1] if i else ""
        if prev[:3] in _MONTH_PREFIXES:
            continue  # "June 1"
        unit = next((t for t in tokens[i + 1 : i + 4] if t not in _STOPWORDS and t not in _NUMBER_WORDS and not t[0].isdigit()), None)
        if unit and len(unit) > 1 and unit[:3] not in _MONTH_PREFIXES:
            found.setdefault(_stem(unit), set()).add(value)
    return found


def _entities(text: str) -> set[str]:
    """Capitalised spans, skipping Title-Case headlines and sentence-initial words."""
    out: set[str] = set()
    for line in re.split(r"[\n\.!?]\s*", text):
        words = line.split()
        if not words:
            continue
        caps = sum(w[:1].isupper() for w in words)
        if len(words) >= 4 and caps / len(words) > 0.6:
            continue  # headline in Title Case: capitals carry no signal
        for m in _ENTITY_RE.finditer(line):
            span = m.group(0)
            if m.start() == 0 and " " not in span:
                continue
            low = span.lower()
            if low in _STOPWORDS or low in _WEEKDAYS or low.split()[0] in _MONTHS:
                continue
            out.add(low)
    return out


def _cue_near_shared(tokens: list[str], shared: set[str]) -> str | None:
    for i, tok in enumerate(tokens):
        if (tok in _NEGATION_CUES or tok.endswith("n't")) and tokens[i + 1 : i + 2] != ["only"]:
            window = tokens[max(0, i - _CUE_WINDOW) : i + _CUE_WINDOW + 1]
            if any(_stem(w) in shared for w in window):
                return tok
    return None


def check_arguments(sentence_a: str, sentence_b: str) -> ArgumentVerdict:
    """Compare what two claim sentences assert; see the module docstring."""
    a, b = strip_attribution(sentence_a), strip_attribution(sentence_b)
    ta, tb = _tokens(a), _tokens(b)
    ca, cb = _content(ta), _content(tb)
    if not ca or not cb:
        return ArgumentVerdict(NO_CONFLICT, "empty text")

    # Conflict first: "confirmed" vs. "denied" is otherwise a near-duplicate.
    shared = ca & cb
    if shared:
        na, nb = _numbers(ta), _numbers(tb)
        for unit in set(na) & set(nb):
            if na[unit] != nb[unit]:
                return ArgumentVerdict(CONFLICT, f"different numbers for '{unit}': {sorted(na[unit])} vs {sorted(nb[unit])}")
        cue_a, cue_b = _cue_near_shared(ta, shared), _cue_near_shared(tb, shared)
        if bool(cue_a) != bool(cue_b):
            return ArgumentVerdict(CONFLICT, f"negation '{cue_a or cue_b}' on one side only")
        wa, wb = set(ta), set(tb)
        for word in wa:
            if word in _ANTONYMS and _ANTONYMS[word] in wb and word not in wb:
                return ArgumentVerdict(CONFLICT, f"opposite words '{word}' vs '{_ANTONYMS[word]}'")

    if len(shared) / len(ca | cb) >= _DUPLICATE_JACCARD or a.lower() in b.lower() or b.lower() in a.lower():
        return ArgumentVerdict(DUPLICATE, "same text after removing site names")

    da, db = _dates(a), _dates(b)
    if da and db and not (da & db):
        return ArgumentVerdict(DIFFERENT_EVENT, f"different dates {sorted(da)} vs {sorted(db)}")
    ea, eb = _entities(a), _entities(b)
    if ea - eb and eb - ea and ea & eb:
        return ArgumentVerdict(DIFFERENT_EVENT, f"different participants {sorted(ea - eb)[:2]} vs {sorted(eb - ea)[:2]}")
    return ArgumentVerdict(NO_CONFLICT, "no conflicting argument")


CONTRADICTION_MODES = ("nli", "filtered", "argument", "hybrid")


def contradicts(mode: str, sentence_a: str, sentence_b: str, nli_score, tau_n: float = 0.5) -> bool:
    """Contradiction decision for one sentence pair under a strategy.

    ``nli_score(a, b) -> float`` is only called by the modes that use NLI:
      nli       NLI >= tau_n (the original detector)
      filtered  NLI, minus pairs the argument check calls duplicate/different_event
      argument  argument conflict only (built on LLM-judge labels; weak on the human labels)
      hybrid    argument conflict, or NLI on pairs the argument check could not explain
    """
    if mode not in CONTRADICTION_MODES:
        raise ValueError(f"unknown contradiction mode {mode!r}; expected one of {CONTRADICTION_MODES}")
    if mode == "nli":  # the default: no argument analysis needed
        return nli_score is not None and (nli_score(sentence_a, sentence_b) or 0.0) >= tau_n
    verdict = check_arguments(sentence_a, sentence_b)
    if mode == "argument":
        return verdict.is_conflict
    explained = verdict.verdict in (DUPLICATE, DIFFERENT_EVENT)
    if mode == "hybrid" and verdict.is_conflict:
        return True
    if mode in ("filtered", "hybrid") and explained:
        return False
    return nli_score is not None and (nli_score(sentence_a, sentence_b) or 0.0) >= tau_n
