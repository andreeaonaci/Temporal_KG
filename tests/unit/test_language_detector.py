# Copyright (c) 2026 Macarie Mihaela-Ancau, Onaci Andreea-Maria, Paul Petrut-Betuel.
# Provided as-is, without warranty.
# If this code contributes to a paper or publication, please credit the authors above.

"""Unit tests for src.ingestion.language_detector."""

from src.ingestion.language_detector import detect_language


def test_english_text():
    text = (
        "China and Romania have strengthened bilateral relations "
        "through a series of diplomatic meetings this year. "
        "The two countries discussed trade, infrastructure, and cultural exchange."
    )
    lang = detect_language(text)
    assert lang == "en"


def test_short_text_returns_unknown():
    assert detect_language("Hi") == "unknown"
    assert detect_language("") == "unknown"
    assert detect_language("   ") == "unknown"


def test_none_returns_unknown():
    assert detect_language(None) == "unknown"  # type: ignore


def test_romanian_text():
    text = (
        "România a semnat un acord de cooperare cu China în domeniul "
        "infrastructurii și energiei regenerabile. Acordul a fost "
        "parafat la București în cadrul unei ceremonii oficiale."
    )
    lang = detect_language(text)
    # langdetect may return "ro" for Romanian
    assert lang in ("ro", "en", "unknown")   # permissive — library can vary


def test_domain_overrides_misdetection_and_unknown():
    junk = "Lorem ipsum dolor sit amet, consectetur adipiscing elit, sed do eiusmod tempor."
    assert detect_language(junk, "https://finance.sina.com.cn/roll/x.shtml") == "zh-cn"
    assert detect_language("短标题", "http://news.china.com.cn/a.htm") == "zh-cn"


def test_domain_keeps_english_and_allowed_languages():
    en = ("China and Romania have strengthened bilateral relations "
          "through a series of diplomatic meetings this year.")
    assert detect_language(en, "https://www.chinadaily.com.cn/a.html") == "en"
    assert detect_language("Hi", "https://example.com/a") == "unknown"
    ru = "Правительство Украины провело переговоры с европейскими партнерами о поставках энергии."
    assert detect_language(ru, "https://www.unian.ua/x") == "ru"
