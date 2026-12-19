"""Consensus engine on the Tahoe sample + synthetic groups (mock LLM, deterministic)."""

from datetime import datetime, timedelta, timezone

from jump_shared.contracts import GroupChatMessage, GroupMember, GroupProfile, SynapseInput
from jump_synapse import core
from jump_synapse.consensus import normalize_priorities

T0 = datetime(2026, 12, 1, 12, tzinfo=timezone.utc)


def _group(*names):
    return GroupProfile(group_id="grp_test", name="test", members=[GroupMember(user_id=f"usr_{n}", display_name=n.title())
                                                                     for n in names])


def _msgs(lines):
    return [GroupChatMessage(message_id=f"m{i}", group_id="grp_test", sender_id=f"usr_{who}",
                             sent_at=T0 + timedelta(minutes=i), text=text) for i, (who, text) in enumerate(lines)]


def test_tahoe_expectations():
    a = core.run_analysis(core.demo_input())
    b = a.brief
    assert b.destination_candidates[0].name == "Lake Tahoe"
    labels = [c.label for c in b.activity_categories]
    assert "cozy_cabin" in labels and "skiing" in labels
    skiing = next(c for c in b.activity_categories if c.label == "skiing")
    assert skiing.why.startswith("optional")                # Priya isn't forced to ski
    assert b.consensus.min_satisfaction >= 0.6              # every friend >= 0.6
    assert b.budget.per_person_hard_max == 240 and b.budget.per_person_soft_max == 200
    reasons = {(c.user_id, c.public_reason) for c in b.scheduling_request.constraints}
    assert ("usr_jordan", "exam") in reasons and ("usr_leo", "work shift") in reasons
    assert any("Yosemite" in f for f in b.forgotten_plans)
    assert not any(f.startswith("Lake Tahoe") for f in b.forgotten_plans)
    assert any("second car" in q for q in b.unresolved_questions)
    assert b.provenance.mode == "mock"
    assert b.intent.is_actionable and b.intent.trigger_message_id == "msg_025"


def test_quiet_member_is_included():
    lines = [("ana", "we should go camping this summer"), ("ana", "camping camping camping"),
             ("ben", "camping would be sick"), ("ana", "seriously let's do camping"),
             ("cal", "I'd rather do a beach day than camping tbh")]
    inp = SynapseInput(group=_group("ana", "ben", "cal"), messages=_msgs(lines))
    a = core.run_analysis(inp)
    best = a.alternatives[0]
    assert "camping" not in best.core or "beach" in best.core + best.optional
    cal = next(i for i in a.brief.consensus.inclusion if i.user_id == "usr_cal")
    assert cal.satisfaction >= 0.5


def test_priorities_change_ranking_deterministically():
    fair = core.analyze_payload({"priorities": {"fairness": 1, "majority": 0}})
    maj = core.analyze_payload({"priorities": {"majority": 1, "fairness": 0, "dissent": 0, "enthusiasm": 0}})
    again = core.analyze_payload({"priorities": {"fairness": 1, "majority": 0}})
    assert fair.alternatives[0].label == again.alternatives[0].label
    assert fair.alternatives[0].min_satisfaction >= maj.alternatives[0].min_satisfaction
    assert fair.brief.consensus.priorities["fairness"] > maj.brief.consensus.priorities["fairness"]


def test_hard_dislike_never_core():
    lines = [("ana", "let's go skiing!!"), ("ben", "skiing for sure"), ("cal", "I hate skiing, not doing that"),
             ("cal", "I'd rather do a cozy cabin than ski"), ("ana", "cabin is cute too")]
    a = core.run_analysis(SynapseInput(group=_group("ana", "ben", "cal"), messages=_msgs(lines)))
    assert "skiing" not in a.alternatives[0].core


def test_corrections_override_inference():
    base = core.analyze_payload({})
    priya = next(m for m in base.brief.member_preferences if m.user_id == "usr_priya")
    assert priya.weights["skiing"] < 0
    fixed = core.analyze_payload({"corrections": [{"user_id": "usr_priya", "value": "skiing", "sentiment": 0.8}]})
    priya2 = next(m for m in fixed.brief.member_preferences if m.user_id == "usr_priya")
    assert priya2.weights["skiing"] > 0.5


def test_determinism():
    a = core.run(core.demo_input()).model_dump(exclude={"provenance", "intent"})
    b = core.run(core.demo_input()).model_dump(exclude={"provenance", "intent"})
    assert a == b


def test_empty_and_tiny_inputs():
    b = core.run(SynapseInput(group=_group("ana"), messages=[]))
    assert b.confidence <= 0.35 and b.unresolved_questions
    b = core.run(SynapseInput(group=_group("ana", "ben"), messages=_msgs([("zed", "hi"), ("ana", "sup")])))
    assert "usr_zed" in b.participants                       # unknown sender -> placeholder, no crash


def test_priority_aliases():
    p = normalize_priorities({"maximin": 2, "mean": 0})
    assert p["fairness"] > p["majority"] == 0
    assert abs(sum(p.values()) - 1) < 1e-3


def test_feedback_updates_profiles():
    from jump_shared.contracts import ExperienceFeedback
    from jump_shared import fixtures as fx
    fb = ExperienceFeedback(experience_id="exp_x", user_id="usr_priya", loved=["sledding"], disliked=["early starts"],
                            approved_by_user=True)
    profs = core.apply_feedback(fx.profiles(), fb)
    priya = next(p for p in profs if p.user_id == "usr_priya")
    assert any(p.value == "sledding" and p.sentiment > 0 for p in priya.preferences)
    unapproved = fb.model_copy(update={"approved_by_user": False})
    assert core.apply_feedback(fx.profiles(), unapproved) == fx.profiles()
