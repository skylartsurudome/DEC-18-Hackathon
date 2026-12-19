"""Jump shared data contracts (pydantic v2).

These models are the single source of truth for every handoff between Jump's
four engines (Synapse, Ordinal, Atlas, Nostalgia) and for anyone calling the API.

Rules
-----
* Never rename or remove a field without bumping ``CONTRACT_VERSION`` and
  re-exporting the JSON Schemas (``python scripts/export_schemas.py``). Adding optional fields is always safe.
* Every top-level payload carries ``experience_id`` so one experience can be
  traced from the first group-chat message to the final Nostalgia recap.
* Every engine output carries ``provenance`` so real vs. mock data is explicit.
* Timestamps are timezone-aware ISO-8601 strings (``datetime`` with tzinfo).
* Money is USD floats rounded to cents unless ``currency`` says otherwise.

Over HTTP, contracts travel as plain JSON (``to_payload``).
"""

from __future__ import annotations

import json
from datetime import date, datetime, timezone
from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, Field

CONTRACT_VERSION = "1.1.0"


class Contract(BaseModel):
    """Base class: tolerant of unknown fields so additive changes never break peers."""

    model_config = ConfigDict(extra="ignore", populate_by_name=True)


def to_payload(obj: "Contract") -> dict:
    """JSON-compatible dict of a contract (datetimes as ISO strings), e.g. for HTTP responses or fixtures."""
    return json.loads(obj.model_dump_json())


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


# ---------------------------------------------------------------------------
# Provenance, evidence, primitives
# ---------------------------------------------------------------------------

DataMode = Literal["live", "mock", "mixed"]


class SourceRef(Contract):
    name: str = Field(description="Human-readable source name, e.g. 'tahoe fixture', 'Open-Meteo', 'weather agent'.")
    kind: Literal["fixture", "api", "agent", "llm", "user", "computed"]
    url: Optional[str] = None
    creator: Optional[str] = Field(None, description="For external sources: the creator or team name.")
    agent_address: Optional[str] = None
    retrieved_at: Optional[datetime] = None
    is_mock: bool = False


class Provenance(Contract):
    """Attached to every agent output. Be honest: mock data must say mock."""

    mode: DataMode
    sources: list[SourceRef] = Field(default_factory=list)
    generated_by: str = Field(description="Agent name + version, e.g. 'synapse@0.1.0'.")
    generated_at: datetime = Field(default_factory=utcnow)
    contract_version: str = CONTRACT_VERSION
    notes: list[str] = Field(default_factory=list)


class Evidence(Contract):
    source_type: Literal[
        "chat_message", "inspiration", "profile", "feedback", "calendar",
        "workload", "media", "itinerary", "computed", "external_agent",
    ]
    source_id: str
    quote: Optional[str] = Field(None, description="Exact text excerpt; only from content the user authorized.")
    timestamp: Optional[datetime] = None
    weight: float = Field(1.0, ge=0)


class Location(Contract):
    name: str
    region: Optional[str] = None
    lat: Optional[float] = None
    lon: Optional[float] = None


class DateRange(Contract):
    start: date
    end: date


class TimeRange(Contract):
    start: datetime
    end: datetime


class DurationSpec(Contract):
    """How long the experience lasts. Use hours for short events, nights for trips."""

    min_hours: Optional[float] = None
    max_hours: Optional[float] = None
    min_nights: Optional[int] = None
    max_nights: Optional[int] = None
    preferred_nights: Optional[int] = None


# ---------------------------------------------------------------------------
# People and groups
# ---------------------------------------------------------------------------

PreferenceCategory = Literal[
    "activity", "destination", "food", "dietary", "vibe", "budget", "timing",
    "travel", "social", "accessibility", "lodging", "other",
]


