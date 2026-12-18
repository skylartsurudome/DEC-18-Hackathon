"""Loader for the shared demo fixtures in ``shared/fixtures/``.

All fixture content is SAMPLE DATA (fictional people, illustrative prices).
Every object built from it must carry ``Provenance(mode="mock")`` or "mixed".
"""

from __future__ import annotations

import json
from functools import lru_cache
from typing import Any

from .config import FIXTURES_DIR
from .contracts import (
    AcademicWorkload, CalendarEvent, ExperienceMemory, GroupChatMessage, GroupProfile,
    InspirationItem, PersonalSchedulingPrefs, Provenance, SourceRef, UserProfile,
)

SCENARIO = "tahoe"
EXPERIENCE_ID = "exp_tahoe_winter_2027"
GROUP_ID = "grp_the_group_chat"


@lru_cache(maxsize=None)
def load_json(name: str, scenario: str = SCENARIO) -> Any:
    path = FIXTURES_DIR / scenario / f"{name}.json"
    with path.open() as fh:
        return json.load(fh)


def fixture_provenance(generated_by: str, extra_notes: list[str] | None = None) -> Provenance:
    return Provenance(
        mode="mock",
        generated_by=generated_by,
        sources=[SourceRef(name=f"{SCENARIO} sample fixture", kind="fixture", is_mock=True)],
        notes=["Sample data: fictional people and illustrative prices."] + (extra_notes or []),
    )


def group() -> GroupProfile:
    return GroupProfile.model_validate(load_json("group"))


def profiles() -> list[UserProfile]:
    return [UserProfile.model_validate(p) for p in load_json("profiles")]


def messages() -> list[GroupChatMessage]:
    return [GroupChatMessage.model_validate(m) for m in load_json("chat")]


def inspirations() -> list[InspirationItem]:
    return [InspirationItem.model_validate(i) for i in load_json("inspirations")]


def calendars() -> list[CalendarEvent]:
    return [CalendarEvent.model_validate(e) for e in load_json("calendars")]


def workloads() -> list[AcademicWorkload]:
    return [AcademicWorkload.model_validate(w) for w in load_json("workloads")]


def scheduling_prefs() -> list[PersonalSchedulingPrefs]:
    return [PersonalSchedulingPrefs.model_validate(p) for p in load_json("scheduling_prefs")]


def catalog() -> dict[str, Any]:
    """Atlas option catalog: accommodations, resorts, activities, restaurants, transport, weather."""
    return load_json("catalog")


def completed_trip() -> ExperienceMemory:
    return ExperienceMemory.model_validate(load_json("completed_trip"))
