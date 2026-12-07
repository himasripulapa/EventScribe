"""Resilient Groq chat completions client with timeout, exponential backoff, jitter, and fallback."""

import json
import logging
import random
import re
import time
from typing import Any, Callable, Dict, List, Optional, Tuple

import httpx

from app.core.config import get_settings

logger = logging.getLogger("eventscribe.ai")

GROQ_CHAT_COMPLETIONS_URL = "https://api.groq.com/openai/v1/chat/completions"
RETRYABLE_STATUS_CODES = {429, 500, 502, 503, 504}
_CODE_FENCE_RE = re.compile(r"^\s*```(?:json)?\s*(.*?)\s*```\s*$", re.DOTALL | re.IGNORECASE)


class GroqServiceError(Exception):
    """Base error for Groq AI integration failures."""


class GroqConfigurationError(GroqServiceError):
    """Raised when GROQ_API_KEY is missing or invalid."""


class GroqUnavailableError(GroqServiceError):
    """Raised when Groq API is unreachable, rate-limited, or returns 5xx across models."""


class GroqMalformedResponseError(GroqServiceError):
    """Raised when the model repeatedly returns malformed or schema-invalid JSON."""


def _extract_json_object(raw_text: str) -> Dict[str, Any]:
    """Parse JSON from model output, stripping optional markdown fences."""
    cleaned = raw_text.strip()
    fence_match = _CODE_FENCE_RE.match(cleaned)
    if fence_match:
        cleaned = fence_match.group(1).strip()

    try:
        parsed = json.loads(cleaned)
    except json.JSONDecodeError:
        start = cleaned.find("{")
        end = cleaned.rfind("}")
        if start == -1 or end == -1 or end <= start:
            raise
        parsed = json.loads(cleaned[start : end + 1])

    if not isinstance(parsed, dict):
        raise ValueError("Expected a JSON object at top level.")
    return parsed


