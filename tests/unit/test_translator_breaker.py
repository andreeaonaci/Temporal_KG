# Copyright (c) 2026 Macarie Mihaela-Ancau, Onaci Andreea-Maria, Paul Petrut-Betuel.
# Provided as-is, without warranty.
# If this code contributes to a paper or publication, please credit the authors above.

"""Circuit breaker for long Google-translate runs: pause instead of failing en masse."""

import sys
import types

import pytest

import src.ingestion.translator as tr


class _FakeGoogle:
    """Stands in for deep_translator.GoogleTranslator; behaviour set per test."""

    ok = False

    def __init__(self, source, target):
        pass

    def translate(self, text):
        if _FakeGoogle.ok:
            return f"EN:{text}"
        raise RuntimeError("Server Error: You made too many requests to the server.")


@pytest.fixture
def fake(monkeypatch):
    monkeypatch.setitem(sys.modules, "deep_translator", types.SimpleNamespace(GoogleTranslator=_FakeGoogle))
    sleeps = []
    monkeypatch.setattr(tr.time, "sleep", sleeps.append)
    monkeypatch.setattr(tr, "_google_wait", lambda: None)
    monkeypatch.setattr(tr, "_breaker_failures", 0)
    monkeypatch.setattr(tr, "_breaker_pause", 0.0)
    overrides = {
        "ingestion.translation_backend": "google",
        "ingestion.translation_max_retries": 2,
        "ingestion.translation_breaker_threshold": 3,
        "ingestion.translation_breaker_pause": 600,
        "ingestion.translation_breaker_max_pause": 3600,
    }
    real = tr.settings
    monkeypatch.setattr(tr, "settings", lambda key, default=None: overrides.get(key, real(key, default)))
    _FakeGoogle.ok = False
    return sleeps


def test_pauses_after_threshold_and_escalates(fake):
    for _ in range(3):  # three failing chunks trip the breaker
        assert tr._translate_text_with_status("x", "ro") == ("x", False)
    assert 600 not in fake
    tr._translate_text_with_status("x", "ro")          # waits 10 min first
    assert fake.count(600) == 1
    tr._translate_text_with_status("x", "ro")          # still failing: doubles
    assert fake.count(1200) == 1


def test_success_resets_breaker(fake):
    for _ in range(3):
        tr._translate_text_with_status("x", "ro")
    _FakeGoogle.ok = True
    assert tr._translate_text_with_status("x", "ro") == ("EN:x", True)  # after one pause
    assert tr._breaker_failures == 0 and tr._breaker_pause == 0.0
    tr._translate_text_with_status("y", "ro")
    assert fake.count(600) == 1  # no further pause once Google answers again
