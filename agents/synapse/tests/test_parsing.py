import asyncio

from jump_synapse import core
from jump_synapse.parsing import looks_like_chat, parse_chat

PLAIN = """Ana: we should go to big sur this summer
Ben: I'm down if it's cheap, 150 is my max
Cal: I'd rather go camping than do a fancy hotel
Ana: camping in big sur?? 🔥
continuation line from ana"""

WHATSAPP = """12/18/26, 9:41 PM - Ana: let's do a beach day saturday
12/18/26, 9:42 PM - Ben: count me in
[12/18/26, 21:43:05] Cal: maybe, I work saturdays till 3"""

IMESSAGE = """Ana: karaoke friday?
Ben: Loved "karaoke friday?"
Cal: I'm in"""


def test_plain_format():
    g, msgs = parse_chat(PLAIN)
    assert [m.display_name for m in g.members] == ["Ana", "Ben", "Cal"]
    assert len(msgs) == 4 and msgs[-1].text.endswith("continuation line from ana")


def test_whatsapp_format():
    g, msgs = parse_chat(WHATSAPP)
    assert len(msgs) == 3 and msgs[0].sent_at.hour == 21 and msgs[2].sender_id == "usr_cal"


def test_imessage_tapbacks_become_reactions():
    g, msgs = parse_chat(IMESSAGE)
    assert len(msgs) == 2 and msgs[0].reactions[0].emoji == "❤️"


def test_detection():
    assert looks_like_chat(PLAIN) and not looks_like_chat("hi") and not looks_like_chat("plan a trip for us")


def test_pasted_chat_over_chat_protocol():
    reply = asyncio.run(core.handle_chat(PLAIN))
    assert "Big Sur" in reply and "$150" in reply and len(reply) < 3500


def test_hi_returns_labeled_sample_with_instructions():
    reply = asyncio.run(core.handle_chat("hi"))
    assert "sample" in reply.lower() and "Name: message" in reply and len(reply) < 3500
