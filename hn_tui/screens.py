"""The three screens: story list, comment thread, and the help overlay."""

from __future__ import annotations

from typing import ClassVar

from rich.text import Text
from textual import events, work
from textual.app import ComposeResult
from textual.containers import VerticalScroll
from textual.screen import ModalScreen, Screen
from textual.widgets import Input, ListItem, ListView, Static

from . import theme
from .api import FEED_ORDER, FEEDS, HNError
from .keymap import ACTIONS, COMMENTS, CONTEXT_TITLES, GLOBAL, STORIES, display_key
from .models import Item, Node
from .render import (
    DEPTH_CLASSES,
    MAX_INDENT_DEPTH,
    comment_body,
    comment_links,
    meta_line,
    story_row,
    title_line,
)


class KeyScreen(Screen):
    """A screen whose keys are dispatched through the user's keymap.

    Nothing is bound with Textual's BINDINGS, so a remapped key takes effect
    everywhere at once and the hint bar can never drift from the real bindings.
    """

    CONTEXT = GLOBAL

    def on_key(self, event: events.Key) -> None:
        if isinstance(self.focused, Input):
            # Typing in a text box is not shortcut input. Escape is the one key that
            # always means "leave the box", whatever the keymap says elsewhere.
            if event.key == "escape":
                event.stop()
                event.prevent_default()
                self.escape_input()
            return
        action = self.app.keymap.resolve(event.key, self.CONTEXT, event.character)
        if action is None:
            return
        handler = getattr(self, f"act_{action}", None)
        if handler is None:
            return
        event.stop()
        event.prevent_default()
        handler()

    def escape_input(self) -> None:
        """Called when escape is pressed inside a text box."""

    # Movement, implemented by each screen over whatever it is showing.
    def move(self, delta: int) -> None: ...

    def move_to(self, position: str) -> None: ...

    def current_item(self) -> Item | None:
        return None

    def current_link(self) -> str | None:
        item = self.current_item()
        return item.link if item else None

    def act_cursor_down(self) -> None:
        self.move(1)

    def act_cursor_up(self) -> None:
        self.move(-1)

    def act_page_down(self) -> None:
        self.move(max(1, self.size.height - 4))

    def act_page_up(self) -> None:
        self.move(-max(1, self.size.height - 4))

    def act_cursor_top(self) -> None:
        self.move_to("top")

    def act_cursor_bottom(self) -> None:
        self.move_to("bottom")

    def act_help(self) -> None:
        self.app.push_screen(HelpScreen())

    def act_quit(self) -> None:
        self.app.exit()

    def act_back(self) -> None:
        if len(self.app.screen_stack) > 2:
            self.app.pop_screen()
        else:
            self.app.exit()

    def act_open_link(self) -> None:
        link = self.current_link()
        if link:
            self.app.launch_url(link)

    def act_open_hn(self) -> None:
        item = self.current_item()
        if item:
            self.app.launch_url(item.hn_url)

    def act_copy_link(self) -> None:
        link = self.current_link()
        if link:
            self.app.copy_to_clipboard(link)
            self.notify(f"Copied {link}")

    def hints(self) -> Text:
        text = Text(no_wrap=True, overflow="ellipsis")
        for index, (key, label) in enumerate(self.app.keymap.hint_items(self.CONTEXT)):
            if index:
                text.append("    ")
            text.append(key, style=f"bold {theme.KEY}")
            text.append(f" {label}", style=theme.META)
        return text


class StoryList(ListView):
    """A ListView with its own key handling removed so the keymap owns every key."""

    BINDINGS: ClassVar[list] = []


