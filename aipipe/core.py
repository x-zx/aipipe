"""OpenAI-compatible client helpers for aipipe."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, List

from openai import OpenAI

from .config import Settings

DEFAULT_MAX_RETRIES = 2


class ProcessingError(Exception):
    """Raised when the model response cannot be used."""


@dataclass(frozen=True)
class ProcessResult:
    """Result of processing one piece of text."""

    text: str
    truncated: bool = False


def create_client(settings: Settings) -> OpenAI:
    """Create an OpenAI SDK client configured from resolved settings."""
    return OpenAI(
        api_key=settings.api_key,
        base_url=settings.base_url,
        timeout=settings.timeout,
        max_retries=DEFAULT_MAX_RETRIES,
    )


def build_messages(prompt: str, text: str, system_prompt: str) -> List[Dict[str, str]]:
    """Build chat messages with the prompt first, then the input data."""
    content = f"{prompt}\n\n{text}" if text else prompt
    return [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": content},
    ]


def process_text(client: Any, text: str, prompt: str, settings: Settings) -> ProcessResult:
    """Send one request and return the processed text.

    ``temperature`` and ``max_tokens`` are only included in the request when
    they are configured (on the CLI or via environment variables).
    """
    params: Dict[str, Any] = {}
    if settings.temperature is not None:
        params["temperature"] = settings.temperature
    if settings.max_tokens is not None:
        params["max_tokens"] = settings.max_tokens

    response = client.chat.completions.create(
        model=settings.model,
        messages=build_messages(prompt, text, settings.system_prompt),
        **params,
    )

    choices = getattr(response, "choices", None)
    if not choices:
        raise ProcessingError("The model returned no choices.")

    choice = choices[0]
    message = getattr(choice, "message", None)
    content = getattr(message, "content", None) or ""
    return ProcessResult(
        text=content.strip(),
        truncated=getattr(choice, "finish_reason", None) == "length",
    )
