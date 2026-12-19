"""Chat UX for ASI:One / Agentverse: intents over free text, JSON input, helpful errors. Replies < ~3,500 chars."""

from __future__ import annotations

import json
import re
from typing import Optional

from pydantic import ValidationError

from jump_shared.contracts import ExperienceMemory, ExperienceRecap

from .models import NostalgiaRecap, NostalgiaRequest

MAX_CHARS = 3400
HOW_TO = ("_To run on your own trip, send a `NostalgiaInput` JSON object: `{\"memory\": {experience_id, group_id, title, "
          "destination, start, end, participants, chat_messages, media, quotes, planned_itinerary, "
          "actual_itinerary, ...}}` (schema: `NostalgiaInput.schema.json`). Send \"format\" for a minimal example._")

MINIMAL_EXAMPLE = {
    "memory": {
        "experience_id": "exp_my_trip", "group_id": "grp_friends", "title": "Big Sur, at last",
        "destination": {"name": "Big Sur", "region": "California"},
        "start": "2027-03-05T10:00:00-08:00", "end": "2027-03-07T17:00:00-08:00",
        "participants": [{"user_id": "u1", "display_name": "Ana"}, {"user_id": "u2", "display_name": "Ben"},
                         {"user_id": "u3", "display_name": "Cy"}],
        "planning_started_at": "2027-01-10T20:00:00-08:00",
        "chat_messages": [{"message_id": "m1", "group_id": "grp_friends", "sender_id": "u2",
                           "sent_at": "2027-03-06T08:10:00-08:00", "text": "who ate all the pancakes",
                           "reactions": [{"user_id": "u1", "emoji": "😂"}, {"user_id": "u3", "emoji": "😂"},
                                         {"user_id": "u1", "emoji": "💀"}]}],
        "media": [{"media_id": "p1", "experience_id": "exp_my_trip", "contributed_by": "u1", "kind": "photo",
                   "uri": "https://example.com/p1.jpg", "caption": "everyone at the bridge",
                   "tagged_user_ids": ["u1", "u2", "u3"], "is_favorite": True}],
        "provenance": {"mode": "live", "generated_by": "my-app"},
    }
}


def _clip(text: str) -> str:
    if len(text) <= MAX_CHARS:
        return text
    return text[: MAX_CHARS - 40].rsplit("\n", 1)[0] + "\n…(trimmed to fit the chat window)"


def _names(r: ExperienceRecap) -> dict[str, str]:
    if isinstance(r, NostalgiaRecap):
        return {p.user_id: p.name for p in r.people}
    return {}


def _label(r: ExperienceRecap) -> str:
    if r.provenance.mode == "live":
        return ""
    return "\n\n_Sample data: fictional friends, illustrative prices, placeholder photos. Every number was computed " \
           "from the input; see `derived_from` in the JSON._"


def _slide_line(s, names: dict[str, str]) -> str:
    t = s.title
    if s.kind == "numbers":
        t = " · ".join(f"**{st.value}** {st.label}" for st in s.stats)
        return f"{s.order + 1}. **The numbers**: {t}"
    if s.kind == "awards":
        t = "; ".join(f"{w.title}: {names.get(w.recipient_id, w.recipient_id)}" for w in s.awards)
        return f"{s.order + 1}. **Awards**: {t}"
    if s.kind == "quote" and s.quote:
        return f"{s.order + 1}. **{s.title}**: “{s.quote.text}” ({s.subtitle})"
    if s.kind == "expectations_vs_reality":
        return f"{s.order + 1}. **Expectations vs reality**: {s.subtitle}"
    if s.kind == "highlight_reel":
        return f"{s.order + 1}. **Highlight reel**: {len(s.media_ids)} moments"
    line = f"{s.order + 1}. **{t}**"
    if s.subtitle:
        line += f" ({s.subtitle})"
    return line


def render_recap(r: ExperienceRecap) -> str:
    names = _names(r)
    lines = [f"## {r.title}: your recap ({len(r.slides)} story slides, private preview)"]
    lines += [_slide_line(s, names) for s in r.slides]
    if isinstance(r, NostalgiaRecap) and r.report.cluster_method:
        lines.append(f"\n_Media: {r.report.approved_media} approved, near-duplicates grouped by "
                     f"{r.report.cluster_method.split(' on ')[0]}._")
    return _clip("\n".join(lines) + _label(r))


