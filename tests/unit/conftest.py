# Copyright (c) 2026 Macarie Mihaela-Ancau, Onaci Andreea-Maria, Paul Petrut-Betuel.
# Provided as-is, without warranty.
# If this code contributes to a paper or publication, please credit the authors above.

"""Shared unit-test fixtures."""

import sys
import types

import pytest


class _NoNetworkGoogleTranslator:
    """Replaces deep_translator.GoogleTranslator during unit tests.

    A real call here once got the developer's IP rate-limited by Google, so any
    test that reaches it fails (see the autouse fixture below). Tests that need
    a translator install their own mock with patch.dict("sys.modules", ...).
    """

    calls: list = []

    def __init__(self, *args, **kwargs):
        pass

    def translate(self, text):
        _NoNetworkGoogleTranslator.calls.append(text)
        raise RuntimeError("unit test tried to call the real Google Translate")


@pytest.fixture(autouse=True)
def no_google_network(monkeypatch):
    _NoNetworkGoogleTranslator.calls = []
    fake = types.SimpleNamespace(GoogleTranslator=_NoNetworkGoogleTranslator)
    monkeypatch.setitem(sys.modules, "deep_translator", fake)
    yield
    assert not _NoNetworkGoogleTranslator.calls, (
        f"test made {len(_NoNetworkGoogleTranslator.calls)} real Google Translate call(s); "
        "mock _translate_text_with_status or deep_translator instead"
    )
