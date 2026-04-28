"""
triage.py — Core triage logic for Mumzworld CS Email Triage system.

Supports two LLM backends:
  - Primary:  Anthropic Claude (claude-sonnet-4-20250514)
  - Fallback: OpenRouter → Llama 3.3 70B (OpenAI-compatible endpoint)

The function triage_email() is the single public entrypoint.
It NEVER raises — failures are returned as structured TriageResult objects.
"""

from __future__ import annotations

import json
import logging
import os
import re
from typing import Any

from dotenv import load_dotenv

from prompts import TRIAGE_SYSTEM_PROMPT
from schemas import Intent, Language, TriageResult, UrgencyLevel

load_dotenv()
logger = logging.getLogger(__name__)

# ── Configuration ──────────────────────────────────────────────────────────────
LLM_PROVIDER = os.getenv("LLM_PROVIDER", "anthropic").lower()

ANTHROPIC_MODEL = os.getenv("ANTHROPIC_MODEL", "claude-sonnet-4-20250514")
OPENROUTER_MODEL = os.getenv(
    "OPENROUTER_MODEL", "meta-llama/llama-3.3-70b-instruct"
)
MAX_TOKENS = 1024


# ── Lazy client singletons ─────────────────────────────────────────────────────

def _get_anthropic_client():
    """Return a cached Anthropic client (imported lazily to allow fallback)."""
    import anthropic  # type: ignore

    api_key = os.getenv("ANTHROPIC_API_KEY")
    if not api_key:
        raise EnvironmentError("ANTHROPIC_API_KEY is not set in the environment.")
    return anthropic.AsyncAnthropic(api_key=api_key)


def _get_openrouter_client():
    """Return an OpenAI-compatible client pointed at OpenRouter."""
    from openai import AsyncOpenAI  # type: ignore

    api_key = os.getenv("OPENROUTER_API_KEY")
    if not api_key:
        raise EnvironmentError("OPENROUTER_API_KEY is not set in the environment.")
    return AsyncOpenAI(
        base_url="https://openrouter.ai/api/v1",
        api_key=api_key,
    )


# ── Model calls ───────────────────────────────────────────────────────────────

async def _call_anthropic(email_text: str) -> str:
    """Call Claude via Anthropic SDK and return raw text response."""
    client = _get_anthropic_client()
    message = await client.messages.create(
        model=ANTHROPIC_MODEL,
        max_tokens=MAX_TOKENS,
        system=TRIAGE_SYSTEM_PROMPT,
        messages=[{"role": "user", "content": email_text}],
    )
    return message.content[0].text


async def _call_openrouter(email_text: str) -> str:
    """Call Llama 3.3 70B via OpenRouter and return raw text response."""
    client = _get_openrouter_client()
    completion = await client.chat.completions.create(
        model=OPENROUTER_MODEL,
        max_tokens=MAX_TOKENS,
        messages=[
            {"role": "system", "content": TRIAGE_SYSTEM_PROMPT},
            {"role": "user", "content": email_text},
        ],
    )
    return completion.choices[0].message.content or ""


async def _call_model(email_text: str) -> str:
    """
    Route to the configured LLM provider.
    If the primary fails, automatically attempts the fallback.
    """
    provider = LLM_PROVIDER
    primary_error: Exception | None = None

    # Try primary
    try:
        if provider == "anthropic":
            return await _call_anthropic(email_text)
        else:
            return await _call_openrouter(email_text)
    except Exception as primary_err:
        primary_error = primary_err
        logger.warning("Primary LLM (%s) failed: %s — trying fallback.", provider, primary_err)

    # Try fallback
    try:
        if provider == "anthropic":
            return await _call_openrouter(email_text)
        else:
            return await _call_anthropic(email_text)
    except Exception as fallback_err:
        raise RuntimeError(
            f"Both LLM providers failed. Primary: {primary_error}. Fallback: {fallback_err}"
        ) from fallback_err