def render_funniest(r: ExperienceRecap) -> str:
    s = next((s for s in r.slides if s.kind == "funniest_moment"), None)
    if not s:
        return "No moment had enough laughing reactions to call it the funniest. (I don't guess.)"
    out = [f"## Funniest moment\n**{s.title}**", s.subtitle or ""]
    if s.body:
        out.append(f"The message: {s.body}")
    if isinstance(r, NostalgiaRecap) and r.report.funniest_ranking:
        out.append("\n**Why this one** (score = reactions 35%, laughing share 25%, humor markers 10%, linked "
                   "photo 15%, plan-vs-reality/quote 15%; ties broken by laughs, then linked media, then time):")
        out += [f"- {x}" for x in r.report.funniest_ranking[:4]]
    return _clip("\n".join(out) + _label(r))


def render_awards(r: ExperienceRecap) -> str:
    s = next((s for s in r.slides if s.kind == "awards"), None)
    if not s:
        return "No award met its evidence threshold, so I didn't invent any."
    names = _names(r)
    out = ["## Group awards"]
    for w in s.awards:
        out.append(f"- **{w.title}**: {names.get(w.recipient_id, w.recipient_id)}. {w.reason}")
    out.append("\n_Every award cites messages, photos or itinerary items, and each one is removable before sharing._")
    return _clip("\n".join(out) + _label(r))


def render_numbers(r: ExperienceRecap) -> str:
    out = ["## By the numbers"]
    for s in r.slides:
        for st in s.stats:
            out.append(f"- **{st.value}** {st.label}  \n  `{st.derived_from}`")
    return _clip("\n".join(out) + _label(r))


def render_reality(r: ExperienceRecap) -> str:
    s = next((s for s in r.slides if s.kind == "expectations_vs_reality"), None)
    if not s or not isinstance(s, type(s)) or not getattr(s, "rows", None):
        return "I need both a planned and an actual itinerary to compare expectations with reality."
    icon = {"happened": "✅", "changed": "🔀", "skipped": "😴", "bonus": "✨"}
    out = [f"## Expectations vs reality\n{s.subtitle}"]
    for row in s.rows:
        line = f"- {icon.get(row.status, '•')} **{row.planned or 'Unplanned'}** → {row.actual}"
        if row.note:
            line += f" _({row.note})_"
        out.append(line)
    return _clip("\n".join(out) + _label(r))


def render_jokes(r: ExperienceRecap) -> str:
    if not isinstance(r, NostalgiaRecap) or not r.report.running_jokes:
        return "No phrase came back often enough (2+ days or 2+ people, 3+ reactions) to count as a running joke."
    return _clip("## Running jokes\n" + "\n".join(f"- {j}" for j in r.report.running_jokes) + _label(r))


def render_highlights(r: ExperienceRecap) -> str:
    if not isinstance(r, NostalgiaRecap):
        return render_recap(r)
    ranked = sorted([m for m in r.media if m.moment_score is not None], key=lambda m: -(m.moment_score or 0))[:6]
    names = _names(r)
    out = ["## Most memorable moments (meaning over pixels)"]
    for m in ranked:
        out.append(f"- **{m.caption or m.media_id}** ({m.kind}, by {names.get(m.contributed_by or '', '?')}) "
                   f"score {m.moment_score:.2f}")
    out.append("\n_Score: reactions 30%, favorite 20%, people tagged 15%, emotion 15%, uniqueness 10%, story 10%. "
               "No penalty for blur._")
    return _clip("\n".join(out) + _label(r))


INTENTS = [
    (re.compile(r"\b(format|schema|example input|how do i|how to use|send my own|own data|help)\b", re.I), "help"),
    (re.compile(r"\b(funn(y|iest)|laugh|hilarious|lol)\b", re.I), "funniest"),
    (re.compile(r"\b(award|superlative|mvp)s?\b", re.I), "awards"),
    (re.compile(r"\b(numbers|stats?|statistics|how many)\b", re.I), "numbers"),
    (re.compile(r"\b(expect|reality|plan vs|vs reality|what changed|itinerary)\b", re.I), "reality"),
    (re.compile(r"\b(running joke|inside joke|jokes?)\b", re.I), "jokes"),
    (re.compile(r"\b(highlight|best (photo|moment)|memorable|top moments?)\b", re.I), "highlights"),
]


