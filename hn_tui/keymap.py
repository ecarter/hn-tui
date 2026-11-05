"""Every shortcut in the app, and the config file that can remap them.

Keys are resolved here rather than through Textual's class-level BINDINGS so that a
user's config file is the single source of truth: the dispatcher, the on-screen hint
bar and the help screen all read this one table.
"""

from __future__ import annotations

import os
import tomllib
from dataclasses import dataclass, field
from pathlib import Path

from textual.keys import _character_to_key, key_to_character

GLOBAL = "global"
STORIES = "stories"
COMMENTS = "comments"

CONTEXT_TITLES = {
    GLOBAL: "Anywhere",
    STORIES: "Story list",
    COMMENTS: "Comments",
}

_KEY_ALIASES = {
    "esc": "escape",
    "return": "enter",
    "cr": "enter",
    "spacebar": "space",
    "pgdn": "pagedown",
    "pgup": "pageup",
    "del": "delete",
    "bs": "backspace",
}

# Textual's key_to_character has gaps ("slash" and "minus" come back empty), so the
# reverse map is built from its own forward conversion instead.
_CHAR_BY_KEY: dict[str, str] = {}
for _character in map(chr, range(33, 127)):
    _CHAR_BY_KEY.setdefault(_character_to_key(_character), _character)

_DISPLAY_OVERRIDES = {
    "escape": "esc",
    "pagedown": "pgdn",
    "pageup": "pgup",
    "shift+tab": "s-tab",
}


@dataclass(frozen=True)
class Action:
    name: str
    context: str
    description: str
    hint: str | None = None  # short label for the bottom hint bar; None keeps it out


ACTIONS: tuple[Action, ...] = (
    # Movement, available wherever there is a cursor.
    Action("cursor_down", GLOBAL, "Move down one item", "move"),
    Action("cursor_up", GLOBAL, "Move up one item"),
    Action("page_down", GLOBAL, "Move down one screen"),
    Action("page_up", GLOBAL, "Move up one screen"),
    Action("cursor_top", GLOBAL, "Jump to the first item"),
    Action("cursor_bottom", GLOBAL, "Jump to the last item"),
    # Acting on whatever the cursor is on.
    Action("open_link", GLOBAL, "Open the link in your browser", "open"),
    Action("open_hn", GLOBAL, "Open the Hacker News page in your browser"),
    Action("copy_link", GLOBAL, "Copy the link to the clipboard"),
    Action("refresh", GLOBAL, "Reload from Hacker News"),
    Action("help", GLOBAL, "Show this help", "help"),
    Action("back", GLOBAL, "Go back, or quit from the story list", "back"),
    Action("quit", GLOBAL, "Quit immediately"),
    # Story list.
    Action("open_comments", STORIES, "Read the comments", "comments"),
    Action("next_feed", STORIES, "Next feed", "feed"),
    Action("prev_feed", STORIES, "Previous feed"),
    Action("feed_top", STORIES, "Jump to the Top feed"),
    Action("feed_new", STORIES, "Jump to the New feed"),
    Action("feed_best", STORIES, "Jump to the Best feed"),
    Action("feed_ask", STORIES, "Jump to the Ask HN feed"),
    Action("feed_show", STORIES, "Jump to the Show HN feed"),
    Action("feed_jobs", STORIES, "Jump to the Jobs feed"),
    Action("search", STORIES, "Search all of Hacker News", "search"),
    Action("sort_search", STORIES, "Sort search results newest first, or by relevance again"),
    Action("load_more", STORIES, "Load the next page of stories", "more"),
    # Comments.
    Action("toggle_collapse", COMMENTS, "Collapse or expand this thread", "fold"),
    Action("collapse_all", COMMENTS, "Collapse every thread"),
    Action("expand_all", COMMENTS, "Expand every thread"),
    Action("goto_parent", COMMENTS, "Jump to the parent comment", "parent"),
    Action("next_root", COMMENTS, "Next top-level comment"),
    Action("prev_root", COMMENTS, "Previous top-level comment"),
)

ACTIONS_BY_NAME = {action.name: action for action in ACTIONS}

DEFAULT_KEYS: dict[str, tuple[str, ...]] = {
    "cursor_down": ("j", "down"),
    "cursor_up": ("k", "up"),
    "page_down": ("ctrl+f", "pagedown"),
    "page_up": ("ctrl+b", "pageup"),
    "cursor_top": ("g", "home"),
    "cursor_bottom": ("G", "end"),
    "open_link": ("o",),
    "open_hn": ("O",),
    "copy_link": ("y",),
    "refresh": ("r", "f5"),
    "help": ("?", "f1"),
    "back": ("escape", "q", "backspace"),
    "quit": ("ctrl+c", "Q"),
    "open_comments": ("enter", "c"),
    "next_feed": ("tab", "l", "right"),
    "prev_feed": ("shift+tab", "h", "left"),
    "feed_top": ("1",),
    "feed_new": ("2",),
    "feed_best": ("3",),
    "feed_ask": ("4",),
    "feed_show": ("5",),
    "feed_jobs": ("6",),
    "search": ("/", "s"),
    "sort_search": ("d",),
    "load_more": ("m",),
    "toggle_collapse": ("space", "tab"),
    "collapse_all": ("z",),
    "expand_all": ("Z",),
    "goto_parent": ("u",),
    "next_root": ("]",),
    "prev_root": ("[",),
}


