import time

import pytest
from openai import OpenAIError

from aipipe.cli import main
from aipipe.config import (
    ANONYMOUS_API_KEY,
    ANONYMOUS_BASE_URL,
    ANONYMOUS_MODEL,
    DEFAULT_MODEL,
)
from tests.fakes import FakeClient, extract_data, make_response


@pytest.fixture
def fake_api(monkeypatch):
    """Replace aipipe.cli.create_client with a FakeClient and capture settings."""

    def install(handler=None):
        client = FakeClient(handler)
        state = {}

        def fake_create_client(settings):
            state["settings"] = settings
            return client

        monkeypatch.setattr("aipipe.cli.create_client", fake_create_client)
        return client, state

    return install


def test_single_mode_uses_anonymous_gateway_and_omits_unset_params(
    cli_runner, fake_api
):
    client, state = fake_api()

    result = cli_runner.invoke(main, ["Translate to French"], input="hello\nworld\n")

    assert result.exit_code == 0, result.output
    assert result.stdout == "OUT:hello\nworld\n"

    settings = state["settings"]
    assert settings.anonymous is True
    assert settings.api_key == ANONYMOUS_API_KEY
    assert settings.base_url == ANONYMOUS_BASE_URL
    assert settings.model == ANONYMOUS_MODEL

    call = client.calls[0]
    assert call["model"] == ANONYMOUS_MODEL
    assert "temperature" not in call
    assert "max_tokens" not in call
    assert call["messages"][1]["content"] == "Translate to French\n\nhello\nworld"


def test_single_mode_uses_configured_credentials(cli_runner, fake_api, monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "sk-test")
    monkeypatch.setenv("OPENAI_BASE_URL", "https://example.test/v1")
    _, state = fake_api()

    result = cli_runner.invoke(main, ["p"], input="data")

    assert result.exit_code == 0, result.output
    settings = state["settings"]
    assert settings.anonymous is False
    assert settings.api_key == "sk-test"
    assert settings.base_url == "https://example.test/v1"
    assert settings.model == DEFAULT_MODEL


def test_temperature_and_max_tokens_from_env_are_sent(cli_runner, fake_api, monkeypatch):
    monkeypatch.setenv("AIPIPE_TEMPERATURE", "0.2")
    monkeypatch.setenv("AIPIPE_MAX_TOKENS", "50")
    client, _ = fake_api()

    result = cli_runner.invoke(main, ["p"], input="data")

    assert result.exit_code == 0, result.output
    call = client.calls[0]
    assert call["temperature"] == 0.2
    assert call["max_tokens"] == 50


def test_temperature_and_max_tokens_from_cli_are_sent(cli_runner, fake_api):
    client, _ = fake_api()

    result = cli_runner.invoke(
        main, ["--temperature", "0.4", "--max-tokens", "80", "p"], input="data"
    )

    assert result.exit_code == 0, result.output
    call = client.calls[0]
    assert call["temperature"] == 0.4
    assert call["max_tokens"] == 80


def test_cli_temperature_out_of_range_is_rejected(cli_runner, fake_api):
    fake_api()

    result = cli_runner.invoke(main, ["-t", "1.5", "p"], input="data")

    assert result.exit_code == 2
    assert "Invalid value" in result.stderr


def test_prompt_source_conflicts(cli_runner, fake_api, tmp_path):
    fake_api()
    prompt_file = tmp_path / "prompt.txt"
    prompt_file.write_text("file prompt", encoding="utf-8")

    for args in (
        ["arg", "--prompt", "opt"],
        ["arg", "--prompt-file", str(prompt_file)],
        ["--prompt", "opt", "--prompt-file", str(prompt_file)],
    ):
        result = cli_runner.invoke(main, args, input="data")
        assert result.exit_code == 2, result.output
        assert "Provide only one prompt source" in result.stderr


def test_missing_prompt_is_usage_error(cli_runner, fake_api):
    fake_api()

    result = cli_runner.invoke(main, [], input="data")

    assert result.exit_code == 2
    assert "Must provide a prompt or prompt file" in result.stderr


