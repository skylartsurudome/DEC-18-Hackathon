"""Participant approvals: approve / remove / reorder / pin / reject captions, applied before any export.

Media removals and pins are applied *inside* the engine (so stats are recomputed without removed media);
slide-level edits are applied here on the finished recap. Opening stays first and Next adventure stays last.
"""

from __future__ import annotations

from .models import Approvals, NostalgiaRecap

NEUTRAL_TITLES = {
    "funniest_moment": "Funniest moment", "friendship": "The friendship", "how_it_started": "How it started",
    "quote": "Quote of the trip", "made_it_out": "You made it out of the group chat.",
}


def apply(recap: NostalgiaRecap, ap: Approvals | None) -> NostalgiaRecap:
    if ap is None:
        return recap
    removed = set(ap.removed_slide_ids)
    approved = set(ap.approved_slide_ids)
    rejected = set(ap.rejected_caption_slide_ids)
    slides = []
    for s in recap.slides:
        if s.slide_id in removed and s.removable and s.kind not in ("opening", "next_adventure"):
            continue
        upd: dict = {"approved": s.slide_id in approved or s.approved}
        if s.slide_id in rejected:
            upd.update({"caption": None, "body": None})
            if s.kind in NEUTRAL_TITLES:
                upd["title"] = NEUTRAL_TITLES[s.kind]
        if ap.removed_award_ids and s.awards:
            upd["awards"] = [w for w in s.awards if w.award_id not in set(ap.removed_award_ids)]
        slides.append(s.model_copy(update=upd))
    slides = [s for s in slides if s.kind != "awards" or s.awards]
    if ap.slide_order:
        pos = {sid: i for i, sid in enumerate(ap.slide_order)}
        first = [s for s in slides if s.kind == "opening"]
        last = [s for s in slides if s.kind == "next_adventure"]
        mid = [s for s in slides if s.kind not in ("opening", "next_adventure")]
        mid.sort(key=lambda s: (pos.get(s.slide_id, len(pos) + s.order)))
        slides = first + mid + last
    slides = [s.model_copy(update={"order": i}) for i, s in enumerate(slides)]
    return recap.model_copy(update={"slides": slides, "approvals_applied": True})


def ready_to_share(recap: NostalgiaRecap) -> bool:
    """Exports that leave the device require every remaining slide to be approved by a participant."""
    return all(s.approved for s in recap.slides)
