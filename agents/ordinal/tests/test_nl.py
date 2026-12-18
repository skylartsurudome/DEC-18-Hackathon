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
