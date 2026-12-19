"""Contract name -> handler. Each handler takes the request payload and the key-value store, returns a contract.

Ported from the four engines' former agent entry points; ``store`` replaces per-agent storage.
Handlers raise ``ValueError`` (pydantic's ``ValidationError`` included) for bad input: the API turns that into 422.
"""

from __future__ import annotations

from typing import Callable, Optional

from jump_shared.contracts import (
    AtlasInput, Contract, EventProposal, ExperienceFeedback, SchedulingRequest, SynapseInput, UserProfile, to_payload,
)

from jump_atlas import core as atlas
from jump_nostalgia import core as nostalgia
from jump_ordinal import core as ordinal
from jump_ordinal import engine as ordinal_engine
from jump_synapse import core as synapse
from jump_synapse import profiles as synapse_profiles
from jump_synapse import store as synapse_store

from .kv import KeyValueStore

Handler = Callable[[dict, KeyValueStore], Contract]


# ---------------------------------------------------------------------------------------------- Synapse


def synapse_input(payload: dict, store: KeyValueStore) -> Contract:
    inp = synapse_store.apply(store, SynapseInput.model_validate(payload))
    return synapse.run(inp)


def synapse_analyze(payload: dict, store: KeyValueStore) -> Contract:
    return synapse.analyze_payload(payload)


def experience_feedback(payload: dict, store: KeyValueStore) -> Contract:
    fb = ExperienceFeedback.model_validate(payload)
    prefs = synapse_profiles.from_feedback(fb)
    if prefs:
        synapse_store.save_prefs(store, prefs)
    uid = fb.user_id or (prefs[0].user_id if prefs else "unknown")
    return UserProfile(user_id=uid, display_name=uid, preferences=[p for p in prefs if p.user_id == uid])


# ---------------------------------------------------------------------------------------------- Ordinal


def ordinal_input(payload: dict, store: KeyValueStore) -> Contract:
    return ordinal.run_payload(payload)


def scheduling_request(payload: dict, store: KeyValueStore) -> Contract:
    req = SchedulingRequest.model_validate(payload)
    inp, notes = ordinal.input_for_request(req)
    ordinal._remember(inp)   # lets a later AvailabilityRevisionRequest re-run with the same people and data
    return ordinal_engine.solve_sync(inp, extra_notes=notes)


def availability_revision(payload: dict, store: KeyValueStore) -> Contract:
    return ordinal.run_revision_payload(payload)


def ordinal_insights(payload: dict, store: KeyValueStore) -> Contract:
    return ordinal.insights_contract(payload)


def ordinal_feedback(payload: dict, store: KeyValueStore) -> Contract:
    return ordinal.feedback_payload(payload)


# ---------------------------------------------------------------------------------------------- Atlas


def atlas_input(payload: dict, store: KeyValueStore) -> Contract:
    inp = AtlasInput.model_validate(payload)
    plan = atlas.run(inp)
    if plan.recommendations or plan.revision_request is None:
        return plan
    # Nothing feasible: ask Ordinal once for different windows (in-process), then re-plan.
    try:
        revised = ordinal.run_revision_payload(to_payload(plan.revision_request))
    except Exception as exc:   # Ordinal has no data for this group: keep the honest "nothing fits" answer
        plan.provenance.notes.append(f"Asked the scheduler for new windows; it could not revise ({type(exc).__name__}).")
        return plan
    if not revised.windows:
        plan.provenance.notes.append("Asked the scheduler for new windows; none fit either.")
        return plan
    retry = atlas.run(inp.model_copy(update={"schedule": revised}))
    retry.provenance.notes.append("Re-planned once with revised windows from the scheduler.")
    return retry


def atlas_demo(payload: dict, store: KeyValueStore) -> Contract:
    inp = atlas.demo_input().model_copy(update={"weights": dict(payload.get("weights") or {})})
    return atlas.run(inp)


def _load_event(store: KeyValueStore, event_id: Optional[str]) -> Optional[EventProposal]:
    if not event_id:
        return None
    raw = store.get(f"event:{event_id}")
    return EventProposal.model_validate(raw) if raw else None


def _save_event(store: KeyValueStore, p: EventProposal) -> None:
    store.set(f"event:{p.event_id}", to_payload(p))


def event_proposal(payload: dict, store: KeyValueStore) -> Contract:
    p = atlas.propose_payload(payload)
    existing = _load_event(store, p.event_id)
    if existing is not None:   # same plan proposed again: keep real RSVPs, never reset them
        p = p.model_copy(update={"rsvps": existing.rsvps, "committed_count": existing.committed_count,
                                 "price_per_person_estimate": existing.price_per_person_estimate,
                                 "status": existing.status})
    _save_event(store, p)
    return p


def rsvp(payload: dict, store: KeyValueStore) -> Contract:
    body = payload.get("rsvp", payload)
    p, _change = atlas.rsvp_payload(payload, _load_event(store, body.get("event_id")))
    _save_event(store, p)
    return p


def confirmed_event(payload: dict, store: KeyValueStore) -> Contract:
    p = _load_event(store, payload.get("event_id"))
    if p is None and "proposal" not in payload:
        raise ValueError("Unknown event: include the EventProposal as `proposal`.")
    ev = atlas.confirm_payload(payload, p)
    if p is not None:
        _save_event(store, p.model_copy(update={"status": "confirmed"}))
    return ev


# ---------------------------------------------------------------------------------------------- Nostalgia


def nostalgia_input(payload: dict, store: KeyValueStore) -> Contract:
    return nostalgia.run_payload(payload)


def nostalgia_paste(payload: dict, store: KeyValueStore) -> Contract:
    return nostalgia.run_paste_payload(payload)


HANDLERS: dict[str, Handler] = {
    "SynapseInput": synapse_input,
    "SynapseAnalyze": synapse_analyze,
    "ExperienceFeedback": experience_feedback,
    "OrdinalInput": ordinal_input,
    "SchedulingRequest": scheduling_request,
    "AvailabilityRevisionRequest": availability_revision,
    "OrdinalInsightsRequest": ordinal_insights,
    "OrdinalFeedback": ordinal_feedback,
    "AtlasInput": atlas_input,
    "AtlasDemo": atlas_demo,
    "EventProposal": event_proposal,
    "RSVP": rsvp,
    "ConfirmedEvent": confirmed_event,
    "NostalgiaInput": nostalgia_input,
    "NostalgiaChatPaste": nostalgia_paste,
}


def accepted() -> list[str]:
    return sorted(HANDLERS)

