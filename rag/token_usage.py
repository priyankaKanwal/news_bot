"""Track Gemini token usage via a LangChain callback.

Attach TOKEN_TRACKER to the LLM; every finished call (streaming or not) logs
its input/output/thinking tokens and adds them to running totals.
"""

import logging
import threading

from langchain_core.callbacks import BaseCallbackHandler

logger = logging.getLogger("rag.token_usage")


def _extract_usage(response):
    """Return (input, output, thinking) tokens from an LLM result, or None."""
    usage = None
    for generations in response.generations:
        for generation in generations:
            usage = getattr(
                getattr(generation, "message", None), "usage_metadata", None
            ) or usage

    if not usage:
        return None

    return (
        usage.get("input_tokens", 0),
        usage.get("output_tokens", 0),
        (usage.get("output_token_details") or {}).get("reasoning", 0),
    )


class RequestUsage(BaseCallbackHandler):
    """Token usage for ONE chat request.

    Create one per request and pass it as
    ``chain.invoke(..., config={"callbacks": [usage]})``. It only sees calls
    made with it, so concurrent requests never mix their counts.
    """

    def __init__(self):
        self._lock = threading.Lock()
        self.calls = 0
        self.input_tokens = 0
        self.output_tokens = 0   # includes thinking tokens
        self.thinking_tokens = 0

    def on_llm_end(self, response, **kwargs):
        extracted = _extract_usage(response)
        if extracted is None:
            return
        input_tokens, output_tokens, thinking = extracted
        with self._lock:
            self.calls += 1
            self.input_tokens += input_tokens
            self.output_tokens += output_tokens
            self.thinking_tokens += thinking

    def snapshot(self) -> dict:
        with self._lock:
            return {
                "llm_calls": self.calls,
                "input_tokens": self.input_tokens,
                "output_tokens": self.output_tokens,
                "thinking_tokens": self.thinking_tokens,
                "total_tokens": self.input_tokens + self.output_tokens,
            }


class TokenUsageTracker(BaseCallbackHandler):
    """Log per-call token usage and keep cumulative totals."""

    def __init__(self):
        self._lock = threading.Lock()
        self.reset()

    def reset(self):
        with self._lock:
            self.calls = 0
            self.input_tokens = 0
            self.output_tokens = 0   # includes thinking tokens
            self.thinking_tokens = 0

    def snapshot(self) -> dict:
        with self._lock:
            return {
                "calls": self.calls,
                "input_tokens": self.input_tokens,
                "output_tokens": self.output_tokens,
                "thinking_tokens": self.thinking_tokens,
                "total_tokens": self.input_tokens + self.output_tokens,
            }

    def on_llm_end(self, response, **kwargs):
        extracted = _extract_usage(response)
        if extracted is None:
            logger.warning("Gemini call finished without usage metadata.")
            return

        input_tokens, output_tokens, thinking = extracted

        with self._lock:
            self.calls += 1
            self.input_tokens += input_tokens
            self.output_tokens += output_tokens
            self.thinking_tokens += thinking
            totals = (
                self.calls,
                self.input_tokens,
                self.output_tokens,
                self.thinking_tokens,
            )

        logger.info(
            "Gemini tokens: input=%d output=%d (thinking=%d) total=%d | "
            "cumulative: calls=%d input=%d output=%d thinking=%d",
            input_tokens,
            output_tokens,
            thinking,
            input_tokens + output_tokens,
            *totals,
        )


TOKEN_TRACKER = TokenUsageTracker()
