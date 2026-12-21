"""Configuration loading and resolution for aipipe."""

from __future__ import annotations

import math
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Mapping, Optional

from dotenv import load_dotenv

# Defaults for the authenticated / custom-endpoint mode.
DEFAULT_MODEL = "gpt-4o-mini"
DEFAULT_TIMEOUT = 120.0
DEFAULT_CONCURRENCY = 4
DEFAULT_SYSTEM_PROMPT = "You are a data processing assistant. Process data only. No explanations."

# Built-in anonymous gateway used when neither an API key nor a base URL is set.
ANONYMOUS_BASE_URL = "https://api.kilo.ai/api/gateway"
ANONYMOUS_MODEL = "kilo-auto/free"
ANONYMOUS_API_KEY = "anonymous"

# Placeholder key required by the OpenAI SDK when a custom base URL needs no auth.
FALLBACK_API_KEY = "not-needed"

# Temperature and max_tokens are omitted from requests unless configured.
DEFAULT_TEMPERATURE: Optional[float] = None
DEFAULT_MAX_TOKENS: Optional[int] = None


class ConfigError(Exception):
    """Raised when a configuration value is invalid."""


@dataclass(frozen=True)
class Settings:
    """Resolved runtime settings for a single CLI invocation."""

    api_key: str
    base_url: Optional[str]
    model: str
    temperature: Optional[float]
    max_tokens: Optional[int]
    system_prompt: str
    timeout: float
    concurrency: int
    anonymous: bool


def load_env_files() -> None:
    """Load ``.env`` files from the current directory and the home directory.

    Existing environment variables always take precedence. A value from the
    current directory wins over the same value from the home directory.
    """
    load_dotenv(Path.cwd() / ".env")
    load_dotenv(Path.home() / ".env")


def _env(environ: Mapping[str, str], name: str) -> Optional[str]:
    value = environ.get(name)
    if value is None:
        return None
    value = value.strip()
    return value or None


def _env_float(
    environ: Mapping[str, str],
    name: str,
    default: Optional[float],
    *,
    minimum: Optional[float] = None,
    maximum: Optional[float] = None,
    exclusive_minimum: bool = False,
) -> Optional[float]:
    raw = _env(environ, name)
    if raw is None:
        return default
    try:
        value = float(raw)
    except ValueError:
        raise ConfigError(f"{name} must be a number, got {raw!r}.")
    if not math.isfinite(value):
        raise ConfigError(f"{name} must be a finite number, got {raw!r}.")
    if minimum is not None:
        if exclusive_minimum and value <= minimum:
            raise ConfigError(f"{name} must be > {minimum:g}, got {raw!r}.")
        if not exclusive_minimum and value < minimum:
            raise ConfigError(f"{name} must be >= {minimum:g}, got {raw!r}.")
    if maximum is not None and value > maximum:
        raise ConfigError(f"{name} must be <= {maximum:g}, got {raw!r}.")
    return value


def _env_int(
    environ: Mapping[str, str],
    name: str,
    default: Optional[int],
    *,
    minimum: Optional[int] = None,
) -> Optional[int]:
    raw = _env(environ, name)
    if raw is None:
        return default
    try:
        value = int(raw)
    except ValueError:
        raise ConfigError(f"{name} must be an integer, got {raw!r}.")
    if minimum is not None and value < minimum:
        raise ConfigError(f"{name} must be >= {minimum}, got {raw!r}.")
    return value


def resolve_settings(
    *,
    model: Optional[str] = None,
    temperature: Optional[float] = None,
    max_tokens: Optional[int] = None,
    system_prompt: Optional[str] = None,
    timeout: Optional[float] = None,
    concurrency: Optional[int] = None,
    environ: Optional[Mapping[str, str]] = None,
) -> Settings:
    """Resolve settings from explicit values, environment variables and defaults.

    Explicit (CLI) values win over ``AIPIPE_*`` environment variables, which win
    over built-in defaults. When neither ``OPENAI_API_KEY`` nor
    ``OPENAI_BASE_URL`` is set, the built-in anonymous gateway is used.
    """
    env = os.environ if environ is None else environ

    api_key = _env(env, "OPENAI_API_KEY")
    base_url = _env(env, "OPENAI_BASE_URL")

    anonymous = api_key is None and base_url is None
    if anonymous:
        api_key = ANONYMOUS_API_KEY
        base_url = ANONYMOUS_BASE_URL
        default_model = ANONYMOUS_MODEL
    else:
        default_model = DEFAULT_MODEL
        if api_key is None:
            # A custom base URL without authentication (e.g. a local server).
            api_key = FALLBACK_API_KEY

    if model is not None:
        if not model.strip():
            raise ConfigError("Model must not be empty.")
        resolved_model = model.strip()
    else:
        env_model = _env(env, "AIPIPE_MODEL")
        resolved_model = env_model if env_model is not None else default_model

    if temperature is not None:
        if not math.isfinite(temperature) or not 0.0 <= temperature <= 1.0:
            raise ConfigError(f"temperature must be between 0 and 1, got {temperature!r}.")
        resolved_temperature = temperature
    else:
        resolved_temperature = _env_float(
            env, "AIPIPE_TEMPERATURE", DEFAULT_TEMPERATURE, minimum=0.0, maximum=1.0
        )

    if max_tokens is not None:
        if max_tokens < 1:
            raise ConfigError(f"max_tokens must be >= 1, got {max_tokens!r}.")
        resolved_max_tokens = max_tokens
    else:
        resolved_max_tokens = _env_int(env, "AIPIPE_MAX_TOKENS", DEFAULT_MAX_TOKENS, minimum=1)

    if system_prompt is not None:
        resolved_system_prompt = system_prompt
    else:
        env_system_prompt = _env(env, "AIPIPE_SYSTEM_PROMPT")
        resolved_system_prompt = (
            env_system_prompt if env_system_prompt is not None else DEFAULT_SYSTEM_PROMPT
        )

    if timeout is not None:
        if not math.isfinite(timeout) or timeout <= 0:
            raise ConfigError(f"timeout must be a positive number, got {timeout!r}.")
        resolved_timeout = timeout
    else:
        resolved_timeout = _env_float(
            env, "AIPIPE_TIMEOUT", DEFAULT_TIMEOUT, minimum=0.0, exclusive_minimum=True
        )

    if concurrency is not None:
        if concurrency < 1:
            raise ConfigError(f"concurrency must be >= 1, got {concurrency!r}.")
        resolved_concurrency = concurrency
    else:
        resolved_concurrency = _env_int(
            env, "AIPIPE_CONCURRENCY", DEFAULT_CONCURRENCY, minimum=1
        )

    return Settings(
        api_key=api_key,
        base_url=base_url,
        model=resolved_model,
        temperature=resolved_temperature,
        max_tokens=resolved_max_tokens,
        system_prompt=resolved_system_prompt,
        timeout=resolved_timeout,
        concurrency=resolved_concurrency,
        anonymous=anonymous,
    )
