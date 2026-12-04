import logging
from collections.abc import Iterator
from datetime import datetime, timezone
from uuid import UUID

from sqlalchemy.orm import Session

from backend.db.models import ChatMessage, Conversation
from backend.db.postgres import SessionLocal
from backend.schemas.chat import ChatRequest
from rag.answer_generator import generate_answer, stream_answer
from rag.token_usage import RequestUsage

logger = logging.getLogger(__name__)

# Saved after any partial answer when the stream stops early, so the stored
# conversation never ends with an unanswered question.
INTERRUPTED_NOTE = "(The answer was interrupted before it finished.)"


class ConversationNotFoundError(Exception):
    pass


class ChatGenerationError(Exception):
    def __init__(self, conversation_id: UUID):
        super().__init__("Could not generate an answer.")
        self.conversation_id = conversation_id


def _get_or_create_conversation(
    request: ChatRequest,
    db: Session,
) -> Conversation:
    if request.conversation_id is not None:
        conversation = db.get(Conversation, request.conversation_id)
        if conversation is None:
            raise ConversationNotFoundError
        return conversation

    title = request.question.strip()
    if len(title) > 117:
        title = title[:117].rstrip() + "..."
    conversation = Conversation(title=title)
    db.add(conversation)
    db.flush()
    return conversation

#saves the user's Question in the database
def _save_user_message(conversation: Conversation, question: str, db: Session) -> None:
    db.add(
        ChatMessage(
            conversation_id=conversation.id,
            role="user",
            content=question,
        )
    )
    conversation.updated_at = datetime.now(timezone.utc)
    db.commit()

#Saves the assistant answer
def _save_assistant_message(
    conversation_id: UUID,
    answer: str,
    sources: list[dict],
    db: Session,
) -> None:
    db.add(
        ChatMessage(
            conversation_id=conversation_id,
            role="assistant",
            content=answer,
            sources=sources,
        )
    )
    conversation = db.get(Conversation, conversation_id)
    if conversation is not None:
        conversation.updated_at = datetime.now(timezone.utc)
    db.commit()


def _save_assistant_message_in_new_session(
    conversation_id: UUID,
    answer: str,
    sources: list[dict],
) -> None:
    """Save from a streaming generator, which outlives the request's session."""
    with SessionLocal() as db:
        _save_assistant_message(conversation_id, answer, sources, db)


def _sources_from_results(results) -> list[dict]:
    """Return one source per article, ordered by its [number] label.

    "ref" is the label the answer cites, so the frontend can match [n] to its
    source even after uncited articles are dropped.
    """
    articles = {}
    for document, score in results:
        meta = document.metadata
        key = meta.get("article_id") or meta.get("article_url") or meta.get("title")
        if key not in articles or score > articles[key]["score"]:
            articles[key] = {
                "ref": meta.get("ref"),
                "title": meta.get("title", "Untitled"),
                "publisher": meta.get("publisher", "Unknown"),
                "published_at": meta.get("published_at"),
                "url": meta.get("article_url"),
                "score": float(score),
            }
    return sorted(
        articles.values(),
        key=lambda source: (source["ref"] is None, source["ref"] or 0, -source["score"]),
    )


def create_chat_response(request: ChatRequest, db: Session) -> dict:
    conversation = _get_or_create_conversation(request, db)
    _save_user_message(conversation, request.question, db)

    usage = RequestUsage()
    try:
        answer, results = generate_answer(
            request.question, top_k=7, usage=usage
        )
    except Exception as error:
        logger.exception("Chat answer generation failed.")
        raise ChatGenerationError(conversation.id) from error

    sources = _sources_from_results(results)
    _save_assistant_message(conversation.id, answer, sources, db)
    token_usage = usage.snapshot()
    logger.info("Chat request token usage: %s", token_usage)
    return {
        "conversation_id": conversation.id,
        "answer": answer,
        "sources": sources,
        "usage": token_usage,
    }


def stream_chat_response(
    request: ChatRequest,
    db: Session,
) -> tuple[UUID, Iterator[dict]]:
    conversation = _get_or_create_conversation(request, db)
    _save_user_message(conversation, request.question, db)
    conversation_id = conversation.id

    def events() -> Iterator[dict]:
        usage = RequestUsage()
        partial: list[str] = []
        saved = False
        try:
            for event in stream_answer(
                request.question, top_k=7, usage=usage
            ):
                if event["type"] == "token":
                    partial.append(event["text"])
                elif event["type"] == "done":
                    sources = _sources_from_results(event["results"])
                    event = {
                        "type": "done",
                        "answer": event["answer"],
                        "sources": sources,
                        "usage": usage.snapshot(),
                    }
                    logger.info(
                        "Chat request token usage: %s", event["usage"]
                    )
                    _save_assistant_message_in_new_session(
                        conversation_id,
                        event["answer"],
                        sources,
                    )
                    saved = True
                yield event
        except Exception:
            logger.exception("Streaming chat answer generation failed.")
            yield {
                "type": "error",
                "message": "Could not generate an answer. Please try again.",
            }
        finally:
            # Runs on errors and when the client disconnects mid-stream
            # (the generator is closed with GeneratorExit).
            if not saved:
                text = "".join(partial).strip()
                note = f"{text}\n\n{INTERRUPTED_NOTE}" if text else INTERRUPTED_NOTE
                try:
                    _save_assistant_message_in_new_session(conversation_id, note, [])
                except Exception:
                    logger.exception("Could not save the interrupted answer.")

    return conversation_id, events()
