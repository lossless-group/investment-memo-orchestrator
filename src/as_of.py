"""Limit web search to what was published before a deal's as-of date.

A deal config can set ``as_of_date`` (``YYYY-MM-DD``) for a retrospective memo
that must use only what was knowable when the firm invested. ``main`` puts the
date in ``MEMOPOP_AS_OF``. Every Perplexity client built through
``as_of_client`` then sends ``search_before_date_filter``, so search returns only
pages published before the day after the as-of date. Steps that search with
other tools (general web research, socials) are switched off instead.

The writer model's own knowledge is not limited by this: the operator still
checks the final draft for anything later. Issue:
context-v/issues/No-Way-to-Write-a-Memo-As-Of-a-Past-Date.md
"""

from __future__ import annotations

import os
from datetime import date, timedelta
from typing import Any, Dict, Optional

ENV = "MEMOPOP_AS_OF"


def as_of_date() -> Optional[date]:
    """The run's as-of date, or None when the run is not limited."""
    value = os.getenv(ENV, "").strip()
    return date.fromisoformat(value) if value else None


def perplexity_filter() -> Dict[str, str]:
    """Perplexity's date filter for the as-of date (inclusive), or {}."""
    d = as_of_date()
    if not d:
        return {}
    cut = d + timedelta(days=1)
    day = f"{cut.month}/{cut.day}/{cut.year}"
    # Both filters: a page first published before the date may have been
    # updated since with later news (tested 2026-12-07: a 2019 company profile
    # carried a 2026 acquisition). With both set, search often returns nothing
    # and the model answers from memory, so curated Sources.md does the work.
    return {"search_before_date_filter": day, "last_updated_before_filter": day}


class _Completions:
    def __init__(self, inner: Any):
        self._inner = inner

    def create(self, **kwargs: Any) -> Any:
        extra = dict(kwargs.pop("extra_body", None) or {})
        extra.update(perplexity_filter())
        return self._inner.create(extra_body=extra, **kwargs)

    def __getattr__(self, name: str) -> Any:
        return getattr(self._inner, name)


class _Chat:
    def __init__(self, inner: Any):
        self.completions = _Completions(inner.completions)

    def __getattr__(self, name: str) -> Any:
        return getattr(self.completions._inner, name)


class _AsOfClient:
    """A Perplexity client whose chat completions carry the date filter."""

    def __init__(self, inner: Any):
        self._inner = inner
        self.chat = _Chat(inner.chat)

    def __getattr__(self, name: str) -> Any:
        return getattr(self._inner, name)


def as_of_client(client: Any) -> Any:
    """Wrap a Perplexity (OpenAI-compatible) client when the run has an as-of date."""
    return _AsOfClient(client) if as_of_date() else client
