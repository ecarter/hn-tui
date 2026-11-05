"""Drives the real app through the keyboard, the way a reader would."""

from __future__ import annotations

from hn_tui.keymap import KeyMap
from hn_tui.screens import CommentsScreen, HelpScreen, StoriesScreen
from tests.conftest import FakeClient


async def settle(pilot):
    """Let the loading workers finish and the screen repaint."""
    await pilot.app.workers.wait_for_complete()
    await pilot.pause()


async def test_boots_on_the_top_feed(app_factory):
    app = app_factory()
    async with app.run_test() as pilot:
        await settle(pilot)
        screen = app.screen
        assert isinstance(screen, StoriesScreen)
        assert [story.title for story in screen.stories] == [
            "First story",
            "Second story",
            "Third story",
            "Fourth story",
            "Fifth story",
        ]
        assert screen.listview.index == 0


async def test_j_and_k_move_the_cursor(app_factory):
    app = app_factory()
    async with app.run_test() as pilot:
        await settle(pilot)
        await pilot.press("j", "j")
        assert app.screen.listview.index == 2
        await pilot.press("k")
        assert app.screen.listview.index == 1


async def test_cursor_stops_at_both_ends(app_factory):
    app = app_factory()
    async with app.run_test() as pilot:
        await settle(pilot)
        await pilot.press("k", "k")
        assert app.screen.listview.index == 0
        await pilot.press(*["j"] * 20)
        await settle(pilot)
        assert app.screen.listview.index == 4


async def test_g_and_shift_g_jump_to_the_ends(app_factory):
    app = app_factory()
    async with app.run_test() as pilot:
        await settle(pilot)
        await pilot.press("G")
        assert app.screen.listview.index == 4
        await pilot.press("g")
        assert app.screen.listview.index == 0


async def test_number_keys_switch_feed(app_factory, client):
    app = app_factory()
    async with app.run_test() as pilot:
        await settle(pilot)
        await pilot.press("2")
        await settle(pilot)
        assert app.screen.feed == "new"
        assert [story.title for story in app.screen.stories] == [
            "Fifth story",
            "Fourth story",
            "Third story",
        ]
        assert ("new", False) in client.feed_calls


async def test_tab_cycles_forward_and_shift_tab_back(app_factory):
    app = app_factory()
    async with app.run_test() as pilot:
        await settle(pilot)
        await pilot.press("tab")
        await settle(pilot)
        assert app.screen.feed == "new"
        await pilot.press("shift+tab")
        await settle(pilot)
        assert app.screen.feed == "top"


async def test_enter_opens_comments_and_escape_returns(app_factory):
    app = app_factory()
    async with app.run_test() as pilot:
        await settle(pilot)
        await pilot.press("enter")
        await settle(pilot)
        assert isinstance(app.screen, CommentsScreen)
        assert app.screen.story.id == 1
        await pilot.press("escape")
        await pilot.pause()
        assert isinstance(app.screen, StoriesScreen)


async def test_opening_a_story_marks_it_visited(app_factory, visited):
    app = app_factory()
    async with app.run_test() as pilot:
        await settle(pilot)
        assert 1 not in visited
        await pilot.press("enter")
        await settle(pilot)
        assert 1 in visited


async def test_o_opens_the_story_link_and_shift_o_the_hn_page(app_factory, opened):
    app = app_factory()
    async with app.run_test() as pilot:
        await settle(pilot)
        await pilot.press("o")
        assert opened == ["https://example.com/1"]
        await pilot.press("O")
        assert opened[-1] == "https://news.ycombinator.com/item?id=1"


async def test_help_opens_and_closes(app_factory):
    app = app_factory()
    async with app.run_test() as pilot:
        await settle(pilot)
        await pilot.press("question_mark")
        await pilot.pause()
        assert isinstance(app.screen, HelpScreen)
        await pilot.press("escape")
        await pilot.pause()
        assert isinstance(app.screen, StoriesScreen)


