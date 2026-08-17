"""OpenRouter via OpenAI-compatible client: chat, embeddings, usage helpers."""

from __future__ import annotations

from typing import Any, Sequence

from openai import OpenAI
from openai.types.chat import ChatCompletion

from config import Settings, get_settings


def get_openrouter_client(settings: Settings | None = None) -> OpenAI:
    s = settings or get_settings()
    return OpenAI(
        api_key=s.openrouter_api_key,
        base_url=s.openrouter_base_url,
    )


def chat(
    messages: Sequence[dict[str, str]],
    *,
    model: str,
    settings: Settings | None = None,
    temperature: float = 0.7,
    max_tokens: int | None = None,
) -> ChatCompletion:
    """Run a chat completion on OpenRouter."""
    client = get_openrouter_client(settings)
    kwargs: dict[str, Any] = {
        "model": model,
        "messages": list(messages),
        "temperature": temperature,
    }
    if max_tokens is not None:
        kwargs["max_tokens"] = max_tokens
    return client.chat.completions.create(**kwargs)


def embed(
    text: str,
    *,
    model: str | None = None,
    settings: Settings | None = None,
) -> list[float]:
    """Return embedding vector for a single input string."""
    s = settings or get_settings()
    m = model or s.model_embedding
    client = get_openrouter_client(s)
    response = client.embeddings.create(model=m, input=text)
    if not response.data:
        raise RuntimeError("OpenRouter embedding returned no data")
    return list(response.data[0].embedding)


def to_usage_dict(
    completion: ChatCompletion,
    model_label: str,
) -> dict[str, int | str]:
    """Map OpenAI-style usage to benchmark token_usage shape."""
    u = completion.usage
    if u is None:
        return {
            "prompt_tokens": 0,
            "completion_tokens": 0,
            "total_tokens": 0,
            "model": model_label,
        }
    total = u.total_tokens
    if total is None:
        total = (u.prompt_tokens or 0) + (u.completion_tokens or 0)
    return {
        "prompt_tokens": u.prompt_tokens or 0,
        "completion_tokens": u.completion_tokens or 0,
        "total_tokens": total,
        "model": model_label,
    }
