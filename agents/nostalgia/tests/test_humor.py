import random

from jump_nostalgia import core
from jump_nostalgia.engine import analyze
from jump_shared import fixtures as fx
from jump_shared.contracts import NostalgiaInput

from helpers import slide


def test_sunrise_contrast_from_fixture_data():
    a = analyze(fx.completed_trip(), use_vision=False)
    lines = [c.line for c in a.contrasts]
    assert "Four weeks of planning. Six alarms. Zero people awake for sunrise." in lines
    r = core.run(core.demo_input())
    assert slide(r, "funniest_moment").title == lines[0]


def test_contrast_not_generated_without_supporting_message():
    mem = fx.completed_trip()
    mem = mem.model_copy(update={"chat_messages": [m for m in mem.chat_messages if m.message_id not in ("tmsg_05",)]})
    a = analyze(mem, use_vision=False)
    assert not any("alarms" in c.line.lower() for c in a.contrasts)
    # Without the alarm message nobody claims "six alarms" anywhere.
    r = core.run(NostalgiaInput(memory=mem))
    assert "Six alarms" not in r.model_dump_json()


def test_funniest_tie_break_is_not_list_order():
    mem = fx.completed_trip()
    for seed in range(5):
        msgs = list(mem.chat_messages)
        random.Random(seed).shuffle(msgs)
        a = analyze(mem.model_copy(update={"chat_messages": msgs}), use_vision=False)
        assert a.funny[0].message.message_id == "tmsg_05"
    top_reacted = [m.message_id for m in mem.chat_messages if len(m.reactions) == 5]
    assert len(top_reacted) == 4  # the tie the tie-break has to resolve


def test_running_jokes_need_recurrence_and_reactions():
    a = analyze(fx.completed_trip(), use_vision=False)
    phrases = [j.phrase for j in a.jokes]
    assert "hour" in phrases  # "ETA 3 hours" -> "4 hours theo" -> "5 hours later"
    for j in a.jokes:
        assert (j.days >= 2 or len(j.speakers) >= 2) and j.reactions >= 3