# ── Response cleaning ─────────────────────────────────────────────────────────

_FENCE_RE = re.compile(r"```(?:json)?\s*([\s\S]*?)```", re.IGNORECASE)


def _strip_fences(raw: str) -> str:
    """Remove accidental markdown code fences that some models add."""
    match = _FENCE_RE.search(raw)
    if match:
        return match.group(1).strip()
    return raw.strip()


def _extract_json(raw: str) -> dict[str, Any]:
    """
    Extract the first JSON object from an arbitrary string.
    Handles leading/trailing prose that some models emit despite instructions.
    """
    cleaned = _strip_fences(raw)
    # Try direct parse first
    try:
        return json.loads(cleaned)
    except json.JSONDecodeError:
        pass
    # Find the first {...} block
    start = cleaned.find("{")
    end = cleaned.rfind("}") + 1
    if start != -1 and end > start:
        try:
            return json.loads(cleaned[start:end])
        except json.JSONDecodeError:
            pass
    raise ValueError(f"No valid JSON object found in model response:\n{raw[:500]}")


# ── Safety post-processing ────────────────────────────────────────────────────

def _enforce_invariants(result: TriageResult) -> TriageResult:
    """
    Enforce non-negotiable business rules regardless of what the model returned.

    Rules:
    - needs_human_review=True if: confidence<0.5, intent=ESCALATE, intent=UNCLEAR
    - suggested_reply=None if: confidence<0.4, intent=UNCLEAR, intent=SPAM
    """
    data = result.model_dump()

    # Enforce needs_human_review
    if (
        data["confidence"] < 0.5
        or data["intent"] in (Intent.ESCALATE, Intent.UNCLEAR)
    ):
        data["needs_human_review"] = True

    # Enforce null reply
    if (
        data["confidence"] < 0.4
        or data["intent"] in (Intent.UNCLEAR, Intent.SPAM)
    ):
        data["suggested_reply"] = None

    return TriageResult(**data)


# ── Fallback TriageResult for hard failures ───────────────────────────────────

def _failure_result(reason: str) -> TriageResult:
    return TriageResult(
        language=Language.UNKNOWN,
        intent=Intent.UNCLEAR,
        urgency=UrgencyLevel.LOW,
        urgency_reasoning="Unable to assess urgency due to a processing error.",
        confidence=0.0,
        suggested_reply=None,
        needs_human_review=True,
        refusal_reason=reason,
    )


# ── Public API ────────────────────────────────────────────────────────────────

async def triage_email(raw_email: str) -> TriageResult:
    """
    Triage a raw customer email and return a validated TriageResult.

    Steps:
    1. Validate the email is not suspiciously empty.
    2. Call the LLM (with automatic fallback).
    3. Strip accidental markdown fences.
    4. Parse JSON.
    5. Validate against TriageResult schema.
    6. Enforce safety invariants.
    7. Return — never raises.
    """
    # Step 1 — empty guard
    if not raw_email or not raw_email.strip():
        return _failure_result(
            "Email body is empty or contains only whitespace. Cannot classify."
        )

    # Step 2 — model call
    try:
        raw_response = await _call_model(raw_email)
    except Exception as exc:
        logger.error("Model call failed: %s", exc)
        return _failure_result(f"LLM call failed: {exc}")

    # Step 3 & 4 — parse JSON
    try:
        data = _extract_json(raw_response)
    except ValueError as exc:
        logger.error("JSON extraction failed: %s", exc)
        return _failure_result(
            f"Model returned non-JSON output. Parse error: {exc}"
        )

    # Step 5 — validate schema
    try:
        result = TriageResult(**data)
    except Exception as exc:
        logger.error("Schema validation failed: %s | Data: %s", exc, data)
        return _failure_result(
            f"Model output failed schema validation: {exc}"
        )

    # Step 6 — enforce invariants
    result = _enforce_invariants(result)

    return result
