"""Jump is a product, not a hackathon entry: no sponsor integrations or sponsor wording may come back."""

import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
TEXT_SUFFIXES = {".py", ".ts", ".tsx", ".js", ".mjs", ".md", ".json", ".toml", ".sh", ".yaml", ".yml", ".txt",
                 ".css", ".example"}
SKIP_PREFIXES = ("docs/superpowers/",)
# test_llm.py names the removed provider on purpose, to prove it falls back to the mock.
SKIP_FILES = {"frontend/package-lock.json", "shared/tests/test_repo_hygiene.py", "shared/tests/test_llm.py"}

SPONSOR_PATTERNS = [re.compile(p) for p in [
    r"(?i)runware", r"(?i)shelled", r"(?i)\bfinch\b", r"\bBAND\b", r"(?i)band[_-]sdk", r"(?i)band\.ai",
    r"(?i)winterhack", r"(?i)sponsor", r"(?i)marketplace",
]]


def tracked_text_files() -> list[str]:
    out = subprocess.run(["git", "ls-files", "--cached", "--others", "--exclude-standard"], cwd=ROOT,
                         capture_output=True, text=True, check=True).stdout.splitlines()
    files = []
    for f in out:
        p = Path(f)
        if f in SKIP_FILES or f.startswith(SKIP_PREFIXES) or p.suffix not in TEXT_SUFFIXES:
            continue
        if (ROOT / f).is_file():
            files.append(f)
    return files


def scan(patterns: list[re.Pattern]) -> list[str]:
    """Every "path:line: text" in the repo's text files that matches any pattern."""
    hits = []
    for f in tracked_text_files():
        try:
            lines = (ROOT / f).read_text(encoding="utf-8").splitlines()
        except UnicodeDecodeError:
            continue
        for i, line in enumerate(lines, 1):
            if any(p.search(line) for p in patterns):
                hits.append(f"{f}:{i}: {line.strip()[:120]}")
    return hits


def test_no_sponsor_references():
    hits = scan(SPONSOR_PATTERNS)
    assert hits == [], "\n".join(hits[:40])


FETCH_PATTERNS = [re.compile(p) for p in [
    r"(?i)\buagents?\b", r"(?i)agentverse", r"(?i)\balmanac\b", r"(?i)asi:?one", r"(?i)\basi1\b", r"(?i)asi_one",
    r"(?i)fetch\.ai", r"(?i)innovationlab", r"\bagent1q[a-z0-9]{20,}",
]]


def test_no_fetch_runtime_references():
    hits = scan(FETCH_PATTERNS)
    assert hits == [], "\n".join(hits[:40])
