"""
Base HTTP client with retry logic, timeout, and error handling.

All external service clients (Plex, TMDb, Overseerr, Radarr, Sonarr) inherit from this.
"""

from __future__ import annotations

import asyncio
import logging
from typing import Any

import httpx

logger = logging.getLogger(__name__)

# Retry configuration
MAX_RETRIES = 3
RETRY_BACKOFF = 2  # seconds, exponential
REQUEST_TIMEOUT = 30  # seconds


class BaseAPIClient:
    """Base class for all external API clients with retry logic."""

    def __init__(self, base_url: str, api_key: str = "", headers: dict[str, str] | None = None):
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.headers = headers or {}
        if api_key:
            self.headers.setdefault("X-Api-Key", api_key)

        self._client: httpx.AsyncClient | None = None

    async def get_client(self) -> httpx.AsyncClient:
        """Get or create the async HTTP client."""
        if self._client is None or self._client.is_closed:
            self._client = httpx.AsyncClient(
                base_url=self.base_url,
                headers=self.headers,
                timeout=httpx.Timeout(REQUEST_TIMEOUT),
            )
        return self._client

    async def request(
        self,
        method: str,
        endpoint: str,
        retries: int = MAX_RETRIES,
        **kwargs: Any,
    ) -> httpx.Response:
        """Make an HTTP request with retry logic."""
        client = await self.get_client()
        last_error: Exception | None = None

        for attempt in range(retries):
            try:
                response = await client.request(method, endpoint, **kwargs)
                response.raise_for_status()
                return response
            except (httpx.TimeoutException, httpx.ConnectionError) as e:
                last_error = e
                logger.warning(
                    "Request failed (attempt %d/%d): %s %s — %s",
                    attempt + 1,
                    retries,
                    method,
                    endpoint,
                    str(e),
                )
                if attempt < retries - 1:
                    await asyncio.sleep(RETRY_BACKOFF ** (attempt + 1))
            except httpx.HTTPStatusError as e:
                # Non-retryable HTTP errors (4xx except 429)
                if e.response.status_code == 429:
                    retry_after = int(e.response.headers.get("Retry-After", RETRY_BACKOFF))
                    logger.warning("Rate limited, waiting %ds", retry_after)
                    await asyncio.sleep(retry_after)
                    continue
                raise

        raise ConnectionError(f"Request failed after {retries} retries: {last_error}")

    async def get(self, endpoint: str, **kwargs: Any) -> httpx.Response:
        return await self.request("GET", endpoint, **kwargs)

    async def post(self, endpoint: str, **kwargs: Any) -> httpx.Response:
        return await self.request("POST", endpoint, **kwargs)

    async def put(self, endpoint: str, **kwargs: Any) -> httpx.Response:
        return await self.request("PUT", endpoint, **kwargs)

    async def delete(self, endpoint: str, **kwargs: Any) -> httpx.Response:
        return await self.request("DELETE", endpoint, **kwargs)

    async def close(self) -> None:
        """Close the HTTP client."""
        if self._client and not self._client.is_closed:
            await self._client.aclose()
