import tomllib

import pytest

from hn_tui.cli import build_parser, starter_config, write_config
from hn_tui.keymap import DEFAULT_KEYS, KeyMap, normalize_key


def uncomment(text: str) -> str:
    """Strip the leading '# ' from every setting line, leaving section comments."""
    lines = []
    for line in text.splitlines():
        stripped = line.removeprefix("# ")
        lines.append(stripped if " = " in stripped else line)
    return "\n".join(lines)


def test_the_starter_config_is_valid_toml_and_changes_nothing_as_written():
    data = tomllib.loads(starter_config())
    assert data == {"settings": {}, "keys": {}}


def test_every_line_of_the_starter_config_is_a_real_binding():
    """Uncommenting the whole file has to reproduce the defaults exactly."""
    keymap = KeyMap()
    keymap.apply(tomllib.loads(uncomment(starter_config()))["keys"])
    assert keymap.problems == []
    expected = {name: tuple(normalize_key(k) for k in keys) for name, keys in DEFAULT_KEYS.items()}
    assert keymap.keys == expected


def test_the_starter_config_covers_every_action():
    listed = set(tomllib.loads(uncomment(starter_config()))["keys"])
    assert listed == set(DEFAULT_KEYS)


def test_the_starter_settings_are_the_documented_ones():
    settings = tomllib.loads(uncomment(starter_config()))["settings"]
    assert set(settings) == {"feed", "page_size", "max_comments"}


def test_write_config_refuses_to_clobber(tmp_path, capsys):
    from rich.console import Console

    path = tmp_path / "config.toml"
    console = Console()
    assert write_config(path, console) == 0
    before = path.read_text()
    assert write_config(path, console) == 1
    assert path.read_text() == before


@pytest.mark.parametrize(
    "argv,expected",
    [
        ([], {"feed": "top", "print_only": False}),
        (["ask"], {"feed": "ask"}),
        (["-p", "best", "-n", "20"], {"feed": "best", "print_only": True, "limit": 20}),
        (["-s", "zig"], {"search": "zig"}),
        (["-s", "zig"], {"by_date": False}),
        (["-s", "zig", "--by-date"], {"search": "zig", "by_date": True}),
        (["-v", "42371401"], {"view": 42371401}),
        (["--keys"], {"keys": True}),
    ],
)
def test_the_documented_invocations_parse(argv, expected):
    args = build_parser().parse_args(argv)
    for field, value in expected.items():
        assert getattr(args, field) == value


def test_an_unknown_feed_is_rejected():
    with pytest.raises(SystemExit):
        build_parser().parse_args(["nonsense"])


def test_ctrl_c_exits_quietly_instead_of_raising(monkeypatch, capsys):
    """A signal during startup or teardown must not print a traceback at the user."""
    import hn_tui.app as app_module
    from hn_tui import cli

    def interrupt(self):
        raise KeyboardInterrupt

    monkeypatch.setattr(app_module.HNApp, "run", interrupt)
    assert cli.main([]) == 130  # the conventional exit code for interrupted by Ctrl+C
    assert "Traceback" not in capsys.readouterr().err


def test_ctrl_c_during_print_mode_exits_quietly(monkeypatch):
    from hn_tui import cli

    def interrupt(coro, *args, **kwargs):
        coro.close()  # the real asyncio.run would have consumed it
        raise KeyboardInterrupt

    monkeypatch.setattr(cli.asyncio, "run", interrupt)
    assert cli.main(["-p"]) == 130
