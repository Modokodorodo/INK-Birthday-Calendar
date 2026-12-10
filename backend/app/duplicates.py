"""Possible duplicate persons.

Two persons are flagged when their names are the same after normalisation
(case, accents, punctuation and spaces ignored, so "Opajan" matches "Opa Jan"),
or when they share a birthday and their names are very similar ("Jef Peters"
and "Jef Peeters"). Pure functions: no DB or web imports.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from difflib import SequenceMatcher
from typing import Iterable, Optional

SIMILAR_NAME_RATIO = 0.85


def normalize_name(name: str) -> str:
    decomposed = unicodedata.normalize("NFKD", name)
    plain = "".join(c for c in decomposed if not unicodedata.combining(c))
    return re.sub(r"[^0-9a-z]", "", plain.casefold())


@dataclass(frozen=True)
class Candidate:
    id: Optional[int]
    name: str
    birthday_month: int
    birthday_day: int


def match_reason(a: Candidate, b: Candidate) -> Optional[str]:
    """Dutch reason why `a` and `b` look like the same person, or None."""
    na, nb = normalize_name(a.name), normalize_name(b.name)
    if not na or not nb:
        return None
    if na == nb:
        return "Zelfde naam"
    same_day = (a.birthday_month, a.birthday_day) == (b.birthday_month, b.birthday_day)
    if same_day and SequenceMatcher(None, na, nb).ratio() >= SIMILAR_NAME_RATIO:
        return "Zelfde verjaardag en bijna dezelfde naam"
    return None


def similar_to(candidate: Candidate, others: Iterable[Candidate]) -> list[tuple[Candidate, str]]:
    """Existing persons that look like `candidate` (itself excluded by id)."""
    out = []
    for other in others:
        if candidate.id is not None and other.id == candidate.id:
            continue
        reason = match_reason(candidate, other)
        if reason:
            out.append((other, reason))
    return out


def duplicate_groups(persons: Iterable[Candidate]) -> list[tuple[str, list[Candidate]]]:
    """Groups of two or more persons that look alike, each with a reason.

    Matches are joined transitively (union-find), so three spellings of one
    name end up in one group.
    """
    people = list(persons)
    parent = list(range(len(people)))

    def find(i: int) -> int:
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    for i in range(len(people)):
        for j in range(i + 1, len(people)):
            if match_reason(people[i], people[j]):
                parent[find(j)] = find(i)

    groups: dict[int, list[Candidate]] = {}
    for i, p in enumerate(people):
        groups.setdefault(find(i), []).append(p)

    result = []
    for members in groups.values():
        if len(members) < 2:
            continue
        same_name = len({normalize_name(m.name) for m in members}) < len(members)
        reason = "Zelfde naam" if same_name else "Zelfde verjaardag en bijna dezelfde naam"
        result.append((reason, sorted(members, key=lambda c: c.name.casefold())))
    result.sort(key=lambda g: g[1][0].name.casefold())
    return result
