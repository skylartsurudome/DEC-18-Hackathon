"""Shared foundation for Jump's four engines (Synapse, Ordinal, Atlas, Nostalgia).

- ``jump_shared.contracts``  pydantic v2 data contracts (the source of truth) + ``to_payload``
- ``jump_shared.llm``        optional model provider (Anthropic) with a deterministic mock fallback
- ``jump_shared.fixtures``   loader for the shared Tahoe sample fixture
- ``jump_shared.ids``        stable identifier helpers
- ``jump_shared.config``     repo paths and env loading
"""

__version__ = "0.2.0"
