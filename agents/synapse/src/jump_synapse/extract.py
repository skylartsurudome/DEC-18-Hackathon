"""Signal extraction: messages + inspiration + profiles -> typed, evidence-backed signals.

The lexicon pass is always run and is deterministic. When an LLM is configured, one
batched structured call per ~40 messages can *add* option mentions and stance nuance;
it never removes lexicon signals and never produces numbers that the math depends on
beyond a bounded, confidence-weighted polarity.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from datetime import date, datetime
from typing import Literal, Optional

from pydantic import BaseModel, Field

from jump_shared.contracts import Evidence, GroupChatMessage, InspirationItem, UserProfile
from jump_shared.llm import get_llm

from . import lexicon as lx

log = logging.getLogger("jump.synapse.extract")

SignalKind = Literal["explicit", "inspiration", "reaction", "profile", "llm", "feedback", "correction"]
SOURCE_WEIGHT = {"explicit": 1.0, "inspiration": 0.6, "reaction": 0.15, "profile": 1.0, "llm": 0.5,
                 "feedback": 1.0, "correction": 1.0}
REACTION_CAP = 0.45


@dataclass
class Signal:
    user_id: str
    option: str                    # canonical option key
    polarity: float                # -1..1
    kind: SignalKind
    source_type: str               # Evidence.source_type
    source_id: str
    quote: Optional[str]
    at: Optional[datetime]
    confidence: float = 1.0

    @property
    def weight(self) -> float:
        w = SOURCE_WEIGHT[self.kind]
        if self.kind == "llm":
            w *= self.confidence
        return w

    def evidence(self) -> Evidence:
        return Evidence(source_type=self.source_type, source_id=self.source_id, quote=self.quote,
                        timestamp=self.at, weight=round(self.weight, 3))


@dataclass
class MessageAnalysis:
    message_id: str
    sender_id: str
    sent_at: datetime
    intent: str
    options: dict[str, float] = field(default_factory=dict)
    destinations: list[str] = field(default_factory=list)
    commit: bool = False
    decline: bool = False
    down: bool = False
    humor: bool = False
    conditions: list[str] = field(default_factory=list)
    timing: list[str] = field(default_factory=list)
    hype: float = 0.0


@dataclass
class BudgetSignal:
    user_id: str
    soft: Optional[float]
    hard: Optional[float]
    source_id: str
    quote: str
    at: datetime


@dataclass
class BlockerSignal:
    user_id: str
    blocker: lx.Blocker
    source_id: str
    at: datetime


@dataclass
class LogisticsSignal:
    user_id: str
    seats: Optional[int]
    drives: bool
    source_id: str
    quote: str


@dataclass
class Extraction:
    signals: list[Signal] = field(default_factory=list)
    messages: list[MessageAnalysis] = field(default_factory=list)
    budgets: list[BudgetSignal] = field(default_factory=list)
    blockers: list[BlockerSignal] = field(default_factory=list)
    logistics: list[LogisticsSignal] = field(default_factory=list)
    destination_mentions: list[tuple[str, str, str, datetime, str, str]] = field(default_factory=list)
    # (destination, user_id, source_id, at, source_type, quote)
    budget_sensitive: set[str] = field(default_factory=set)
    llm_used: bool = False
    notes: list[str] = field(default_factory=list)


def _q(text: str, n: int = 140) -> str:
    text = " ".join(text.split())
    return text if len(text) <= n else text[: n - 1] + "…"


def extract(messages: list[GroupChatMessage], inspirations: list[InspirationItem], profiles: list[UserProfile],
            window: Optional[tuple[date, date]] = None, use_llm: bool = True) -> Extraction:
    ex = Extraction()
    insp_by_id = {i.item_id: i for i in inspirations}
    shared_via_message: set[str] = set()
    reacted: set[tuple[str, str, str]] = set()   # (user, option, root item): one reaction signal per post

    for m in messages:
        f = lx.classify(m.text)
        mentioned = lx.find_options(m.text)
        overrides = lx.negative_options(m.text, mentioned)
        ma = MessageAnalysis(message_id=m.message_id, sender_id=m.sender_id, sent_at=m.sent_at, intent=f.intent,
                             commit=f.commit, decline=f.decline, down=f.down, humor=f.humor or f.joke_question,
                             conditions=f.conditions, timing=f.timing, hype=f.hype)
        for key, _pos in mentioned:
            pol = overrides.get(key, 0.6 + 0.4 * f.hype)
            if f.joke_question and key not in overrides:
                pol = -0.4                       # "who is waking up for sunrise 😂": mild negative, not a veto
            elif f.intent == "joke" and key not in overrides:
                pol = 0.15
            if f.lowkey and pol > 0:
                pol *= 0.85
            if f.decline and pol > 0:
                pol = -0.5
            if key == "low_cost":
                ex.budget_sensitive.add(m.sender_id)
            ma.options[key] = round(pol, 3)
            ex.signals.append(Signal(m.sender_id, key, pol, "explicit", "chat_message", m.message_id, _q(m.text),
                                     m.sent_at))
        for d in lx.find_destinations(m.text):
            ma.destinations.append(d)
            ex.destination_mentions.append((d, m.sender_id, m.message_id, m.sent_at, "chat_message", _q(m.text)))

        # inspiration shared through this message counts as the sender's own inspiration
        for iid in m.inspiration_ids:
            if iid in insp_by_id:
                shared_via_message.add(iid)
                for key, pol in _inspiration_options(insp_by_id[iid]).items():
                    ma.options.setdefault(key, round(pol, 3))

        b = lx.parse_budget(m.text)
        if b.hard is not None or b.soft is not None:
            ex.budgets.append(BudgetSignal(m.sender_id, b.soft, b.hard, m.message_id, _q(m.text), m.sent_at))
        if b.sensitive:
            ex.budget_sensitive.add(m.sender_id)
        for bl in lx.parse_blockers(m.text, m.sent_at, window):
            ex.blockers.append(BlockerSignal(m.sender_id, bl, m.message_id, m.sent_at))
        seats = lx.parse_seats(m.text)
        drives = bool(lx.DRIVE_OFFER.search(m.text))
        if seats or drives:
            ex.logistics.append(LogisticsSignal(m.sender_id, seats, drives, m.message_id, _q(m.text)))

        # reactions: a small enthusiasm signal, never a commitment
        targets = dict(ma.options)
        for r in m.reactions:
            if r.user_id == m.sender_id:
                continue
            rv = lx.reaction_value(r.emoji)
            if rv == 0:
                continue
            root = m.inspiration_ids[0] if m.inspiration_ids else m.message_id
            for key, pol in targets.items():
                if pol > 0 and (r.user_id, key, root) not in reacted:
                    reacted.add((r.user_id, key, root))
                    ex.signals.append(Signal(r.user_id, key, rv, "reaction", "chat_message", m.message_id,
                                             f"{r.emoji} on: {_q(m.text, 80)}", m.sent_at))
        ex.messages.append(ma)

    for item in inspirations:
        opts = _inspiration_options(item)
        caption = _q(item.caption or item.transcript or " ".join(item.tags) or item.url or item.item_id)
        for key, pol in opts.items():
            ex.signals.append(Signal(item.shared_by, key, pol, "inspiration", "inspiration", item.item_id, caption,
                                     item.shared_at))
        for r in item.reactions:
            rv = lx.reaction_value(r.emoji)
            if r.user_id == item.shared_by or rv == 0:
                continue
            for key, pol in opts.items():
                if pol > 0 and (r.user_id, key, item.item_id) not in reacted:
                    reacted.add((r.user_id, key, item.item_id))
                    ex.signals.append(Signal(r.user_id, key, rv, "reaction", "inspiration", item.item_id,
                                             f"{r.emoji} on: {_q(caption, 80)}", item.shared_at))
        place = lx.resolve_place(item.location_hint) or next(iter(lx.find_destinations(caption)), None)
        if place:
            ex.destination_mentions.append((place, item.shared_by, item.item_id, item.shared_at, "inspiration", caption))
        if "low_cost" in opts:
            ex.budget_sensitive.add(item.shared_by)

    for p in profiles:
        for pref in p.preferences:
            key = lx.canonical_value(pref.value)
            kind: SignalKind = "correction" if pref.user_confirmed else "profile"
            ex.signals.append(Signal(p.user_id, key, pref.sentiment * pref.strength, kind, "profile",
                                     pref.preference_id, f"profile: {pref.value} ({pref.sentiment:+.1f})", None,
                                     confidence=pref.confidence))
            if key == "low_cost" and pref.sentiment > 0:
                ex.budget_sensitive.add(p.user_id)
        if p.budget_hard_max_usd is not None and p.budget_hard_max_usd <= 250:
            ex.budget_sensitive.add(p.user_id)

    if use_llm:
        _llm_pass(ex, messages)
    return ex


def _inspiration_options(item: InspirationItem) -> dict[str, float]:
    """What a shared post is about. Caption and tags are the point of the post (0.8); things only
    mentioned in a long transcript are background (0.35): a budget guide that mentions lift prices
    is not a skiing vote."""
    head = " ".join([item.caption or "", " ".join(t.replace("_", " ") for t in item.tags)])
    found = lx.find_options(head)
    overrides = lx.negative_options(head, found)
    out = {k: overrides.get(k, 0.8) for k, _ in found}
    if item.transcript:
        for k, _ in lx.find_options(item.transcript):
            out.setdefault(k, 0.35)
    return out


# ---------------------------------------------------------------------------
# Optional LLM layer (batched; never required)
# ---------------------------------------------------------------------------

class _LLMMention(BaseModel):
    message_id: str
    option: str = Field(description="Canonical option key from the provided list.")
    polarity: float = Field(ge=-1, le=1)
    confidence: float = Field(ge=0, le=1)


class _LLMBatch(BaseModel):
    mentions: list[_LLMMention] = Field(default_factory=list)


_SYSTEM = (
    "You analyze a friend group's chat to find which activities each sender genuinely wants or dislikes. "
    "Only use the allowed option keys. Polarity: +1 strong want, -1 strong dislike. Jokes and sarcasm get low "
    "polarity. A reaction emoji is never a commitment. Only report mentions that are clearly implied by the text "
    "(including slang, e.g. 'shred the mountain' -> skiing). Do not invent anything."
)


MAX_LLM_MESSAGES = 300   # the model reads at most this many, the most recent; the keyword lexicon reads them all


def _llm_pass(ex: Extraction, messages: list[GroupChatMessage]) -> None:
    llm = get_llm()
    if llm.is_mock or not messages:
        return
    if len(messages) > MAX_LLM_MESSAGES:   # a long paste must not mean an unbounded number of model calls
        ex.notes.append(f"The language model read the most recent {MAX_LLM_MESSAGES} of {len(messages)} messages; "
                        "keywords were read in all of them.")
        messages = sorted(messages, key=lambda m: m.sent_at)[-MAX_LLM_MESSAGES:]
    keys = ", ".join(lx.COMPONENT_KEYS + ["low_cost", "early_start"])
    by_id = {m.message_id: m for m in messages}
    existing = {(s.source_id, s.option) for s in ex.signals if s.kind == "explicit"}
    added = 0
    for start in range(0, len(messages), 40):
        batch = messages[start:start + 40]
        lines = "\n".join(f"[{m.message_id}] {m.sender_id}: {m.text}" for m in batch)
        try:
            res = llm.structured(_SYSTEM, f"Allowed option keys: {keys}\n\nMessages:\n{lines}", _LLMBatch,
                                 max_tokens=4000)
        except Exception as exc:  # network/SDK errors never break Synapse
            log.warning("LLM extraction failed: %s", type(exc).__name__)
            res = None
        if res is None:
            ex.notes.append("LLM extraction unavailable for a batch; used lexicon signals only.")
            continue
        ex.llm_used = True
        for mention in res.mentions:
            m = by_id.get(mention.message_id)
            key = lx.canonical_value(mention.option)
            if m is None or key not in lx.OPTION_BY_KEY or (m.message_id, key) in existing:
                continue
            ex.signals.append(Signal(m.sender_id, key, mention.polarity, "llm", "chat_message", m.message_id,
                                     _q(m.text), m.sent_at, confidence=mention.confidence))
            added += 1
    if ex.llm_used:
        ex.notes.append(f"LLM extraction added {added} option signals on top of the lexicon.")
