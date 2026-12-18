"""Wire format for agent-to-agent and REST calls.

uAgents 0.27 ``Model`` is pydantic v1, so we do not nest our pydantic v2
contracts inside it. Instead every structured call is an ``AgentRequest`` whose
``payload`` is the contract serialized to a JSON-compatible dict, and the
answer is an ``AgentResponse``.

    req = pack_request("SynapseInput", synapse_input)
    ...
    brief = unpack(resp, ExperienceBrief)
"""

from __future__ import annotations

import json
from typing import Any, Optional, TypeVar

from uagents import Model

from .contracts import Contract
from .ids import new_id

C = TypeVar("C", bound=Contract)


class AgentRequest(Model):
    request_id: str
    contract: str
    experience_id: Optional[str] = None
    payload: dict[str, Any]
    reply_contract: Optional[str] = None


class AgentResponse(Model):
    request_id: str
    contract: str
    ok: bool
    experience_id: Optional[str] = None
    payload: dict[str, Any] = {}
    error: Optional[str] = None
    is_mock: bool = False


class HealthResponse(Model):
    agent: str
    address: str
    version: str
    status: str
    mode: str


def to_payload(obj: Contract) -> dict[str, Any]:
    return json.loads(obj.model_dump_json())


def pack_request(contract: str, obj: Contract, experience_id: Optional[str] = None,
                 reply_contract: Optional[str] = None) -> AgentRequest:
    return AgentRequest(
        request_id=new_id("request"),
        contract=contract,
        experience_id=experience_id or getattr(obj, "experience_id", None),
        payload=to_payload(obj),
        reply_contract=reply_contract,
    )


def pack_response(request_id: str, obj: Contract, is_mock: bool = False) -> AgentResponse:
    return AgentResponse(
        request_id=request_id,
        contract=type(obj).__name__,
        ok=True,
        experience_id=getattr(obj, "experience_id", None),
        payload=to_payload(obj),
        is_mock=is_mock,
    )


def error_response(request_id: str, contract: str, error: str) -> AgentResponse:
    return AgentResponse(request_id=request_id, contract=contract, ok=False, error=error)


def unpack(msg: AgentRequest | AgentResponse, cls: type[C]) -> C:
    if isinstance(msg, AgentResponse) and not msg.ok:
        raise RuntimeError(f"agent error ({msg.contract}): {msg.error}")
    return cls.model_validate(msg.payload)
