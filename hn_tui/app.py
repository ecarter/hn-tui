"""The hn-tui application object."""

from __future__ import annotations

import webbrowser
from collections.abc import Callable

from textual import work
from textual.app import App

from .api import FEEDS, HNClient, HNError
from .keymap import KeyMap
from .screens import CommentsScreen, StoriesScreen
from .state import VisitedStore

DEFAULT_PAGE_SIZE = 30
DEFAULT_MAX_COMMENTS = 400


class HNApp(App):
    """A keyboard-driven Hacker News reader.

    Keys are not declared in BINDINGS: `KeyScreen.on_key` routes every press through
    the KeyMap, so one config file drives the dispatcher, the hint bar and the help.
    """

    CSS_PATH = "app.tcss"
    TITLE = "hn-tui"

    def __init__(
        self,
        keymap: KeyMap | None = None,
        client: HNClient | None = None,
        visited: VisitedStore | None = None,
        feed: str | None = None,
        search: str | None = None,
        search_by_date: bool = False,
        story_id: int | None = None,
        url_opener: Callable[[str], None] | None = None,
    ) -> None:
        super().__init__()
        self.keymap = keymap or KeyMap()
        self.client = client or HNClient()
        self._owns_client = client is None
        self.visited = visited if visited is not None else VisitedStore()
        settings = self.keymap.settings
        self.start_feed = feed or settings.get("feed") or "top"
        if self.start_feed not in FEEDS:
            self.start_feed = "top"
        self.search = search
        self.search_by_date = search_by_date
        self.story_id = story_id
        self.page_size = int(settings.get("page_size") or DEFAULT_PAGE_SIZE)
        self.max_comments = int(settings.get("max_comments") or DEFAULT_MAX_COMMENTS)
        self.url_opener = url_opener or webbrowser.open

    def on_mount(self) -> None:
        self.push_screen(StoriesScreen(self.start_feed, search=self.search, by_date=self.search_by_date))
        if self.story_id:
            self.open_story(self.story_id)
        for problem in self.keymap.problems:
            self.notify(problem, severity="warning", title="Keymap")

    @work(group="open-story")
    async def open_story(self, story_id: int) -> None:
        """Jump straight into one story's comments, for `hn view <id>`."""
        try:
            item = await self.client.item(story_id)
        except HNError as exc:
            self.notify(str(exc), severity="error", title="Hacker News")
            return
        if item is None:
            self.notify(f"No item {story_id} on Hacker News", severity="error")
            return
        self.visited.add(item.id)
        self.push_screen(CommentsScreen(item))

    async def on_unmount(self) -> None:
        if self._owns_client:
            await self.client.aclose()

    def launch_url(self, url: str) -> None:
        """Hand a URL to the browser, reporting failure instead of swallowing it."""
        try:
            self.url_opener(url)
        except Exception as exc:  # noqa: BLE001 - webbrowser raises a variety of OS errors
            self.notify(f"Could not open {url}: {exc}", severity="error")
            return
        self.notify(f"Opened {url}", timeout=2)
