"""Ordinal-specific payloads (pydantic v2, carried in the shared envelope like any contract).

These are additive and owned by Ordinal; the shared contracts are untouched.
"""

from __future__ import annotations

from typing import Any, Literal, Optional

from pydantic import Field

from jump_shared.contracts import Contract, Provenance


class OrdinalInsights(Contract):
    """UI data: per-person timelines (public labels only), day reports, workload estimates, the 'reveal'."""

    experience_id: Optional[str] = None
    insights: dict[str, Any]
    provenance: Provenance


class OrdinalFeedback(Contract):
    """Accept/decline outcome from a user, used (with consent) to learn scheduling preferences."""

    user_id: str
    window_id: Optional[str] = None
    outcome: Literal["accepted", "declined"]
    reason: Optional[Literal["too_early", "too_late", "needs_more_buffer", "protect_exam_eve", "prefers_weekends",
                             "other"]] = None
    consent_to_learn: bool = True


class OrdinalFeedbackAck(Contract):
    user_id: str
    learned: dict[str, Any] = Field(default_factory=dict)
    message: str
    provenance: Provenance
