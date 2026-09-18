"""Turning Hacker News' HTML and unix timestamps into terminal-friendly text."""

from __future__ import annotations

import time
from html.parser import HTMLParser
from urllib.parse import urlparse


def relative_time(timestamp: int, now: float | None = None) -> str:
    """'3 hours ago' for a unix timestamp. Empty string for a missing one."""
    if not timestamp:
        return ""
    seconds = int((now if now is not None else time.time()) - timestamp)
    seconds = max(seconds, 0)
    for limit, divisor, unit in (
        (60, 1, "second"),
        (3600, 60, "minute"),
        (86400, 3600, "hour"),
        (2592000, 86400, "day"),
        (31536000, 2592000, "month"),
        (None, 31536000, "year"),
    ):
        if limit is None or seconds < limit:
            value = seconds // divisor
            plural = "" if value == 1 else "s"
            return f"{value} {unit}{plural} ago"
    return ""


def domain_of(url: str) -> str:
    """'github.com' for a URL; empty for a blank or unparseable one."""
    if not url:
        return ""
    try:
        host = urlparse(url).netloc.lower()
    except ValueError:
        return ""
    host = host.removeprefix("www.")
    return host


class _CommentParser(HTMLParser):
    """Flattens the small HTML subset Hacker News emits into plain text."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []
        self.links: list[str] = []
        self._href: str | None = None
        self._link_text: list[str] = []
        self._in_code = False

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag == "p":
            self.parts.append("\n\n")
        elif tag == "br":
            self.parts.append("\n")
        elif tag == "a":
            href = dict(attrs).get("href") or ""
            self._href = href
            self._link_text = []
            if href:
                self.links.append(href)
        elif tag in ("pre", "code"):
            self._in_code = True

    def handle_endtag(self, tag: str) -> None:
        if tag == "a" and self._href is not None:
            shown = "".join(self._link_text).strip()
            # HN truncates long link text with an ellipsis; show the real target instead.
            if not shown or shown.endswith(("...", "…")):
                self.parts.append(self._href)
            else:
                self.parts.append(shown)
            self._href = None
            self._link_text = []
        elif tag in ("pre", "code"):
            self._in_code = False

    def handle_data(self, data: str) -> None:
        if self._href is not None:
            self._link_text.append(data)
        else:
            self.parts.append(data)


def html_to_text(html: str) -> tuple[str, list[str]]:
    """Return (plain text, links found) for a Hacker News comment body."""
    if not html:
        return "", []
    parser = _CommentParser()
    parser.feed(html)
    parser.close()
    text = "".join(parser.parts)
    # Collapse the runs of blank lines that <p> boundaries leave behind.
    lines = [line.rstrip() for line in text.split("\n")]
    out: list[str] = []
    for line in lines:
        if not line and (not out or not out[-1]):
            continue
        out.append(line)
    return "\n".join(out).strip(), parser.links


def plural(count: int, word: str) -> str:
    return f"{count} {word}" + ("" if count == 1 else "s")
