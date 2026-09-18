"""Plain data types for Hacker News items."""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(slots=True)
class Item:
    """One Hacker News item: a story, comment, job, poll or pollopt."""

    id: int
    type: str = "story"
    by: str = ""
    time: int = 0
    text: str = ""
    url: str = ""
    title: str = ""
    score: int = 0
    descendants: int = 0
    kids: tuple[int, ...] = ()
    parent: int | None = None
    deleted: bool = False
    dead: bool = False

    @classmethod
    def from_json(cls, data: dict) -> Item:
        return cls(
            id=int(data.get("id", 0)),
            type=data.get("type") or "story",
            by=data.get("by") or "",
            time=int(data.get("time") or 0),
            text=data.get("text") or "",
            url=data.get("url") or "",
            title=data.get("title") or "",
            score=int(data.get("score") or 0),
            descendants=int(data.get("descendants") or 0),
            kids=tuple(int(k) for k in (data.get("kids") or ())),
            parent=data.get("parent"),
            deleted=bool(data.get("deleted")),
            dead=bool(data.get("dead")),
        )

    @classmethod
    def from_algolia(cls, hit: dict) -> Item:
        """Build an Item from an Algolia search hit, whose field names differ."""
        return cls(
            id=int(hit.get("objectID") or hit.get("story_id") or 0),
            type="story",
            by=hit.get("author") or "",
            time=int(hit.get("created_at_i") or 0),
            text=hit.get("story_text") or hit.get("comment_text") or "",
            url=hit.get("url") or "",
            title=hit.get("title") or hit.get("story_title") or "",
            score=int(hit.get("points") or 0),
            descendants=int(hit.get("num_comments") or 0),
        )

    @property
    def hn_url(self) -> str:
        return f"https://news.ycombinator.com/item?id={self.id}"

    @property
    def link(self) -> str:
        """The story's outbound link, falling back to its own HN page."""
        return self.url or self.hn_url

    @property
    def is_visible(self) -> bool:
        return not (self.deleted or self.dead)


@dataclass(slots=True)
class Node:
    """A comment and its replies, as a tree."""

    item: Item
    depth: int = 0
    children: list[Node] = field(default_factory=list)

    def walk(self):
        yield self
        for child in self.children:
            yield from child.walk()

    def count(self) -> int:
        return sum(1 for _ in self.walk()) - 1
