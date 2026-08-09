"""OpenRouter LLM helpers for personalised property-advisor copy."""

from __future__ import annotations

import json
import os
import re
from typing import Any

import httpx

OPENROUTER_URL = "https://openrouter.ai/api/v1/chat/completions"
DEFAULT_MODEL = "openai/gpt-4o-mini"


def llm_configured() -> bool:
    return bool(os.environ.get("OPENROUTER_API_KEY", "").strip())


def _model_name() -> str:
    return os.environ.get("OPENROUTER_MODEL", DEFAULT_MODEL).strip() or DEFAULT_MODEL


def enrich_property_brief(payload: dict[str, Any]) -> dict[str, Any] | None:
    """Ask OpenRouter for agent-facing narrative grounded in scored recommendations.

    Returns a dict with summary, advisor_tips, and optional per-area copy, or None on failure.
    """
    api_key = os.environ.get("OPENROUTER_API_KEY", "").strip()
    if not api_key:
        return None

    customer = payload.get("customer") or {}
    recommendations = payload.get("recommendations") or []
    compact_areas = [
        {
            "town_city": item.get("town_city"),
            "region": item.get("region"),
            "match_score": item.get("match_score"),
            "recommended_action": item.get("recommended_action"),
            "why_this_customer": item.get("why_this_customer"),
            "market": item.get("market"),
            "example_homes": item.get("example_homes"),
        }
        for item in recommendations[:5]
    ]

    system = (
        "You are a UK estate-agency enablement copilot writing for a human agent, "
        "not for the end buyer. Be specific to THIS customer brief and the scored areas. "
        "Do not invent towns, prices, or metrics outside the JSON. "
        "Do not claim to be a RICS valuation. Keep British English. "
        "Return ONLY valid JSON matching the schema."
    )
    user = {
        "task": (
            "Write a personalised area brief the agent can read aloud or email. "
            "Ground every claim in the scored recommendations."
        ),
        "schema": {
            "summary": "2-4 sentences naming the customer and top areas",
            "advisor_tips": ["up to 4 short tips for the agent conversation"],
            "area_narratives": [
                {
                    "town_city": "must match a scored town",
                    "headline": "one short headline",
                    "why_this_customer": ["up to 4 reasons for this customer"],
                }
            ],
        },
        "customer": customer,
        "fallback_summary": payload.get("summary"),
        "fallback_tips": payload.get("advisor_tips"),
        "recommendations": compact_areas,
    }

    try:
        response = httpx.post(
            OPENROUTER_URL,
            headers={
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json",
                "HTTP-Referer": os.environ.get("OPENROUTER_SITE_URL", "https://omnivibe.app"),
                "X-Title": os.environ.get("OPENROUTER_APP_NAME", "Omnivibe Property Advisor"),
            },
            json={
                "model": _model_name(),
                "temperature": 0.4,
                "response_format": {"type": "json_object"},
                "messages": [
                    {"role": "system", "content": system},
                    {"role": "user", "content": json.dumps(user)},
                ],
            },
            timeout=25.0,
        )
        response.raise_for_status()
        body = response.json()
        content = body["choices"][0]["message"]["content"]
        parsed = _parse_json_content(content)
        if not isinstance(parsed, dict):
            return None
        return {
            "summary": str(parsed.get("summary") or "").strip() or None,
            "advisor_tips": _as_str_list(parsed.get("advisor_tips")),
            "area_narratives": parsed.get("area_narratives") if isinstance(parsed.get("area_narratives"), list) else [],
            "model": body.get("model") or _model_name(),
        }
    except (httpx.HTTPError, KeyError, IndexError, TypeError, ValueError, json.JSONDecodeError):
        return None


def _parse_json_content(content: str) -> Any:
    text = content.strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*", "", text)
        text = re.sub(r"\s*```$", "", text)
    return json.loads(text)


def _as_str_list(value: Any) -> list[str]:
    if not isinstance(value, list):
        return []
    tips: list[str] = []
    for item in value:
        text = str(item).strip()
        if text:
            tips.append(text)
    return tips[:4]
