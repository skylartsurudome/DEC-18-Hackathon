"""Pasted group chats: the recap comes from THE BUYER'S lines, never the sample, and never claims what isn't there."""

import re
from pathlib import Path

import pytest

from jump_nostalgia import chat, core, paste

PASTED = Path(__file__).resolve().parents[1] / "fixtures" / "pasted"
JT = (PASTED / "joshua_tree_whatsapp.txt").read_text()
LISBON = (PASTED / "lisbon_plain.txt").read_text()


@pytest.fixture(autouse=True)
def _no_llm(monkeypatch):
    monkeypatch.setenv("NOSTALGIA_LLM", "off")
    monkeypatch.setenv("NOSTALGIA_VISION", "off")


def test_detects_chat_but_not_greetings():
    assert paste.looks_like_chat(JT) and paste.looks_like_chat(LISBON)
    for t in ("hi", "what can you do?", "Trip: Lisbon", "funniest moment"):
        assert not paste.looks_like_chat(t)


def test_whatsapp_export_with_timestamps():
    recap, p = core.run_pasted(JT)
    m = p.memory
    assert p.timeline_known and p.trip_known
    assert [x.display_name for x in m.participants] == ["Ana", "Ben", "Cy", "Dee"]
    assert m.destination.name == "Joshua Tree" and m.provenance.mode == "live"
    by = {s.kind: s for s in recap.slides}
    assert by["how_it_started"].title.startswith("“ok are we actually doing Joshua Tree")
    assert by["made_it_out"].stats[0].value == "32"  # Feb 1 -> Mar 6 (from the Dates: note)
    texts = {c.text for c in m.chat_messages}
    funny = by["funniest_moment"].title.strip("“”")
    assert funny in texts  # picked from the pasted lines
    assert by["quote"].quote.text in texts
    people = {x.user_id for x in m.participants}
    assert all(w.recipient_id in people for w in by["awards"].awards)
    assert {w.award_id for w in by["awards"].awards} >= {"award_made_it_happen", "award_alarm"}
    assert "Cy already asked" in by["next_adventure"].subtitle


def test_plain_lines_without_timestamps_state_no_dates():
    recap, p = core.run_pasted(LISBON)
    assert not p.timeline_known and not p.trip_known
    assert p.memory.destination.name == "Lisbon"
    assert p.tapbacks >= 1 and any("tapback" in n for n in recap.provenance.notes)
    by = {s.kind: s for s in recap.slides}
    assert "made_it_out" not in by
    assert by["funniest_moment"].title == "“Marco booked the flights without asking anyone”"  # inline (😂 x3)
    date_rx = re.compile(r"\b(Mon|Tue|Wed|Thu|Fri|Sat|Sun|Jan|Feb|Mar|Apr|Jun|Jul|Aug|Sep|Oct|Nov|Dec)\b|\d+ days")
    for s in recap.slides:
        assert not date_rx.search(f"{s.subtitle or ''} {s.title}"), s
        assert not any("start" in st.derived_from for st in s.stats)
        for w in s.awards:
            assert not re.search(r"\d+ days", w.reason)
    assert "Porto" in by["next_adventure"].subtitle


def test_chat_reply_uses_paste_not_sample():
    out = chat.respond(JT)
    assert "Built from the 21 messages you pasted" in out and "Not sample data" in out
    assert "Tahoe" not in out and "Maya" not in out
    out2 = chat.respond(LISBON)
    assert "Lisbon" in out2 and "Marco" in out2 and "Sample data" not in out2


def test_greeting_explains_paste_and_sample_is_labeled():
    hi = chat.respond("hi")
    assert "Paste the chat" in hi and "Maya" not in hi
    s = chat.respond("show me a sample")
    assert s.startswith("_Sample data: no chat was pasted")


def test_flavor_line_is_optional(monkeypatch):
    monkeypatch.setenv("NOSTALGIA_LLM", "on")
    monkeypatch.setenv("JUMP_LLM_PROVIDER", "mock")
    import jump_shared.llm as llm

    monkeypatch.setattr(llm, "_instance", None)
    out = chat.respond(LISBON)
    assert "AI-written" not in out and "Lisbon" in out


def test_structured_contract_nostalgia_chat_paste():
    r = core.run_paste_payload({"text": LISBON, "viewer_user_id": "usr_jules", "max_slides": 6})
    assert r.provenance.mode == "live" and not r.is_sample
    assert len(r.slides) <= 6 and r.slides[0].kind == "opening" and r.slides[-1].kind == "next_adventure"
    assert r.viewer_user_id == "usr_jules"
    with pytest.raises(Exception):
        core.run_paste_payload({"text": "hi"})
