"""Command line interface for aipipe."""

from __future__ import annotations

import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import click
from openai import OpenAIError

from . import __version__
from .config import ConfigError, Settings, load_env_files, resolve_settings
from .core import ProcessingError, ProcessResult, create_client, process_text

PROCESS_ERRORS = (OpenAIError, ProcessingError)


def _resolve_prompt(
    prompt_arg: Optional[str],
    prompt: Optional[str],
    prompt_file: Optional[Path],
) -> str:
    """Validate and return the prompt text from exactly one source."""
    sources = [
        ("argument", prompt_arg),
        ("--prompt", prompt),
        ("--prompt-file", prompt_file),
    ]
    provided = [name for name, value in sources if value is not None]
    if len(provided) > 1:
        raise click.UsageError(
            "Provide only one prompt source, got: " + ", ".join(provided) + "."
        )
    if not provided:
        raise click.UsageError("Must provide a prompt or prompt file.")

    if prompt_file is not None:
        try:
            text = Path(prompt_file).read_text(encoding="utf-8-sig")
        except (OSError, UnicodeDecodeError) as exc:
            raise click.ClickException(f"Could not read prompt file {prompt_file}: {exc}")
    elif prompt is not None:
        text = prompt
    else:
        assert prompt_arg is not None
        text = prompt_arg

    text = text.strip()
    if not text:
        raise click.ClickException("Prompt cannot be empty.")
    return text


def _run_single(client, text: str, prompt: str, settings: Settings) -> None:
    try:
        result = process_text(client, text, prompt, settings)
    except PROCESS_ERRORS as exc:
        raise click.ClickException(f"Processing failed: {exc}")
    if result.truncated:
        click.echo("Warning: response was truncated (token limit reached).", err=True)
    click.echo(result.text)


def _process_line(client, line: str, prompt: str, settings: Settings) -> Tuple[Optional[ProcessResult], Optional[str]]:
    """Process one line, returning ``(result, error)`` instead of raising."""
    try:
        return process_text(client, line, prompt, settings), None
    except PROCESS_ERRORS as exc:
        return None, str(exc)
    except Exception as exc:  # keep the rest of the batch running
        return None, f"{type(exc).__name__}: {exc}"


def _run_batch(client, input_text: str, prompt: str, settings: Settings) -> None:
    all_lines: List[Tuple[int, str]] = list(
        enumerate(input_text.splitlines(), start=1)
    )
    non_empty_lines = [(number, line) for number, line in all_lines if line.strip()]

    results: Dict[int, Tuple[Optional[ProcessResult], Optional[str]]] = {}
    workers = max(1, min(settings.concurrency, len(non_empty_lines)))
    with ThreadPoolExecutor(max_workers=workers) as executor:
        futures = {
            executor.submit(_process_line, client, line, prompt, settings): number
            for number, line in non_empty_lines
        }
        for future, number in futures.items():
            results[number] = future.result()

    failures = 0
    for number, line in all_lines:
        if not line.strip():
            click.echo("")
            continue

        result, error = results[number]
        if error is not None:
            # Keep one output line per input line so line alignment is preserved.
            click.echo("")
        else:
            assert result is not None
            click.echo(result.text)

        if error is not None:
            failures += 1
            click.echo(f"Line {number}: {error}", err=True)
        elif result is not None and result.truncated:
            click.echo(
                f"Line {number}: warning: response was truncated (token limit reached).",
                err=True,
            )

    if failures:
        click.echo(
            f"Error: {failures} of {len(non_empty_lines)} line(s) failed.", err=True
        )
        raise click.exceptions.Exit(1)


@click.command(context_settings={"help_option_names": ["-h", "--help"]})
@click.version_option(__version__, "--version", "-V", message="%(prog)s %(version)s")
@click.argument("prompt_arg", required=False)
@click.option("--prompt", "-p", help="Prompt for processing text.")
@click.option(
    "--prompt-file",
    "-f",
    type=click.Path(exists=True, dir_okay=False, readable=True, path_type=Path),
    help="Read the prompt from a UTF-8 file.",
)
@click.option(
    "--model",
    "-m",
    default=None,
    help="AI model to use (default: gpt-4o-mini, or kilo-auto/free in anonymous mode).",
)
@click.option(
    "--temperature",
    "-t",
    type=click.FloatRange(0.0, 1.0),
    default=None,
    help="Output randomness (0-1). Omitted from the request when unset.",
)
@click.option(
    "--max-tokens",
    type=click.IntRange(min=1),
    default=None,
    help="Maximum output tokens. Omitted from the request when unset.",
)
@click.option(
    "--system-prompt",
    default=None,
    help="System prompt (default: AIPIPE_SYSTEM_PROMPT or built-in).",
)
@click.option("--batch", "-b", is_flag=True, help="Process stdin line by line.")
@click.option(
    "--concurrency",
    "-c",
    type=click.IntRange(min=1),
    default=None,
    help="Concurrent requests in batch mode (default: 4).",
)
@click.option(
    "--timeout",
    type=click.FloatRange(min=0.0, min_open=True),
    default=None,
    help="Request timeout in seconds (default: 120).",
)
def main(
    prompt_arg: Optional[str],
    prompt: Optional[str],
    prompt_file: Optional[Path],
    model: Optional[str],
    temperature: Optional[float],
    max_tokens: Optional[int],
    system_prompt: Optional[str],
    batch: bool,
    concurrency: Optional[int],
    timeout: Optional[float],
) -> None:
    """AI pipeline processing tool.

    Reads data from stdin and processes it with an AI model using PROMPT.
    When neither OPENAI_API_KEY nor OPENAI_BASE_URL is configured, the built-in
    anonymous gateway (https://api.kilo.ai/api/gateway, model kilo-auto/free)
    is used.
    """
    load_env_files()

    try:
        settings = resolve_settings(
            model=model,
            temperature=temperature,
            max_tokens=max_tokens,
            system_prompt=system_prompt,
            timeout=timeout,
            concurrency=concurrency,
        )
    except ConfigError as exc:
        raise click.ClickException(str(exc))

    prompt_text = _resolve_prompt(prompt_arg, prompt, prompt_file)

    raw_input = sys.stdin.read()
    if not raw_input.strip():
        raise click.ClickException("No input data.")

    try:
        client = create_client(settings)
    except OpenAIError as exc:
        raise click.ClickException(f"Could not initialise API client: {exc}")

    if batch:
        _run_batch(client, raw_input, prompt_text, settings)
    else:
        _run_single(client, raw_input.strip(), prompt_text, settings)


if __name__ == "__main__":
    main()