async def test_help_lists_every_action_and_its_keys(app_factory):
    app = app_factory()
    async with app.run_test() as pilot:
        await settle(pilot)
        await pilot.press("question_mark")
        await pilot.pause()
        text = app.screen.help_text().plain
        assert "Collapse or expand this thread" in text
        assert "Jump to the Ask HN feed" in text
        assert "enter, c" in text


async def test_search_runs_and_replaces_the_list(app_factory, client):
    app = app_factory()
    async with app.run_test() as pilot:
        await settle(pilot)
        await pilot.press("slash")
        await pilot.pause()
        assert app.screen.query_one("#search").display is True
        await pilot.press("r", "u", "s", "t")
        await pilot.press("enter")
        await settle(pilot)
        assert client.search_calls == ["rust"]
        assert app.screen.stories[0].title == "Result for rust"
        assert app.screen.query_one("#search").display is False


async def test_typing_in_the_search_box_does_not_fire_shortcuts(app_factory, client):
    """'j' and 'o' are shortcuts, but inside the search box they are just letters."""
    app = app_factory()
    async with app.run_test() as pilot:
        await settle(pilot)
        start_index = app.screen.listview.index
        await pilot.press("slash")
        await pilot.pause()
        await pilot.press("j", "o", "b", "s")
        await pilot.pause()
        assert app.screen.query_one("#search").value == "jobs"
        assert app.screen.listview.index == start_index


async def test_escape_cancels_the_search_box(app_factory, client):
    app = app_factory()
    async with app.run_test() as pilot:
        await settle(pilot)
        await pilot.press("slash")
        await pilot.pause()
        await pilot.press("a", "escape")
        await pilot.pause()
        assert app.screen.query_one("#search").display is False
        assert client.search_calls == []


async def search_for(pilot, query: str) -> None:
    await pilot.press("slash")
    await pilot.pause()
    await pilot.press(*query)
    await pilot.press("enter")
    await settle(pilot)


def feedbar(app) -> str:
    return str(app.screen.query_one("#feedbar").render())


async def test_search_starts_by_relevance(app_factory, client):
    app = app_factory()
    async with app.run_test() as pilot:
        await settle(pilot)
        await search_for(pilot, "rust")
        assert client.search_by_date == [False]
        assert "best match" in feedbar(app)


async def test_d_re_sorts_the_search_by_date_and_back(app_factory, client):
    app = app_factory()
    async with app.run_test() as pilot:
        await settle(pilot)
        await search_for(pilot, "rust")
        await pilot.press("d")
        await settle(pilot)
        assert client.search_calls == ["rust", "rust"]
        assert client.search_by_date == [False, True]
        assert "newest first" in feedbar(app)
        await pilot.press("d")
        await settle(pilot)
        assert client.search_by_date == [False, True, False]
        assert "best match" in feedbar(app)


async def test_the_date_order_carries_to_the_next_search(app_factory, client):
    app = app_factory()
    async with app.run_test() as pilot:
        await settle(pilot)
        await search_for(pilot, "rust")
        await pilot.press("d")
        await settle(pilot)
        await search_for(pilot, "zig")
        assert client.search_calls == ["rust", "rust", "zig"]
        assert client.search_by_date[-1] is True


async def test_d_on_a_feed_sets_the_order_without_searching(app_factory, client):
    app = app_factory()
    async with app.run_test() as pilot:
        await settle(pilot)
        await pilot.press("d")
        await settle(pilot)
        assert client.search_calls == []
        assert "newest first" in str(app.screen.query_one("#status").render())
        await search_for(pilot, "rust")
        assert client.search_by_date == [True]


async def test_d_after_leaving_a_search_does_not_search_again(app_factory, client):
    app = app_factory()
    async with app.run_test() as pilot:
        await settle(pilot)
        await search_for(pilot, "rust")
        await pilot.press("2")  # back to a feed
        await settle(pilot)
        await pilot.press("d")
        await settle(pilot)
        assert client.search_calls == ["rust"]
        assert app.screen.feed == "new"


