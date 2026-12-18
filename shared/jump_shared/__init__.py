"""Shared foundation for the four Jump agents (Synapse, Ordinal, Atlas, Nostalgia).

- ``jump_shared.contracts``  pydantic v2 data contracts (the source of truth)
- ``jump_shared.envelope``   uAgents wire messages that carry contracts as JSON
- ``jump_shared.runtime``    agent factory, chat protocol helper, local resolver
- ``jump_shared.llm``        swappable model providers (anthropic / asi1 / mock)
- ``jump_shared.fixtures``   loader for the shared Tahoe demo fixture
- ``jump_shared.ids``        stable identifier helpers
- ``jump_shared.config``     ports, agent names, env loading
"""

__version__ = "0.1.0"
