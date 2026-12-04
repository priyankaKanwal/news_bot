from langchain_core.documents import Document

from rag.answer_generator import _cited_results, _source_ids, requested_count
from rag.config import RERANK_TOP_N


def _result(article_id, score):
    return (Document(page_content=article_id, metadata={"article_id": article_id}), score)


def test_requested_count_parses_digits_and_words_and_caps():
    assert requested_count("top 5 tech stories") == 5
    assert requested_count("give me three headlines") == 3
    assert requested_count("top 50 news") == 10
    assert requested_count("what happened in markets?") == RERANK_TOP_N


def test_source_ids_number_articles_by_best_score():
    results = [_result("a", 0.5), _result("b", 0.9), _result("a", 0.95), _result("c", 0.7)]
    assert _source_ids(results) == {"a": 1, "b": 2, "c": 3}


def test_cited_results_keeps_only_cited_articles():
    results = [_result("a", 0.9), _result("b", 0.8), _result("c", 0.7)]
    kept = _cited_results("Fact one [2]. Fact two [3].", results)
    assert [doc.metadata["article_id"] for doc, _ in kept] == ["b", "c"]


def test_cited_results_falls_back_to_all_without_citations():
    results = [_result("a", 0.9), _result("b", 0.8)]
    assert _cited_results("No citations here.", results) == results
