from datetime import datetime, timedelta, timezone

import pytest

from ingestion.date_filter import filter_articles, is_within_window

NOW = datetime(2026, 12, 4, 12, 0, tzinfo=timezone.utc)


def test_is_within_window_bounds():
    assert is_within_window(NOW - timedelta(days=29), NOW)
    assert not is_within_window(NOW - timedelta(days=31), NOW)
    assert is_within_window(NOW + timedelta(hours=12), NOW)
    assert not is_within_window(NOW + timedelta(days=2), NOW)


def test_is_within_window_rejects_naive_datetimes():
    with pytest.raises(ValueError):
        is_within_window(datetime(2026, 12, 1), NOW)


def test_filter_articles_counts_skipped_reasons():
    articles = [
        {"published_at": NOW - timedelta(days=1)},
        {"published_at": NOW - timedelta(days=40)},
        {"published_at": NOW + timedelta(days=3)},
    ]
    kept, skipped = filter_articles(articles, NOW)
    assert kept == [articles[0]]
    assert skipped == {"older than 30 days": 1, "published in the future": 1}
