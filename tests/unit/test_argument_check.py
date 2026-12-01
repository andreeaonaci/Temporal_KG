"""Argument-level contradiction check (src/credibility/argument_check.py)."""

import pytest

from src.credibility.argument_check import (
    CONFLICT,
    DIFFERENT_EVENT,
    DUPLICATE,
    NO_CONFLICT,
    check_arguments,
    contradicts,
    strip_attribution,
)


@pytest.mark.parametrize(
    "a, b",
    [
        ("Twelve people were injured when the drone struck the building.", "Only two people were injured after the drone hit the building."),
        ("The plant will have a capacity of 500 megawatts.", "The plant's capacity was set at just 50 megawatts, not 500."),
        ("The government confirmed the drone entered national airspace.", "Officials denied that any drone entered the airspace."),
        ("Romania and China signed the energy agreement on Friday.", "Talks on the energy agreement collapsed without a deal."),
        ("The summit held on June 1 saw high turnout.", "The summit held on June 1 saw low turnout."),
        ("Huawei's 5G initiatives played a significant role in Romania's networks.",
         "Romania Rejects Partnering With China's Huawei On 5G - Radio Free Europe"),
    ],
)
def test_conflicts(a, b):
    assert check_arguments(a, b).verdict == CONFLICT


def test_site_name_variants_are_duplicates():
    a = "Liu Yunshan pays official goodwill visit to Romania --- Party Building Network"
    b = "Liu Yunshan pays official goodwill visit to Romania _ News Channel _ China.com"
    assert check_arguments(a, b).verdict == DUPLICATE


def test_same_template_different_meeting_is_a_different_event():
    a = "Beijing, September 2nd (IDCPC) -- Sun Haiyan met with Adrian Nastase, former Prime Minister of Romania."
    b = "Beijing, September 3rd (IDCPC) -- Sun Haiyan met with a delegation of the Bulgarian Socialist Party."
    assert check_arguments(a, b).verdict == DIFFERENT_EVENT


@pytest.mark.parametrize(
    "a, b",
    [
        ("A Russian drone struck an apartment building in Romania, injuring civilians.",
         "Civilians were injured after a drone of Russian origin hit a residential building in Romania."),
        ("The exchange not only offered participants experience but also new contacts.",
         "The student exchange offered participants international experience."),
    ],
)
def test_paraphrases_do_not_conflict(a, b):
    assert check_arguments(a, b).verdict in (NO_CONFLICT, DUPLICATE)


def test_markup_and_links_are_ignored():
    text = 'Air China launches flights - The Romania Journal\n<a href="https://news.google.com/rss/articles/CBMi45">x</a>'
    assert "http" not in strip_attribution(text) and "<a" not in strip_attribution(text)


def test_modes():
    nli_says_yes = lambda a, b: 0.99  # noqa: E731
    dup = ("Visit to Romania - Xinhua", "Visit to Romania _ China.com")
    assert contradicts("nli", *dup, nli_says_yes)  # the failure the argument check fixes
    assert not contradicts("argument", *dup, nli_says_yes)
    assert not contradicts("filtered", *dup, nli_says_yes)
    with pytest.raises(ValueError):
        contradicts("bogus", *dup, nli_says_yes)
