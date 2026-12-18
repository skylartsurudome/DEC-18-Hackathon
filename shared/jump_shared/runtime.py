"""Agent runtime shared by Synapse, Ordinal, Atlas, Nostalgia and the Conductor.

Every Jump agent is a real Fetch.ai uAgent with:
  * a persistent identity derived from ``<AGENT>_SEED`` (never commit seeds)
  * the official Agent Chat Protocol (ASI:One compatible, manifest published)
  * a structured protocol ``jump-<agent>`` carrying our contracts in envelopes
  * REST endpoints for the web frontend and for developers who prefer HTTP:
        GET  /health
        POST /<agent>/run      body: AgentRequest   -> AgentResponse
  * optional Agentverse mailbox (JUMP_MAILBOX=true) so ASI:One can reach it

Usage inside agents/<name>/agent.py::

    agent = build_agent("synapse", version="0.1.0", readme_path=HERE / "README.md")
    attach_chat(agent, "synapse", handle_chat_text)
    attach_structured(agent, "synapse", {"SynapseInput": handle_synapse_input})
    attach_rest(agent, "synapse", {"SynapseInput": handle_synapse_input})
    agent.run()
"""

from __future__ import annotations

import asyncio
import logging
import os
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Awaitable, Callable, Optional
from uuid import uuid4

from uagents import Agent, Context, Protocol
from uagents.crypto import Identity
from uagents.resolver import GlobalResolver, Resolver
from uagents_core.contrib.protocols.chat import (
    ChatAcknowledgement,
    ChatMessage,
    EndSessionContent,
    StartSessionContent,
    TextContent,
    chat_protocol_spec,
)

from .config import AGENTS, load_env, local_mode, use_mailbox
from .contracts import Contract
from .envelope import AgentRequest, AgentResponse, HealthResponse, error_response, pack_response

log = logging.getLogger("jump")

# A handler receives (ctx, payload_dict) and returns a Contract instance.
StructuredHandler = Callable[[Context, dict[str, Any]], Awaitable[Contract]]
ChatHandler = Callable[[Context, str, str], Awaitable[str]]

_SECRET_PATTERNS = [
    re.compile(r"sk-ant-[A-Za-z0-9_\-]+"),
    re.compile(r"sk-[A-Za-z0-9_\-]{16,}"),
    re.compile(r"(?i)(seed|api[_-]?key|token|secret)=\S+"),
]


def redact(text: str) -> str:
    """Strip anything that looks like a credential before it reaches a log line."""
    for pat in _SECRET_PATTERNS:
        text = pat.sub("[REDACTED]", text)
    return text


# ---------------------------------------------------------------------------
# Identity
# ---------------------------------------------------------------------------


_warned: set[str] = set()


def agent_seed(key: str, quiet: bool = False) -> str:
    load_env()
    spec = AGENTS[key]
    seed = os.getenv(spec.seed_env)
    if seed:
        return seed
    if not quiet and key not in _warned:
        _warned.add(key)
        log.warning(
        "%s is not set: using a PUBLIC development seed for '%s'. Run `bash scripts/setup.sh` "
        "to generate private seeds before registering on Agentverse.", spec.seed_env, key,
    )
    return f"jump-dev-public-seed-{key}-do-not-register"


def agent_address(key: str) -> str:
    return Identity.from_seed(agent_seed(key, quiet=True), 0).address


class LocalFirstResolver(Resolver):
    """Resolve Jump agents to localhost when they run on this machine; otherwise use the Almanac."""

    def __init__(self) -> None:
        self._global = GlobalResolver()
        self._rules: dict[str, list[str]] = {}
        if local_mode():
            for key, spec in AGENTS.items():
                try:
                    self._rules[agent_address(key)] = [f"http://127.0.0.1:{spec.port}/submit"]
                except Exception:  # pragma: no cover - defensive
                    continue

    async def resolve(self, destination: str) -> tuple[Optional[str], list[str]]:
        if destination in self._rules:
            return destination, self._rules[destination]
        return await self._global.resolve(destination)


# ---------------------------------------------------------------------------
# Agent factory
# ---------------------------------------------------------------------------


def build_agent(key: str, version: str, readme_path: Optional[Path] = None,
                description: Optional[str] = None) -> Agent:
    load_env()
    spec = AGENTS[key]
    port = int(os.getenv(f"{key.upper()}_PORT", spec.port))
    kwargs: dict[str, Any] = dict(
        name=spec.handle,
        seed=agent_seed(key),
        port=port,
        version=version,
        description=description or spec.tagline,
        resolve=LocalFirstResolver(),
        publish_agent_details=True,
    )
    if readme_path and Path(readme_path).is_file():
        kwargs["readme_path"] = str(readme_path)
    if use_mailbox():
        kwargs["mailbox"] = True
    else:
        kwargs["endpoint"] = [f"http://127.0.0.1:{port}/submit"]
    agent = Agent(**kwargs)
    log.info("%s address=%s port=%s mailbox=%s", spec.display_name, agent.address, port, use_mailbox())
    return agent


# ---------------------------------------------------------------------------
# Agent Chat Protocol (ASI:One)
# ---------------------------------------------------------------------------


