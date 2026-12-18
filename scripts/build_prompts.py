#!/usr/bin/env python3
"""Assemble the four master prompts from prompts/parts/ (edit the parts, then run this)."""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
P = ROOT / "prompts"
PARTS = P / "parts"

AGENTS = {
    "synapse": ("SKYLAR_SYNAPSE.md", "Synapse", "Skylar", "skylar/synapse", 8101),
    "atlas": ("SKYLAR_ATLAS.md", "Atlas", "Skylar", "skylar/atlas", 8103),
    "ordinal": ("JARED_ORDINAL.md", "Ordinal", "Jared", "jared/ordinal", 8102),
    "nostalgia": ("JARED_NOSTALGIA.md", "Nostalgia", "Jared", "jared/nostalgia", 8104),
}

HEADER = """# JUMP · MASTER BUILD PROMPT · {TITLE_UP}
## Owner: {OWNER} · Branch: `{BRANCH}` · Agent port: {PORT}

You are an exceptionally capable senior engineer, product designer and founder-in-residence. You are being handed
**full ownership of {TITLE}**, one of the four agents of Jump, as if it were your own startup, with very limited
time before a hackathon demo. This document is complete: you do not need any previous conversation.

**How to use this prompt:** read it end to end once. Then read the repository files listed in section 2. Then build:
implement, run, test, debug, publish and polish {TITLE}. Do not stop at a plan. Do not ask for permission for
engineering decisions; ask the human ({OWNER}) only for things only they can do (deadline, account logins, API keys,
Agentverse mailbox confirmation, real photos and consent).

You run in an isolated git worktree on branch `{BRANCH}`. Three other Claude sessions are building Jump's other
agents in parallel in their own worktrees. Stay in your lane (section 5) and integrate only through the shared
contracts.

Sections: 1 product context · 2 repository · 3 rules · 4 mission · 5 allowed directories · 6 required functionality ·
7 architecture · 8 implementation stages · 9 integrations · 10 schemas · 11 coordination · 12 example data ·
13 algorithms · 14 error handling · 15 standalone UI · 16 Fetch.ai registration · 17 Agentverse publishing ·
18 marketplace listing · 19 testing · 20 definition of done · 21 demo · 22 time-based priorities · 23 fallbacks ·
24 final integration.

---

"""


def main() -> None:
    common = (PARTS / "_common_context.md").read_text()
    tail = (PARTS / "_common_tail.md").read_text()
    for key, (fname, title, owner, branch, port) in AGENTS.items():
        body = (PARTS / f"_body_{key}.md").read_text()
        # number the tail sections to match the section list
        t = tail.replace("## Fetch.ai registration", "## 16. Fetch.ai registration")
        t = t.replace("## Agentverse publishing and marketplace listing", "## 17-18. Agentverse publishing and marketplace listing")
        t = t.replace("## Time-based priorities", "## 22. Time-based priorities")
        t = t.replace("## Final integration procedure", "## 24. Final integration procedure")
        # split the tail into its numbered sections and interleave with the body in numeric order
        sections = {}
        for chunk in ("\n" + t).split("\n## ")[1:]:
            num = chunk.split(".", 1)[0]
            sections[num] = "## " + chunk.rstrip() + "\n"
        reg = sections["16"] + "\n" + sections["17-18"]
        reminder = t.split("## Final reminder", 1)[1]
        main_part, rest = body.split("## 19.", 1)
        rest = "## 19." + rest
        before_23, after_23 = rest.split("## 23.", 1)
        doc = (HEADER + common + "\n" + main_part + reg + "\n" + before_23 + sections["22"] + "\n## 23." + after_23
               + "\n" + sections["24"] + "\n## Final reminder" + reminder)
        fmt = dict(TITLE=title, TITLE_UP=title.upper(), OWNER=owner, BRANCH=branch, PORT=port, AGENT=key, UPPER=key.upper())
        for k, v in fmt.items():
            doc = doc.replace("{" + k + "}", str(v))
        (P / fname).write_text(doc)
        print(f"wrote prompts/{fname} ({len(doc.splitlines())} lines)")


if __name__ == "__main__":
    main()