def test_prompt_file_is_read_as_utf8(cli_runner, fake_api, tmp_path):
    client, _ = fake_api()
    prompt_file = tmp_path / "prompt.txt"
    prompt_file.write_text("翻译成英文\n", encoding="utf-8")

    result = cli_runner.invoke(main, ["--prompt-file", str(prompt_file)], input="你好")

    assert result.exit_code == 0, result.output
    assert client.calls[0]["messages"][1]["content"] == "翻译成英文\n\n你好"


def test_empty_prompt_rejected(cli_runner, fake_api):
    fake_api()

    result = cli_runner.invoke(main, ["--prompt", "   "], input="data")

    assert result.exit_code == 1
    assert "Prompt cannot be empty" in result.stderr


def test_single_mode_without_input_uses_prompt(cli_runner, fake_api):
    client, _ = fake_api()

    result = cli_runner.invoke(main, ["hello"], input="")

    assert result.exit_code == 0, result.output
    assert result.stdout == "OUT:hello\n"
    assert client.calls[0]["messages"][1]["content"] == "hello"


def test_batch_empty_input_rejected(cli_runner, fake_api):
    fake_api()

    result = cli_runner.invoke(main, ["--batch", "p"], input="  \n ")

    assert result.exit_code == 1
    assert "No input data" in result.stderr


def test_single_processing_error_exits_nonzero(cli_runner, fake_api):
    fake_api(lambda kwargs: OpenAIError("boom"))

    result = cli_runner.invoke(main, ["p"], input="data")

    assert result.exit_code == 1
    assert result.stdout == ""
    assert "Processing failed: boom" in result.stderr


def test_truncated_response_warns(cli_runner, fake_api):
    fake_api(lambda kwargs: make_response("partial", finish_reason="length"))

    result = cli_runner.invoke(main, ["p"], input="data")

    assert result.exit_code == 0
    assert result.stdout == "partial\n"
    assert "truncated" in result.stderr


def test_invalid_env_config_reports_error(cli_runner, fake_api, monkeypatch):
    monkeypatch.setenv("AIPIPE_TEMPERATURE", "5")
    fake_api()

    result = cli_runner.invoke(main, ["p"], input="data")

    assert result.exit_code == 1
    assert "AIPIPE_TEMPERATURE" in result.stderr


def test_cli_loads_dotenv_from_working_directory(cli_runner, fake_api, isolated_env):
    (isolated_env["work"] / ".env").write_text(
        "OPENAI_API_KEY=file-key\nAIPIPE_MODEL=file-model\n", encoding="utf-8"
    )
    _, state = fake_api()

    result = cli_runner.invoke(main, ["p"], input="data")

    assert result.exit_code == 0, result.output
    assert state["settings"].anonymous is False
    assert state["settings"].api_key == "file-key"
    assert state["settings"].model == "file-model"


def test_batch_mode_preserves_order_and_empty_lines(cli_runner, fake_api):
    def handler(kwargs):
        data = extract_data(kwargs)
        time.sleep({"slow": 0.05, "medium": 0.02}.get(data, 0.0))
        return make_response(f"OUT:{data}")

    client, state = fake_api(handler)

    result = cli_runner.invoke(
        main,
        ["--batch", "--concurrency", "3", "p"],
        input="\nslow\n\nmedium\nfast\n\n",
    )

    assert result.exit_code == 0, result.output
    assert result.stdout.splitlines() == [
        "",
        "OUT:slow",
        "",
        "OUT:medium",
        "OUT:fast",
        "",
    ]
    assert len(client.calls) == 3
    assert state["settings"].concurrency == 3


def test_batch_failure_preserves_line_alignment_and_exits_nonzero(cli_runner, fake_api):
    def handler(kwargs):
        data = extract_data(kwargs)
        if data == "bad":
            return OpenAIError("boom")
        return make_response(f"OUT:{data}")

    fake_api(handler)

    result = cli_runner.invoke(main, ["--batch", "p"], input="ok\nbad\ngood")

    assert result.exit_code == 1
    assert result.stdout == "OUT:ok\n\nOUT:good\n"
    assert "Line 2: boom" in result.stderr
    assert "1 of 3 line(s) failed" in result.stderr