class Preference(Contract):
    preference_id: str
    user_id: str
    category: PreferenceCategory
    value: str = Field(description="Normalized value, e.g. 'skiing', 'cabin', 'vegetarian', 'max_drive_4h'.")
    sentiment: float = Field(ge=-1, le=1, description="-1 strong dislike .. +1 strong like.")
    strength: float = Field(ge=0, le=1, description="How important this is to the person.")
    kind: Literal["explicit", "inferred"] = "inferred"
    confidence: float = Field(0.5, ge=0, le=1)
    evidence: list[Evidence] = Field(default_factory=list)
    user_confirmed: bool = False


class ConsentSettings(Contract):
    analyze_group_chat: bool = True
    use_calendar: bool = False
    use_academic_data: bool = False
    use_media_for_recaps: bool = False
    friendship_nudges: bool = False


class UserProfile(Contract):
    user_id: str
    display_name: str
    handle: Optional[str] = None
    avatar_url: Optional[str] = None
    initials: Optional[str] = None
    timezone: str = "America/Los_Angeles"
    home_location: Optional[Location] = None
    preferences: list[Preference] = Field(default_factory=list)
    budget_soft_max_usd: Optional[float] = None
    budget_hard_max_usd: Optional[float] = None
    dietary: list[str] = Field(default_factory=list)
    accessibility: list[str] = Field(default_factory=list)
    has_car: bool = False
    car_seats: Optional[int] = None
    willing_to_drive: bool = False
    consent: ConsentSettings = Field(default_factory=ConsentSettings)


class GroupMember(Contract):
    user_id: str
    display_name: str
    role: Literal["organizer", "member"] = "member"
    joined_at: Optional[datetime] = None


class PastExperienceRef(Contract):
    experience_id: str
    title: str
    happened: bool
    on_date: Optional[date] = None
    who_chose: Optional[str] = Field(None, description="user_id whose preference dominated (for fairness).")


class GroupProfile(Contract):
    group_id: str
    name: str
    members: list[GroupMember]
    created_at: Optional[datetime] = None
    history: list[PastExperienceRef] = Field(default_factory=list)


class Reaction(Contract):
    user_id: str
    emoji: str


class InspirationItem(Contract):
    """A voluntarily shared link / screenshot / export. Never scraped private data."""

    item_id: str
    shared_by: str
    platform: Literal["tiktok", "instagram", "youtube", "pinterest", "web", "screenshot", "other"]
    url: Optional[str] = None
    caption: Optional[str] = None
    transcript: Optional[str] = None
    tags: list[str] = Field(default_factory=list)
    location_hint: Optional[str] = None
    shared_at: datetime
    reactions: list[Reaction] = Field(default_factory=list)


class GroupChatMessage(Contract):
    message_id: str
    group_id: str
    sender_id: str
    sent_at: datetime
    text: str
    reactions: list[Reaction] = Field(default_factory=list)
    inspiration_ids: list[str] = Field(default_factory=list)
    reply_to: Optional[str] = None


# ---------------------------------------------------------------------------
# SYNAPSE outputs
# ---------------------------------------------------------------------------

IntentStrength = Literal["joke", "casual", "tentative", "strong", "committed"]
Stance = Literal["enthusiastic", "interested", "tentative", "neutral", "unlikely", "declined", "unknown"]


class ExperienceIntent(Contract):
    intent_id: str
    experience_id: str
    group_id: str
    trigger_message_id: Optional[str] = None
    raw_text: str
    detected_at: datetime = Field(default_factory=utcnow)
    activity_type: str = Field(description="e.g. 'ski_trip', 'dinner', 'road_trip', 'international_trip'.")
    destination_hint: Optional[str] = None
    intent_strength: IntentStrength
    confidence: float = Field(ge=0, le=1)
    is_actionable: bool = Field(description="True when Jump should start planning.")


class MemberStance(Contract):
    user_id: str
    stance: Stance
    conditions: list[str] = Field(default_factory=list, description="e.g. 'if under $200', 'after finals'.")
    evidence: list[Evidence] = Field(default_factory=list)


