from datetime import datetime, timedelta, timezone

from jump_shared.contracts import GroupChatMessage, GroupMember, GroupProfile, SynapseInput
from jump_synapse import core


def test_yosemite_flagged_tahoe_not():
    b = core.run(core.demo_input())
    assert len(b.forgotten_plans) == 1 and b.forgotten_plans[0].startswith("Yosemite")
    assert "came up again recently" in b.forgotten_plans[0]


def test_committed_plan_is_not_forgotten():
    t0 = datetime(2026, 9, 1, tzinfo=timezone.utc)
    g = GroupProfile(group_id="g", name="g", members=[GroupMember(user_id=u, display_name=u) for u in ("usr_a", "usr_b")])
    lines = [(0, "usr_a", "big sur?"), (5, "usr_b", "big sur would be fun"), (9, "usr_a", "big sur trip!!"),
             (10, "usr_b", "I'm in, I'll book it")]
    msgs = [GroupChatMessage(message_id=f"m{i}", group_id="g", sender_id=u, sent_at=t0 + timedelta(days=d), text=t)
            for i, (d, u, t) in enumerate(lines)]
    b = core.run(SynapseInput(group=g, messages=msgs + [GroupChatMessage(
        message_id="m9", group_id="g", sender_id="usr_a", sent_at=t0 + timedelta(days=60), text="what about vegas")]))
    assert not any("Big Sur" in f for f in b.forgotten_plans)
