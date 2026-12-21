import os

import pytest
from click.testing import CliRunner

CLEARED_ENV_VARS = [
    "OPENAI_API_KEY",
    "OPENAI_BASE_URL",
    "AIPIPE_MODEL",
    "AIPIPE_TEMPERATURE",
    "AIPIPE_MAX_TOKENS",
    "AIPIPE_SYSTEM_PROMPT",
    "AIPIPE_TIMEOUT",
    "AIPIPE_CONCURRENCY",
]


@pytest.fixture(autouse=True)
def isolated_env(tmp_path, monkeypatch):
    """Run every test in a clean environment with no real ~/.env or .env."""
    saved_environ = os.environ.copy()
    for name in CLEARED_ENV_VARS:
        monkeypatch.delenv(name, raising=False)

    home = tmp_path / "home"
    work = tmp_path / "work"
    home.mkdir()
    work.mkdir()
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.chdir(work)

    try:
        yield {"home": home, "work": work}
    finally:
        # load_dotenv() mutates os.environ directly, so restore it manually.
        os.environ.clear()
        os.environ.update(saved_environ)


@pytest.fixture
def cli_runner():
    try:
        # Click < 8.2 needs this to capture stdout and stderr separately.
        return CliRunner(mix_stderr=False)
    except TypeError:
        # Click >= 8.2 separates streams by default.
        return CliRunner()