class ScoredOption(Contract):
    option_id: str
    label: str
    score: float = Field(ge=0, le=1)
    supporters: list[str] = Field(default_factory=list)
    detractors: list[str] = Field(default_factory=list)
    evidence: list[Evidence] = Field(default_factory=list)
    why: Optional[str] = None


class MemberInclusion(Contract):
    user_id: str
    satisfaction: float = Field(ge=0, le=1)
    how_included: str = Field(description="One sentence: how the recommendation reflects this person.")


class GroupConsensus(Contract):
    experience_id: str
    method: str = Field(description="Aggregation method, e.g. 'weighted-utilitarian+maximin'.")
    recommended_categories: list[ScoredOption]
    ranked_destinations: list[ScoredOption]
    member_stances: list[MemberStance] = Field(default_factory=list)
    inclusion: list[MemberInclusion] = Field(default_factory=list)
    mean_satisfaction: float = Field(ge=0, le=1)
    min_satisfaction: float = Field(ge=0, le=1)
    explanation: str
    priorities: dict[str, float] = Field(default_factory=dict, description="Adjustable aggregation weights.")
    confidence: float = Field(ge=0, le=1)


class BudgetBounds(Contract):
    currency: str = "USD"
    per_person_soft_max: Optional[float] = None
    per_person_hard_max: Optional[float] = Field(None, description="Strictest member hard cap (the default cap for anyone not in per_member_hard_max).")
    per_member_hard_max: dict[str, float] = Field(default_factory=dict, description="user_id -> hard cap. Atlas must never make a member pay more than their cap.")


class HardConstraint(Contract):
    constraint_id: str
    type: Literal[
        "max_budget_per_person", "max_travel_hours", "min_participants", "accessibility",
        "dietary", "required_participant", "date_blackout", "lodging_capacity", "other",
    ]
    value: str
    applies_to: list[str] = Field(default_factory=list, description="user_ids; empty = whole group.")
    source: Optional[Evidence] = None


class MemberPreferenceSummary(Contract):
    user_id: str
    top_likes: list[str] = Field(default_factory=list)
    dislikes: list[str] = Field(default_factory=list)
    weights: dict[str, float] = Field(default_factory=dict, description="Preference value -> utility weight (-1..1).")
    budget_hard_max: Optional[float] = None
    notes: list[str] = Field(default_factory=list)


class DestinationCandidate(Contract):
    name: str
    region: Optional[str] = None
    score: float = Field(ge=0, le=1)
    why: str
    evidence: list[Evidence] = Field(default_factory=list)


class SchedulingConstraint(Contract):
    """Privacy rule: ``public_reason`` is the only text other people may see."""

    constraint_id: str
    user_id: Optional[str] = None
    kind: Literal["busy", "protected", "preference", "deadline", "travel_buffer", "sleep", "blackout"]
    start: Optional[datetime] = None
    end: Optional[datetime] = None
    hard: bool = True
    public_reason: str = "prior commitment"


class SchedulingRequest(Contract):
    """SYNAPSE -> ORDINAL."""

    experience_id: str
    group_id: str
    participants: list[str]
    activity_type: str
    location_hint: Optional[str] = None
    duration: DurationSpec
    search_range: DateRange
    min_participants: int = 1
    travel_minutes_each_way: Optional[int] = None
    constraints: list[SchedulingConstraint] = Field(default_factory=list)
    preferred_days: list[str] = Field(default_factory=list, description="e.g. ['fri','sat','sun'].")


