"""A pasted chat can be huge. The language model reads only the most recent messages (the keyword lexicon still reads
all of them), so one paste can't run up an unbounded bill."""

from datetime import datetime, timedelta, timezone

from jump_shared.contracts import GroupChatMessage
from jump_synapse import extract


class CountingLLM:
    is_mock = False

    def __init__(self):
        self.calls = 0
        self.seen: list[str] = []

    def structured(self, system, prompt, schema, max_tokens=0):
        self.calls += 1
        self.seen.append(prompt)
        return schema(mentions=[])


def _messages(n):
    t0 = datetime(2026, 12, 1, tzinfo=timezone.utc)
    return [GroupChatMessage(message_id=f"m{i}", group_id="g", sender_id=f"u{i % 5}", text=f"message {i}: skiing?",
                             sent_at=t0 + timedelta(minutes=i)) for i in range(n)]


def test_only_the_latest_messages_reach_the_model(monkeypatch):
    llm = CountingLLM()
    monkeypatch.setattr(extract, "get_llm", lambda: llm)
    ex = extract.Extraction() if hasattr(extract, "Extraction") else None
    extract._llm_pass(ex, _messages(3000))
    assert llm.calls <= -(-extract.MAX_LLM_MESSAGES // 40)
    text = "\n".join(llm.seen)
    assert "[m2999]" in text and "[m0]" not in text, "the most recent messages are the ones read"
    assert any("most recent" in n for n in ex.notes)