async def test_start_on_a_search_by_date(app_factory, client):
    app = app_factory(search="zig", search_by_date=True)
    async with app.run_test() as pilot:
        await settle(pilot)
        assert client.search_calls == ["zig"]
        assert client.search_by_date == [True]
        assert "newest first" in feedbar(app)


async def test_comments_load_as_a_tree(app_factory):
    app = app_factory()
    async with app.run_test() as pilot:
        await settle(pilot)
        await pilot.press("enter")
        await settle(pilot)
        screen = app.screen
        assert [node.item.id for node in screen.flat] == [11, 111, 1111, 12]
        assert [node.depth for node in screen.flat] == [0, 1, 2, 0]
        assert sum(screen.shown) == 4


async def test_collapsing_hides_the_replies_below(app_factory):
    app = app_factory()
    async with app.run_test() as pilot:
        await settle(pilot)
        await pilot.press("enter")
        await settle(pilot)
        screen = app.screen
        await pilot.press("space")
        await pilot.pause()
        assert screen.collapsed == {11}
        assert sum(screen.shown) == 2
        assert [node.item.id for node, shown in zip(screen.flat, screen.shown) if shown] == [11, 12]
        await pilot.press("space")
        await pilot.pause()
        assert sum(screen.shown) == 4


async def test_collapsing_a_childless_comment_folds_its_parent(app_factory):
    app = app_factory()
    async with app.run_test() as pilot:
        await settle(pilot)
        await pilot.press("enter")
        await settle(pilot)
        screen = app.screen
        await pilot.press("j", "j")  # onto the deep reply
        assert screen.flat[screen.cursor].item.id == 1111
        await pilot.press("space")
        await pilot.pause()
        assert screen.collapsed == {111}
        assert screen.flat[screen.cursor].item.id == 111


async def test_collapse_all_and_expand_all(app_factory):
    app = app_factory()
    async with app.run_test() as pilot:
        await settle(pilot)
        await pilot.press("enter")
        await settle(pilot)
        screen = app.screen
        await pilot.press("z")
        await pilot.pause()
        assert sum(screen.shown) == 2  # the two roots
        await pilot.press("Z")
        await pilot.pause()
        assert sum(screen.shown) == 4


async def test_u_jumps_to_the_parent_comment(app_factory):
    app = app_factory()
    async with app.run_test() as pilot:
        await settle(pilot)
        await pilot.press("enter")
        await settle(pilot)
        screen = app.screen
        await pilot.press("j", "j")
        assert screen.cursor == 2
        await pilot.press("u")
        assert screen.cursor == 1
        await pilot.press("u")
        assert screen.cursor == 0


async def test_bracket_keys_move_between_top_level_comments(app_factory):
    app = app_factory()
    async with app.run_test() as pilot:
        await settle(pilot)
        await pilot.press("enter")
        await settle(pilot)
        screen = app.screen
        await pilot.press("right_square_bracket")
        assert screen.flat[screen.cursor].item.id == 12
        await pilot.press("left_square_bracket")
        assert screen.flat[screen.cursor].item.id == 11


async def test_o_in_a_thread_opens_the_comments_own_link(app_factory, opened):
    app = app_factory()
    async with app.run_test() as pilot:
        await settle(pilot)
        await pilot.press("enter")
        await settle(pilot)
        await pilot.press("right_square_bracket")  # the comment holding a link
        await pilot.press("o")
        assert opened[-1] == "https://linked.example"


async def test_o_in_a_thread_falls_back_to_the_story_link(app_factory, opened):
    app = app_factory()
    async with app.run_test() as pilot:
        await settle(pilot)
        await pilot.press("enter")
        await settle(pilot)
        await pilot.press("o")  # first comment has no link of its own
        assert opened[-1] == "https://example.com/1"


