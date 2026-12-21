"""Coordinator: runs negotiation rounds over a transport (in-process personal evaluators).

Round 1  propose every public candidate window; personal agents accept / reject privately. For the "focus" windows
         (one default variant per date range with the preferred length), a rejecting agent also counter-proposes
         the smallest shift it could accept.
Round 2  propose the counters (merged when several people shift the same window); everyone votes again, with
         counters for anything still rejected.
Round 3  if round 2 produced new counters, one more pass. Then the coordinator commits: the best window is announced
         with ``NegotiationDone``.
Max 3 rounds, per-round timeout (default 5 s). Any personal agent that does not answer is treated as unknown.
"""

from __future__ import annotations

import asyncio
import time as _time
from dataclasses import dataclass, field
from datetime import datetime, time
from typing import Any, Optional, Protocol as TypingProtocol
from zoneinfo import ZoneInfo

from jump_shared.contracts import NegotiationStep, SchedulingRequest
from jump_shared.ids import new_id

from .. import candidates as cands
from ..candidates import Candidate
from ..personal import WindowSpec
from ..scoring import Scored, describe_shift, names, score_window
from ..timegrid import fmt_dt
from .personal_agent import PersonalEvaluator, spec_to_dict

MAX_ROUNDS = 3
ROUND_TIMEOUT_S = 5.0


class Transport(TypingProtocol):
    mode: str  # "agents" | "in-process"

    def actor(self, user_id: str) -> str: ...

    def has(self, user_id: str) -> bool: ...

    async def ask(self, user_id: str, proposal: dict[str, Any], timeout: float) -> Optional[dict[str, Any]]: ...

    async def done(self, user_id: str, msg: dict[str, Any]) -> None: ...


class LocalTransport:
    """In-process personal evaluators: same logic, no network. Used offline and as the timeout fallback."""

    mode = "in-process"

    def __init__(self, evaluators: dict[str, PersonalEvaluator]):
        self.evaluators = evaluators

    def actor(self, user_id: str) -> str:
        return f"personal-agent:{user_id}"

    def has(self, user_id: str) -> bool:
        return user_id in self.evaluators

    async def ask(self, user_id: str, proposal: dict[str, Any], timeout: float) -> Optional[dict[str, Any]]:
        ev = self.evaluators.get(user_id)
        return ev.vote(proposal) if ev else None

    async def done(self, user_id: str, msg: dict[str, Any]) -> None:
        return None


@dataclass
class Outcome:
    negotiation_id: str
    scored: list[Scored]
    log: list[NegotiationStep]
    modifications: list[tuple]           # (score, text, date pair, people available after the change)
    hidden_hours: dict[str, float]
    spec: WindowSpec
    mode: str
    notes: list[str] = field(default_factory=list)
    rounds: int = 0
    elapsed_s: float = 0.0
    converged_on: Optional[str] = None


