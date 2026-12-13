"""Search used by the sidebar and the Timeline: every word of the query, in any order, ignoring
accents and case ("captura hoje" finds "Hoje · Capturas"; "acao" finds "Ação")."""

from __future__ import annotations

import unicodedata


def fold(text: str) -> str:
    nfkd = unicodedata.normalize("NFKD", text or "")
    return "".join(c for c in nfkd if not unicodedata.combining(c)).casefold()


def words(query: str) -> list:
    return fold(query).split()


def matches(query: str, *fields: str) -> bool:
    hay = " ".join(fold(f) for f in fields if f)
    return all(w in hay for w in words(query))
