"""
Ambee Natural Disaster API client.

Responsibilities: authentication, HTTP request, timeout, retries, error
handling, JSON parsing, logging. No FastAPI/HTTP-layer logic belongs here,
and no cyclone data is ever fabricated - this client either returns what
Ambee returned, or raises a typed error describing exactly what went wrong.
"""
from __future__ import annotations

import asyncio
from typing import Any

import httpx

from app.core.config import Settings, get_settings
from app.core.logging import get_logger

logger = get_logger(__name__)


class AmbeeError(Exception):
    """Base error for all Ambee client failures."""

    def __init__(self, code: str, message: str, status_code: int = 502):
        self.code = code
        self.message = message
        self.status_code = status_code
        super().__init__(message)


class AmbeeAuthError(AmbeeError):
    def __init__(self, message: str = "Ambee authentication failed (invalid or missing API key)."):
        super().__init__("AMBEE_AUTH_ERROR", message, status_code=401)


class AmbeeForbiddenError(AmbeeError):
    def __init__(self, message: str = "Ambee rejected the request (forbidden)."):
        super().__init__("AMBEE_FORBIDDEN", message, status_code=403)


class AmbeeNotFoundError(AmbeeError):
    def __init__(self, message: str = "No cyclone data found for the requested location."):
        super().__init__("AMBEE_NOT_FOUND", message, status_code=404)


class AmbeeRateLimitError(AmbeeError):
    def __init__(self, message: str = "Ambee rate limit exceeded."):
        super().__init__("AMBEE_RATE_LIMITED", message, status_code=429)


class AmbeeServerError(AmbeeError):
    def __init__(self, message: str = "Ambee upstream server error."):
        super().__init__("AMBEE_SERVER_ERROR", message, status_code=502)


class AmbeeTimeoutError(AmbeeError):
    def __init__(self, message: str = "Timed out while contacting Ambee."):
        super().__init__("AMBEE_TIMEOUT", message, status_code=504)


class AmbeeConnectionError(AmbeeError):
    def __init__(self, message: str = "Could not connect to Ambee."):
        super().__init__("AMBEE_CONNECTION_ERROR", message, status_code=502)


class AmbeeInvalidResponseError(AmbeeError):
    def __init__(self, message: str = "Ambee returned an invalid/unparseable response."):
        super().__init__("AMBEE_INVALID_RESPONSE", message, status_code=502)


class AmbeeNotConfiguredError(AmbeeError):
    def __init__(self, message: str = "AMBEE_API_KEY is not configured on the server."):
        super().__init__("AMBEE_NOT_CONFIGURED", message, status_code=503)


class AmbeeClient:
    """Thin, well-behaved HTTP client for the Ambee disasters API."""

    CYCLONE_PATH = "/disasters/processed/latest/by-lat-lng"

    def __init__(self, settings: Settings | None = None, client: httpx.AsyncClient | None = None):
        self._settings = settings or get_settings()
        self._client = client  # optional injected client, primarily for tests

    def _headers(self) -> dict[str, str]:
        return {
            "x-api-key": self._settings.AMBEE_API_KEY,
            "Content-Type": "application/json",
        }

    async def get_cyclones(self, lat: float, lng: float) -> dict[str, Any]:
        """
        Fetch raw cyclone/tropical-cyclone disaster data from Ambee for a
        given lat/lng. Returns the raw parsed JSON response, unmodified.
        """
        if not self._settings.ambee_configured:
            raise AmbeeNotConfiguredError()

        params = {"lat": lat, "lng": lng, "eventType": "TC"}
        url = f"{self._settings.AMBEE_BASE_URL}{self.CYCLONE_PATH}"

        last_exc: Exception | None = None
        attempts = max(1, self._settings.HTTP_MAX_RETRIES + 1)

        for attempt in range(1, attempts + 1):
            try:
                return await self._do_request(url, params)
            except (AmbeeTimeoutError, AmbeeConnectionError, AmbeeServerError) as exc:
                last_exc = exc
                logger.warning(
                    "Ambee request failed (attempt %s/%s): %s", attempt, attempts, exc
                )
                if attempt < attempts:
                    await asyncio.sleep(0.5 * attempt)
                    continue
                raise
            except AmbeeError:
                # Non-retryable (auth, forbidden, not found, rate limit, invalid json)
                raise

        # Should not be reachable, but keep mypy/logic happy.
        if last_exc:
            raise last_exc
        raise AmbeeError("AMBEE_UNKNOWN_ERROR", "Unknown Ambee client failure.")

    async def _do_request(self, url: str, params: dict[str, Any]) -> dict[str, Any]:
        owns_client = self._client is None
        client = self._client or httpx.AsyncClient(timeout=self._settings.HTTP_TIMEOUT_SECONDS)
        try:
            try:
                response = await client.get(url, params=params, headers=self._headers())
            except httpx.TimeoutException as exc:
                raise AmbeeTimeoutError() from exc
            except httpx.ConnectError as exc:
                raise AmbeeConnectionError() from exc
            except httpx.HTTPError as exc:
                raise AmbeeConnectionError(f"HTTP error contacting Ambee: {exc}") from exc

            return self._handle_response(response)
        finally:
            if owns_client:
                await client.aclose()

    def _handle_response(self, response: httpx.Response) -> dict[str, Any]:
        status = response.status_code

        if status == 401:
            raise AmbeeAuthError()
        if status == 403:
            raise AmbeeForbiddenError()
        if status == 404:
            raise AmbeeNotFoundError()
        if status == 429:
            raise AmbeeRateLimitError()
        if status >= 500:
            raise AmbeeServerError(f"Ambee upstream returned status {status}.")
        if status >= 400:
            raise AmbeeError("AMBEE_CLIENT_ERROR", f"Ambee returned status {status}.", status_code=status)

        try:
            data = response.json()
        except ValueError as exc:
            raise AmbeeInvalidResponseError() from exc

        if not isinstance(data, dict):
            raise AmbeeInvalidResponseError("Ambee response JSON was not an object.")

        return data
