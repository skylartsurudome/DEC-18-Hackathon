"""Lexicon: 25+ real chat phrases (intent, budgets, blockers, reactions, polarity)."""

from datetime import date, datetime, timezone

import pytest

from jump_synapse import lexicon as lx

SENT = datetime(2026, 12, 18, 12, tzinfo=timezone.utc)
WINDOW = (date(2027, 1, 8), date(2027, 1, 24))


@pytest.mark.parametrize("text,intent", [
    ("I'm in but my chem 1A midterm is the 19th", "committed"),
    ("count me in", "committed"),
    ("I'll book the cabin tonight", "committed"),
    ("I can drive. outback fits 5", "committed"),
    ("I'm bringing the camera. emerald bay at sunrise, I said what I said", "committed"),
    ("I'm down if it's not expensive", "tentative"),
    ("maybe if it's after finals", "tentative"),
    ("november is midterm hell for me but maybe", "tentative"),
    ("tahoe in november?? before it gets crazy", "tentative"),
    ("lowkey I'd rather do a cozy cabin + hot tub than ski all day. I'm not a good skier lol", "tentative"),
    ("sunrise?? who is waking up for sunrise 😂", "joke"),
    ("did we ever decide on november lol", "joke"),
    ("we actually need to go to Tahoe before break ends fr. let's actually make this happen", "strong"),
    ("Bro are we ever actually going to Tahoe?", "strong"),
    ("I'm snowboarding every single day no matter what", "strong"),
    ("bro this would be so sick", "strong"),
])
def test_intent(text, intent):
    assert lx.classify(text).intent == intent


def test_decline_is_not_commitment():
    f = lx.classify("sorry I'm out this time, can't make it")
    assert f.decline and f.intent != "committed"


@pytest.mark.parametrize("text,soft,hard", [
    ("ideally under 200 all in, 240 is my absolute max", 200, 240),
    ("$150 max", None, 150),
    ("can't go over $300", None, 300),
    ("hopefully around 120", 120, None),
    ("no more than 80 bucks", None, 80),
])
def test_budgets(text, soft, hard):
    b = lx.parse_budget(text)
    assert b.soft == soft and b.hard == hard and b.sensitive


def test_not_expensive_is_budget_sensitive_without_numbers():
    b = lx.parse_budget("I'm down if it's not expensive")
    assert b.sensitive and b.hard is None


def test_reaction_emoji_is_never_a_commitment():
    assert lx.reaction_value("😂") == 0 and lx.reaction_value("💀") == 0
    assert 0 < lx.reaction_value("👍") < 1
    assert lx.reaction_value("👎") < 0


def test_exam_blocker_resolves_into_planning_window():
    bl = lx.parse_blockers("my chem 1A midterm is the 19th so I can't be gone the whole long weekend", SENT, WINDOW)
    assert bl[0].kind == "exam" and bl[0].on_date == date(2027, 1, 19) and bl[0].soft_note
    assert "chem" not in bl[0].public_reason.lower()


def test_after_finals_is_timing_not_a_blocker():
    assert lx.parse_blockers("ok after finals we HAVE to plan something", SENT, WINDOW) == []


def test_recurring_work_shift():
    bl = lx.parse_blockers("I work fridays till 2 btw", SENT, WINDOW)
    assert bl[0].kind == "work" and bl[0].weekday == 4 and bl[0].until.hour == 14


def test_explicit_dates():
    assert lx.resolve_day("final on jan 22", SENT) == date(2027, 1, 22)
    assert lx.resolve_day("busy 1/9", SENT) == date(2027, 1, 9)


def test_rather_than_polarity():
    t = "lowkey I'd rather do a cozy cabin + hot tub than ski all day"
    pol = lx.negative_options(t, lx.find_options(t))
    assert pol["skiing"] < 0 and pol["cozy_cabin"] > 0


def test_negation_before_option():
    t = "I'm not a good skier lol"
    assert lx.negative_options(t, lx.find_options(t))["skiing"] < 0


def test_no_matter_what_is_not_negation():
    t = "I'm snowboarding every single day no matter what"
    assert "skiing" not in lx.negative_options(t, lx.find_options(t))


def test_slang_and_aliases():
    assert {k for k, _ in lx.find_options("haven't boarded since high school")} == {"skiing"}
    assert lx.find_destinations("first chair at Heavenly") == ["Lake Tahoe"]
    assert lx.resolve_place("Kings Beach, Lake Tahoe") == "Lake Tahoe"
    assert lx.resolve_place("Some Tiny Town, Oregon") == "Oregon"


def test_seats():
    assert lx.parse_seats("outback fits 5") == 5
    assert lx.parse_seats("I have a 7-seater") == 7