async def test_remapped_keys_take_effect(app_factory):
    keymap = KeyMap()
    keymap.apply({"cursor_down": ["n"], "open_comments": ["space"]})
    app = app_factory(keymap=keymap)
    async with app.run_test() as pilot:
        await settle(pilot)
        await pilot.press("n", "n")
        assert app.screen.listview.index == 2
        await pilot.press("space")
        await settle(pilot)
        assert isinstance(app.screen, CommentsScreen)
        assert app.screen.story.id == 3


async def test_a_remapped_default_stops_working(app_factory):
    keymap = KeyMap()
    keymap.apply({"cursor_down": ["n"]})
    app = app_factory(keymap=keymap)
    async with app.run_test() as pilot:
        await settle(pilot)
        await pilot.press("j", "j")
        assert app.screen.listview.index == 0


async def test_hint_bar_shows_the_users_keys(app_factory):
    keymap = KeyMap()
    keymap.apply({"search": ["*"]})
    app = app_factory(keymap=keymap)
    async with app.run_test() as pilot:
        await settle(pilot)
        hints = app.screen.query_one("#hints").content
        assert "* search" in str(hints)


async def test_start_on_another_feed(app_factory):
    app = app_factory(feed="ask")
    async with app.run_test() as pilot:
        await settle(pilot)
        assert app.screen.feed == "ask"
        assert app.screen.stories[0].title == "Third story"


async def test_start_on_a_search(app_factory, client):
    app = app_factory(search="zig")
    async with app.run_test() as pilot:
        await settle(pilot)
        assert client.search_calls == ["zig"]
        assert app.screen.stories[0].title == "Result for zig"


async def test_view_a_story_directly(app_factory):
    app = app_factory(story_id=1)
    async with app.run_test() as pilot:
        await settle(pilot)
        assert isinstance(app.screen, CommentsScreen)
        assert app.screen.story.id == 1


async def test_a_network_failure_is_reported_not_fatal(visited, opened):
    from hn_tui.app import HNApp

    app = HNApp(client=FakeClient(fail=True), visited=visited, url_opener=opened.append)
    async with app.run_test() as pilot:
        await settle(pilot)
        assert isinstance(app.screen, StoriesScreen)
        assert app.screen.stories == []
        assert "network is down" in str(app.screen.query_one("#status").content)
        await pilot.press("j")  # still responsive with nothing loaded
        assert app.screen.listview.index in (None, 0)


async def test_refresh_refetches_the_feed(app_factory, client):
    app = app_factory()
    async with app.run_test() as pilot:
        await settle(pilot)
        await pilot.press("r")
        await settle(pilot)
        assert ("top", True) in client.feed_calls


async def test_quit_key_exits(app_factory):
    app = app_factory()
    async with app.run_test() as pilot:
        await settle(pilot)
        await pilot.press("q")
        await pilot.pause()
        assert not app.is_running


async def test_a_comment_binding_shadows_the_global_key_it_reuses(app_factory, opened):
    keymap = KeyMap()
    keymap.apply({"toggle_collapse": ["o"]})
    app = app_factory(keymap=keymap)
    async with app.run_test() as pilot:
        await settle(pilot)
        await pilot.press("o")  # in the list, o still opens the link
        assert opened == ["https://example.com/1"]
        await pilot.press("enter")
        await settle(pilot)
        await pilot.press("o")  # in a thread, o now folds
        await pilot.pause()
        assert app.screen.collapsed == {11}
        assert opened == ["https://example.com/1"]


async def test_the_help_overlay_scrolls(app_factory):
    """The shortcut list is taller than most terminals, so it has to move."""
    app = app_factory()
    async with app.run_test(size=(80, 20)) as pilot:
        await settle(pilot)
        await pilot.press("question_mark")
        await pilot.pause()
        box = app.screen.query_one("#helpbox")
        assert box.max_scroll_y > 0  # there is more help than screen
        await pilot.press("G")
        await pilot.pause()
        assert box.scroll_offset.y == box.max_scroll_y
        await pilot.press("g")
        await pilot.pause()
        assert box.scroll_offset.y == 0
        await pilot.press("j")
        await pilot.pause()
        assert box.scroll_offset.y > 0
