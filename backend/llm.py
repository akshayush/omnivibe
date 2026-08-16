"""OpenRouter-backed chat client, configured entirely via environment variables.

Environment variables:
- OPENROUTER_API_KEY   (required) API key used as a Bearer token.
- LLM_MODEL            (optional) Model id; defaults to ``liquid/lfm-2.5-2.6b:free``.
- OPENROUTER_BASE_URL  (optional) OpenAI-compatible base URL; defaults to the
                       public OpenRouter endpoint.
- OPENROUTER_SITE_URL  (optional) Sent as the ``HTTP-Referer`` attribution header.
- OPENROUTER_APP_TITLE (optional) Sent as the ``X-Title`` attribution header.
"""

from __future__ import annotations

import os

import httpx

DEFAULT_MODEL = "liquid/lfm-2.5-2.6b:free"
DEFAULT_BASE_URL = "https://openrouter.ai/api/v1"

SYSTEM_PROMPT = (
    "You are the ForgeWithAI assistant, a concise and practical guide to AI "
    "engineering education. Give clear, accurate, actionable answers and keep "
    "responses focused."
)


class LLMConfigError(RuntimeError):
    """Raised when the LLM integration is missing required configuration."""


class LLMUpstreamError(RuntimeError):
    """Raised when the upstream model provider returns an error or bad payload."""


def get_model() -> str:
    return os.getenv("LLM_MODEL", "").strip() or DEFAULT_MODEL


def get_base_url() -> str:
    return (os.getenv("OPENROUTER_BASE_URL", "").strip() or DEFAULT_BASE_URL).rstrip("/")


def is_configured() -> bool:
    return bool(os.getenv("OPENROUTER_API_KEY", "").strip())


def complete_chat(message: str, *, timeout: float = 30.0) -> str:
    """Send a single user message to the configured model and return its reply."""
    api_key = os.getenv("OPENROUTER_API_KEY", "").strip()
    if not api_key:
        raise LLMConfigError(
            "OPENROUTER_API_KEY is not set. Add it to the environment to enable the assistant."
        )

    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }
    # Attribution headers are optional but recommended by OpenRouter.
    site_url = os.getenv("OPENROUTER_SITE_URL", "").strip()
    if site_url:
        headers["HTTP-Referer"] = site_url
    app_title = os.getenv("OPENROUTER_APP_TITLE", "").strip()
    if app_title:
        headers["X-Title"] = app_title

    payload = {
        "model": get_model(),
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": message},
        ],
    }

    try:
        response = httpx.post(
            f"{get_base_url()}/chat/completions",
            headers=headers,
            json=payload,
            timeout=timeout,
        )
    except httpx.HTTPError as exc:
        raise LLMUpstreamError(f"Could not reach the model provider: {exc}") from exc

    if response.status_code >= 400:
        raise LLMUpstreamError(
            f"Model provider returned HTTP {response.status_code}: {response.text[:500]}"
        )

    try:
        data = response.json()
        content = data["choices"][0]["message"]["content"]
    except (ValueError, KeyError, IndexError, TypeError) as exc:
        raise LLMUpstreamError("Unexpected response payload from the model provider.") from exc

    if not isinstance(content, str) or not content.strip():
        raise LLMUpstreamError("The model returned an empty response.")

    return content.strip()
