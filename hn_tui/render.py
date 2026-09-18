"""Rich renderables for a story row and a comment body."""

from __future__ import annotations

from rich.console import RenderableType
from rich.table import Table
from rich.text import Text

from . import theme
from .models import Item, Node
from .textfmt import domain_of, html_to_text, plural, relative_time

# Indenting forever would leave no room for text in a deep thread.
MAX_INDENT_DEPTH = 10
# Thread guides cycle through muted hues as CSS classes d0..d5.
DEPTH_CLASSES = 6

SEPARATOR = "  ·  "


def meta_line(item: Item) -> Text:
    """Points, author, age and comment count, in one quiet tone."""
    parts: list[str] = []
    if item.type == "job":
        parts.append("job")
    else:
        parts.append(plural(item.score, "point"))
        if item.by:
            parts.append(item.by)
    when = relative_time(item.time)
    if when:
        parts.append(when)
    if item.type != "job":
        parts.append(plural(item.descendants, "comment"))
    text = Text(no_wrap=False)
    for index, part in enumerate(parts):
        if index:
            text.append(SEPARATOR, style=theme.FAINT)
        text.append(part, style=theme.META)
    return text


def title_line(item: Item, visited: bool = False) -> Text:
    text = Text(no_wrap=False)
    text.append(item.title or "(untitled)", style=theme.READ if visited else theme.TITLE)
    domain = domain_of(item.url)
    if domain:
        text.append(f"   {domain}", style=f"italic {theme.FAINT}")
    return text


def story_row(position: int, item: Item, visited: bool = False) -> RenderableType:
    """The rank in its own column, so a wrapped title hangs under itself."""
    grid = Table.grid(padding=(0, 2))
    grid.add_column(width=3, justify="right", no_wrap=True)
    grid.add_column(ratio=1)
    body = title_line(item, visited)
    body.append("\n")
    body.append_text(meta_line(item))
    grid.add_row(Text(str(position), style=theme.FAINT), body)
    return grid


def comment_body(node: Node, collapsed: bool = False, hidden: int = 0) -> Text:
    """A comment's byline and text, or a one-line summary when it is collapsed."""
    item = node.item
    text = Text(no_wrap=False)
    text.append(item.by or "unknown", style=theme.AUTHOR)
    when = relative_time(item.time)
    if when:
        text.append(SEPARATOR, style=theme.FAINT)
        text.append(when, style=theme.META)
    if collapsed:
        word = "reply" if hidden == 1 else "replies"
        text.append(SEPARATOR, style=theme.FAINT)
        text.append(f"+{hidden} {word}", style=theme.KEY)
        return text
    body, _links = html_to_text(item.text)
    if body:
        text.append("\n")
        text.append(body, style=theme.TEXT)
    return text


def comment_links(node: Node) -> list[str]:
    _body, links = html_to_text(node.item.text)
    return links
