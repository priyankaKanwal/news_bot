from datetime import datetime, timezone

from ingestion.cleaner import (
    canonical_url,
    clean_article,
    clean_text,
    parse_published_at,
)


def _article(**overrides):
    article = {
        "title": "Title",
        "content": "<p>Body</p>",
        "url": "https://example.com/story",
        "published_at": "Tue, 01 Dec 2026 10:00:00 GMT",
        "publisher": "Example",
        "category": "World News",
        "guid": "guid-1",
        "author": None,
        "image_url": None,
    }
    article.update(overrides)
    return article


def test_clean_text_strips_markup_entities_and_whitespace():
    assert clean_text("<p>Hello&nbsp;<b>world</b>\n\n &amp; more</p>") == "Hello world & more"


def test_canonical_url_drops_tracking_params_fragment_and_trailing_slash():
    url = "HTTPS://Example.com/a/b/?utm_source=x&id=7&fbclid=y#top"
    assert canonical_url(url) == "https://example.com/a/b?id=7"


def test_canonical_url_rejects_non_http_and_bad_ports():
    assert canonical_url("ftp://example.com/file") is None
    assert canonical_url("https://example.com:notaport/") is None
    assert canonical_url("not a url") is None


def test_parse_published_at_handles_rfc822_iso_and_naive_dates():
    expected = datetime(2026, 12, 1, 10, 0, tzinfo=timezone.utc)
    assert parse_published_at("Tue, 01 Dec 2026 10:00:00 GMT") == expected
    assert parse_published_at("2026-12-01T15:30:00+05:30") == expected
    assert parse_published_at("2026-12-01T10:00:00") == expected
    assert parse_published_at("yesterday") is None
    assert parse_published_at(None) is None


def test_clean_article_reports_skip_reasons():
    assert clean_article(_article(title="  ")) == (None, "missing title")
    assert clean_article(_article(url="mailto:a@b.c")) == (None, "missing or invalid url")
    assert clean_article(_article(published_at="soon")) == (None, "missing or invalid date")


def test_clean_article_uses_title_when_content_is_empty_and_stable_id():
    first, reason = clean_article(_article(content=""))
    second, _ = clean_article(_article(url="https://example.com/story/?utm_medium=rss"))
    assert reason is None
    assert first["content"] == "Title"
    assert first["article_id"] == second["article_id"]
