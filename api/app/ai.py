"""The AI client: one place that talks to OpenAI, or pretends to (AI-01).

AI_MODE=mock  deterministic answers, no network, no key. Embeddings are a hashed
              bag of words, so texts that share words get close vectors and search
              can be checked without a key.
AI_MODE=live  OpenAI through the official SDK, with OPENAI_API_KEY. Without a key
              the API still starts; these calls raise Unavailable (503).

Reliability and cost (AI-04): a 20-second timeout, one retry inside the SDK,
max_completion_tokens is limited. Only the model, the duration and the token
counts are logged, never the text of a request.
"""

from __future__ import annotations

import hashlib
import json
import logging
import math
import re
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from app.config import settings
from app.errors import Unavailable

log = logging.getLogger("catalog.ai")

PROMPTS = Path(__file__).resolve().parent.parent / "prompts"
TIMEOUT_SECONDS = 20
MAX_COMPLETION_TOKENS = 600
MOCK_CHAT_MODEL = "mock-advisor"
MOCK_EMBEDDING_MODEL = "mock-hash"

_STOP = {
    "a", "an", "and", "are", "as", "at", "be", "by", "can", "do", "for", "from", "how", "i", "in",
    "is", "it", "me", "my", "of", "on", "or", "so", "that", "the", "this", "to", "want", "what",
    "which", "with", "you", "your", "about", "learn", "course", "courses", "like", "would", "some",
}  # fmt: skip


def prompt(name: str) -> str:
    """AI-03: the system instructions live in files, not in code."""
    return (PROMPTS / f"{name}.md").read_text(encoding="utf-8")


def chat_model() -> str:
    return MOCK_CHAT_MODEL if settings.ai_mode == "mock" else settings.openai_model


def embedding_model() -> str:
    """Stored next to every vector: a change of model or dimension makes old vectors outdated."""
    name = MOCK_EMBEDDING_MODEL if settings.ai_mode == "mock" else settings.openai_embedding_model
    return f"{name}:{settings.embedding_dimensions}"


# ---------------------------------------------------------------- mock


def words(text: str) -> list[str]:
    """Lower-case words without stop words; the first 6 letters stand for the word,
    so "database" and "databases" count as the same."""
    return [w[:6] for w in re.findall(r"[^\W\d_]{2,}", text.lower()) if w not in _STOP]


def mock_vector(text: str, dims: int) -> list[float]:
    vector = [0.0] * dims
    for word in words(text):
        digest = hashlib.blake2b(word.encode(), digest_size=8).digest()
        index = int.from_bytes(digest[:4], "big") % dims
        vector[index] += 1.0 if digest[4] & 1 else -1.0
    norm = math.sqrt(sum(v * v for v in vector)) or 1.0
    return [v / norm for v in vector]


def cosine(a: list[float], b: list[float]) -> float:
    return sum(x * y for x, y in zip(a, b, strict=True))


# ---------------------------------------------------------------- live


_client = None


def _openai():
    global _client
    if not settings.openai_api_key:
        raise Unavailable("ai-unavailable", "The AI assistant is not configured right now. Try again later.")
    if _client is None:
        from openai import AsyncOpenAI

        _client = AsyncOpenAI(
            api_key=settings.openai_api_key,
            base_url=settings.openai_base_url or None,
            timeout=TIMEOUT_SECONDS,
            max_retries=1,
        )
    return _client


def _sdk_errors() -> type[Exception]:
    from openai import OpenAIError

    return OpenAIError


def _unavailable(kind: str, exc: Exception) -> Unavailable:
    # the exception class only: its text may quote the request
    log.warning("ai call failed kind=%s error=%s", kind, type(exc).__name__)
    return Unavailable("ai-unavailable", "The AI assistant is not answering right now. Try again in a minute.")


@dataclass
class ChatResult:
    text: str
    model: str


async def embed(texts: list[str]) -> list[list[float]]:
    dims = settings.embedding_dimensions
    if settings.ai_mode == "mock":
        return [mock_vector(t, dims) for t in texts]
    client = _openai()
    started = time.monotonic()
    try:
        response = await client.embeddings.create(model=settings.openai_embedding_model, input=texts, dimensions=dims)
    except _sdk_errors() as exc:  # network, 429, 5xx, timeout, a wrong key
        raise _unavailable("embedding", exc) from None
    log.info(
        "ai call kind=embedding model=%s ms=%d tokens=%s",
        settings.openai_embedding_model,
        (time.monotonic() - started) * 1000,
        getattr(response.usage, "total_tokens", "?"),
    )
    vectors = [item.embedding for item in response.data]
    if len(vectors) != len(texts) or any(len(v) != dims for v in vectors):
        raise Unavailable("ai-unavailable", "The embedding model gave vectors of another size")
    return vectors


async def chat(kind: str, system: str, messages: list[dict[str, Any]], mock_answer: dict[str, Any]) -> ChatResult:
    """One chat call that must return a JSON object.

    `messages` are the application's data messages (each a JSON object, sent as a
    separate user message). In mock mode `mock_answer` is returned as the model's
    text, so it goes through exactly the same validation as a live answer.
    """
    if settings.ai_mode == "mock":
        log.info("ai call kind=%s model=%s ms=0 tokens=0", kind, MOCK_CHAT_MODEL)
        return ChatResult(json.dumps(mock_answer), MOCK_CHAT_MODEL)
    client = _openai()
    started = time.monotonic()
    try:
        response = await client.chat.completions.create(
            model=settings.openai_model,
            messages=[
                {"role": "system", "content": system},
                *({"role": "user", "content": json.dumps(m, ensure_ascii=False)} for m in messages),
            ],
            response_format={"type": "json_object"},
            max_completion_tokens=MAX_COMPLETION_TOKENS,
        )
    except _sdk_errors() as exc:
        raise _unavailable(kind, exc) from None
    usage = response.usage
    log.info(
        "ai call kind=%s model=%s ms=%d tokens_in=%s tokens_out=%s",
        kind,
        settings.openai_model,
        (time.monotonic() - started) * 1000,
        getattr(usage, "prompt_tokens", "?"),
        getattr(usage, "completion_tokens", "?"),
    )
    return ChatResult(response.choices[0].message.content or "", settings.openai_model)
