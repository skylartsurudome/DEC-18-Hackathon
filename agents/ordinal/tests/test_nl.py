"""Plain-English chat input: deterministic rule path (no LLM, so it runs offline in CI)."""
from datetime import date

from jump_ordinal import nl

TODAY = date(2026, 12, 18)


def test_late_month_range_and_constraints():
    sc, method = nl.extract("4 of us want a weekend trip in late January. I have a midterm Jan 27, "
                            "Sam works Saturdays 9-5, Priya is away Jan 23-25", TODAY, use_llm=False)
    assert method == "rules"
    assert sc.start == date(2027, 1, 20) and sc.end == date(2027, 1, 31)
    assert {b.person for b in sc.busy} >= {"Sam", "Priya"}
    assert any(d.person == "You" for d in sc.deadlines)
    built = nl.build_input(sc)
    assert len(built.inp.request.participants) == 4


def test_explicit_nights_are_exact():
    sc, _ = nl.extract("me, alex and kai want a 2 night trip in february. kai is out of town feb 5-8", TODAY,
                       use_llm=False)
    assert sc.nights == 2 and sc.nights_explicit
    d = nl.build_input(sc).inp.request.duration
    assert d.min_nights == d.max_nights == 2


def test_dinner_is_an_evening_event_and_no_duplicate_lines():
    sc, _ = nl.extract("can we get dinner next week? 3 of us. tom works mon 9-5 and wed 9-5", TODAY, use_llm=False)
    assert sc.kind == "event" and sc.meal == "dinner"
    built = nl.build_input(sc)
    assert len(built.understood) == len(set(built.understood))


def test_brief_example_end_to_end(monkeypatch):
    """The requester's own message drives the result (not the sample group)."""
    import asyncio

    from jump_ordinal import core

    text = ("5 of us want a weekend trip in January. I have a midterm Tue Jan 20; Sam works Sat 9-5; "
            "Priya is busy Jan 10-11; Leo can only do Fri night onward")
    sc, _ = nl.extract(text, TODAY, use_llm=False)
    assert {b.person for b in sc.busy} == {"Sam", "Priya", "Leo"}
    assert sc.deadlines[0].person == "You" and sc.deadlines[0].due.date() == date(2027, 1, 20)
    assert any("Wednesday" in n for n in sc.notes)  # Jan 20, 2027 is not a Tuesday: say so, keep the date
    built = nl.build_input(sc)
    res = core.run(built.inp)
    assert res.windows and res.provenance.mode == "live"
    for w in res.windows:  # Sam works every Saturday 9-5 and Leo is free only from Fri 6 PM
        if "usr_sam" in w.participants_available:
            assert not any(w.start.date() <= d <= w.end.date() and w.start.hour < 17
                           for d in [w.start.date()] if w.start.weekday() == 5)
    assert res.hidden_workload_hours.get("usr_you", 0) > 0  # midterm prep reserved
    monkeypatch.setenv("JUMP_LLM_PROVIDER", "mock")
    reply = asyncio.run(core.handle_chat(text))
    assert "computed from your message" in reply and "Protected study time" in reply and "Jordan" not in reply


def test_study_session_hours_and_self_in_list():
    sc, _ = nl.extract("Find a 3-hour study session next week for me, Ana, Ben and Chris. Ana has class Mon and "
                       "Wed 10-2, Ben works Tuesday 5-10pm", TODAY, use_llm=False)
    assert sc.kind == "event" and sc.hours == 3
    built = nl.build_input(sc)
    assert built.inp.request.participants[0] == "usr_you" and len(built.inp.request.participants) == 4


def test_me_and_friends_counts_requester_and_trims_range():
    import asyncio

    from jump_ordinal import core
    sc, _ = nl.extract("Me and 3 friends want a 2-night cabin trip between Jan 8 and Jan 24. Maya is away Jan 15-18, "
                       "Theo has a final Jan 12 at 2pm, I work Saturdays 8-12.", TODAY, use_llm=False)
    assert sc.group_size == 4 and sc.start == date(2027, 1, 8) and sc.end == date(2027, 1, 24)
    built = nl.build_input(sc)
    res = core._within_range(core.run(built.inp, max_windows=8), sc.end)
    assert res.windows and all(w.end.date() <= date(2027, 1, 24) for w in res.windows)


def test_no_scheduling_info_falls_back_to_labeled_sample(monkeypatch):
    import asyncio

    from jump_ordinal import core
    monkeypatch.setenv("JUMP_LLM_PROVIDER", "mock")
    reply = asyncio.run(core.handle_chat("when can we all hang out?"))
    assert "sample friend group (fictional" in reply
