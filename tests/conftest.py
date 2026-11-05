"""Fixtures: a fake Hacker News with a known shape, so tests are offline and exact."""

from __future__ import annotations

import time

import pytest

from hn_tui.api import HNError
from hn_tui.models import Item, Node
from hn_tui.state import VisitedStore

NOW = int(time.time())


def make_story(story_id: int, title: str, **kwargs) -> Item:
    return Item(
        id=story_id,
        type="story",
        title=title,
        by=f"user{story_id}",
        time=NOW - story_id * 60,
        score=100 - story_id,
        descendants=kwargs.pop("descendants", 0),
        url=kwargs.pop("url", f"https://example.com/{story_id}"),
        kids=kwargs.pop("kids", ()),
        **kwargs,
    )


# Story 1 has this thread:
#   11  root A
#     111  reply to A
#       1111 reply to reply
#   12  root B
COMMENTS = {
    11: Item(id=11, type="comment", by="alice", time=NOW - 300, text="Root A", kids=(111,), parent=1),
    111: Item(id=111, type="comment", by="bob", time=NOW - 200, text="Reply to A", kids=(1111,), parent=11),
    1111: Item(id=1111, type="comment", by="carol", time=NOW - 100, text="Deep reply", parent=111),
    12: Item(id=12, type="comment", by="dave", time=NOW - 50, text="Root B <a href=\"https://linked.example\">link</a>", parent=1),
}

STORIES = {
    1: make_story(1, "First story", kids=(11, 12), descendants=4),
    2: make_story(2, "Second story"),
    3: make_story(3, "Third story"),
    4: make_story(4, "Fourth story"),
    5: make_story(5, "Fifth story"),
}

FEEDS = {
    "top": [1, 2, 3, 4, 5],
    "new": [5, 4, 3],
    "best": [2, 1],
    "ask": [3],
    "show": [4],
    "jobs": [5],
}


class FakeClient:
    """Stands in for HNClient, with counters so tests can see what was fetched."""

    def __init__(self, fail: bool = False) -> None:
        self.fail = fail
        self.feed_calls: list[tuple[str, bool]] = []
        self.search_calls: list[str] = []
        self.search_by_date: list[bool] = []  # one entry per search, in step with search_calls

    async def feed_ids(self, feed: str, force: bool = False) -> list[int]:
        self.feed_calls.append((feed, force))
        if self.fail:
            raise HNError("network is down")
        return list(FEEDS[feed])

    async def item(self, item_id: int, force: bool = False):
        return STORIES.get(item_id) or COMMENTS.get(item_id)

    async def items(self, item_ids, force: bool = False):
        if self.fail:
            raise HNError("network is down")
        out = []
        for item_id in item_ids:
            found = STORIES.get(item_id) or COMMENTS.get(item_id)
            if found is not None:
                out.append(found)
        return out

    async def comment_tree(self, story: Item, max_comments: int = 400) -> list[Node]:
        if self.fail:
            raise HNError("network is down")

        def build(item_id: int, depth: int) -> Node:
            item = COMMENTS[item_id]
            return Node(item=item, depth=depth, children=[build(k, depth + 1) for k in item.kids])

        return [build(k, 0) for k in story.kids]

    async def search(self, query: str, limit: int = 40, by_date: bool = False, tags: str = "story"):
        self.search_calls.append(query)
        self.search_by_date.append(by_date)
        if self.fail:
            raise HNError("network is down")
        return [make_story(9, f"Result for {query}")]

    async def aclose(self) -> None:
        pass


@pytest.fixture
def client() -> FakeClient:
    return FakeClient()


@pytest.fixture
def visited(tmp_path) -> VisitedStore:
    return VisitedStore(tmp_path / "visited.json")


@pytest.fixture
def opened() -> list[str]:
    return []


@pytest.fixture
def app_factory(client, visited, opened):
    from hn_tui.app import HNApp
    from hn_tui.keymap import KeyMap

    def factory(keymap: KeyMap | None = None, **kwargs):
        return HNApp(
            keymap=keymap or KeyMap(),
            client=client,
            visited=visited,
            url_opener=opened.append,
            **kwargs,
        )

    return factory
