import time

import pytest

from hn_tui.textfmt import domain_of, html_to_text, plural, relative_time


def test_relative_time_scales():
    now = 1_000_000
    assert relative_time(now - 1, now) == "1 second ago"
    assert relative_time(now - 120, now) == "2 minutes ago"
    assert relative_time(now - 7200, now) == "2 hours ago"
    assert relative_time(now - 86400 * 3, now) == "3 days ago"
    assert relative_time(now - 86400 * 40, now) == "1 month ago"
    assert relative_time(now - 86400 * 400, now) == "1 year ago"


def test_relative_time_handles_missing_and_future_stamps():
    assert relative_time(0) == ""
    assert relative_time(int(time.time()) + 500) == "0 seconds ago"


@pytest.mark.parametrize(
    "url,expected",
    [
        ("https://www.GitHub.com/a/b", "github.com"),
        ("http://example.org", "example.org"),
        ("", ""),
        ("not a url", ""),
    ],
)
def test_domain_of(url, expected):
    assert domain_of(url) == expected


def test_html_to_text_unescapes_and_paragraphs():
    text, links = html_to_text("A &amp; B<p>second para")
    assert text == "A & B\n\nsecond para"
    assert links == []


def test_html_to_text_keeps_link_text_and_collects_hrefs():
    text, links = html_to_text('see <a href="https://ex.com/page" rel="nofollow">the page</a>')
    assert text == "see the page"
    assert links == ["https://ex.com/page"]


def test_html_to_text_expands_hn_truncated_link_text():
    text, links = html_to_text('<a href="https://ex.com/very/long/path">https://ex.com/ver...</a>')
    assert text == "https://ex.com/very/long/path"
    assert links == ["https://ex.com/very/long/path"]


def test_html_to_text_on_empty_input():
    assert html_to_text("") == ("", [])


def test_plural():
    assert plural(1, "point") == "1 point"
    assert plural(0, "point") == "0 points"
