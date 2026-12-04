import logging
from contextlib import asynccontextmanager

from fastapi import APIRouter, FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend.api.routes import articles, chat, conversations, health, ingestion
from backend.core.config import CORS_ORIGINS
from backend.core.logging import configure_logging
from backend.db.models import Article, ChatMessage, Conversation
from backend.db.postgres import Base, engine
from rag.answer_generator import get_reranker
from rag.config import GOOGLE_API_KEY, JINA_API_KEY, USE_RERANKER

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    Base.metadata.create_all(bind=engine)

    # Warn instead of failing so /health and the article endpoints still work.
    for name, value in (("GOOGLE_API_KEY", GOOGLE_API_KEY), ("JINA_API_KEY", JINA_API_KEY)):
        if not value:
            logger.warning("%s is not set; chat requests will fail.", name)

    # Load the reranker now so the first chat request is not slowed by it.
    if USE_RERANKER:
        try:
            get_reranker()
        except Exception:
            logger.exception("Could not load the reranker; it will be retried on first use.")

    yield


configure_logging()

app = FastAPI(
    title="AI News Intelligence API",
    description="Backend APIs for our RAG chatbot",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["X-Conversation-ID"],
)

api_router = APIRouter()
api_router.include_router(health.router)
api_router.include_router(articles.router)
api_router.include_router(ingestion.router)
api_router.include_router(conversations.router)
api_router.include_router(chat.router)
app.include_router(api_router, prefix="/api")