class ExperienceBrief(Contract):
    """SYNAPSE -> ATLAS (and the main Synapse output for external developers)."""

    experience_id: str
    group_id: str
    title: str
    intent: ExperienceIntent
    participants: list[str]
    activity_categories: list[ScoredOption]
    destination_candidates: list[DestinationCandidate]
    budget: BudgetBounds
    preferred_dates: Optional[DateRange] = None
    duration: DurationSpec
    hard_constraints: list[HardConstraint] = Field(default_factory=list)
    member_preferences: list[MemberPreferenceSummary] = Field(default_factory=list)
    consensus: GroupConsensus
    scheduling_request: Optional[SchedulingRequest] = None
    unresolved_questions: list[str] = Field(default_factory=list)
    forgotten_plans: list[str] = Field(default_factory=list)
    confidence: float = Field(ge=0, le=1)
    provenance: Provenance


# ---------------------------------------------------------------------------
# ORDINAL outputs
# ---------------------------------------------------------------------------


class AcademicWorkload(Contract):
    workload_id: str
    user_id: str
    course: Optional[str] = None
    title: str
    kind: Literal["exam", "assignment", "project", "reading", "study", "work_shift", "other"]
    due_at: datetime
    estimated_hours: float = Field(ge=0)
    estimate_source: Literal["user", "history", "heuristic", "llm"] = "heuristic"
    confidence: float = Field(0.5, ge=0, le=1)
    remaining_fraction: float = Field(1.0, ge=0, le=1)
    confirmed: bool = Field(False, description="True = user confirmed; False = Ordinal's estimate.")


class CalendarEvent(Contract):
    """Private to the owner's Ordinal agent. Titles never leave it."""

    event_id: str
    user_id: str
    title: str
    start: datetime
    end: datetime
    kind: Literal["class", "work", "social", "exercise", "appointment", "travel", "other"] = "other"
    flexible: bool = False
    source: Literal["google", "outlook", "apple", "canvas", "manual", "fixture"] = "manual"


class PersonalSchedulingPrefs(Contract):
    user_id: str
    sleep_start: str = "00:00"
    sleep_end: str = "08:00"
    earliest_social_start: Optional[str] = None
    protect_day_before_exam: bool = True
    prefers_weekend_trips: bool = True
    extra_travel_buffer_minutes: int = 0
    study_blocks: list[str] = Field(default_factory=list, description="Recurring, e.g. 'sun 18:00-22:00'.")


class ParticipantConflict(Contract):
    user_id: str
    public_reason: str


class AvailabilityWindow(Contract):
    window_id: str
    start: datetime
    end: datetime
    rank: int
    participants_available: list[str]
    participants_unavailable: list[ParticipantConflict] = Field(default_factory=list)
    feasibility_score: float = Field(ge=0, le=1)
    confidence: float = Field(ge=0, le=1)
    protected_time_respected: list[str] = Field(default_factory=list, description="Public descriptions only.")
    travel_buffer_minutes: int = 0
    explanation: str


class NegotiationStep(Contract):
    round: int
    actor: str = Field(description="user_id or agent address of the personal agent.")
    action: Literal["propose", "reject", "counter", "accept", "info"]
    window_id: Optional[str] = None
    public_reason: str


class SchedulingResult(Contract):
    """ORDINAL -> ATLAS."""

    experience_id: str
    windows: list[AvailabilityWindow]
    suggested_modifications: list[str] = Field(default_factory=list)
    negotiation_log: list[NegotiationStep] = Field(default_factory=list)
    hidden_workload_hours: dict[str, float] = Field(default_factory=dict, description="user_id -> hours Ordinal protected (number only).")
    confidence: float = Field(ge=0, le=1)
    provenance: Provenance


class AvailabilityRevisionRequest(Contract):
    """ATLAS -> ORDINAL when every window is infeasible for the plan."""

    experience_id: str
    reason: str
    required_duration: DurationSpec
    rejected_window_ids: list[str] = Field(default_factory=list)
    earliest_start: Optional[datetime] = None
    latest_end: Optional[datetime] = None
    must_include: list[str] = Field(default_factory=list)


# ---------------------------------------------------------------------------
# ATLAS outputs
# ---------------------------------------------------------------------------


