from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class ChatRequest(BaseModel):
    """Chat request payload."""

    question: str = Field(..., min_length=3, max_length=500)
    conversation_id: UUID | None = None


class Source(BaseModel):
    """News source returned with an answer."""

    # The [number] label the answer cites. None for messages saved before
    # labels were stored; those match citations by list position.
    ref: int | None = None
    title: str
    publisher: str
    published_at: str | None = None 
    url: str | None = None
    score: float


class TokenUsage(BaseModel):
    """Gemini tokens spent answering one request."""

    llm_calls: int
    input_tokens: int
    output_tokens: int
    thinking_tokens: int
    total_tokens: int


class ChatResponse(BaseModel):
    """Chat response payload."""

    conversation_id: UUID
    answer: str
    sources: list[Source]
    usage: TokenUsage | None = None


class StoredMessage(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    role: Literal["user", "assistant"]
    content: str
    sources: list[Source]
    created_at: datetime


class ConversationSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    title: str
    created_at: datetime
    updated_at: datetime


class ConversationDetail(ConversationSummary):
    messages: list[StoredMessage]