class StoriesScreen(KeyScreen):
    CONTEXT = STORIES

    def __init__(self, feed: str = "top", search: str | None = None, by_date: bool = False) -> None:
        super().__init__()
        self.feed = feed
        self.search_query = search  # the search on screen, or None while showing a feed
        self.by_date = by_date  # sticks for the session, so the next search keeps the order
        self.feed_label = FEEDS[feed][1]
        self.stories: list[Item] = []
        self.ids: list[int] = []
        self.loading = False

    def compose(self) -> ComposeResult:
        yield Static(id="feedbar")
        search = Input(placeholder="Search Hacker News, then Enter (Esc cancels)", id="search")
        search.display = False  # hidden before mount, so it cannot take the initial focus
        yield search
        yield StoryList(id="stories")
        yield Static(id="status")
        yield Static(self.hints(), id="hints")

    def on_mount(self) -> None:
        self.query_one("#stories", StoryList).focus()
        self.update_feedbar()
        if self.search_query:
            self.run_search(self.search_query)
        else:
            self.load_feed(self.feed)

    # -- data ---------------------------------------------------------------
    @work(exclusive=True, group="stories")
    async def load_feed(self, feed: str, force: bool = False) -> None:
        self.feed = feed
        self.search_query = None
        self.feed_label = FEEDS[feed][1]
        self.update_feedbar()
        self.set_status(f"Loading {self.feed_label}…", busy=True)
        try:
            self.ids = await self.app.client.feed_ids(feed, force=force)
            page = await self.app.client.items(self.ids[: self.app.page_size], force=force)
        except HNError as exc:
            self.set_status(f"Could not load {self.feed_label}: {exc}")
            self.notify(str(exc), severity="error", title="Hacker News")
            return
        self.stories = page
        await self.populate(reset=True)

    @work(exclusive=True, group="stories")
    async def load_more(self) -> None:
        start = len(self.stories)
        chunk = self.ids[start : start + self.app.page_size]
        if not chunk:
            self.set_status("That is the whole feed.")
            return
        self.set_status("Loading more…", busy=True)
        try:
            more = await self.app.client.items(chunk)
        except HNError as exc:
            self.set_status(f"Could not load more: {exc}")
            return
        self.stories.extend(more)
        await self.populate(reset=False)

    @work(exclusive=True, group="stories")
    async def run_search(self, query: str) -> None:
        self.set_status(f"Searching for {query!r}…", busy=True)
        try:
            hits = await self.app.client.search(
                query, limit=self.app.page_size, by_date=self.by_date
            )
        except HNError as exc:
            self.set_status(f"Search failed: {exc}")
            return
        self.search_query = query
        self.feed_label = f"Search: {query}"
        self.ids = []
        self.stories = hits
        self.update_feedbar()
        await self.populate(reset=True)
        if not hits:
            self.set_status(f"Nothing found for {query!r}.")

    async def populate(self, reset: bool) -> None:
        listview = self.query_one("#stories", StoryList)
        keep = 0 if reset else (listview.index or 0)
        await listview.clear()
        rows = [
            ListItem(Static(story_row(position, item, item.id in self.app.visited)))
            for position, item in enumerate(self.stories, 1)
        ]
        if rows:
            await listview.extend(rows)
            listview.index = min(keep, len(rows) - 1)
        self.set_status()

    # -- chrome -------------------------------------------------------------
    def update_feedbar(self) -> None:
        searching = self.feed_label.startswith("Search")
        bar = Text()
        bar.append("Y", style=f"bold {theme.ACCENT}")
        bar.append("    ")
        for name in FEED_ORDER:
            active = name == self.feed and not searching
            bar.append(FEEDS[name][1], style=theme.TITLE if active else theme.FAINT)
            bar.append("     ")
        if searching:
            bar.append(self.feed_label, style=f"bold {theme.KEY}")
            bar.append("  ")
            bar.append(self.order_label(), style=theme.FAINT)
        self.query_one("#feedbar", Static).update(bar)

    def set_status(self, message: str | None = None, busy: bool = False) -> None:
        listview = self.query_one("#stories", StoryList)
        position = (listview.index or 0) + 1 if self.stories else 0
        left = message or ""
        if busy:
            left = f"⟳ {left}"
        right = f"{position}/{len(self.stories)}" if self.stories else ""
        text = Text()
        text.append(left, style=theme.BUSY if busy else theme.META)
        width = self.query_one("#status", Static).content_size.width or self.size.width
        pad = max(1, width - len(left) - len(right))
        text.append(" " * pad)
        text.append(right, style=theme.FAINT)
        self.query_one("#status", Static).update(text)

    def refresh_hints(self) -> None:
        self.query_one("#hints", Static).update(self.hints())

    # -- cursor -------------------------------------------------------------
    @property
    def listview(self) -> StoryList:
        return self.query_one("#stories", StoryList)

    def move(self, delta: int) -> None:
        if not self.stories:
            return
        index = (self.listview.index or 0) + delta
        index = max(0, min(index, len(self.stories) - 1))
        self.listview.index = index
        self.set_status()
        if index >= len(self.stories) - 3 and self.ids:
            self.load_more()

    def move_to(self, position: str) -> None:
        if not self.stories:
            return
        self.listview.index = 0 if position == "top" else len(self.stories) - 1
        self.set_status()

    def current_item(self) -> Item | None:
        index = self.listview.index
        if index is None or not (0 <= index < len(self.stories)):
            return None
        return self.stories[index]

    # -- actions ------------------------------------------------------------
    def act_open_comments(self) -> None:
        item = self.current_item()
        if item is None:
            return
        self.app.visited.add(item.id)
        self.app.push_screen(CommentsScreen(item))
        self.call_after_refresh(self.repaint_visited)

    def repaint_visited(self) -> None:
        """Redraw rows so a story just opened shows as read."""
        rows = self.listview.children
        for index, item in enumerate(self.stories[: len(rows)]):
            for row in rows[index].query(Static):
                row.update(story_row(index + 1, item, item.id in self.app.visited))

    def act_open_link(self) -> None:
        item = self.current_item()
        if item is None:
            return
        self.app.visited.add(item.id)
        self.app.launch_url(item.link)
        self.repaint_visited()

    def act_refresh(self) -> None:
        self.load_feed(self.feed, force=True)

    def act_load_more(self) -> None:
        self.load_more()

    def act_next_feed(self) -> None:
        self.step_feed(1)

    def act_prev_feed(self) -> None:
        self.step_feed(-1)

    def step_feed(self, delta: int) -> None:
        try:
            index = FEED_ORDER.index(self.feed)
        except ValueError:
            index = 0
        self.load_feed(FEED_ORDER[(index + delta) % len(FEED_ORDER)])

    def act_feed_top(self) -> None:
        self.load_feed("top")

    def act_feed_new(self) -> None:
        self.load_feed("new")

    def act_feed_best(self) -> None:
        self.load_feed("best")

    def act_feed_ask(self) -> None:
        self.load_feed("ask")

    def act_feed_show(self) -> None:
        self.load_feed("show")

    def act_feed_jobs(self) -> None:
        self.load_feed("jobs")

    def act_search(self) -> None:
        search = self.query_one("#search", Input)
        search.display = True
        search.focus()

    def order_label(self) -> str:
        return "newest first" if self.by_date else "best match"

    def act_sort_search(self) -> None:
        self.by_date = not self.by_date
        if self.search_query:
            self.run_search(self.search_query)
            return
        # Nothing to re-sort yet; the order is kept for the next search.
        keys = self.app.keymap.keys_for("search")
        how = f" (press {display_key(keys[0])} to search)" if keys else ""
        self.set_status(f"Searches will show {self.order_label()}{how}.")

    def escape_input(self) -> None:
        self.close_search()

    def close_search(self) -> None:
        search = self.query_one("#search", Input)
        search.display = False
        search.value = ""
        self.listview.focus()

    def on_input_submitted(self, event: Input.Submitted) -> None:
        query = event.value.strip()
        self.close_search()
        if query:
            self.run_search(query)

    def on_list_view_selected(self, event: ListView.Selected) -> None:
        self.act_open_comments()

    def on_list_view_highlighted(self, event: ListView.Highlighted) -> None:
        if self.is_mounted:
            self.set_status()


