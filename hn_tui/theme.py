"""The palette, in one place. app.tcss repeats these values as $variables.

Hierarchy comes from brightness and weight, since a terminal has one font size:
titles are bright and bold, everything about a title is one quiet tone.
"""

TEXT = "#e6e4e1"
TITLE = f"bold {TEXT}"
READ = "#6b6f76"  # a story already opened
META = "#7c8189"  # points, author, age, comment count: all one tone
FAINT = "#50555d"  # separators, ranks, inactive tabs
ACCENT = "#c98a5e"  # used sparingly: the Y mark, nothing else
KEY = "#9fb4cc"  # key names in the hint bar and help
BUSY = "#c9b27c"
AUTHOR = "bold #b8bdc5"
