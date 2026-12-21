from jump_nostalgia import core
from jump_shared import fixtures as fx


def test_every_number_is_recomputable():
    mem = fx.completed_trip()
    r = core.run(core.demo_input())
    stats = {st.label: st for s in r.slides for st in s.stats}
    for st in stats.values():
        assert st.derived_from
    assert stats["days from the first idea to the real thing"].value == str((mem.start - mem.planning_started_at).days) == "153"
    assert stats["miles traveled"].value == "380"
    assert stats["photos shared"].value == str(sum(1 for m in mem.media if m.kind == "photo"))
    assert stats["group spend"].value == f"${mem.expenses.total:,.0f}"
    reacts = sum(len(m.reactions) for m in mem.chat_messages) + sum(len(m.reactions) for m in mem.media)
    assert stats["reactions"].value == str(reacts)


def test_no_spend_or_miles_without_inputs():
    mem = fx.completed_trip().model_copy(update={"expenses": None, "miles_traveled": None})
    r = core.run(core.demo_input().model_copy(update={"memory": mem}))
    labels = {st.label for s in r.slides for st in s.stats}
    assert not any("spend" in l or "miles" in l for l in labels)
