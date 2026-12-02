"""Render the README screenshot from invented stories, so it is reproducible.

    .venv/bin/python scripts/screenshot.py docs/screenshot.svg

Writes an SVG of the story list. The JPEG in docs/ is that SVG rendered in a
browser (librsvg ignores textLength and closes up the spacing).
"""

from __future__ import annotations

import asyncio
import re
import sys
import tempfile
import time
from pathlib import Path

from hn_tui.app import HNApp
from hn_tui.models import Item
from hn_tui.state import VisitedStore

NOW = int(time.time())

# (title, url, points, author, minutes ago, comments). All invented.
DEMO = [
    ("Show HN: A tiny SQLite extension for vector search", "https://github.com/demo/vec", 412, "quietloop", 95, 128),
    ("The quiet death of the RSS reader", "https://essays.example.org/rss", 388, "fernwick", 180, 244),
    ("Designing a keyboard-first terminal UI", "https://blog.example.dev/tui", 256, "moss_and_iron", 140, 87),
    ("Ask HN: What's your favourite small, well-made tool?", "", 231, "lanternfish", 300, 402),
    ("A visual guide to how CPUs predict branches", "https://arxiv.org/abs/2509.01234", 199, "pellucid", 420, 61),
    ("Rewriting our build system in 400 lines of Make", "https://eng.example.com/make", 174, "ottertail", 60, 139),
    ("Why the Voyager probes still phone home", "https://www.example.net/voyager", 162, "stargazey", 510, 48),
    ("Lessons from running a one-person SaaS for ten years", "https://notes.example.io/ten", 141, "brambleweed", 720, 173),
    ("Show HN: I built a synth that runs in a spreadsheet", "https://github.com/demo/cellsynth", 118, "kettledrum", 45, 36),
    ("How typefaces are hinted for small screens", "https://type.example.org/hinting", 97, "serifsans", 260, 22),
]


class DemoClient:
    def __init__(self) -> None:
        self.stories = {
            i + 1: Item(id=i + 1, title=t, url=u, score=s, by=b, time=NOW - m * 60, descendants=c)
            for i, (t, u, s, b, m, c) in enumerate(DEMO)
        }

    async def feed_ids(self, feed, force=False):
        return list(self.stories)

    async def items(self, ids, force=False):
        return [self.stories[i] for i in ids if i in self.stories]

    async def aclose(self):
        pass


async def main(out: Path) -> None:
    with tempfile.TemporaryDirectory() as tmp:
        visited = VisitedStore(Path(tmp) / "visited.json")
        visited.add(2)  # show what an already-read story looks like
        app = HNApp(client=DemoClient(), visited=visited, url_opener=lambda url: None)
        async with app.run_test(size=(100, 34)) as pilot:
            await app.workers.wait_for_complete()
            await pilot.press("j", "j")
            await pilot.pause()
            app.save_screenshot(filename=out.name, path=str(out.parent))
    out.write_text(borderless(out.read_text(encoding="utf-8")), encoding="utf-8")


def borderless(svg: str) -> str:
    """Drop the window outline and let the frame fill the image edge to edge.

    Textual draws the window 1px in from the edge with rounded corners and a translucent
    white stroke; on a web page the stroke and the uncovered gap both read as a border.
    """
    view = re.search(r'viewBox="0 0 ([\d.]+) ([\d.]+)"', svg)
    width, height = view.group(1), view.group(2)
    frame = re.compile(r'<rect fill="([^"]+)" stroke="rgba\(255,255,255,0\.35\)"[^>]*rx="8"/>')
    svg, count = frame.subn(
        lambda m: f'<rect fill="{m.group(1)}" x="0" y="0" width="{width}" height="{height}"/>', svg
    )
    if count != 1:
        raise SystemExit("window frame not found; Textual's SVG layout may have changed")
    return svg


if __name__ == "__main__":
    target = Path(sys.argv[1] if len(sys.argv) > 1 else "docs/screenshot.svg").resolve()
    asyncio.run(main(target))
    print(target)
