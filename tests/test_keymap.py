import pytest

from hn_tui.keymap import COMMENTS, GLOBAL, STORIES, KeyMap, display_key, normalize_key


@pytest.mark.parametrize(
    "written,expected",
    [
        ("?", "question_mark"),
        ("question_mark", "question_mark"),
        ("/", "slash"),
        ("Esc", "escape"),
        ("  esc ", "escape"),
        ("Return", "enter"),
        ("ctrl+F", "ctrl+f"),
        ("Shift+Tab", "shift+tab"),
        ("G", "G"),
        ("g", "g"),
    ],
)
def test_normalize_key(written, expected):
    assert normalize_key(written) == expected


@pytest.mark.parametrize(
    "key,expected", [("slash", "/"), ("question_mark", "?"), ("space", "space"), ("escape", "esc")]
)
def test_display_key(key, expected):
    assert display_key(key) == expected


def test_defaults_resolve_in_their_context():
    keymap = KeyMap()
    assert keymap.resolve("j", STORIES) == "cursor_down"
    assert keymap.resolve("enter", STORIES) == "open_comments"
    assert keymap.resolve("slash", STORIES) == "search"
    assert keymap.resolve("u", COMMENTS) == "goto_parent"


def test_context_specific_binding_beats_global():
    keymap = KeyMap()
    # tab is "next feed" in the list and "collapse" in a thread.
    assert keymap.resolve("tab", STORIES) == "next_feed"
    assert keymap.resolve("tab", COMMENTS) == "toggle_collapse"


def test_story_keys_do_not_leak_into_the_comment_screen():
    keymap = KeyMap()
    assert keymap.resolve("m", COMMENTS) is None
    assert keymap.resolve("space", STORIES) is None


def test_defaults_have_no_conflicts():
    assert KeyMap().problems == []


def test_override_replaces_the_default():
    keymap = KeyMap()
    keymap.apply({"cursor_down": ["n"]})
    assert keymap.resolve("n", STORIES) == "cursor_down"
    assert keymap.resolve("j", STORIES) is None


def test_override_accepts_a_bare_string_and_a_raw_character():
    keymap = KeyMap()
    keymap.apply({"search": "*"})
    assert keymap.keys_for("search") == ("asterisk",)
    assert keymap.resolve("asterisk", STORIES) == "search"


def test_unknown_action_is_reported_not_raised():
    keymap = KeyMap()
    keymap.apply({"not_an_action": ["x"]})
    assert any("not_an_action" in problem for problem in keymap.problems)


def test_bad_value_type_is_reported():
    keymap = KeyMap()
    keymap.apply({"search": 42})
    assert any("search" in problem for problem in keymap.problems)
    assert keymap.resolve("slash", STORIES) == "search"


def test_double_binding_within_a_context_is_reported():
    keymap = KeyMap()
    keymap.apply({"refresh": ["y"]})  # y is already copy_link
    assert any("bound twice" in problem for problem in keymap.problems)


def test_load_reads_a_config_file(tmp_path):
    path = tmp_path / "config.toml"
    path.write_text(
        '[settings]\npage_size = 5\nfeed = "best"\n\n[keys]\ncursor_down = ["n"]\nhelp = "F2"\n'
    )
    keymap = KeyMap.load(path)
    assert keymap.keys_for("cursor_down") == ("n",)
    assert keymap.keys_for("help") == ("f2",)
    assert keymap.settings == {"page_size": 5, "feed": "best"}
    assert keymap.problems == []


def test_load_without_a_config_file_uses_defaults(tmp_path):
    keymap = KeyMap.load(tmp_path / "absent.toml")
    assert keymap.keys_for("cursor_down") == ("j", "down")
    assert keymap.problems == []


def test_broken_toml_is_reported_and_defaults_survive(tmp_path):
    path = tmp_path / "config.toml"
    path.write_text("[keys\nthis is not toml")
    keymap = KeyMap.load(path)
    assert keymap.problems
    assert keymap.resolve("j", STORIES) == "cursor_down"


def test_hint_bar_follows_a_remap():
    keymap = KeyMap()
    keymap.apply({"search": ["*"]})
    assert "* search" in keymap.hint_bar(STORIES)
    assert "/ search" not in keymap.hint_bar(STORIES)


def test_a_context_binding_shadows_a_global_one():
    """Binding a thread action onto a global key wins inside the thread only."""
    keymap = KeyMap()
    keymap.apply({"toggle_collapse": ["o"]})
    assert keymap.resolve("o", COMMENTS) == "toggle_collapse"
    assert keymap.resolve("o", STORIES) == "open_link"
    assert keymap.resolve("o", GLOBAL) == "open_link"
    assert keymap.problems == []  # shadowing is deliberate, not a conflict
