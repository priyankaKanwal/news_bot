from types import SimpleNamespace
from uuid import uuid4

import pytest
from langchain_core.documents import Document

from backend.schemas.chat import ChatRequest
from backend.services import chat_service
from rag import answer_generator
from rag.answer_generator import _cited_results


def _result(article_id, score):
    return (
        Document(
            page_content=article_id,
            metadata={"article_id": article_id, "title": article_id, "article_url": f"https://x/{article_id}"},
        ),
        score,
    )


def test_sources_keep_the_label_the_answer_cites():
    results = [_result("a", 0.9), _result("b", 0.8), _result("c", 0.7)]
    kept = _cited_results("First [2]. Second [3].", results)
    sources = chat_service._sources_from_results(kept)
    assert [(s["ref"], s["title"]) for s in sources] == [(2, "b"), (3, "c")]


@pytest.fixture
def stream_setup(monkeypatch):
    """Run stream_chat_response with fake DB writes and a scripted stream."""
    conversation_id = uuid4()
    saved = []

    monkeypatch.setattr(
        chat_service, "_get_or_create_conversation",
        lambda request, db: SimpleNamespace(id=conversation_id),
    )
    monkeypatch.setattr(chat_service, "_save_user_message", lambda *args: None)
    monkeypatch.setattr(
        chat_service, "_save_assistant_message_in_new_session",
        lambda cid, answer, sources: saved.append((cid, answer, sources)),
    )

    def start(script):
        def fake_stream(question, top_k, usage):
            for item in script:
                if isinstance(item, Exception):
                    raise item
                yield item

        monkeypatch.setattr(chat_service, "stream_answer", fake_stream)
        _, events = chat_service.stream_chat_response(ChatRequest(question="What happened?"), db=None)
        return events

    return conversation_id, saved, start


def test_completed_stream_saves_answer_once(stream_setup):
    conversation_id, saved, start = stream_setup
    events = list(start([
        {"type": "token", "text": "Hi [1]"},
        {"type": "done", "answer": "Hi [1]", "results": [_result("a", 0.9)]},
    ]))
    assert events[-1]["type"] == "done"
    assert len(saved) == 1 and saved[0][1] == "Hi [1]"


def test_client_disconnect_saves_partial_answer(stream_setup):
    _, saved, start = stream_setup
    events = start([
        {"type": "token", "text": "Partial"},
        {"type": "token", "text": " answer"},
        {"type": "done", "answer": "Partial answer", "results": []},
    ])
    next(events)
    events.close()  # what Starlette does when the client goes away
    assert saved == [(saved[0][0], f"Partial\n\n{chat_service.INTERRUPTED_NOTE}", [])]


def test_generation_error_saves_interruption_note(stream_setup):
    _, saved, start = stream_setup
    events = list(start([RuntimeError("LLM down")]))
    assert events == [{"type": "error", "message": "Could not generate an answer. Please try again."}]
    assert saved[0][1] == chat_service.INTERRUPTED_NOTE


def test_missing_google_key_fails_on_use_not_import(monkeypatch):
    monkeypatch.setattr(answer_generator, "GOOGLE_API_KEY", "")
    answer_generator.get_llm.cache_clear()
    try:
        with pytest.raises(ValueError, match="GOOGLE_API_KEY"):
            answer_generator.get_llm()
    finally:
        answer_generator.get_llm.cache_clear()