class GroqClient:
    """HTTPX client for Groq OpenAI-compatible chat completions."""

    def __init__(
        self,
        sleep_fn: Callable[[float], None] = time.sleep,
        transport: Optional[httpx.BaseTransport] = None,
    ) -> None:
        self._sleep = sleep_fn
        self._transport = transport

    def _validate_api_key(self) -> str:
        settings = get_settings()
        key = settings.GROQ_API_KEY.strip()
        if not key or key == "your_groq_api_key_here":
            raise GroqConfigurationError(
                "GROQ_API_KEY is not configured. Set GROQ_API_KEY in backend/.env."
            )
        return key

    def _call_model_with_retries(
        self,
        api_key: str,
        model: str,
        messages: List[Dict[str, str]],
        temperature: float = 0.3,
    ) -> str:
        settings = get_settings()
        max_retries = settings.GROQ_MAX_RETRIES
        timeout = settings.GROQ_TIMEOUT_SECONDS
        headers = {
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        }
        payload = {
            "model": model,
            "messages": messages,
            "temperature": temperature,
            "response_format": {"type": "json_object"},
        }

        last_error: Optional[Exception] = None
        client_kwargs: Dict[str, Any] = {"timeout": timeout}
        if self._transport is not None:
            client_kwargs["transport"] = self._transport

        with httpx.Client(**client_kwargs) as client:
            for attempt in range(1, max_retries + 1):
                try:
                    resp = client.post(
                        GROQ_CHAT_COMPLETIONS_URL,
                        headers=headers,
                        json=payload,
                    )
                except httpx.RequestError as exc:
                    last_error = exc
                    logger.warning(
                        "Groq network error on model=%s attempt=%d/%d: %s",
                        model,
                        attempt,
                        max_retries,
                        type(exc).__name__,
                    )
                    if attempt < max_retries:
                        delay = (2 ** (attempt - 1)) * 0.5 + random.uniform(0.05, 0.35)
                        self._sleep(delay)
                    continue

                if resp.status_code in (401, 403):
                    raise GroqConfigurationError(
                        "Groq API rejected the configured GROQ_API_KEY."
                    )

                if resp.status_code in RETRYABLE_STATUS_CODES:
                    last_error = GroqUnavailableError(
                        f"Groq API returned HTTP {resp.status_code} for model '{model}'."
                    )
                    logger.warning(
                        "Groq retryable status=%d on model=%s attempt=%d/%d",
                        resp.status_code,
                        model,
                        attempt,
                        max_retries,
                    )
                    if attempt < max_retries:
                        delay = (2 ** (attempt - 1)) * 0.5 + random.uniform(0.05, 0.35)
                        self._sleep(delay)
                    continue

                if resp.status_code != 200:
                    raise GroqUnavailableError(
                        f"Groq API returned unexpected status {resp.status_code} for model '{model}'."
                    )

                data = resp.json()
                choices = data.get("choices") or []
                if not choices or not isinstance(choices[0], dict):
                    raise GroqMalformedResponseError(
                        f"Groq response missing choices for model '{model}'."
                    )
                message = choices[0].get("message") or {}
                content = message.get("content")
                if not isinstance(content, str) or not content.strip():
                    raise GroqMalformedResponseError(
                        f"Groq response contained empty content for model '{model}'."
                    )
                return content

        err_name = type(last_error).__name__ if last_error else "UnknownError"
        raise GroqUnavailableError(
            f"Groq model '{model}' failed after {max_retries} attempt(s) ({err_name})."
        )

    def complete_raw_with_fallback(
        self,
        messages: List[Dict[str, str]],
        temperature: float = 0.3,
    ) -> Tuple[str, str]:
        """Call primary model, falling back to fallback model if primary is unavailable."""
        settings = get_settings()
        api_key = self._validate_api_key()
        primary = settings.GROQ_MODEL
        fallback = settings.GROQ_FALLBACK_MODEL

        try:
            content = self._call_model_with_retries(
                api_key=api_key,
                model=primary,
                messages=messages,
                temperature=temperature,
            )
            return content, primary
        except GroqConfigurationError:
            raise
        except GroqServiceError as primary_exc:
            if not fallback or fallback == primary:
                raise
            logger.warning(
                "Primary Groq model=%s failed (%s); switching to fallback=%s",
                primary,
                type(primary_exc).__name__,
                fallback,
            )
            content = self._call_model_with_retries(
                api_key=api_key,
                model=fallback,
                messages=messages,
                temperature=temperature,
            )
            return content, fallback

    def generate_validated_json(
        self,
        messages: List[Dict[str, str]],
        validator: Callable[[Dict[str, Any]], Dict[str, Any]],
        temperature: float = 0.3,
    ) -> Tuple[Dict[str, Any], str]:
        """
        Invoke Groq expecting strict JSON matching `validator`.

        If the model returns malformed JSON or invalid schema, performs one corrective retry
        before raising GroqMalformedResponseError.
        """
        last_parse_err: Optional[Exception] = None
        current_messages = list(messages)

        for attempt in range(2):
            raw_content, model_used = self.complete_raw_with_fallback(
                messages=current_messages,
                temperature=temperature,
            )
            try:
                parsed = _extract_json_object(raw_content)
                validated = validator(parsed)
                return validated, model_used
            except (json.JSONDecodeError, ValueError, TypeError) as exc:
                last_parse_err = exc
                logger.warning(
                    "Malformed JSON from Groq model=%s on json_attempt=%d/2: %s",
                    model_used,
                    attempt + 1,
                    type(exc).__name__,
                )
                if attempt == 0:
                    current_messages = list(messages) + [
                        {
                            "role": "assistant",
                            "content": raw_content[:1500],
                        },
                        {
                            "role": "user",
                            "content": (
                                "Your previous response was not valid JSON matching the required schema "
                                f"({exc}). Reply ONLY with a single valid JSON object matching the exact keys."
                            ),
                        },
                    ]

        raise GroqMalformedResponseError(
            f"Model returned malformed JSON after retry: {last_parse_err}"
        )


def get_groq_client() -> GroqClient:
    """FastAPI dependency returning a GroqClient instance."""
    return GroqClient()
