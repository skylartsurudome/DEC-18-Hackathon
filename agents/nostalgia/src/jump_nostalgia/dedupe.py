"""Near-duplicate detection.

* Pixel path: 64-bit dHash on a 9x8 grayscale thumbnail, clustered with union-find at Hamming <= 6.
* Metadata path (used when pixels are unavailable, e.g. SVG placeholders or remote URIs): photos captured within
  a few minutes of each other with (nearly) the same explicit tags are the same *moment*. This is reported as a
  metadata grouping, never as a perceptual match.
"""

from __future__ import annotations

from datetime import timedelta
from typing import Iterable, Optional

from jump_shared.contracts import MediaContribution

HAMMING_THRESHOLD = 6
BURST_WINDOW = timedelta(minutes=5)


def dhash(image) -> int:
    """64-bit difference hash of a PIL image."""
    from PIL import Image

    small = image.convert("L").resize((9, 8), Image.Resampling.LANCZOS)
    px = list(small.tobytes())
    bits = 0
    for row in range(8):
        for col in range(8):
            left = px[row * 9 + col]
            right = px[row * 9 + col + 1]
            bits = (bits << 1) | (1 if left > right else 0)
    return bits


def hamming(a: int, b: int) -> int:
    return bin(a ^ b).count("1")


class _UnionFind:
    def __init__(self, items: Iterable[str]):
        self.parent = {i: i for i in items}

    def find(self, x: str) -> str:
        while self.parent[x] != x:
            self.parent[x] = self.parent[self.parent[x]]
            x = self.parent[x]
        return x

    def union(self, a: str, b: str) -> None:
        ra, rb = self.find(a), self.find(b)
        if ra != rb:
            self.parent[max(ra, rb)] = min(ra, rb)

    def groups(self) -> list[list[str]]:
        out: dict[str, list[str]] = {}
        for i in self.parent:
            out.setdefault(self.find(i), []).append(i)
        return sorted((sorted(g) for g in out.values()), key=lambda g: g[0])


def cluster_hashes(hashes: dict[str, int], threshold: int = HAMMING_THRESHOLD) -> list[list[str]]:
    """Clusters (size >= 2) of media ids whose dHashes are within ``threshold`` bits."""
    uf = _UnionFind(hashes)
    ids = sorted(hashes)
    for i, a in enumerate(ids):
        for b in ids[i + 1:]:
            if hamming(hashes[a], hashes[b]) <= threshold:
                uf.union(a, b)
    return [g for g in uf.groups() if len(g) > 1]


def _jaccard(a: set[str], b: set[str]) -> float:
    if not a and not b:
        return 0.0
    return len(a & b) / len(a | b)


def metadata_bursts(media: list[MediaContribution], skip: Optional[set[str]] = None) -> list[list[str]]:
    """Group photos of the same moment by timestamp + explicit tags (for media without pixel hashes)."""
    skip = skip or set()
    cands = [m for m in media if m.kind == "photo" and m.captured_at and m.tagged_user_ids and m.media_id not in skip]
    uf = _UnionFind(m.media_id for m in cands)
    for i, a in enumerate(cands):
        for b in cands[i + 1:]:
            if abs(a.captured_at - b.captured_at) <= BURST_WINDOW and \
                    _jaccard(set(a.tagged_user_ids), set(b.tagged_user_ids)) >= 0.8:
                uf.union(a.media_id, b.media_id)
    return [g for g in uf.groups() if len(g) > 1]