class ExpenseItem(Contract):
    category: Literal["lodging", "transport", "fuel", "tickets", "rentals", "food", "activities", "parking", "fees", "other"]
    label: str
    total: float
    split_among: list[str]
    per_person: float
    estimated: bool = True
    source: Optional[str] = None


class ExpenseBreakdown(Contract):
    currency: str = "USD"
    items: list[ExpenseItem]
    total: float
    per_person: float
    per_member: dict[str, float] = Field(default_factory=dict)


class TransportPlan(Contract):
    mode: Literal["car", "multi_car", "rental", "train", "bus", "flight", "rideshare", "walk", "mixed"]
    vehicles: list[str] = Field(default_factory=list, description="e.g. ['Theo's Outback (5 seats)', 'rental SUV'].")
    drivers: list[str] = Field(default_factory=list)
    depart_at: datetime
    return_at: datetime
    travel_minutes_each_way: int
    notes: list[str] = Field(default_factory=list)


class Accommodation(Contract):
    listing_id: str
    name: str
    location: Location
    nights: int
    capacity: int
    bedrooms: Optional[int] = None
    price_per_night: float
    fees: float = 0
    image_url: Optional[str] = None
    url: Optional[str] = None
    features: list[str] = Field(default_factory=list)


class ActivitySlot(Contract):
    activity_id: str
    name: str
    category: str
    start: datetime
    end: datetime
    location: Optional[Location] = None
    cost_per_person: float = 0
    optional: bool = False
    weather_sensitive: bool = False
    participants: list[str] = Field(default_factory=list)


class MealPlan(Contract):
    meal_id: str
    label: str
    at: datetime
    style: Literal["restaurant", "groceries", "takeout", "packed"]
    venue: Optional[str] = None
    cost_per_person: float = 0


class ExperienceCandidate(Contract):
    candidate_id: str
    experience_id: str
    destination: Location
    window_id: Optional[str] = None
    start: datetime
    end: datetime
    participants: list[str]
    transport: TransportPlan
    accommodation: Optional[Accommodation] = None
    activities: list[ActivitySlot] = Field(default_factory=list)
    meals: list[MealPlan] = Field(default_factory=list)
    expenses: ExpenseBreakdown
    features: dict[str, float] = Field(default_factory=dict, description="Raw computed features used by scoring.")


class CandidateScore(Contract):
    candidate_id: str
    feasible: bool
    rejected_reason: Optional[str] = None
    total: float = 0
    components: dict[str, float] = Field(default_factory=dict)
    cost_per_person: float = 0
    satisfaction: float = 0


class SimulationResult(Contract):
    experience_id: str
    run_id: str
    generated: int
    rejected: int
    feasible: int
    shortlisted: int
    rejection_reasons: dict[str, int] = Field(default_factory=dict)
    weights: dict[str, float]
    scores: list[CandidateScore] = Field(default_factory=list, description="Every evaluated candidate (for the scatterplot).")
    duration_ms: int
    random_seed: Optional[int] = None
    provenance: Provenance


class WeatherSummary(Contract):
    day: date
    summary: str
    high_f: Optional[float] = None
    low_f: Optional[float] = None
    snow_in: Optional[float] = None
    source: str


RecommendationLabel = Literal["best_overall", "best_value", "most_memorable"]


class RankedExperience(Contract):
    label: RecommendationLabel
    rank: int
    candidate: ExperienceCandidate
    score: CandidateScore
    headline: str
    why_selected: str
    computed_comparisons: list[str] = Field(default_factory=list, description="Every number must come from candidate data.")
    tradeoffs: list[str] = Field(default_factory=list)
    risks: list[str] = Field(default_factory=list)
    backup_plans: list[str] = Field(default_factory=list)
    reservation_requirements: list[str] = Field(default_factory=list)
    weather: list[WeatherSummary] = Field(default_factory=list)
    sources: list[SourceRef] = Field(default_factory=list)


