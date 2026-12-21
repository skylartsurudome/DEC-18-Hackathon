"""Shared test helpers."""

from jump_shared import fixtures as fx
from jump_shared.contracts import NostalgiaInput


def tahoe(**kw) -> NostalgiaInput:
    return NostalgiaInput(memory=fx.completed_trip(), **kw)


def tahoe_memory_dict() -> dict:
    return fx.completed_trip().model_dump(mode="json")


def slide(recap, kind):
    return next((s for s in recap.slides if s.kind == kind), None)
