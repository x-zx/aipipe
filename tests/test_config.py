import pytest

from aipipe.config import (
    ANONYMOUS_API_KEY,
    ANONYMOUS_BASE_URL,
    ANONYMOUS_MODEL,
    DEFAULT_CONCURRENCY,
    DEFAULT_MODEL,
    DEFAULT_SYSTEM_PROMPT,
    DEFAULT_TIMEOUT,
    FALLBACK_API_KEY,
    ConfigError,
    load_env_files,
    resolve_settings,
)


def test_anonymous_gateway_used_when_no_credentials():
    settings = resolve_settings(environ={})

    assert settings.anonymous is True
    assert settings.api_key == ANONYMOUS_API_KEY
    assert settings.base_url == ANONYMOUS_BASE_URL
    assert settings.model == ANONYMOUS_MODEL
    assert settings.temperature is None
    assert settings.max_tokens is None
    assert settings.system_prompt == DEFAULT_SYSTEM_PROMPT
    assert settings.timeout == DEFAULT_TIMEOUT
    assert settings.concurrency == DEFAULT_CONCURRENCY


def test_empty_credentials_fall_back_to_anonymous():
    settings = resolve_settings(environ={"OPENAI_API_KEY": "  ", "OPENAI_BASE_URL": ""})

    assert settings.anonymous is True
    assert settings.base_url == ANONYMOUS_BASE_URL
    assert settings.model == ANONYMOUS_MODEL


def test_api_key_uses_openai_defaults():
    settings = resolve_settings(environ={"OPENAI_API_KEY": "sk-test"})

    assert settings.anonymous is False
    assert settings.api_key == "sk-test"
    assert settings.base_url is None
    assert settings.model == DEFAULT_MODEL


def test_custom_base_url_without_key_uses_placeholder():
    settings = resolve_settings(environ={"OPENAI_BASE_URL": "http://localhost:8000/v1"})

    assert settings.anonymous is False
    assert settings.base_url == "http://localhost:8000/v1"
    assert settings.api_key == FALLBACK_API_KEY
    assert settings.model == DEFAULT_MODEL


def test_environment_variables_override_defaults():
    settings = resolve_settings(
        environ={
            "OPENAI_API_KEY": "sk-test",
            "OPENAI_BASE_URL": "https://example.test/v1",
            "AIPIPE_MODEL": "my-model",
            "AIPIPE_TEMPERATURE": "0.25",
            "AIPIPE_MAX_TOKENS": "123",
            "AIPIPE_SYSTEM_PROMPT": "custom system",
            "AIPIPE_TIMEOUT": "30",
            "AIPIPE_CONCURRENCY": "2",
        }
    )

    assert settings.model == "my-model"
    assert settings.temperature == 0.25
    assert settings.max_tokens == 123
    assert settings.system_prompt == "custom system"
    assert settings.timeout == 30.0
    assert settings.concurrency == 2


def test_explicit_values_override_environment():
    settings = resolve_settings(
        model="cli-model",
        temperature=0.1,
        max_tokens=10,
        system_prompt="cli system",
        timeout=5.0,
        concurrency=1,
        environ={
            "AIPIPE_MODEL": "env-model",
            "AIPIPE_TEMPERATURE": "0.9",
            "AIPIPE_MAX_TOKENS": "999",
            "AIPIPE_SYSTEM_PROMPT": "env system",
            "AIPIPE_TIMEOUT": "99",
            "AIPIPE_CONCURRENCY": "8",
        },
    )

    assert settings.model == "cli-model"
    assert settings.temperature == 0.1
    assert settings.max_tokens == 10
    assert settings.system_prompt == "cli system"
    assert settings.timeout == 5.0
    assert settings.concurrency == 1


@pytest.mark.parametrize(
    "env_name, value",
    [
        ("AIPIPE_TEMPERATURE", "abc"),
        ("AIPIPE_TEMPERATURE", "-0.1"),
        ("AIPIPE_TEMPERATURE", "1.1"),
        ("AIPIPE_TEMPERATURE", "nan"),
        ("AIPIPE_MAX_TOKENS", "abc"),
        ("AIPIPE_MAX_TOKENS", "0"),
        ("AIPIPE_TIMEOUT", "0"),
        ("AIPIPE_TIMEOUT", "-5"),
        ("AIPIPE_CONCURRENCY", "0"),
        ("AIPIPE_CONCURRENCY", "x"),
    ],
)
def test_invalid_environment_values_raise_config_error(env_name, value):
    with pytest.raises(ConfigError):
        resolve_settings(environ={env_name: value})


def test_invalid_explicit_values_raise_config_error():
    with pytest.raises(ConfigError):
        resolve_settings(model="  ", environ={})
    with pytest.raises(ConfigError):
        resolve_settings(temperature=1.5, environ={})
    with pytest.raises(ConfigError):
        resolve_settings(max_tokens=0, environ={})
    with pytest.raises(ConfigError):
        resolve_settings(timeout=0, environ={})
    with pytest.raises(ConfigError):
        resolve_settings(concurrency=0, environ={})


def test_load_env_files_reads_cwd_then_home_and_respects_existing_env(
    monkeypatch, isolated_env
):
    work = isolated_env["work"]
    home = isolated_env["home"]
    (work / ".env").write_text(
        "OPENAI_API_KEY=cwd-key\nAIPIPE_MODEL=cwd-model\n", encoding="utf-8"
    )
    (home / ".env").write_text(
        "OPENAI_BASE_URL=https://home.example/v1\nAIPIPE_MODEL=home-model\n",
        encoding="utf-8",
    )

    load_env_files()

    settings = resolve_settings()
    assert settings.api_key == "cwd-key"
    assert settings.base_url == "https://home.example/v1"
    # The current directory wins over the home directory.
    assert settings.model == "cwd-model"

    monkeypatch.setenv("AIPIPE_MODEL", "already-exported")
    load_env_files()
    assert resolve_settings().model == "already-exported"