class AtlasPlan(Contract):
    """Main Atlas output: the three recommendations plus the simulation that produced them."""

    experience_id: str
    recommendations: list[RankedExperience]
    simulation: SimulationResult
    revision_request: Optional[AvailabilityRevisionRequest] = None
    provenance: Provenance


# ---------------------------------------------------------------------------
# Commitment
# ---------------------------------------------------------------------------

RSVPStatus = Literal["in", "maybe", "out", "pending"]


class RSVP(Contract):
    event_id: str
    user_id: str
    status: RSVPStatus
    responded_at: Optional[datetime] = None
    note: Optional[str] = None


class EventProposal(Contract):
    event_id: str
    experience_id: str
    group_id: str
    title: str
    cover_image_url: Optional[str] = None
    location: Location
    start: datetime
    end: datetime
    selected: RankedExperience
    alternatives: list[RankedExperience] = Field(default_factory=list)
    price_per_person_estimate: float
    rsvps: list[RSVP] = Field(default_factory=list)
    committed_count: int = 0
    min_participants: int = 1
    status: Literal["draft", "proposed", "confirmed", "cancelled"] = "proposed"
    created_at: datetime = Field(default_factory=utcnow)


class ConfirmedEvent(Contract):
    event_id: str
    experience_id: str
    group_id: str
    title: str
    plan: RankedExperience
    attendees: list[str]
    expenses: ExpenseBreakdown
    confirmed_at: datetime
    calendar_ics: Optional[str] = None


# ---------------------------------------------------------------------------
# NOSTALGIA
# ---------------------------------------------------------------------------


class MediaContribution(Contract):
    media_id: str
    experience_id: str
    contributed_by: str
    kind: Literal["photo", "video", "voice_note", "screenshot"]
    uri: str
    captured_at: Optional[datetime] = None
    caption: Optional[str] = None
    location: Optional[Location] = None
    duration_s: Optional[float] = None
    tagged_user_ids: list[str] = Field(default_factory=list, description="Explicit tags only. No face recognition.")
    reactions: list[Reaction] = Field(default_factory=list)
    is_favorite: bool = False
    approved_for_recap: bool = True
    is_demo_placeholder: bool = False


class ApprovedQuote(Contract):
    quote_id: str
    speaker_id: str
    text: str
    said_at: Optional[datetime] = None
    context: Optional[str] = None
    source_message_id: Optional[str] = None
    approved: bool = True


class ExperienceMemory(Contract):
    """ATLAS/Jump -> NOSTALGIA: everything about a completed experience that participants approved."""

    experience_id: str
    group_id: str
    title: str
    destination: Location
    start: datetime
    end: datetime
    participants: list[GroupMember]
    origin_message: Optional[GroupChatMessage] = None
    planning_started_at: Optional[datetime] = None
    confirmed_at: Optional[datetime] = None
    planned_itinerary: list[ActivitySlot] = Field(default_factory=list)
    actual_itinerary: list[ActivitySlot] = Field(default_factory=list)
    chat_messages: list[GroupChatMessage] = Field(default_factory=list)
    media: list[MediaContribution] = Field(default_factory=list)
    quotes: list[ApprovedQuote] = Field(default_factory=list)
    expenses: Optional[ExpenseBreakdown] = None
    miles_traveled: Optional[float] = None
    user_memories: list[str] = Field(default_factory=list)
    provenance: Provenance


class RecapStat(Contract):
    label: str
    value: str
    unit: Optional[str] = None
    derived_from: str = Field(description="How the number was computed from inputs. Required: no fabricated stats.")


class RecapAward(Contract):
    award_id: str
    title: str
    recipient_id: str
    reason: str
    evidence: list[Evidence] = Field(default_factory=list)
    removable: bool = True


class Palette(Contract):
    background: str
    foreground: str
    accent: str
    secondary: Optional[str] = None


