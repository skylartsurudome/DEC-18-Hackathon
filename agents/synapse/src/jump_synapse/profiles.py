"""Preference profiles: corrections, ExperienceFeedback, and inspectable inferred preferences."""

from __future__ import annotations

from typing import Iterable, Optional

from jump_shared.contracts import (
    Evidence, ExperienceBrief, ExperienceFeedback, Preference, UserProfile,
)
from jump_shared.ids import stable_id

from . import lexicon as lx


def correction(user_id: str, value: str, sentiment: float, strength: float = 0.9) -> Preference:
    """A user's own edit: explicit, confirmed, and it overrides every inferred signal for that option."""
    key = lx.canonical_value(value)
    opt = lx.OPTION_BY_KEY.get(key)
    return Preference(preference_id=stable_id("pref", user_id, key, "correction"), user_id=user_id,
                      category=opt.category if opt else "other", value=key, sentiment=max(-1.0, min(1.0, sentiment)),
                      strength=max(0.0, min(1.0, strength)), kind="explicit", confidence=1.0, user_confirmed=True,
                      evidence=[Evidence(source_type="profile", source_id="user_correction", quote="edited by the user")])


def merge(profiles: list[UserProfile], extra: Iterable[Preference]) -> list[UserProfile]:
    """Add preferences to profiles (creating minimal profiles when needed); same user+value is replaced."""
    by_user = {p.user_id: p.model_copy(deep=True) for p in profiles}
    for pref in extra:
        p = by_user.get(pref.user_id)
        if p is None:
            p = by_user[pref.user_id] = UserProfile(user_id=pref.user_id, display_name=pref.user_id)
        key = lx.canonical_value(pref.value)
        p.preferences = [x for x in p.preferences if lx.canonical_value(x.value) != key] + [pref]
    return list(by_user.values())


def from_feedback(fb: ExperienceFeedback) -> list[Preference]:
    """Turn user-approved post-trip feedback into explicit preferences. Unapproved feedback is ignored."""
    if not fb.approved_by_user:
        return []
    out = list(fb.preference_updates)
    uid = fb.user_id
    if uid:
        ev = Evidence(source_type="feedback", source_id=fb.experience_id, quote="post-trip feedback (approved)")
        for v, s in [(x, 0.8) for x in fb.loved] + [(x, -0.6) for x in fb.disliked]:
            key = lx.canonical_value(v)
            opt = lx.OPTION_BY_KEY.get(key)
            out.append(Preference(preference_id=stable_id("pref", uid, key, fb.experience_id), user_id=uid,
                                  category=opt.category if opt else "other", value=key, sentiment=s, strength=0.7,
                                  kind="explicit", confidence=0.9, evidence=[ev]))
    return out


def inferred_profiles(brief: ExperienceBrief, names: Optional[dict[str, str]] = None) -> list[UserProfile]:
    """Inspectable profiles derived from a brief (what Synapse believes about each person)."""
    names = names or {}
    out = []
    for s in brief.member_preferences:
        prefs = []
        for k, w in s.weights.items():
            if abs(w) < 0.2 or k not in lx.OPTION_BY_KEY:
                continue
            prefs.append(Preference(preference_id=stable_id("pref", s.user_id, k, "inferred"), user_id=s.user_id,
                                    category=lx.OPTION_BY_KEY[k].category, value=k, sentiment=max(-1, min(1, w)),
                                    strength=min(1.0, abs(w)), kind="inferred", confidence=round(min(0.9, abs(w)), 2)))
        out.append(UserProfile(user_id=s.user_id, display_name=names.get(s.user_id, s.user_id), preferences=prefs,
                               budget_hard_max_usd=s.budget_hard_max))
    return out