def _sample_for(text: str):
    from . import core, samples

    if re.search(r"\bhackathon\b", text, re.I):
        return samples.hackathon_input(), "a fictional hackathon team"
    return core.demo_input(), "a fictional friend group's Tahoe trip"


def _parse_json(text: str) -> tuple[Optional[NostalgiaRequest], Optional[str]]:
    try:
        data = json.loads(text)
    except json.JSONDecodeError as exc:
        return None, f"That looks like JSON but doesn't parse (line {exc.lineno}, col {exc.colno}: {exc.msg})."
    if not isinstance(data, dict):
        return None, "Send a JSON object (`{\"memory\": {...}}`)."
    if "memory" not in data and "experience_id" in data and "participants" in data:
        data = {"memory": data}  # a bare ExperienceMemory is fine too
    try:
        return NostalgiaRequest.model_validate(data), None
    except ValidationError as exc:
        errs = exc.errors()[:5]
        lines = [f"- `{'.'.join(str(p) for p in e['loc'])}`: {e['msg']}" for e in errs]
        return None, "I couldn't read that as `NostalgiaInput`:\n" + "\n".join(lines)


def respond(text: str) -> str:
    from . import core

    stripped = (text or "").strip()
    try:
        if stripped.startswith("{"):
            req, err = _parse_json(stripped)
            if err:
                return _clip(err + "\n\n" + HOW_TO)
            recap = core.run(req)
            return render_recap(recap) + "\n\n_Want the full JSON (media, evidence, palettes)? Call me with "\
                "`AgentRequest(contract=\"NostalgiaInput\")` or `POST /nostalgia/run`._"
        from . import paste
        if paste.looks_like_chat(stripped):
            return render_pasted(stripped)
        intent = next((name for rx, name in INTENTS if rx.search(stripped)), "recap")
        if intent == "help" and re.search(r"\b(json|schema|format)\b", stripped, re.I):
            return _clip("## Send your own memories as JSON\n" + HOW_TO + "\n\nMinimal example:\n```json\n"
                         + json.dumps(MINIMAL_EXAMPLE, ensure_ascii=False)[:1800] + "\n```\nOnly media with "
                         "`approved_for_recap: true` and quotes with `approved: true` are used. People are known only "
                         "by explicit tags (no face recognition).")
        wants_sample = re.search(r"\b(sample|demo|example|show me|tahoe|hackathon)\b", stripped, re.I)
        if intent in ("help", "recap") and len(stripped) < 60 and not wants_sample:
            return _clip(PASTE_HOWTO)
        inp, what = _sample_for(stripped)
        recap = core.run(inp)
        body = {"funniest": render_funniest, "awards": render_awards, "numbers": render_numbers,
                "reality": render_reality, "jokes": render_jokes, "highlights": render_highlights}.get(
            intent, render_recap)(recap)
        intro = (f"_Sample data: no chat was pasted, so this is shown on {what}. Paste your own group chat "
                 f"(`Name: message` lines) to get yours._\n\n")
        return _clip(intro + body)
    except Exception as exc:  # never a stack trace in chat
        return f"Nostalgia couldn't finish that one ({type(exc).__name__}). Send \"format\" to see the expected input."


PASTE_HOWTO = """## Nostalgia turns your group chat into a story recap
**Paste the chat** (copy it from WhatsApp, iMessage or anywhere) as `Name: message` lines. Timestamps are optional,
and a `Dates:` line helps:

```
Dates: Mar 6-8 2027
[2/1/27, 9:14 PM] Ana: ok are we actually doing Joshua Tree or is this another group chat trip
[2/1/27, 9:15 PM] Ben: I'm in if someone else drives
[3/6/27, 11:40 AM] Cy: we made it. Ben drove 40 under the whole way
[3/6/27, 11:41 AM] Ana: lmaooo
...
```

I'll give you back: how it started, how long it took to make it out of the group chat, the numbers, the funniest
moment and the quote of the trip (picked from your lines, with the reasons), awards per person (each one cites
messages), and where you're going next. It's deterministic: nothing is invented, and reactions only count if the
paste shows them (tapbacks, `(😂 x3)`, or laughing replies). Your recap stays private.

Want to see it first? Say **"sample"** for a fictional Tahoe trip, or **"format"** for the JSON API."""


