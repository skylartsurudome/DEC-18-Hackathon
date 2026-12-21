"""After the trip: photos and favorite messages (private to the plan), the recap story, and signed photo links."""

from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, Request, Response, UploadFile
from sqlalchemy.orm import Session

from . import recap as recap_mod
from .db import SessionDep
from .media import (MAX_PHOTO_BYTES, LocalMediaStore, MediaError, MediaStore, check_key, clean_photo,
                    content_type_for, media_key)
from .models import Memory, Participant, Plan, new_id
from .security import get_plan, require_organizer, require_participant

router = APIRouter(prefix="/v1")
MAX_PHOTOS = 300
MAX_TEXT = 500


def get_media(request: Request) -> MediaStore:
    return request.app.state.media


def delete_media(store: MediaStore, memories: list[Memory]) -> None:
    keys = [m.media_key for m in memories if m.media_key]
    if keys:
        store.delete_many(keys)


@router.post("/plans/{plan_id}/memories", status_code=201)
def add_memory(plan: Plan = Depends(get_plan), me: Participant = Depends(require_participant),
               store: MediaStore = Depends(get_media), session: Session = SessionDep,
               file: Optional[UploadFile] = File(None), text: Optional[str] = Form(None)) -> dict:
    """One photo (JPEG, PNG or WebP, up to 10 MB; its GPS location is removed) or one favorite message."""
    if not plan.proposal:
        raise HTTPException(409, "Memories open once the group has picked an option.")
    if (file is None) == (text is None):
        raise HTTPException(422, "Add one photo or one message at a time.")
    if text is not None:
        text = text.strip()
        if not 1 <= len(text) <= MAX_TEXT:
            raise HTTPException(422, f"Messages can be 1 to {MAX_TEXT} characters.")
        memory = Memory(participant_id=me.id, kind="text", text=text)
    else:
        if sum(1 for m in plan.memories if m.kind == "photo") >= MAX_PHOTOS:
            raise HTTPException(409, f"This plan already has {MAX_PHOTOS} photos.")
        try:
            data, ctype, ext = clean_photo(file.file.read(MAX_PHOTO_BYTES + 1))
        except MediaError as exc:
            raise HTTPException(exc.status, str(exc))
        mid = new_id()
        key = media_key(new_id(), mid, ext)   # a random folder: a forwarded photo link never reveals the plan
        store.put(key, data, ctype)
        memory = Memory(id=mid, participant_id=me.id, kind="photo", media_key=key, content_type=ctype)
    plan.memories.append(memory)
    session.flush()
    return {"id": memory.id, "kind": memory.kind}


@router.get("/plans/{plan_id}/memories")
def list_memories(plan: Plan = Depends(get_plan), me: Participant = Depends(require_participant),
                  store: MediaStore = Depends(get_media)) -> list[dict]:
    names = {p.id: p.name for p in plan.participants}
    keys = [m.media_key for m in plan.memories if m.media_key]
    links = store.signed_urls(keys, recap_mod.LINK_SECONDS) if keys else {}
    return [{"id": m.id, "kind": m.kind, "text": m.text, "url": links.get(m.media_key) if m.media_key else None,
             "by": names.get(m.participant_id), "mine": m.participant_id == me.id,
             "created_at": recap_mod._aware(m.created_at).isoformat()} for m in plan.memories]


@router.delete("/plans/{plan_id}/memories/{memory_id}", status_code=204)
def delete_memory(memory_id: str, plan: Plan = Depends(get_plan), me: Participant = Depends(require_participant),
                  store: MediaStore = Depends(get_media)) -> Response:
    memory = next((m for m in plan.memories if m.id == memory_id), None)
    if memory is None:
        raise HTTPException(404, "That memory isn't in this plan.")
    allowed = {memory.participant_id, recap_mod.credited_to(plan, memory.text)}
    if me.id not in allowed and me.role != "organizer":
        raise HTTPException(403, "Only the person who added it, the person it quotes, or the organizer can remove it.")
    delete_media(store, [memory])
    plan.memories.remove(memory)
    recap_mod.forget_recap(plan)
    return Response(status_code=204)


@router.post("/plans/{plan_id}/recap")
def make_recap(plan: Plan = Depends(get_plan), _: Participant = Depends(require_organizer),
               store: MediaStore = Depends(get_media)) -> dict:
    """Build the story from everyone's photos and messages (Nostalgia). Re-running replaces it."""
    if not plan.proposal:
        raise HTTPException(409, "Pick an option first: the recap tells the story of that trip.")
    plan.recap = recap_mod.make_recap(plan, store)
    plan.status = "done"
    return recap_mod.recap_view(plan.recap, store)


@router.get("/plans/{plan_id}/recap")
def get_recap(plan: Plan = Depends(get_plan), _: Participant = Depends(require_participant),
              store: MediaStore = Depends(get_media)) -> dict:
    if not plan.recap:
        raise HTTPException(404, "There's no recap yet.")
    return recap_mod.recap_view(plan.recap, store)


@router.get("/media/{key:path}")
def media_file(key: str, request: Request, exp: int = Query(0), sig: str = Query("")) -> Response:
    """Photos from the local store, only with a valid, unexpired signature (links come from the API)."""
    store = get_media(request)
    if not isinstance(store, LocalMediaStore):
        raise HTTPException(404, "Not found.")
    try:
        check_key(key)
    except MediaError:
        raise HTTPException(404, "Not found.")
    if not sig or not store.verify(key, exp, sig):
        raise HTTPException(403, "This link has expired or isn't valid.")
    if not store.exists(key):
        raise HTTPException(404, "Not found.")
    return Response(store.get(key), media_type=content_type_for(key),
                    headers={"cache-control": "private, max-age=3600"})