class CommentRow(Static):
    """One comment in the thread, carrying the node it renders."""

    def __init__(self, node: Node, index: int) -> None:
        super().__init__(comment_body(node))
        self.node = node
        self.index = index
        self.collapsed = False
        # Margin sits outside the border, so the guide lands at the indent rather
        # than at the far left of the pane.
        self.styles.margin = (0, 0, 1, min(node.depth, MAX_INDENT_DEPTH) * 2)
        # The guide colour is a class, not an inline style, so the cursor can override it.
        self.add_class(f"d{node.depth % DEPTH_CLASSES}")


class CommentsScreen(KeyScreen):
    CONTEXT = COMMENTS

    def __init__(self, story: Item) -> None:
        super().__init__()
        self.story = story
        self.roots: list[Node] = []
        self.flat: list[Node] = []
        self.parents: list[int] = []
        self.rows: list[CommentRow] = []
        self.shown: list[bool] = []
        self.collapsed: set[int] = set()
        self.cursor = 0

    def compose(self) -> ComposeResult:
        yield Static(id="storyhead")
        yield VerticalScroll(id="comments")
        yield Static(id="status")
        yield Static(self.hints(), id="hints")

    def on_mount(self) -> None:
        self.render_head()
        self.load_comments()

    def render_head(self) -> None:
        text = title_line(self.story)
        text.append("\n")
        text.append_text(meta_line(self.story))
        self.query_one("#storyhead", Static).update(text)

    @work(exclusive=True, group="comments")
    async def load_comments(self) -> None:
        cap = self.app.max_comments
        self.set_status("Loading comments…", busy=True)
        try:
            # Show the top-level replies first; the deep thread follows from cache.
            first = await self.app.client.items(self.story.kids[:cap])
            self.roots = [Node(item=item, depth=0) for item in first if item.is_visible]
            await self.rebuild()
            self.roots = await self.app.client.comment_tree(self.story, max_comments=cap)
            await self.rebuild()
        except HNError as exc:
            self.set_status(f"Could not load comments: {exc}")
            self.notify(str(exc), severity="error", title="Hacker News")
            return
        if not self.flat:
            self.set_status("No comments yet.")
        else:
            self.set_status()

    async def rebuild(self) -> None:
        """Flatten the tree depth-first and mount a row per comment."""
        focused = self.flat[self.cursor].item.id if self.flat else None
        self.flat = []
        self.parents = []

        def walk(node: Node, parent_index: int) -> None:
            index = len(self.flat)
            self.flat.append(node)
            self.parents.append(parent_index)
            for child in node.children:
                walk(child, index)

        for root in self.roots:
            walk(root, -1)

        pane = self.query_one("#comments", VerticalScroll)
        await pane.remove_children()
        self.rows = [CommentRow(node, index) for index, node in enumerate(self.flat)]
        if self.rows:
            await pane.mount_all(self.rows)
        self.cursor = 0
        if focused is not None:
            for index, node in enumerate(self.flat):
                if node.item.id == focused:
                    self.cursor = index
                    break
        self.apply_visibility()

    def apply_visibility(self) -> None:
        """Hide every row under a collapsed ancestor, then place the cursor."""
        shown: list[bool] = []
        for index, node in enumerate(self.flat):
            parent = self.parents[index]
            visible = True if parent < 0 else (shown[parent] and node.item.parent not in self.collapsed)
            shown.append(visible)
            self.rows[index].display = visible
        for index, node in enumerate(self.flat):
            collapsed = node.item.id in self.collapsed
            row = self.rows[index]
            if collapsed != row.collapsed:
                row.collapsed = collapsed
                row.update(comment_body(node, collapsed=collapsed, hidden=node.count()))
        self.shown = shown
        if self.flat:
            self.set_cursor(self.cursor)
        self.set_status()

    def set_cursor(self, index: int) -> None:
        if not self.flat:
            return
        index = max(0, min(index, len(self.flat) - 1))
        if not self.shown[index]:
            index = self.nearest_visible(index)
        for row in self.rows:
            row.remove_class("cursor")
        self.cursor = index
        row = self.rows[index]
        row.add_class("cursor")
        self.query_one("#comments", VerticalScroll).scroll_to_widget(row, animate=False)
        self.set_status()

    def nearest_visible(self, index: int) -> int:
        for candidate in range(index, -1, -1):
            if self.shown[candidate]:
                return candidate
        for candidate in range(index, len(self.flat)):
            if self.shown[candidate]:
                return candidate
        return 0

    def move(self, delta: int) -> None:
        if not self.flat:
            return
        step = 1 if delta > 0 else -1
        remaining = abs(delta)
        index = self.cursor
        while remaining:
            probe = index + step
            while 0 <= probe < len(self.flat) and not self.shown[probe]:
                probe += step
            if not (0 <= probe < len(self.flat)):
                break
            index = probe
            remaining -= 1
        self.set_cursor(index)

    def move_to(self, position: str) -> None:
        if not self.flat:
            return
        self.set_cursor(0 if position == "top" else len(self.flat) - 1)

    def current_item(self) -> Item | None:
        if not self.flat:
            return self.story
        return self.flat[self.cursor].item

    def current_link(self) -> str | None:
        """In a thread, `open` means the comment's own link, else the story's."""
        if self.flat:
            links = comment_links(self.flat[self.cursor])
            if links:
                return links[0]
        return self.story.link

    def set_status(self, message: str | None = None, busy: bool = False) -> None:
        left = message or ""
        if busy:
            left = f"⟳ {left}"
        right = f"{self.cursor + 1}/{len(self.flat)}" if self.flat else ""
        if self.collapsed:
            right = f"{len(self.collapsed)} folded  {right}"
        text = Text()
        text.append(left, style=theme.BUSY if busy else theme.META)
        width = self.query_one("#status", Static).content_size.width or self.size.width
        pad = max(1, width - len(left) - len(right))
        text.append(" " * pad)
        text.append(right, style=theme.FAINT)
        self.query_one("#status", Static).update(text)

    # -- actions ------------------------------------------------------------
    def act_toggle_collapse(self) -> None:
        if not self.flat:
            return
        node = self.flat[self.cursor]
        if not node.children:
            node_id = self.flat[self.parents[self.cursor]].item.id if self.parents[self.cursor] >= 0 else None
            if node_id is None:
                return
            self.collapsed.add(node_id)
            self.set_cursor(self.parents[self.cursor])
            self.apply_visibility()
            return
        if node.item.id in self.collapsed:
            self.collapsed.discard(node.item.id)
        else:
            self.collapsed.add(node.item.id)
        self.apply_visibility()

    def act_collapse_all(self) -> None:
        self.collapsed = {node.item.id for node in self.flat if node.children}
        self.set_cursor(0)
        self.apply_visibility()

    def act_expand_all(self) -> None:
        self.collapsed.clear()
        self.apply_visibility()

    def act_goto_parent(self) -> None:
        if not self.flat:
            return
        parent = self.parents[self.cursor]
        if parent >= 0:
            self.set_cursor(parent)

    def act_next_root(self) -> None:
        for index in range(self.cursor + 1, len(self.flat)):
            if self.flat[index].depth == 0:
                self.set_cursor(index)
                return

    def act_prev_root(self) -> None:
        for index in range(self.cursor - 1, -1, -1):
            if self.flat[index].depth == 0:
                self.set_cursor(index)
                return

    def act_refresh(self) -> None:
        self.collapsed.clear()
        self.load_comments()