def _focus_variant(group: list[Candidate], allowed: set) -> Optional[Candidate]:
    """Default public variant for a date range: Friday-after-class 14:00 or 08:00 on a free day; return 15:00."""
    if not group:
        return None
    d = group[0].start.date()
    want_dep = time(8) if d in allowed else time(14)
    best = [c for c in group if c.start.time() == want_dep and c.end.time() == time(15)]
    return best[0] if best else group[len(group) // 2]


class Coordinator:
    def __init__(self, req: SchedulingRequest, transport: Transport, tz_name: str = "America/Los_Angeles",
                 round_timeout: float = ROUND_TIMEOUT_S, max_rounds: int = MAX_ROUNDS):
        self.req = req
        self.transport = transport
        self.tz_name = tz_name
        self.tz = ZoneInfo(tz_name)
        self.round_timeout = round_timeout
        self.max_rounds = max_rounds
        self.spec = cands.window_spec(req, self.tz)
        self.nid = new_id("negotiation")
        self.log: list[NegotiationStep] = []
        self.votes: dict[str, dict[str, dict]] = {}       # window_id -> user_id -> vote
        self.by_id: dict[str, Candidate] = {}
        self.round_of: dict[str, int] = {}
        self.hidden: dict[str, float] = {}
        self.silent: set[str] = set()
        self.notes: list[str] = []
        self.final_round = 1

    # ------------------------------------------------------------------ helpers
    def _step(self, rnd: int, actor: str, action: str, reason: str, window_id: Optional[str] = None) -> None:
        self.log.append(NegotiationStep(round=rnd, actor=actor, action=action, window_id=window_id,
                                        public_reason=reason))

    def _proposal(self, rnd: int, windows: list[Candidate], focus: list[str]) -> dict[str, Any]:
        return {"negotiation_id": self.nid, "round": rnd, "timezone": self.tz_name,
                "search_start": self.req.search_range.start.isoformat(),
                "search_end": self.req.search_range.end.isoformat(), "spec": spec_to_dict(self.spec),
                "windows": [[c.window_id, c.start.isoformat(), c.end.isoformat()] for c in windows],
                "focus": focus, "constraints": [c.model_dump(mode="json") for c in self.req.constraints]}

    async def _round(self, rnd: int, windows: list[Candidate], focus: list[str]) -> None:
        for c in windows:
            self.by_id.setdefault(c.window_id, c)
            self.round_of.setdefault(c.window_id, rnd)
        proposal = self._proposal(rnd, windows, focus)
        parts = self.req.participants

        async def one(uid: str):
            try:
                return uid, await asyncio.wait_for(self.transport.ask(uid, proposal, self.round_timeout),
                                                   timeout=self.round_timeout + 1)
            except (asyncio.TimeoutError, Exception):  # a down agent must never break the negotiation
                return uid, None

        replies = await asyncio.gather(*(one(u) for u in parts))
        for uid, rep in replies:
            if rep is None:
                if uid not in self.silent:
                    self.silent.add(uid)
                    self._step(rnd, self.transport.actor(uid), "info",
                               "did not answer in time; treated as unknown availability")
                continue
            self.hidden[uid] = float(rep.get("hidden_workload_hours", 0.0))
            for v in rep["votes"]:
                self.votes.setdefault(v["window_id"], {})[uid] = v

    def _score_all(self) -> list[Scored]:
        # usable time is compared with the longest window of the preferred length (or the longest overall)
        travel_h = self.spec.travel_minutes / 60
        pref = self.req.duration.preferred_nights
        usable = [((c.end - c.start).total_seconds() / 3600 - travel_h, (c.end.date() - c.start.date()).days)
                  for c in self.by_id.values()]
        pool = [u for u, nights in usable if pref is None or nights == pref] or [u for u, _ in usable]
        best = max(pool, default=0.0)
        out = []
        for wid, c in self.by_id.items():
            out.append(score_window(c, self.votes.get(wid, {}), self.req.participants, self.req.min_participants,
                                    self.spec, self.req.duration.preferred_nights, best,
                                    self.round_of.get(wid, 1)))
        out.sort(key=lambda s: (s.meets_min, s.score, -s.cand.start.timestamp()), reverse=True)
        return out

    def _counters(self, window_ids: list[str]) -> dict[str, list[tuple[str, datetime, datetime, str]]]:
        """window_id -> [(user_id, counter_start, counter_end, public reason)]."""
        out: dict[str, list] = {}
        for wid in window_ids:
            for uid, v in self.votes.get(wid, {}).items():
                if v["action"] == "reject" and v.get("counter_start"):
                    out.setdefault(wid, []).append((uid, datetime.fromisoformat(v["counter_start"]),
                                                    datetime.fromisoformat(v["counter_end"]),
                                                    v.get("counter_reason") or v.get("public_reason")))
        return out

    def _merge(self, orig: Candidate, cs: list[tuple[str, datetime, datetime, str]]) -> list[Candidate]:
        """Counters for one window -> proposals: each counter, plus a merge when they all move the same way."""
        props: dict[tuple, Candidate] = {}
        for _, s, e, _ in cs:
            props[(s, e)] = cands.make_candidate(self.req.experience_id, s, e, orig.label + " (counter)")
        later_starts = [s for _, s, e, _ in cs if s >= orig.start and e == orig.end]
        if len(later_starts) > 1:
            s = max(later_starts)
            props[(s, orig.end)] = cands.make_candidate(self.req.experience_id, s, orig.end, orig.label + " (merged)")
        earlier_ends = [e for _, s, e, _ in cs if e <= orig.end and s == orig.start]
        if len(earlier_ends) > 1:
            e = min(earlier_ends)
            props[(orig.start, e)] = cands.make_candidate(self.req.experience_id, orig.start, e, orig.label + " (merged)")
        return list(props.values())

    # ------------------------------------------------------------------ main loop
    async def run(self) -> Outcome:
        t0 = _time.perf_counter()
        allc = cands.generate(self.req, self.tz, self.spec)
        if not allc:
            self._step(0, "ordinal", "info", "No candidate windows fit the search range and duration.")
            return self._outcome([], [], t0, 0)
        groups: dict[tuple, list[Candidate]] = {}
        for c in allc:
            groups.setdefault(c.pair, []).append(c)
        pref = self.req.duration.preferred_nights
        focus: list[Candidate] = []
        if self.spec.kind == "trip":
            for pair, g in sorted(groups.items()):
                nights = (pair[1] - pair[0]).days
                if pref is None or nights == pref:
                    f = _focus_variant(g, self.spec.allowed_days)
                    if f:
                        focus.append(f)
            focus = focus[:6]
        n_ranges = len(groups)
        self._step(1, "ordinal", "info",
                   f"Proposed {len(allc)} candidate windows across {n_ranges} date ranges from public templates; "
                   f"each personal agent evaluates them privately.")
        for f in focus:
            self._step(1, "ordinal", "propose", f"{fmt_dt(f.start)} to {fmt_dt(f.end)}", f.window_id)

        # Round 1
        await self._round(1, allc, [f.window_id for f in focus])
        self._log_votes(1, [f.window_id for f in focus], allc)
        rounds = 1
        pending = [f.window_id for f in focus]
        proposed = set(pending)
        modifications: list[tuple[float, str, tuple, int]] = []
        seen_pairs: set = set()
        while rounds < self.max_rounds:
            counters = self._counters(pending)
            new: list[Candidate] = []
            origin: dict[str, str] = {}
            for wid, cs in counters.items():
                for c in self._merge(self.by_id[wid], cs):
                    if c.window_id not in proposed and c.window_id not in origin:
                        new.append(c)
                        origin[c.window_id] = wid
            if not new:
                break
            rounds += 1
            proposed.update(c.window_id for c in new)
            for c in new:
                self._step(rounds, "ordinal", "propose",
                           f"Counter: {fmt_dt(c.start)} to {fmt_dt(c.end)} "
                           f"({describe_shift(self.by_id[origin[c.window_id]], c.start, c.end)})", c.window_id)
            await self._round(rounds, new, [c.window_id for c in new])
            self._log_votes(rounds, [c.window_id for c in new], new)
            scored_now = {s.cand.window_id: s for s in self._score_all()}
            for c in new:
                o = scored_now[origin[c.window_id]]
                s = scored_now[c.window_id]
                if len(s.available) > len(o.available) and (o.cand.pair, len(s.available)) not in seen_pairs:
                    seen_pairs.add((o.cand.pair, len(s.available)))
                    joined = [u for u in s.available if u not in o.available]
                    why = ", ".join(sorted({r for u, r in o.unavailable if u in joined}))
                    text = (f"{o.cand.start:%a %b} {o.cand.start.day} trip: {describe_shift(o.cand, c.start, c.end)} "
                            f"and {names(joined)} can come ({why}); {len(s.available)} of "
                            f"{len(self.req.participants)} in total.")
                    modifications.append((s.score, text, s.cand.pair, len(s.available)))
            pending = [c.window_id for c in new]
            if any(not scored_now[c.window_id].unavailable for c in new):
                break  # converged: a counter works for everyone
        scored = self._score_all()
        self.final_round = rounds + 1
        return self._outcome(scored, modifications, t0, rounds)

    def _log_votes(self, rnd: int, logged: list[str], windows: list[Candidate]) -> None:
        logged_set = set(logged)
        for uid in self.req.participants:
            actor = self.transport.actor(uid)
            n_acc = 0
            for c in windows:
                v = self.votes.get(c.window_id, {}).get(uid)
                if v is None:
                    continue
                if v["action"] == "accept":
                    n_acc += 1
                    continue
                if c.window_id not in logged_set:
                    continue
                if v.get("counter_start"):
                    cs, ce = datetime.fromisoformat(v["counter_start"]), datetime.fromisoformat(v["counter_end"])
                    self._step(rnd, actor, "counter",
                               f"{v['public_reason']}: could do it if we {describe_shift(c, cs, ce)}", c.window_id)
                else:
                    self._step(rnd, actor, "reject", v["public_reason"], c.window_id)
            if uid not in self.silent:
                self._step(rnd, actor, "info", f"accepts {n_acc} of {len(windows)} proposed windows")

    def _outcome(self, scored: list[Scored], mods: list[tuple], t0: float, rounds: int) -> Outcome:
        if self.silent:
            self.notes.append(f"{len(self.silent)} personal agent(s) did not answer: treated as unknown.")
        mods_sorted = sorted(mods, key=lambda m: -m[0])
        return Outcome(negotiation_id=self.nid, scored=scored, log=self.log, modifications=mods_sorted,
                       hidden_hours=self.hidden, spec=self.spec, mode=self.transport.mode, notes=self.notes,
                       rounds=rounds, elapsed_s=round(_time.perf_counter() - t0, 3))

    async def announce(self, best: Scored) -> None:
        msg = {"negotiation_id": self.nid, "window_id": best.cand.window_id, "start": best.cand.start.isoformat(),
               "end": best.cand.end.isoformat(),
               "summary": f"{len(best.available)} of {len(self.req.participants)} available"}
        rnd = self.final_round
        self._step(rnd, "ordinal", "accept",
                   f"Converged on {fmt_dt(best.cand.start)} to {fmt_dt(best.cand.end)}: "
                   f"{len(best.available)} of {len(self.req.participants)} accept.", best.cand.window_id)
        await asyncio.gather(*(self.transport.done(u, msg) for u in best.available), return_exceptions=True)
        for u in best.available:
            if u in self.silent:
                continue
            self._step(rnd, self.transport.actor(u), "accept", "free", best.cand.window_id)


def fixture_evaluators(user_ids: Optional[list[str]] = None) -> dict[str, PersonalEvaluator]:
    """Personal agents for the people whose data Ordinal holds (the labeled sample fixture + any ICS files)."""
    from datetime import date

    from jump_shared import fixtures as fx
    from jump_shared.contracts import DateRange

    from .. import adapters

    ids = user_ids or [m.user_id for m in fx.group().members]
    data = adapters.load_for(ids, DateRange(start=date(2027, 1, 1), end=date(2027, 1, 31)))
    prefs = {p.user_id: p for p in data.prefs}
    return {u: PersonalEvaluator(u, data.calendars, data.workloads, prefs.get(u)) for u in ids}
