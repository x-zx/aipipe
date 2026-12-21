from types import SimpleNamespace

import pytest

from aipipe import core
from aipipe.config import resolve_settings
from aipipe.core import (
    ProcessingError,
    build_messages,
    create_client,
    process_text,
)
from tests.fakes import FakeClient, make_response


def test_create_client_uses_resolved_settings(monkeypatch):
    captured = {}
    sentinel = object()

    def fake_openai(**kwargs):
        captured.update(kwargs)
        return sentinel

    monkeypatch.setattr(core, "OpenAI", fake_openai)

    settings = resolve_settings(environ={})
    assert create_client(settings) is sentinel
    assert captured == {
        "api_key": "anonymous",
        "base_url": "https://api.kilo.ai/api/gateway",
        "timeout": 120.0,
        "max_retries": 2,
    }


def test_process_text_omits_unset_temperature_and_max_tokens():
    client = FakeClient()
    settings = resolve_settings(environ={})

    result = process_text(client, "hello", "Say hi", settings)

    assert result.text == "OUT:hello"
    assert result.truncated is False
    call = client.calls[0]
    assert call["model"] == "kilo-auto/free"
    assert "temperature" not in call
    assert "max_tokens" not in call
    assert call["messages"][0]["content"] == settings.system_prompt
    assert call["messages"][1]["content"] == "Say hi\n\nhello"


def test_process_text_sends_configured_temperature_and_max_tokens():
    client = FakeClient()
    settings = resolve_settings(temperature=0.3, max_tokens=64, environ={})

    process_text(client, "hello", "p", settings)

    call = client.calls[0]
    assert call["temperature"] == 0.3
    assert call["max_tokens"] == 64


def test_process_text_detects_truncated_response():
    client = FakeClient(lambda kwargs: make_response("partial", finish_reason="length"))

    result = process_text(client, "hello", "p", resolve_settings(environ={}))

    assert result.text == "partial"
    assert result.truncated is True


def test_process_text_handles_missing_content():
    client = FakeClient(lambda kwargs: make_response(None))

    result = process_text(client, "hello", "p", resolve_settings(environ={}))

    assert result.text == ""
    assert result.truncated is False


def test_process_text_raises_when_no_choices():
    client = FakeClient(lambda kwargs: SimpleNamespace(choices=[]))

    with pytest.raises(ProcessingError):
        process_text(client, "hello", "p", resolve_settings(environ={}))


def test_build_messages_puts_prompt_before_data():
    assert build_messages("Do it", "a\nb", "sys") == [
        {"role": "system", "content": "sys"},
        {"role": "user", "content": "Do it\n\na\nb"},
    ]
