"""
Wraps the Groq API (OpenAI-compatible chat completions endpoint) via httpx.AsyncClient.
"""

import time

import httpx

from app.config import settings

import json
from typing import AsyncGenerator

class LLMServiceError(Exception):
    """Raised when the Groq API is unreachable or returns something unexpected."""
    pass


async def get_chat_completion(messages: list[dict[str, str]]) -> dict:
    """
    messages: [{"role": "user", "content": "..."}, {"role": "assistant", "content": "..."}, ...]
    Returns: {"content": str, "tokens_used": int, "response_time_ms": int}
    """
    start = time.perf_counter()

    async with httpx.AsyncClient(timeout=30.0) as client:
        try:
            response = await client.post(
                f"{settings.GROQ_BASE_URL}/chat/completions",
                headers={"Authorization": f"Bearer {settings.GROQ_API_KEY}"},
                json={"model": settings.GROQ_MODEL, "messages": messages},
            )
        except httpx.RequestError as e:
            raise LLMServiceError(f"Could not reach Groq API: {e}") from e

    elapsed_ms = int((time.perf_counter() - start) * 1000)

    if response.status_code == 429:
        raise LLMServiceError("Groq rate limit hit — free tier quota exceeded. Try again shortly.")
    if response.status_code != 200:
        raise LLMServiceError(f"Groq API error {response.status_code}: {response.text}")

    data = response.json()
    try:
        content = data["choices"][0]["message"]["content"]
        tokens_used = data.get("usage", {}).get("total_tokens", 0)
    except (KeyError, IndexError) as e:
        raise LLMServiceError(f"Unexpected Groq response shape: {data}") from e

    return {
        "content": content,
        "tokens_used": tokens_used,
        "response_time_ms": elapsed_ms,
    }
    
    
async def get_chat_completion_stream(
    messages: list[dict[str, str]]
) -> AsyncGenerator[str, None]:
    """
    Streams tokens from Groq API token-by-token using httpx.
    Yields text content as Server-Sent Events (SSE) arrive.
    """
    url = f"{settings.GROQ_BASE_URL}/chat/completions"
    headers = {"Authorization": f"Bearer {settings.GROQ_API_KEY}"}
    payload = {
        "model": settings.GROQ_MODEL,
        "messages": messages,
        "stream": True,
    }

    async with httpx.AsyncClient(timeout=30.0) as client:
        try:
            async with client.stream("POST", url, headers=headers, json=payload) as response:
                if response.status_code == 429:
                    raise LLMServiceError("Groq rate limit hit — free tier quota exceeded.")
                if response.status_code != 200:
                    error_text = await response.aread()
                    raise LLMServiceError(f"Groq API error {response.status_code}: {error_text.decode('utf-8')}")

                async for line in response.aiter_lines():
                    line = line.strip()
                    if not line or not line.startswith("data: "):
                        continue
                    
                    data_str = line[len("data: "):]
                    if data_str == "[DONE]":
                        break
                    
                    try:
                        data = json.loads(data_str)
                        delta = data["choices"][0]["delta"]
                        content_chunk = delta.get("content", "")
                        if content_chunk:
                            yield content_chunk
                    except (json.JSONDecodeError, KeyError, IndexError):
                        continue
        except httpx.RequestError as e:
            raise LLMServiceError(f"Could not reach Groq API: {e}") from e