class HelpScreen(ModalScreen):
    """Every shortcut, generated from the live keymap so it cannot go stale."""

    CONTEXT = GLOBAL

    def compose(self) -> ComposeResult:
        with VerticalScroll(id="helpbox"):
            yield Static(self.help_text(), id="helptext")

    def help_text(self) -> Text:
        keymap = self.app.keymap
        text = Text()
        text.append("Keyboard shortcuts\n\n", style=theme.TITLE)
        for context in (GLOBAL, STORIES, COMMENTS):
            text.append(f"{CONTEXT_TITLES[context].upper()}\n", style=f"bold {theme.META}")
            for action in ACTIONS:
                if action.context != context:
                    continue
                keys = keymap.keys_for(action.name)
                shown = ", ".join(display_key(key) for key in keys) or "(unbound)"
                text.append(f"  {shown:<20}", style=theme.KEY)
                text.append(f"{action.description}\n", style=theme.TEXT)
            text.append("\n")
        text.append("REMAPPING\n", style=f"bold {theme.META}")
        text.append(f"  Edit {keymap.source}\n", style="dim")
        text.append('  [keys]\n  cursor_down = ["n", "down"]\n  open_link = "Enter"\n', style="dim")
        text.append("  Action names are the ones listed above.\n", style="dim")
        if keymap.problems:
            text.append("\nProblems in your config\n", style="bold red")
            for problem in keymap.problems:
                text.append(f"  {problem}\n", style="red")
        text.append("\nPress ", style="dim")
        text.append(keymap.display_for("back") or "esc", style=theme.KEY)
        text.append(" to close.\n", style="dim")
        return text

    SCROLLS: ClassVar[dict[str, str]] = {
        "cursor_down": "scroll_down",
        "cursor_up": "scroll_up",
        "page_down": "scroll_page_down",
        "page_up": "scroll_page_up",
        "cursor_top": "scroll_home",
        "cursor_bottom": "scroll_end",
    }

    def on_key(self, event: events.Key) -> None:
        event.stop()
        event.prevent_default()
        action = self.app.keymap.resolve(event.key, GLOBAL, event.character)
        if action in ("back", "help", "quit"):
            self.app.pop_screen()
        elif action in self.SCROLLS:
            box = self.query_one("#helpbox", VerticalScroll)
            getattr(box, self.SCROLLS[action])(animate=False)
