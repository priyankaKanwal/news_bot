from datetime import datetime, timedelta, timezone

from ingestion.deduplicator import deduplicate_articles, detect_near_duplicates

NOW = datetime(2026, 12, 4, tzinfo=timezone.utc)


def _article(article_id, url, title="Title", content="Body", guid=None, publisher="Pub", published_at=NOW):
    return {
        "article_id": article_id,
        "url": url,
        "title": title,
        "content": content,
        "guid": guid,
        "publisher": publisher,
        "published_at": published_at,
    }


def test_deduplicate_by_known_id_url_guid_and_content():
    articles = [
        _article("1", "https://a/1", title="One"),
        _article("known", "https://a/k", title="Known"),
        _article("2", "https://a/1", title="Same URL"),
        _article("3", "https://a/3", title="Guid A", guid="g"),
        _article("4", "https://a/4", title="Guid B", guid="g"),
        _article("5", "https://a/5", title="One!!"),  # same normalized text as #1
    ]
    unique, removed = deduplicate_articles(articles, known_article_ids={"known"})
    assert [a["article_id"] for a in unique] == ["1", "3"]
    assert removed == 4


def test_same_guid_from_different_publishers_is_not_a_duplicate():
    articles = [
        _article("1", "https://a/1", title="A", guid="g", publisher="X"),
        _article("2", "https://a/2", title="B", guid="g", publisher="Y"),
    ]
    unique, removed = deduplicate_articles(articles)
    assert len(unique) == 2 and removed == 0


class FakeEmbeddings:
    """Embeds text by keyword so similarity is predictable."""

    def embed_documents(self, texts):
        return [[1.0, 0.0] if "rocket" in text else [0.0, 1.0] for text in texts]


def test_detect_near_duplicates_respects_threshold_and_time_window():
    articles = [
        _article("1", "u1", title="Rocket launch"),
        _article("2", "u2", title="Rocket launch reworded"),
        _article("3", "u3", title="Election result"),
        _article("4", "u4", title="Rocket again", published_at=NOW - timedelta(days=10)),
    ]
    kept, removed = detect_near_duplicates(articles, FakeEmbeddings(), threshold=0.88)
    assert [a["article_id"] for a in kept] == ["1", "3", "4"]
    assert removed == 1


def test_detect_near_duplicates_uses_stored_vectors_for_known_articles():
    known = [{"title": "x", "content": "y", "vector": [1.0, 0.0], "published_at": NOW}]
    kept, removed = detect_near_duplicates(
        [_article("1", "u1", title="Rocket")], FakeEmbeddings(), known_articles=known
    )
    assert kept == [] and removed == 1
