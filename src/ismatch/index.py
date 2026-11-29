"""Search and de-duplicate lists of names without comparing every pair."""

from __future__ import annotations

from .match import DEFAULT_THRESHOLD, _join_keys, compare, token_keys

__all__ = ["NameIndex", "dedupe"]


class NameIndex:
    """An in-memory index of names that can be searched in any script.

    >>> idx = NameIndex(["محمد علي", "Fatima Zahra", "Yusuf Hasan"])
    >>> [name for name, _ in idx.search("Mohamed Aly")]
    ['محمد علي']
    """

    def __init__(self, names=()):
        self._names: list = []
        self._ids: list = []
        self._parts: list = []      # number of name parts of each stored name
        self._buckets: dict = {}    # blocking key -> positions
        self._joined: dict = {}     # key of two adjacent parts written as one -> positions
        for name in names:
            self.add(name)

    def __len__(self) -> int:
        return len(self._names)

    def add(self, name: str, id=None) -> None:
        """Add a name. ``id`` is returned by :meth:`search_ids` (default: position)."""
        pos = len(self._names)
        groups = token_keys(name)
        self._names.append(name)
        self._ids.append(pos if id is None else id)
        self._parts.append(len(groups))
        for k in {k for g in groups for k in g}:
            self._buckets.setdefault(k, []).append(pos)
        for k in {k for g in _join_keys(name) for k in g}:
            self._joined.setdefault(k, []).append(pos)

    def _candidates(self, name: str, after: int = -1) -> list:
        """Stored names sharing a key for two name parts (one, for 1-part names).

        Two adjacent parts written as one word on the other side count as a
        shared part, so "Nour Eddine" and "Noureddine" find each other.
        """
        groups = token_keys(name)
        buckets, joined = self._buckets, self._joined
        hits: dict = {}

        def count(g, *tables):
            seen = set()
            for k in g:
                for table in tables:
                    seen.update(table.get(k, ()))
            for pos in seen:
                if pos > after:
                    hits[pos] = hits.get(pos, 0) + 1

        for g in groups:      # a part of the query vs. a part, or two joined parts, stored
            count(g, buckets, joined)
        for g in _join_keys(name):   # two joined parts of the query vs. one stored part
            count(g, buckets)
        n = len(groups)
        parts = self._parts
        return sorted(pos for pos, c in hits.items() if c >= min(2, n, parts[pos]))

    def _search(self, query, limit, min_score, exhaustive):
        cands = range(len(self._names)) if exhaustive else self._candidates(query)
        hits = []
        for pos in cands:
            s = compare(query, self._names[pos]).score
            if s >= min_score:
                hits.append((s, pos))
        hits.sort(key=lambda h: (-h[0], h[1]))
        return hits[:limit] if limit else hits

    def search(self, query: str, limit: int = 10, min_score: float = 0.7, exhaustive: bool = False) -> list:
        """Return ``[(name, score), ...]`` best first.

        Candidates are found through blocking keys, which is fast but can miss
        a rare spelling; pass ``exhaustive=True`` to score every stored name.
        """
        return [(self._names[p], s) for s, p in self._search(query, limit, min_score, exhaustive)]

    def search_ids(self, query: str, limit: int = 10, min_score: float = 0.7, exhaustive: bool = False) -> list:
        """Like :meth:`search` but returns ``[(id, score), ...]``."""
        return [(self._ids[p], s) for s, p in self._search(query, limit, min_score, exhaustive)]


def dedupe(names, threshold: float = DEFAULT_THRESHOLD) -> list:
    """Group names that refer to the same person.

    Returns a list of clusters, each a list of indexes into ``names``; only
    clusters with two or more members are returned. Matching is transitive
    (single linkage), so review large clusters before merging records.
    """
    names = list(names)
    index = NameIndex(names)
    parent = list(range(len(names)))

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    for i, name in enumerate(names):
        for j in index._candidates(name, after=i):
            ri, rj = find(i), find(j)
            if ri != rj and compare(name, names[j]).score >= threshold:
                parent[max(ri, rj)] = min(ri, rj)
    groups: dict = {}
    for pos in range(len(names)):
        groups.setdefault(find(pos), []).append(pos)
    return [g for g in groups.values() if len(g) > 1]