def _flavor(recap, parsed) -> str:
    """One optional AI-written line (ASI:One / Claude via get_llm), from facts already in the recap. Never required."""
    import os
    from concurrent.futures import ThreadPoolExecutor, TimeoutError as FutTimeout

    if os.getenv("NOSTALGIA_LLM", "on").lower() in {"0", "off", "false", "no"}:
        return ""
    try:
        from jump_shared.llm import get_llm

        llm = get_llm()
        if getattr(llm, "is_mock", False):
            return ""
        facts = [f"title: {recap.title}"] + [f"{s.kind}: {s.title} ({s.subtitle or ''})" for s in recap.slides]
        facts += [f"award: {w.title} -> {_names(recap).get(w.recipient_id, '')}" for s in recap.slides for w in s.awards]
        system = ("You write ONE short, warm, funny sentence (max 25 words) to open a friend group's trip recap. Use "
                  "only the facts given. No new events, numbers, names or places. No hashtags, no quotes, no emojis.")
        with ThreadPoolExecutor(max_workers=1) as ex:
            line = ex.submit(llm.text, system, "\n".join(facts)[:2500], 120).result(
                timeout=float(os.getenv("NOSTALGIA_LLM_TIMEOUT", "20")))
        line = " ".join((line or "").split()).strip('"“” ')
        if not line or line.startswith("[mock") or len(line) > 220:
            return ""
        return f"_{line}_ (AI-written intro line, {getattr(llm, 'name', 'llm')})\n"
    except (FutTimeout, Exception):  # optional flavor: never block or fail the recap
        return ""


def render_pasted(text: str) -> str:
    from . import core

    recap, parsed = core.run_pasted(text)
    names = _names(recap)
    n, people = len(parsed.memory.chat_messages), len(parsed.memory.participants)
    out = [f"## {recap.title}", f"Built from the {n} messages you pasted ({people} people). Not sample data; private "
           "preview.\n"]
    flavor = _flavor(recap, parsed)
    if flavor:
        out.append(flavor)
    by = {s.kind: s for s in recap.slides}
    if "how_it_started" in by:
        s = by["how_it_started"]
        out.append(f"**How it started**: {s.title} ({s.subtitle})")
    if "made_it_out" in by:
        out.append(f"**Made it out of the group chat**: {by['made_it_out'].subtitle}")
    nums = [st for s in recap.slides for st in s.stats if s.kind == "numbers"]
    if nums:
        out.append("**The numbers**: " + " · ".join(f"**{st.value}** {st.label}" for st in nums))
    if "funniest_moment" in by:
        s = by["funniest_moment"]
        out.append(f"**Funniest moment**: {s.title} ({s.subtitle})" + (f" {s.body}" if s.body else ""))
        if recap.report.funniest_ranking:
            out.append(f"  _why: {recap.report.funniest_ranking[0].split(': ', 1)[-1]}_")
    if "quote" in by and by["quote"].quote:
        s = by["quote"]
        out.append(f"**Quote of the trip**: “{s.quote.text}” ({s.subtitle})")
    if "awards" in by:
        out.append("**Awards**:")
        for w in by["awards"].awards:
            badge = " 🏅" if w.award_id in recap.award_badges else ""
            out.append(f"- **{w.title}**{badge}: {names.get(w.recipient_id, w.recipient_id)}. {w.reason}")
    if recap.report.running_jokes:
        out.append("**Running jokes**: " + "; ".join(recap.report.running_jokes[:2]))
    s = by.get("next_adventure")
    if s:
        out.append(f"**Where next?** {s.subtitle}")
    art = sum(1 for s in recap.slides if s.background_art) + len(recap.award_badges)
    if art:
        out.append(f"\n_{art} pieces of AI-generated art (Runware): slide backgrounds and badges in the story view._")
    if parsed.notes:
        out.append("_" + " ".join(parsed.notes[:3]) + "_")
    out.append("\nPaste more of the chat (with timestamps) for a fuller story, or ask for the full JSON via "
               "`AgentRequest(contract=\"NostalgiaInput\")`.")
    return _clip("\n".join(out))


def memory_from(obj: dict) -> ExperienceMemory:
    return ExperienceMemory.model_validate(obj)
