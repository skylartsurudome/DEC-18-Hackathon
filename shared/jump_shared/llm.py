"""Swappable model providers.

Agents never import a vendor SDK directly. They call::

    from jump_shared.llm import get_llm
    llm = get_llm()
    result = llm.structured(system, user, MyPydanticModel)   # -> MyPydanticModel or None
    text   = llm.text(system, user)                           # -> str

Provider selection (``JUMP_LLM_PROVIDER``):
  * ``anthropic`` - Claude via the official Anthropic SDK (default model claude-opus-5-5,
                    override with ``JUMP_ANTHROPIC_MODEL``). Credentials: ANTHROPIC_API_KEY
                    or an ``ant auth login`` profile.
  * ``asi1``      - ASI:One (OpenAI-compatible endpoint https://api.asi1.ai/v1), key ASI_ONE_API_KEY.
  * ``mock``      - no network. ``structured`` returns None and ``text`` returns a labeled
                    placeholder, so callers MUST keep a deterministic fallback path.
  * ``auto``      - (default) anthropic if credentials exist, else asi1 if key exists, else mock.

Design rule: use LLMs for language (extraction, ideas, explanations). Use code for
numbers, constraints, costs and optimization.
"""

from __future__ import annotations

import json
import logging
import os
from typing import Optional, TypeVar

import httpx
from pydantic import BaseModel, ValidationError

from .config import load_env

log = logging.getLogger("jump.llm")
T = TypeVar("T", bound=BaseModel)


class LLM:
    name = "base"
    is_mock = False

    def text(self, system: str, user: str, max_tokens: int = 4000) -> str:  # pragma: no cover
        raise NotImplementedError

    def structured(self, system: str, user: str, schema: type[T], max_tokens: int = 8000) -> Optional[T]:
        """Return a validated instance or None on any failure (callers fall back to heuristics)."""
        instruction = (
            "Respond with ONLY a JSON object that validates against this JSON Schema. No prose.\n"
            + json.dumps(schema.model_json_schema())
        )
        raw = self.text(system + "\n\n" + instruction, user, max_tokens=max_tokens)
        return _parse_json(raw, schema)


def _parse_json(raw: str, schema: type[T]) -> Optional[T]:
    raw = raw.strip()
    if raw.startswith("```"):
        raw = raw.strip("`")
        raw = raw[raw.find("{"):]
    start, end = raw.find("{"), raw.rfind("}")
    if start == -1 or end == -1:
        return None
    try:
        return schema.model_validate_json(raw[start:end + 1])
    except ValidationError as exc:
        log.warning("LLM JSON failed validation: %s", str(exc)[:300])
        return None


class AnthropicLLM(LLM):
    name = "anthropic"

    def __init__(self) -> None:
        import anthropic  # optional dependency

        self._anthropic = anthropic
        self.client = anthropic.Anthropic(timeout=float(os.getenv("JUMP_LLM_TIMEOUT", "90")))
        self.model = os.getenv("JUMP_ANTHROPIC_MODEL", "claude-opus-5-5")

    def text(self, system: str, user: str, max_tokens: int = 4000) -> str:
        resp = self.client.messages.create(
            model=self.model,
            max_tokens=max_tokens,
            system=system,
            messages=[{"role": "user", "content": user}],
        )
        if resp.stop_reason == "refusal":
            return ""
        return "".join(b.text for b in resp.content if b.type == "text")

    def structured(self, system: str, user: str, schema: type[T], max_tokens: int = 8000) -> Optional[T]:
        try:
            resp = self.client.messages.parse(
                model=self.model,
                max_tokens=max_tokens,
                system=system,
                    messages=[{"role": "user", "content": user}],
                output_format=schema,
            )
            if resp.stop_reason == "refusal":
                return None
            return resp.parsed_output
        except self._anthropic.APIError as exc:
            log.warning("anthropic structured call failed: %s", type(exc).__name__)
            return None


class ASI1LLM(LLM):
    """ASI:One chat completions (OpenAI-compatible REST)."""

    name = "asi1"

    def __init__(self) -> None:
        self.key = os.environ["ASI_ONE_API_KEY"]
        self.model = os.getenv("JUMP_ASI1_MODEL", "asi1")
        self.base = os.getenv("JUMP_ASI1_BASE_URL", "https://api.asi1.ai/v1")

    def text(self, system: str, user: str, max_tokens: int = 4000) -> str:
        r = httpx.post(
            f"{self.base}/chat/completions",
            headers={"Authorization": f"Bearer {self.key}"},
            json={"model": self.model, "max_tokens": max_tokens,
                  "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}]},
            timeout=float(os.getenv("JUMP_LLM_TIMEOUT", "90")),
        )
        r.raise_for_status()
        return r.json()["choices"][0]["message"]["content"] or ""


class MockLLM(LLM):
    name = "mock"
    is_mock = True

    def text(self, system: str, user: str, max_tokens: int = 4000) -> str:
        return "[mock LLM: set ANTHROPIC_API_KEY or ASI_ONE_API_KEY for generated text]"

    def structured(self, system: str, user: str, schema: type[T], max_tokens: int = 8000) -> Optional[T]:
        return None


_instance: Optional[LLM] = None


def _has_anthropic_credentials() -> bool:
    if os.getenv("ANTHROPIC_API_KEY") or os.getenv("ANTHROPIC_AUTH_TOKEN"):
        return True
    return os.path.isdir(os.path.expanduser("~/.config/anthropic"))


def get_llm(force: Optional[str] = None) -> LLM:
    global _instance
    if _instance is not None and force is None:
        return _instance
    load_env()
    choice = (force or os.getenv("JUMP_LLM_PROVIDER", "auto")).lower()
    llm: LLM
    try:
        if choice == "anthropic" or (choice == "auto" and _has_anthropic_credentials()):
            llm = AnthropicLLM()
        elif choice == "asi1" or (choice == "auto" and os.getenv("ASI_ONE_API_KEY")):
            llm = ASI1LLM()
        else:
            llm = MockLLM()
    except Exception as exc:  # missing SDK or key -> never block the demo
        log.warning("LLM provider '%s' unavailable (%s); using mock.", choice, type(exc).__name__)
        llm = MockLLM()
    log.info("LLM provider: %s", llm.name)
    if force is None:
        _instance = llm
    return llm