def normalize_key(key: str) -> str:
    """Turn what a config file writes into the key name Textual reports.

    '?' and 'question_mark' both arrive as 'question_mark'; 'Esc' becomes 'escape';
    modifiers keep their order ('ctrl+F' -> 'ctrl+F').
    """
    key = key.strip()
    if not key:
        return ""
    if key.lower() in _KEY_ALIASES:
        return _KEY_ALIASES[key.lower()]
    if "+" in key and len(key) > 1:
        *modifiers, last = key.split("+")
        # Textual reports modified letters in lower case: ctrl+F arrives as ctrl+f.
        last = last.lower() if len(last) == 1 else normalize_key(last)
        return "+".join([m.strip().lower() for m in modifiers] + [last])
    if len(key) == 1:
        try:
            return _character_to_key(key)
        except Exception:  # noqa: BLE001 - a private helper; an odd character must not crash startup
            return key
    return key.lower()


def display_key(key: str) -> str:
    """The short label shown in the hint bar and help screen."""
    if key in _DISPLAY_OVERRIDES:
        return _DISPLAY_OVERRIDES[key]
    if "+" not in key:
        character = _CHAR_BY_KEY.get(key) or key_to_character(key)
        if character and character.isprintable() and not character.isspace():
            return character
    return key


def config_path() -> Path:
    base = os.environ.get("XDG_CONFIG_HOME")
    root = Path(base) if base else Path.home() / ".config"
    return root / "hn-tui" / "config.toml"


@dataclass
class KeyMap:
    """Action -> keys, plus the reverse lookup the dispatcher uses."""

    keys: dict[str, tuple[str, ...]] = field(default_factory=lambda: dict(DEFAULT_KEYS))
    problems: list[str] = field(default_factory=list)
    settings: dict = field(default_factory=dict)
    source: Path | None = None

    def __post_init__(self) -> None:
        # Defaults are written the way a person would type them ("?", "/"), so they go
        # through the same normalisation as anything read from a config file.
        self.keys = {name: tuple(normalize_key(k) for k in keys) for name, keys in self.keys.items()}
        self._rebuild()

    def _rebuild(self) -> None:
        self._lookup: dict[tuple[str, str], str] = {}
        for name, keys in self.keys.items():
            action = ACTIONS_BY_NAME.get(name)
            if action is None:
                continue
            for key in keys:
                slot = (action.context, key)
                if slot in self._lookup:
                    self.problems.append(
                        f"key {display_key(key)!r} is bound twice in "
                        f"{CONTEXT_TITLES[action.context].lower()}: "
                        f"{self._lookup[slot]} and {name}"
                    )
                    continue
                self._lookup[slot] = name

    def resolve(self, key: str, context: str, character: str | None = None) -> str | None:
        """The action a keypress triggers in a context, or None.

        A context-specific binding wins over a global one bound to the same key.
        """
        candidates = [key]
        if character:
            candidates.append(normalize_key(character))
        for candidate in candidates:
            for scope in (context, GLOBAL):
                action = self._lookup.get((scope, candidate))
                if action is not None:
                    return action
        return None

    def keys_for(self, action: str) -> tuple[str, ...]:
        return self.keys.get(action, ())

    def display_for(self, action: str) -> str:
        return "/".join(display_key(key) for key in self.keys_for(action))

    def hint_items(self, context: str) -> list[tuple[str, str]]:
        """(key, label) pairs for the bottom reminder, first key of each hinted action."""
        items: list[tuple[str, str]] = []
        for action in ACTIONS:
            if action.hint is None or action.context not in (GLOBAL, context):
                continue
            keys = self.keys_for(action.name)
            if keys:
                items.append((display_key(keys[0]), action.hint))
        return items

    def hint_bar(self, context: str) -> str:
        """The one-line reminder shown at the bottom of a screen, as plain text."""
        return "  ".join(f"{key} {label}" for key, label in self.hint_items(context))

    @classmethod
    def load(cls, path: Path | None = None) -> KeyMap:
        """Read the user's config, falling back to the defaults for anything absent."""
        path = path or config_path()
        keymap = cls()
        keymap.source = path
        if not path.exists():
            return keymap
        try:
            data = tomllib.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            keymap.problems.append(f"{path}: {exc}")
            return keymap
        keymap.apply(data.get("keys") or {})
        settings = data.get("settings")
        if isinstance(settings, dict):
            keymap.settings = settings
        return keymap

    def apply(self, overrides: dict) -> None:
        """Merge a `[keys]` table over the defaults, recording anything unusable."""
        for name, value in overrides.items():
            if name not in ACTIONS_BY_NAME:
                self.problems.append(f"unknown action {name!r} in [keys]")
                continue
            if isinstance(value, str):
                value = [value]
            if not isinstance(value, list) or not all(isinstance(v, str) for v in value):
                self.problems.append(f"{name}: expected a key or a list of keys")
                continue
            normalized = tuple(normalize_key(v) for v in value if v.strip())
            self.keys[name] = normalized
        self._rebuild()