SlideKind = Literal[
    "opening", "how_it_started", "made_it_out", "numbers", "funniest_moment", "quote",
    "awards", "expectations_vs_reality", "highlight_reel", "friendship", "next_adventure", "custom",
]


class RecapSlide(Contract):
    slide_id: str
    order: int
    kind: SlideKind
    title: str
    subtitle: Optional[str] = None
    body: Optional[str] = None
    media_ids: list[str] = Field(default_factory=list)
    quote: Optional[ApprovedQuote] = None
    stats: list[RecapStat] = Field(default_factory=list)
    awards: list[RecapAward] = Field(default_factory=list)
    palette: Optional[Palette] = None
    layout: str = "full-bleed"
    duration_ms: int = 5000
    evidence: list[Evidence] = Field(default_factory=list)
    approved: bool = False
    removable: bool = True


class ExperienceRecap(Contract):
    recap_id: str
    experience_id: str
    group_id: Optional[str] = None
    title: str
    slides: list[RecapSlide]
    visibility: Literal["private", "group", "link"] = "private"
    share_url: Optional[str] = None
    generated_at: datetime = Field(default_factory=utcnow)
    provenance: Provenance


class ExperienceFeedback(Contract):
    """NOSTALGIA -> SYNAPSE (only with explicit user approval)."""

    experience_id: str
    user_id: Optional[str] = None
    loved: list[str] = Field(default_factory=list)
    disliked: list[str] = Field(default_factory=list)
    preference_updates: list[Preference] = Field(default_factory=list)
    approved_by_user: bool = False


# ---------------------------------------------------------------------------
# Request payloads for standalone use (external developers)
# ---------------------------------------------------------------------------


class SynapseInput(Contract):
    experience_id: Optional[str] = None
    group: GroupProfile
    profiles: list[UserProfile] = Field(default_factory=list)
    messages: list[GroupChatMessage] = Field(default_factory=list)
    inspirations: list[InspirationItem] = Field(default_factory=list)
    trigger_message_id: Optional[str] = None
    priorities: dict[str, float] = Field(default_factory=dict)
    search_range: Optional[DateRange] = None


class OrdinalInput(Contract):
    request: SchedulingRequest
    calendars: list[CalendarEvent] = Field(default_factory=list)
    workloads: list[AcademicWorkload] = Field(default_factory=list)
    prefs: list[PersonalSchedulingPrefs] = Field(default_factory=list)


class AtlasInput(Contract):
    brief: ExperienceBrief
    schedule: Optional[SchedulingResult] = None
    weights: dict[str, float] = Field(default_factory=dict)
    options_catalog: Optional[dict] = Field(None, description="Override the destination catalog (accommodations, activities, transport).")
    hide_budgets: bool = Field(False, description="Real groups: never name a person's budget cap or their margin to it in any text.")
    names: dict[str, str] = Field(default_factory=dict, description="user_id -> display name used in explanations.")


class NostalgiaInput(Contract):
    memory: ExperienceMemory
    style: Optional[str] = None
    max_slides: int = 12
    viewer_user_id: Optional[str] = None


CONTRACTS: dict[str, type[Contract]] = {
    cls.__name__: cls
    for cls in [
        UserProfile, GroupProfile, GroupMember, Preference, ExperienceIntent, GroupConsensus,
        ExperienceBrief, SchedulingRequest, AvailabilityWindow, AcademicWorkload, SchedulingConstraint,
        SchedulingResult, AvailabilityRevisionRequest, ExperienceCandidate, SimulationResult,
        RankedExperience, AtlasPlan, EventProposal, RSVP, ConfirmedEvent, ExpenseBreakdown,
        MediaContribution, ExperienceMemory, RecapSlide, ExperienceRecap, ExperienceFeedback,
        GroupChatMessage, InspirationItem, CalendarEvent, PersonalSchedulingPrefs,
        SynapseInput, OrdinalInput, AtlasInput, NostalgiaInput,
    ]
}
