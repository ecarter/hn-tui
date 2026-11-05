"""Async access to the Hacker News Firebase API and the Algolia search index."""

from __future__ import annotations

import asyncio
import time
from collections.abc import Iterable
from typing import Self

import httpx

from .models import Item, Node

FIREBASE = "https://hacker-news.firebaseio.com/v0"
ALGOLIA = "https://hn.algolia.com/api/v1"

FEEDS: dict[str, tuple[str, str]] = {
    "top": ("topstories", "Top"),
    "new": ("newstories", "New"),
    "best": ("beststories", "Best"),
    "ask": ("askstories", "Ask"),
    "show": ("showstories", "Show"),
    "jobs": ("jobstories", "Jobs"),
}
FEED_ORDER = list(FEEDS)

# How long a fetched id list stays fresh before a reload goes back to the network.
FEED_TTL = 300.0


class HNError(RuntimeError):
    """A request to Hacker News failed in a way worth showing the reader."""


class HNClient:
    """Fetches items, feeds and search results, caching items for the session."""

    def __init__(self, timeout: float = 15.0, concurrency: int = 16) -> None:
        self._client = httpx.AsyncClient(
            timeout=timeout,
            headers={"User-Agent": "hn-tui"},
            follow_redirects=True,
        )
        self._semaphore = asyncio.Semaphore(concurrency)
        self._items: dict[int, Item] = {}
        self._feeds: dict[str, tuple[float, list[int]]] = {}

    async def __aenter__(self) -> Self:
        return self

    async def __aexit__(self, *exc_info: object) -> None:
        await self.aclose()

    async def aclose(self) -> None:
        await self._client.aclose()

    async def _get_json(self, url: str, params: dict | None = None):
        async with self._semaphore:
            try:
                response = await self._client.get(url, params=params)
                response.raise_for_status()
                return response.json()
            except httpx.HTTPError as exc:
                raise HNError(f"{type(exc).__name__}: {exc}") from exc
            except ValueError as exc:
                raise HNError(f"Bad JSON from {url}") from exc

    async def feed_ids(self, feed: str, force: bool = False) -> list[int]:
        """Story ids for a named feed, served from cache while still fresh."""
        if feed not in FEEDS:
            raise HNError(f"Unknown feed {feed!r}. Try one of: {', '.join(FEED_ORDER)}")
        cached = self._feeds.get(feed)
        if cached and not force and time.time() - cached[0] < FEED_TTL:
            return cached[1]
        data = await self._get_json(f"{FIREBASE}/{FEEDS[feed][0]}.json")
        ids = [int(i) for i in (data or [])]
        self._feeds[feed] = (time.time(), ids)
        return ids

    async def item(self, item_id: int, force: bool = False) -> Item | None:
        if not force and item_id in self._items:
            return self._items[item_id]
        data = await self._get_json(f"{FIREBASE}/item/{item_id}.json")
        if not data:
            return None
        item = Item.from_json(data)
        self._items[item_id] = item
        return item

    async def items(self, item_ids: Iterable[int], force: bool = False) -> list[Item]:
        """Fetch many items concurrently, preserving the order asked for.

        Items that 404 or come back null are dropped rather than failing the batch.
        """
        ids = list(item_ids)
        if not ids:
            return []
        results = await asyncio.gather(
            *(self.item(i, force=force) for i in ids), return_exceptions=True
        )
        out: list[Item] = []
        for result in results:
            if isinstance(result, Item):
                out.append(result)
        return out

    async def comment_tree(self, story: Item, max_comments: int = 400) -> list[Node]:
        """Fetch a story's comments breadth-first, one batched round trip per level.

        Deleted and dead comments are skipped, and the walk stops after `max_comments`
        so a thousand-reply thread cannot hang the reader.
        """
        roots: list[Node] = []
        frontier: list[tuple[Node | None, tuple[int, ...]]] = [(None, story.kids)]
        depth = 0
        fetched = 0

        while frontier and fetched < max_comments:
            wanted: list[int] = []
            for _parent, kids in frontier:
                wanted.extend(kids)
            wanted = wanted[: max_comments - fetched]
            if not wanted:
                break
            items = {item.id: item for item in await self.items(wanted)}
            fetched += len(items)

            next_frontier: list[tuple[Node | None, tuple[int, ...]]] = []
            for parent, kids in frontier:
                for kid in kids:
                    item = items.get(kid)
                    if item is None or not item.is_visible:
                        continue
                    node = Node(item=item, depth=depth)
                    if parent is None:
                        roots.append(node)
                    else:
                        parent.children.append(node)
                    if item.kids:
                        next_frontier.append((node, item.kids))
            frontier = next_frontier
            depth += 1

        return roots

    async def search(
        self, query: str, limit: int = 40, by_date: bool = False, tags: str = "story"
    ) -> list[Item]:
        params: dict = {"query": query, "tags": tags, "hitsPerPage": limit}
        if by_date:
            # Ranked by relevance, near-miss spellings ("Russian" for "rust") sink out of
            # sight. Sorted by date they would fill the top of the list, so only exact
            # words count.
            params["typoTolerance"] = "false"
        endpoint = "search_by_date" if by_date else "search"
        data = await self._get_json(f"{ALGOLIA}/{endpoint}", params=params)
        return [Item.from_algolia(hit) for hit in (data or {}).get("hits", [])]

    async def user(self, username: str) -> dict | None:
        return await self._get_json(f"{FIREBASE}/user/{username}.json")
