"""Nostalgia's additive output/input extensions.

``NostalgiaRecap`` IS an ``ExperienceRecap`` (subclass) with optional extra fields the story UI uses (media manifest,
people, expectations-vs-reality rows, engine report). Peers that validate with the shared contract simply ignore
the extras (``extra="ignore"``), so this never breaks the shared contract.

``NostalgiaRequest`` IS a ``NostalgiaInput`` plus optional ``approvals`` (participant edits applied before export).
"""

from __future__ import annotations

from typing import Optional

from pydantic import Field

from jump_shared.contracts import Contract, ExperienceRecap, NostalgiaInput, RecapSlide


class RecapMedia(Contract):
    media_id: str
    kind: str
    uri: str
    caption: Optional[str] = None
    contributed_by: Optional[str] = None
    tagged_user_ids: list[str] = Field(default_factory=list)
    captured_at: Optional[str] = None
    duration_s: Optional[float] = None
    is_demo_placeholder: bool = False
    is_favorite: bool = False
    moment_score: Optional[float] = None
    vision_caption: Optional[str] = None
    colors: list[str] = Field(default_factory=list)


class RecapPerson(Contract):
    user_id: str
    name: str
    color: str


class RealityRowOut(Contract):
    status: str  # happened | changed | skipped | bonus
    planned: Optional[str] = None
    planned_time: Optional[str] = None
    actual: Optional[str] = None
    actual_time: Optional[str] = None
    note: Optional[str] = None


class EngineReport(Contract):
    approved_media: int = 0
    excluded_media: int = 0
    analyzed_media: int = 0
    placeholder_media: int = 0
    skipped_media: list[str] = Field(default_factory=list, description="'<media_id>: reason' (no paths).")
    near_duplicate_clusters: list[list[str]] = Field(default_factory=list)
    cluster_method: Optional[str] = None
    running_jokes: list[str] = Field(default_factory=list)
    reaction_outliers: list[str] = Field(default_factory=list)
    funniest_ranking: list[str] = Field(default_factory=list)
    candidate_slides: list[str] = Field(default_factory=list, description="kind: kept/dropped (reason)")
    features: list[str] = Field(default_factory=list)


class RecapArt(Contract):
    """Decorative AI-generated art (stylized, no people). Always shown with ``label``."""

    asset_id: str
    uri: str = Field(description="Public path served by the frontend, e.g. /generated/nostalgia/bg_opening.webp.")
    provider: str = "Runware"
    model: Optional[str] = None
    prompt: Optional[str] = None
    ai_generated: bool = True
    label: str = "AI-generated art (Runware)"


class NostalgiaSlide(RecapSlide):
    kicker: Optional[str] = None
    caption: Optional[str] = None
    rows: list[RealityRowOut] = Field(default_factory=list)
    pinned: bool = False
    background_art: Optional[RecapArt] = None


class NostalgiaRecap(ExperienceRecap):
    slides: list[NostalgiaSlide]
    media: list[RecapMedia] = Field(default_factory=list)
    people: list[RecapPerson] = Field(default_factory=list)
    viewer_user_id: Optional[str] = None
    is_sample: bool = False
    report: EngineReport = Field(default_factory=EngineReport)
    approvals_applied: bool = False
    award_badges: dict[str, RecapArt] = Field(default_factory=dict, description="award_id -> AI badge emblem.")


class Approvals(Contract):
    """Participant edits. Slide ids come from a previous run (ids are stable for the same input)."""

    approved_slide_ids: list[str] = Field(default_factory=list)
    removed_slide_ids: list[str] = Field(default_factory=list)
    slide_order: list[str] = Field(default_factory=list)
    pinned_media_ids: list[str] = Field(default_factory=list)
    removed_media_ids: list[str] = Field(default_factory=list)
    rejected_caption_slide_ids: list[str] = Field(default_factory=list)
    removed_award_ids: list[str] = Field(default_factory=list)


class NostalgiaRequest(NostalgiaInput):
    approvals: Optional[Approvals] = None


class PastedChatRequest(Contract):
    """Contract ``NostalgiaChatPaste``: a group chat pasted by a participant (+ optional notes lines)."""

    text: str = Field(min_length=10, max_length=200_000,
                      description="'Name: message' lines or a WhatsApp/iMessage-style export; optional 'Dates:' line.")
    viewer_user_id: Optional[str] = None
    max_slides: int = Field(12, ge=2, le=20)
    approvals: Optional[Approvals] = None

