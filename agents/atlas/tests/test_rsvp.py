import pytest

from jump_shared.contracts import RSVP
from jump_atlas import commit


@pytest.fixture()
def proposal(demo):
    _, _, plan = demo
    return commit.propose(plan, "best_overall", group_id="grp_test")


def test_shared_costs_resplit_personal_costs_stay(proposal):
    base = proposal.selected.candidate.expenses
    everyone = proposal.selected.candidate.participants
    full = commit.resplit(base, everyone)
    assert abs(full.total - base.total) < 0.05
    assert full.per_member == pytest.approx(base.per_member, abs=0.05)
    two = commit.resplit(base, everyone[:2])
    for it in two.items:
        orig = next(i for i in base.items if i.label == it.label)
        if commit.is_personal(it):
            assert it.per_person == orig.per_person
        else:
            assert it.total == orig.total and it.per_person == round(orig.total / len(it.split_among), 2)


def test_price_drops_as_people_join_and_counts_are_real(proposal):
    p = proposal
    assert p.committed_count == 0
    prices = []
    for u in p.selected.candidate.participants:
        p, change = commit.apply_rsvp(p, RSVP(event_id=p.event_id, user_id=u, status="in"))
        prices.append(change["after"])
        assert change["after"] == commit.current_price(p)
    assert p.committed_count == len(prices)
    # with shared costs, each new person lowers the shared part for everyone
    shared_only = [commit.resplit(proposal.selected.candidate.expenses, proposal.selected.candidate.participants[:k])
                   for k in range(1, len(prices) + 1)]
    lodging = [next(i.per_person for i in s.items if i.category == "lodging") for s in shared_only]
    assert lodging == sorted(lodging, reverse=True)
    assert prices[-1] == pytest.approx(proposal.selected.candidate.expenses.per_person, abs=0.01)


def test_leaving_and_maybe_do_not_count(proposal):
    p = proposal
    p, _ = commit.apply_rsvp(p, RSVP(event_id=p.event_id, user_id="usr_theo", status="in"))
    p, _ = commit.apply_rsvp(p, RSVP(event_id=p.event_id, user_id="usr_maya", status="maybe"))
    p, ch = commit.apply_rsvp(p, RSVP(event_id=p.event_id, user_id="usr_theo", status="out"))
    assert p.committed_count == 0 and ch["committed"] == 0


def test_confirm_requires_minimum_and_emits_ics(proposal):
    p = proposal
    with pytest.raises(ValueError):
        commit.confirm(p)
    for u in p.selected.candidate.participants[:p.min_participants]:
        p, _ = commit.apply_rsvp(p, RSVP(event_id=p.event_id, user_id=u, status="in"))
    ev = commit.confirm(p)
    assert ev.attendees == commit.going(p)
    assert ev.calendar_ics.startswith("BEGIN:VCALENDAR") and "BEGIN:VEVENT" in ev.calendar_ics
    assert all(len(line.encode()) <= 75 for line in ev.calendar_ics.split("\r\n"))


def test_uninvited_rsvp_rejected(proposal):
    with pytest.raises(ValueError):
        commit.apply_rsvp(proposal, RSVP(event_id=proposal.event_id, user_id="usr_stranger", status="in"))
