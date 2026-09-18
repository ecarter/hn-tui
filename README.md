# hn-tui

A keyboard-driven Hacker News reader for the terminal.

Like [haxor-news](https://github.com/donnemartin/haxor-news), but it is a full-screen
reader rather than a set of commands: you move with `j`/`k`, open comments with `Enter`,
fold a thread with `Space`, and switch feeds with `Tab` or `1`-`6`. **Every shortcut can
be remapped** from a config file, and the on-screen hint bar and help screen are generated
from your bindings, so they can never disagree with what the keys actually do.

```
  Y    Top     New     Best     Ask     Show     Jobs

    1  Cloudflare Quick Tunnels   try.cloudflare.com
       181 points  ·  jcbhmr  ·  2 hours ago  ·  84 comments

    2  An Empirical Study of Harness Design for Coding Agents   arxiv.org
       156 points  ·  wek  ·  3 hours ago  ·  33 comments
                                                                    2/30
  j move    o open    ? help    esc back    enter comments    / search
```

Titles are bright and bold; everything about a title sits in one quiet tone beneath it.

## Install

Needs Python 3.11 or newer.

```sh
uv tool install hn-tui      # or: pipx install hn-tui
hn
```

From a checkout:

```sh
uv venv && uv pip install -e ".[dev]"
.venv/bin/hn
```

## Use

```sh
hn                 # the reader, on the top stories
hn ask             # open on a feed: top, new, best, ask, show, jobs
hn -s "zig"        # open on search results
hn -v 42371401     # open one story's comments
hn -p best -n 20   # print 20 stories and exit, for piping
hn --keys          # print the shortcut table
hn --write-config  # write a starter config listing every remappable action
```

## Keys

Movement and the actions below work in both the story list and a comment thread.

| Key | Does |
| --- | --- |
| `j` `k` / `↓` `↑` | Move down / up |
| `ctrl+f` `ctrl+b` | Move a screen down / up |
| `g` `G` | First / last item |
| `o` | Open the link in your browser |
| `O` | Open the Hacker News page |
| `y` | Copy the link to the clipboard |
| `r` | Reload from Hacker News |
| `?` | Help, listing your current bindings |
| `Esc` `q` | Back, or quit from the story list |

In the story list:

| Key | Does |
| --- | --- |
| `Enter` `c` | Read the comments |
| `Tab` `shift+Tab` | Next / previous feed |
| `1`-`6` | Jump to Top, New, Best, Ask, Show, Jobs |
| `/` `s` | Search all of Hacker News |
| `m` | Load the next page |

In a comment thread:

| Key | Does |
| --- | --- |
| `Space` `Tab` | Fold or unfold this thread |
| `z` `Z` | Fold / unfold everything |
| `u` | Jump to the parent comment |
| `]` `[` | Next / previous top-level comment |

Folding a comment that has no replies folds its parent instead, so you can always
collapse your way back out of a thread with one key.

## Remapping

`hn --write-config` writes `~/.config/hn-tui/config.toml` with every action listed and
commented out. Uncomment what you want to change:

```toml
[settings]
feed = "best"        # which feed to open on
page_size = 30       # stories fetched per page
max_comments = 400   # ceiling on comments loaded per thread

[keys]
cursor_down = ["n", "down"]   # one key, or a list of them
cursor_up = ["p", "up"]
open_comments = "Enter"
search = "*"
```

Keys can be written the way you would type them (`"?"`, `"/"`, `"Esc"`) or by their
Textual name (`"question_mark"`, `"slash"`, `"escape"`). Action names are the ones
`hn --keys` prints.

Bindings are scoped: an action listed under **Comments** only fires in a thread, so
you can reuse a key there that means something else in the story list. If you bind the
same key to two actions in the same scope, the reader says so on startup and in the
help screen instead of silently picking one.

## How it talks to Hacker News

Feeds and items come from the [official Firebase API](https://github.com/HackerNews/API);
search goes through [Algolia's HN index](https://hn.algolia.com/api). No account, no key,
nothing is sent anywhere else. Items are cached for the session; the ids you have opened
are remembered in `~/.local/state/hn-tui/visited.json` so read stories show dimmed.

## Development

```sh
uv pip install -e ".[dev]"
.venv/bin/python -m pytest      # 84 tests, offline against a fake HN
.venv/bin/ruff check .
```

The tests drive the real app through its keyboard with Textual's pilot, so a broken
shortcut, a fold that stops hiding replies, or a remap that fails to take effect all
turn the suite red.

## License

MIT.
