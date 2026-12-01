"""Command line entry point: open the reader, or print a feed and quit."""

from __future__ import annotations

import argparse
import asyncio
import sys
from pathlib import Path

from rich.console import Console

from .api import FEED_ORDER, HNClient, HNError
from .keymap import (
    ACTIONS,
    COMMENTS,
    CONTEXT_TITLES,
    DEFAULT_KEYS,
    GLOBAL,
    STORIES,
    KeyMap,
    config_path,
    display_key,
)
from .render import story_row

# Shells report a program stopped by Ctrl+C as 128 + SIGINT.
INTERRUPTED = 130


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="hn",
        description="A keyboard-driven Hacker News reader for the terminal.",
        epilog="With no arguments, opens the reader on the top stories. Press ? inside for keys.",
    )
    parser.add_argument(
        "feed",
        nargs="?",
        default="top",
        choices=FEED_ORDER,
        help="which feed to open (default: top)",
    )
    parser.add_argument("-s", "--search", metavar="QUERY", help="open on search results")
    parser.add_argument(
        "--by-date",
        action="store_true",
        help="sort search results newest first instead of by relevance",
    )
    parser.add_argument("-v", "--view", type=int, metavar="ID", help="open one story's comments")
    parser.add_argument(
        "-p",
        "--print",
        dest="print_only",
        action="store_true",
        help="print the feed to stdout and exit instead of opening the reader",
    )
    parser.add_argument(
        "-n", "--limit", type=int, default=10, metavar="N", help="how many to print (default: 10)"
    )
    parser.add_argument("-c", "--config", type=Path, help="path to a config file")
    parser.add_argument("--keys", action="store_true", help="print the shortcut table and exit")
    parser.add_argument(
        "--write-config",
        action="store_true",
        help="write a starter config file listing every remappable action",
    )
    return parser


def starter_config() -> str:
    lines = [
        "# hn-tui configuration.",
        "# Every shortcut below is a default; uncomment a line to remap it.",
        "# A value is one key or a list of keys: \"n\" or [\"n\", \"down\"].",
        "",
        "[settings]",
        '# feed = "top"        # top, new, best, ask, show, jobs',
        "# page_size = 30      # stories fetched per page",
        "# max_comments = 400  # ceiling on comments loaded per thread",
        "",
        "[keys]",
    ]
    for context in (GLOBAL, STORIES, COMMENTS):
        lines.append(f"# --- {CONTEXT_TITLES[context]} ---")
        for action in ACTIONS:
            if action.context != context:
                continue
            keys = ", ".join(f'"{key}"' for key in DEFAULT_KEYS.get(action.name, ()))
            lines.append(f"# {action.name} = [{keys}]  # {action.description}")
        lines.append("")
    return "\n".join(lines)


def write_config(path: Path, console: Console) -> int:
    if path.exists():
        console.print(f"[yellow]{path} already exists; leaving it alone.[/]")
        return 1
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(starter_config(), encoding="utf-8")
    except OSError as exc:
        console.print(f"[red]Could not write {path}: {exc}[/]")
        return 1
    console.print(f"Wrote {path}")
    return 0


def print_keys(keymap: KeyMap, console: Console) -> None:
    for context in (GLOBAL, STORIES, COMMENTS):
        console.print(f"[bold underline]{CONTEXT_TITLES[context]}[/]")
        for action in ACTIONS:
            if action.context != context:
                continue
            keys = ", ".join(display_key(key) for key in keymap.keys_for(action.name)) or "(unbound)"
            console.print(f"  [cyan]{keys:<18}[/]{action.description}")
        console.print()
    console.print(f"[dim]Config file: {keymap.source} "
                  f"({'present' if keymap.source and keymap.source.exists() else 'not created yet'})[/]")
    for problem in keymap.problems:
        console.print(f"[red]  {problem}[/]")


async def print_feed(
    feed: str, limit: int, search: str | None, console: Console, by_date: bool = False
) -> int:
    async with HNClient() as client:
        try:
            if search:
                items = await client.search(search, limit=limit, by_date=by_date)
            else:
                ids = await client.feed_ids(feed)
                items = await client.items(ids[:limit])
        except HNError as exc:
            console.print(f"[red]{exc}[/]")
            return 1
    for position, item in enumerate(items, 1):
        console.print(story_row(position, item))
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    console = Console()

    path = args.config or config_path()
    if args.write_config:
        return write_config(path, console)

    keymap = KeyMap.load(path)
    if args.keys:
        print_keys(keymap, console)
        return 0

    try:
        if args.print_only:
            return asyncio.run(
                print_feed(args.feed, args.limit, args.search, console, by_date=args.by_date)
            )

        from .app import HNApp  # imported late so --print and --keys stay fast

        app = HNApp(
            keymap=keymap,
            feed=args.feed,
            search=args.search,
            search_by_date=args.by_date,
            story_id=args.view,
        )
        app.run()
    except KeyboardInterrupt:
        # Inside the reader, Ctrl+C is an ordinary key the keymap handles. It only
        # arrives as a signal outside that window, while the app is starting up or
        # handing the terminal back, and a stack trace is no way to answer it.
        return INTERRUPTED
    return 0


if __name__ == "__main__":
    sys.exit(main())