def chat_text(text: str, end_session: bool = True) -> ChatMessage:
    content: list[Any] = [TextContent(type="text", text=text)]
    if end_session:
        content.append(EndSessionContent(type="end-session"))
    return ChatMessage(timestamp=datetime.now(timezone.utc), msg_id=uuid4(), content=content)


def attach_chat(agent: Agent, key: str, handler: ChatHandler, timeout_s: Optional[float] = None) -> Protocol:
    """Attach the official chat protocol. ``handler(ctx, sender, text) -> reply text``."""
    timeout = timeout_s or float(os.getenv("JUMP_CHAT_TIMEOUT", "60"))
    proto = Protocol(spec=chat_protocol_spec)

    @proto.on_message(ChatMessage)
    async def _on_chat(ctx: Context, sender: str, msg: ChatMessage) -> None:
        await ctx.send(sender, ChatAcknowledgement(timestamp=datetime.now(timezone.utc),
                                                   acknowledged_msg_id=msg.msg_id))
        text = " ".join(c.text for c in msg.content if isinstance(c, TextContent)).strip()
        if not text:
            if any(isinstance(c, StartSessionContent) for c in msg.content):
                return
            return
        ctx.logger.info("chat from %s: %s", sender[:16], redact(text[:200]))
        try:
            reply = await asyncio.wait_for(handler(ctx, sender, text), timeout=timeout)
        except asyncio.TimeoutError:
            reply = f"{AGENTS[key].display_name} took too long on that one. Try a smaller request."
        except Exception as exc:  # never crash the agent on bad input
            ctx.logger.exception("chat handler failed")
            reply = f"{AGENTS[key].display_name} hit an error: {redact(str(exc))[:300]}"
        await ctx.send(sender, chat_text(reply))

    @proto.on_message(ChatAcknowledgement)
    async def _on_ack(ctx: Context, sender: str, msg: ChatAcknowledgement) -> None:
        return None

    agent.include(proto, publish_manifest=True)
    return proto


# ---------------------------------------------------------------------------
# Structured protocol (agent-to-agent, typed contracts)
# ---------------------------------------------------------------------------


async def _dispatch(ctx: Context, key: str, handlers: dict[str, StructuredHandler],
                    req: AgentRequest, timeout: float) -> AgentResponse:
    handler = handlers.get(req.contract)
    if handler is None:
        return error_response(req.request_id, req.contract,
                              f"{key} does not accept '{req.contract}'. Accepted: {sorted(handlers)}")
    try:
        result = await asyncio.wait_for(handler(ctx, req.payload), timeout=timeout)
    except asyncio.TimeoutError:
        return error_response(req.request_id, req.contract, f"{key} timed out after {timeout}s")
    except Exception as exc:
        ctx.logger.exception("structured handler failed")
        return error_response(req.request_id, req.contract, redact(f"{type(exc).__name__}: {exc}")[:500])
    prov = getattr(result, "provenance", None)
    is_mock = bool(prov and prov.mode != "live")
    return pack_response(req.request_id, result, is_mock=is_mock)


def attach_structured(agent: Agent, key: str, handlers: dict[str, StructuredHandler],
                      timeout_s: Optional[float] = None) -> Protocol:
    timeout = timeout_s or float(os.getenv("JUMP_STRUCTURED_TIMEOUT", "120"))
    proto = Protocol(name=f"jump-{key}", version="1.0.0")

    @proto.on_message(AgentRequest, replies={AgentResponse})
    async def _on_request(ctx: Context, sender: str, req: AgentRequest) -> None:
        ctx.logger.info("%s request %s from %s", req.contract, req.request_id, sender[:16])
        resp = await _dispatch(ctx, key, handlers, req, timeout)
        await ctx.send(sender, resp)

    agent.include(proto, publish_manifest=True)
    return proto


def attach_rest(agent: Agent, key: str, handlers: dict[str, StructuredHandler], version: str = "0.1.0",
                timeout_s: Optional[float] = None) -> None:
    timeout = timeout_s or float(os.getenv("JUMP_STRUCTURED_TIMEOUT", "120"))

    @agent.on_rest_get("/health", HealthResponse)
    async def _health(ctx: Context) -> HealthResponse:
        return HealthResponse(agent=key, address=ctx.agent.address, version=version, status="ok",
                              mode="mailbox" if use_mailbox() else "local")

    @agent.on_rest_post(f"/{key}/run", AgentRequest, AgentResponse)
    async def _run(ctx: Context, req: AgentRequest) -> AgentResponse:
        return await _dispatch(ctx, key, handlers, req, timeout)


async def call_agent(ctx: Context, target_key_or_address: str, req: AgentRequest,
                     timeout: int = 60) -> AgentResponse:
    """Agent-to-agent call from inside a handler. Accepts 'ordinal' or a full agent1... address."""
    address = (agent_address(target_key_or_address) if target_key_or_address in AGENTS
               else target_key_or_address)
    reply, status = await ctx.send_and_receive(address, req, response_type=AgentResponse, timeout=timeout)
    if reply is None:
        return error_response(req.request_id, req.contract, f"no reply from {address[:20]}...: {status}")
    return reply  # type: ignore[return-value]
