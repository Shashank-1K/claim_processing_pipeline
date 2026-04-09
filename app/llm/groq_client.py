from __future__ import annotations

import asyncio
import random
import threading
from typing import Any

from openai import APIConnectionError, APIStatusError, APITimeoutError, OpenAI, RateLimitError

from app.utils.json_utils import coerce_json_object
from app.utils.pdf_utils import image_to_data_url


def _is_retryable_exception(exc: Exception) -> bool:
    if isinstance(exc, (RateLimitError, APITimeoutError, APIConnectionError)):
        return True
    if isinstance(exc, APIStatusError):
        return exc.status_code in {408, 409, 425, 429, 500, 502, 503, 504}

    text = str(exc).lower()
    retry_fragments = ("rate limit", "timeout", "timed out", "temporarily unavailable", "429", "503")
    return any(fragment in text for fragment in retry_fragments)


class RotatingGroqClient:
    def __init__(self, api_keys: list[str], base_url: str, max_retries: int = 8) -> None:
        if not api_keys:
            raise ValueError("At least one Groq API key is required.")

        self._clients = [OpenAI(api_key=key, base_url=base_url) for key in api_keys]
        self._max_retries = max(max_retries, len(self._clients))
        self._lock = threading.Lock()
        self._cursor = random.randint(0, len(self._clients) - 1)

    def _next_client(self) -> OpenAI:
        with self._lock:
            idx = self._cursor
            self._cursor = (self._cursor + 1) % len(self._clients)
        return self._clients[idx]

    async def chat_json(
        self,
        *,
        model: str,
        messages: list[dict[str, Any]],
        max_tokens: int = 1200,
        temperature: float = 0.0,
    ) -> dict[str, Any]:
        last_error: Exception | None = None

        for attempt in range(self._max_retries):
            client = self._next_client()
            try:
                response = await asyncio.to_thread(
                    client.chat.completions.create,
                    model=model,
                    messages=messages,
                    temperature=temperature,
                    max_tokens=max_tokens,
                )
                raw = self._extract_response_text(response)
                parsed = coerce_json_object(raw)
                if parsed:
                    return parsed
                raise ValueError(f"Model response was not valid JSON: {raw[:240]}")
            except Exception as exc:  # noqa: BLE001
                last_error = exc
                if attempt >= self._max_retries - 1:
                    break
                backoff_seconds = min(1.5**attempt, 8.0)
                if _is_retryable_exception(exc):
                    await asyncio.sleep(backoff_seconds)
                    continue
                # Even for non-retryable errors on one key/client, try other keys.
                await asyncio.sleep(0.05)

        raise RuntimeError(f"Groq completion failed after {self._max_retries} attempts: {last_error}") from last_error

    @staticmethod
    def _extract_response_text(response: Any) -> str:
        choice = response.choices[0]
        content = choice.message.content
        if isinstance(content, str):
            return content
        if isinstance(content, list):
            chunks: list[str] = []
            for part in content:
                if isinstance(part, dict) and part.get("type") == "text":
                    chunks.append(part.get("text", ""))
            return "\n".join(chunks).strip()
        return str(content)

    @staticmethod
    def build_vision_messages(
        *,
        system_prompt: str,
        user_prompt: str,
        image_paths: list[str],
        extracted_text_hint: str | None = None,
    ) -> list[dict[str, Any]]:
        prompt = user_prompt.strip()
        if extracted_text_hint:
            prompt += (
                "\n\nOptional OCR/Text hint (may be empty or noisy):\n"
                f"{extracted_text_hint[:2500]}"
            )

        content: list[dict[str, Any]] = [{"type": "text", "text": prompt}]
        for image_path in image_paths:
            content.append({"type": "image_url", "image_url": {"url": image_to_data_url(image_path)}})

        return [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": content},
        ]
