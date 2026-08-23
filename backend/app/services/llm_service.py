"""
LLM service: a thin, provider-agnostic wrapper around an OpenAI-compatible
chat completions endpoint. Isolated here so the provider can be swapped by
changing LLM_BASE_URL / LLM_MODEL / LLM_API_KEY only - no other code depends
on a specific provider.
"""
from __future__ import annotations

import json
from typing import Any, Optional

import httpx

from app.core.config import Settings, get_settings
from app.core.logging import get_logger

logger = get_logger(__name__)


class LLMNotConfiguredError(Exception):
    pass


class LLMRequestError(Exception):
    pass


class LLMService:
    def __init__(self, settings: Optional[Settings] = None, client: Optional[httpx.AsyncClient] = None):
        self._settings = settings or get_settings()
        self._client = client

    @property
    def configured(self) -> bool:
        return self._settings.llm_configured

    async def complete_json(self, system_prompt: str, user_prompt: str) -> dict[str, Any]:
        """
        Call the chat completions endpoint asking for a strict JSON object
        response, and parse it. Raises LLMRequestError on failure.
        """
        if not self.configured:
            raise LLMNotConfiguredError("LLM_API_KEY is not configured on the server.")

        url = f"{self._settings.LLM_BASE_URL.rstrip('/')}/chat/completions"
        payload = {
            "model": self._settings.LLM_MODEL,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            "temperature": 0.2,
            "response_format": {"type": "json_object"},
        }
        headers = {
            "Authorization": f"Bearer {self._settings.LLM_API_KEY}",
            "Content-Type": "application/json",
        }

        owns_client = self._client is None
        client = self._client or httpx.AsyncClient(timeout=self._settings.HTTP_TIMEOUT_SECONDS)
        try:
            try:
                response = await client.post(url, json=payload, headers=headers)
            except httpx.TimeoutException as exc:
                raise LLMRequestError("Timed out contacting the LLM provider.") from exc
            except httpx.HTTPError as exc:
                raise LLMRequestError(f"Error contacting the LLM provider: {exc}") from exc

            if response.status_code >= 400:
                raise LLMRequestError(
                    f"LLM provider returned status {response.status_code}: {response.text[:300]}"
                )

            try:
                body = response.json()
            except ValueError as exc:
                raise LLMRequestError("LLM provider returned invalid JSON envelope.") from exc

            try:
                content = body["choices"][0]["message"]["content"]
            except (KeyError, IndexError, TypeError) as exc:
                raise LLMRequestError("Unexpected LLM response shape.") from exc

            try:
                return json.loads(content)
            except json.JSONDecodeError as exc:
                raise LLMRequestError("LLM did not return valid JSON content.") from exc
        finally:
            if owns_client:
                await client.aclose()


_llm_singleton: Optional[LLMService] = None


def get_llm_service() -> LLMService:
    global _llm_singleton
    if _llm_singleton is None:
        _llm_singleton = LLMService()
    return _llm_singleton
