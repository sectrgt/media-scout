"""
LLM client — supports OpenAI-compatible, Anthropic Claude, and Google Gemini.

This is a unified interface for AI-powered recommendation features:
- "Reason why" explanations for recommendations
- Mood detection from watch patterns
- AI search (natural language → recommendations)
- Adjacent genre/lane suggestions

The LLM is optional. The deterministic scoring engine works without it.

Supported providers:
- openai_compatible: Ollama, vLLM, llama.cpp, LM Studio, OpenAI, LiteLLM proxies
- anthropic: Anthropic Claude (uses /v1/messages endpoint)
- gemini: Google Gemini (uses Generative AI API)
"""

from __future__ import annotations

import logging
from typing import Any

import httpx

logger = logging.getLogger(__name__)


class LLMClient:
    """Unified LLM client supporting multiple providers."""

    def __init__(
        self,
        provider: str = "openai_compatible",
        endpoint: str = "",
        api_key: str = "",
        model: str = "",
    ):
        self.provider = provider
        self.endpoint = endpoint.rstrip("/") if endpoint else ""
        self.api_key = api_key
        self.model = model
        self._client: httpx.AsyncClient | None = None

    async def get_client(self) -> httpx.AsyncClient:
        """Get or create the async HTTP client."""
        if self._client is None or self._client.is_closed:
            headers = {"Content-Type": "application/json"}
            if self.provider == "anthropic":
                headers["x-api-key"] = self.api_key
                headers["anthropic-version"] = "2023-06-01"
            elif self.api_key:
                headers["Authorization"] = f"Bearer {self.api_key}"
            self._client = httpx.AsyncClient(
                base_url=self.endpoint,
                headers=headers,
                timeout=httpx.Timeout(120),  # LLM calls can be slow
            )
        return self._client

    async def test_connection(self) -> dict[str, Any]:
        """Test the LLM connection by making a simple completion request."""
        try:
            if self.provider == "openai_compatible":
                return await self._test_openai_compatible()
            elif self.provider == "anthropic":
                return await self._test_anthropic()
            elif self.provider == "gemini":
                return await self._test_gemini()
            else:
                return {"success": False, "error": f"Unknown provider: {self.provider}"}
        except Exception as e:
            logger.error("LLM connection test failed: %s", str(e))
            return {"success": False, "error": str(e)}

    async def _test_openai_compatible(self) -> dict[str, Any]:
        """Test OpenAI-compatible endpoint."""
        client = await self.get_client()
        response = await client.post(
            "/chat/completions",
            json={
                "model": self.model,
                "messages": [{"role": "user", "content": "Say 'hello' in one word."}],
                "max_tokens": 10,
            },
        )
        response.raise_for_status()
        data = response.json()
        content = data.get("choices", [{}])[0].get("message", {}).get("content", "")
        return {"success": True, "provider": "openai_compatible", "model": self.model, "response": content}

    async def _test_anthropic(self) -> dict[str, Any]:
        """Test Anthropic Claude endpoint."""
        client = await self.get_client()
        # Anthropic uses /v1/messages
        response = await client.post(
            "/v1/messages",
            json={
                "model": self.model,
                "max_tokens": 10,
                "messages": [{"role": "user", "content": "Say 'hello' in one word."}],
            },
        )
        response.raise_for_status()
        data = response.json()
        content = data.get("content", [{}])[0].get("text", "")
        return {"success": True, "provider": "anthropic", "model": self.model, "response": content}

    async def _test_gemini(self) -> dict[str, Any]:
        """Test Google Gemini endpoint."""
        # Gemini uses a different URL structure
        # https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{self.model}:generateContent"
        async with httpx.AsyncClient(timeout=httpx.Timeout(120)) as client:
            response = await client.post(
                url,
                headers={"Content-Type": "application/json"},
                params={"key": self.api_key},
                json={
                    "contents": [{"parts": [{"text": "Say 'hello' in one word."}]}],
                    "generationConfig": {"maxOutputTokens": 10},
                },
            )
            response.raise_for_status()
            data = response.json()
            content = data.get("candidates", [{}])[0].get("content", {}).get("parts", [{}])[0].get("text", "")
            return {"success": True, "provider": "gemini", "model": self.model, "response": content}

    async def complete(
        self,
        prompt: str,
        system_prompt: str | None = None,
        temperature: float = 0.7,
        max_tokens: int = 500,
    ) -> str:
        """
        Generate a text completion using the configured LLM.

        Args:
            prompt: The user prompt
            system_prompt: Optional system prompt for context
            temperature: Sampling temperature (0=deterministic, 1=creative)
            max_tokens: Maximum tokens to generate

        Returns:
            The generated text response.
        """
        try:
            if self.provider == "openai_compatible":
                return await self._complete_openai_compatible(prompt, system_prompt, temperature, max_tokens)
            elif self.provider == "anthropic":
                return await self._complete_anthropic(prompt, system_prompt, temperature, max_tokens)
            elif self.provider == "gemini":
                return await self._complete_gemini(prompt, system_prompt, temperature, max_tokens)
            else:
                logger.warning("LLM provider '%s' not supported, skipping", self.provider)
                return ""
        except Exception as e:
            logger.error("LLM completion failed: %s", str(e))
            return ""

    async def _complete_openai_compatible(
        self, prompt: str, system_prompt: str | None, temperature: float, max_tokens: int
    ) -> str:
        """OpenAI-compatible completion (Ollama, vLLM, llama.cpp, LM Studio, OpenAI, etc.)."""
        client = await self.get_client()
        messages = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": prompt})

        response = await client.post(
            "/chat/completions",
            json={
                "model": self.model,
                "messages": messages,
                "temperature": temperature,
                "max_tokens": max_tokens,
            },
        )
        response.raise_for_status()
        data = response.json()
        return data.get("choices", [{}])[0].get("message", {}).get("content", "")

    async def _complete_anthropic(
        self, prompt: str, system_prompt: str | None, temperature: float, max_tokens: int
    ) -> str:
        """Anthropic Claude completion."""
        client = await self.get_client()
        payload: dict[str, Any] = {
            "model": self.model,
            "max_tokens": max_tokens,
            "temperature": temperature,
            "messages": [{"role": "user", "content": prompt}],
        }
        if system_prompt:
            payload["system"] = system_prompt

        response = await client.post("/v1/messages", json=payload)
        response.raise_for_status()
        data = response.json()
        return data.get("content", [{}])[0].get("text", "")

    async def _complete_gemini(
        self, prompt: str, system_prompt: str | None, temperature: float, max_tokens: int
    ) -> str:
        """Google Gemini completion."""
        contents = [{"parts": [{"text": prompt}]}]
        if system_prompt:
            # Gemini uses systemInstruction field
            contents.insert(0, {"role": "user", "parts": [{"text": system_prompt}]})

        url = f"https://generativelanguage.googleapis.com/v1beta/models/{self.model}:generateContent"
        async with httpx.AsyncClient(timeout=httpx.Timeout(120)) as client:
            response = await client.post(
                url,
                headers={"Content-Type": "application/json"},
                params={"key": self.api_key},
                json={
                    "contents": [{"parts": [{"text": prompt}]}],
                    "generationConfig": {
                        "temperature": temperature,
                        "maxOutputTokens": max_tokens,
                    },
                    **({"systemInstruction": {"parts": [{"text": system_prompt}]}} if system_prompt else {}),
                },
            )
            response.raise_for_status()
            data = response.json()
            return (
                data.get("candidates", [{}])[0]
                .get("content", {})
                .get("parts", [{}])[0]
                .get("text", "")
            )

    async def recommend_explanation(
        self,
        title: str,
        overview: str,
        user_taste: dict[str, Any],
        watched_titles: list[str],
    ) -> str:
        """
        Generate a human-readable "reason why" explanation for a recommendation.

        Uses the LLM to explain why this title was recommended based on the user's
        taste profile and watched titles that influenced the recommendation.
        """
        system_prompt = (
            "You are a media recommendation assistant. Explain why a movie or TV show "
            "was recommended to a user based on their watching history and taste profile. "
            "Be concise (2-3 sentences), specific, and conversational. Do not use generic phrases."
        )

        taste_summary = ", ".join(f"{k}: {v}" for k, v in user_taste.items() if isinstance(v, (str, int, float)))
        watched_summary = ", ".join(watched_titles[:10])

        prompt = (
            f"Title: {title}\n"
            f"Overview: {overview[:300]}\n\n"
            f"User taste profile: {taste_summary}\n"
            f"Influenced by watched titles: {watched_summary}\n\n"
            f"Explain why this title was recommended to this user in 2-3 sentences."
        )

        return await self.complete(prompt, system_prompt=system_prompt, temperature=0.5, max_tokens=150)

    async def detect_mood(self, recent_titles: list[str], recent_genres: list[str]) -> str:
        """
        Detect the user's current watching mood based on recent activity.

        Returns a short mood description like "dark thrillers" or "light comedy binge".
        """
        system_prompt = (
            "You are a media analyst. Based on a user's recent watching history, "
            "detect their current viewing mood in a short phrase (3-5 words). "
            "Examples: 'dark thriller streak', 'comfort comedy binge', 'documentary deep dive'."
        )

        prompt = (
            f"Recent titles watched: {', '.join(recent_titles[:15])}\n"
            f"Recent genres: {', '.join(recent_genres[:10])}\n\n"
            f"What is this user's current viewing mood? Respond in 3-5 words only."
        )

        return await self.complete(prompt, system_prompt=system_prompt, temperature=0.3, max_tokens=30)

    async def ai_search(self, query: str, available_titles: list[dict[str, Any]]) -> list[dict[str, Any]]:
        """
        AI-powered search: describe what you want in plain language → get recommendations.

        Given a natural language query and a list of available titles (from TMDb),
        the LLM ranks the most relevant titles and explains why.
        """
        system_prompt = (
            "You are a media recommendation engine. Given a user's natural language request "
            "and a list of available titles with metadata, select the top 5 most relevant titles. "
            "Return a JSON array where each item has: tmdb_id, title, reason (one sentence)."
        )

        # Truncate to keep token count reasonable
        titles_str = "\n".join(
            f"- ID:{t.get('tmdb_id')} | {t.get('title', '')} | {t.get('overview', '')[:100]}"
            for t in available_titles[:50]
        )

        prompt = f"User request: '{query}'\n\nAvailable titles:\n{titles_str}\n\nReturn top 5 as JSON."

        response = await self.complete(prompt, system_prompt=system_prompt, temperature=0.5, max_tokens=500)
        # Try to parse JSON from the response
        try:
            import json
            # Find JSON array in response
            start = response.find("[")
            end = response.rfind("]") + 1
            if start >= 0 and end > start:
                return json.loads(response[start:end])
        except Exception:
            pass
        return []

    async def close(self) -> None:
        """Close the HTTP client."""
        if self._client and not self._client.is_closed:
            await self._client.aclose()
