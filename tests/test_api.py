"""What the client asks Algolia for, checked without touching the network."""

from __future__ import annotations

import pytest

from hn_tui.api import ALGOLIA, HNClient


@pytest.fixture
def requests(monkeypatch):
    seen: list[tuple[str, dict]] = []

    async def fake_get_json(self, url, params=None):
        seen.append((url, dict(params or {})))
        return {"hits": []}

    monkeypatch.setattr(HNClient, "_get_json", fake_get_json)
    return seen


async def test_search_by_relevance_keeps_algolia_defaults(requests):
    async with HNClient() as client:
        await client.search("rust", limit=5)
    url, params = requests[0]
    assert url == f"{ALGOLIA}/search"
    assert params == {"query": "rust", "tags": "story", "hitsPerPage": 5}


async def test_search_by_date_uses_the_date_index_and_exact_words(requests):
    async with HNClient() as client:
        await client.search("rust", limit=5, by_date=True)
    url, params = requests[0]
    assert url == f"{ALGOLIA}/search_by_date"
    assert params["typoTolerance"] == "false"
    assert params["query"] == "rust"
