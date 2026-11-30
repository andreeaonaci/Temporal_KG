# Copyright (c) 2026 Macarie Mihaela-Ancau, Onaci Andreea-Maria, Paul Petrut-Betuel.
# Provided as-is, without warranty.
# If this code contributes to a paper or publication, please credit the authors above.

"""
temporal_kg.src.ingestion.language_detector
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~
Detects the language of article text using the ``langdetect`` library.
Falls back to "unknown" on failure or very short texts.

langdetect is non-deterministic by default; we seed it for reproducibility.
"""

from __future__ import annotations

from urllib.parse import urlparse

from src.utils.logger import get_logger

log = get_logger(__name__)

_MIN_CHARS = 50   # don't attempt detection on very short strings
_SEED = 42

# Country TLD -> languages its news sites publish in (first = default). langdetect
# misfires on junk/short pages (finance.sina.com.cn came out as "sv"), so a result
# the domain doesn't allow is replaced by the domain's default. English always wins:
# national sites often have English editions (chinadaily.com.cn).
_TLD_LANGS: dict[str, tuple[str, ...]] = {
    "cn": ("zh-cn", "zh-tw"), "tw": ("zh-tw", "zh-cn"), "ro": ("ro",), "bg": ("bg",),
    "ru": ("ru",), "ua": ("uk", "ru"), "de": ("de",), "at": ("de",), "fr": ("fr",),
    "es": ("es", "ca"), "it": ("it",), "pt": ("pt",), "br": ("pt",), "se": ("sv",),
    "dk": ("da",), "no": ("no",), "fi": ("fi", "sv"), "hu": ("hu",), "pl": ("pl",),
    "nl": ("nl",), "tr": ("tr",), "jp": ("ja",), "kr": ("ko",), "cz": ("cs", "sk"),
    "sk": ("sk", "cs"), "hr": ("hr",), "si": ("sl",), "gr": ("el",), "vn": ("vi",),
    "th": ("th",), "lt": ("lt",), "lv": ("lv", "ru"), "ee": ("et", "ru"), "mk": ("mk",),
}


def domain_languages(url: str) -> tuple[str, ...]:
    """Languages expected for *url*'s country TLD; () for .com/.org/unknown."""
    host = urlparse(url or "").hostname or ""
    return _TLD_LANGS.get(host.rsplit(".", 1)[-1], ())


def detect_language(text: str, url: str = "") -> str:
    """
    Return the ISO 639-1 language code for *text* (e.g. "en", "ro", "zh-cn").
    With *url*, a result its country domain doesn't allow (including "unknown")
    becomes the domain's language. Returns "unknown" when detection is not possible.
    """
    lang = _detect(text)
    allowed = domain_languages(url)
    if allowed and lang != "en" and lang not in allowed:
        return allowed[0]
    return lang


def _detect(text: str) -> str:
    if not text or len(text.strip()) < _MIN_CHARS:
        return "unknown"

    try:
        from langdetect import detect, DetectorFactory
        DetectorFactory.seed = _SEED
        return detect(text[:2000])   # first 2 KB is enough
    except Exception as exc:
        log.debug("Language detection failed: %s", exc)
        return "unknown"
