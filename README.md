# AIPipe

AIPipe is a command-line tool for processing text through AI prompts. It reads
data from stdin and writes the result to stdout. It supports processing the
whole input at once or processing it line by line in batch mode.

## Installation

```bash
pip install aipipe
```

## Usage

### Basic Usage

```bash
# Specify prompt via command line parameter
cat input.txt | aipipe "Translate the following text to English"

# Use prompt file
cat input.txt | aipipe --prompt-file prompt.txt

# Specify AI model
cat input.txt | aipipe --model "gpt-4" --prompt "Summarize the following text"
```

### Configuration

If neither `OPENAI_API_KEY` nor `OPENAI_BASE_URL` is set, a built-in anonymous
API is used.

To use your own OpenAI-compatible endpoint, provide the credentials through
environment variables or a `.env` file in the current working directory or in
your home directory (`~/.env`):

```bash
export OPENAI_BASE_URL=https://api.openai.com/v1
export OPENAI_API_KEY=your_api_key
```

Or create a `.env` file:

```
OPENAI_API_KEY=your_api_key
```

### Parameters

| Option | Environment variable | Default | Description |
|---|---|---|---|
| `PROMPT` (positional) | | | Prompt text |
| `--prompt`, `-p TEXT` | | | Prompt text |
| `--prompt-file`, `-f FILE` | | | Read the prompt from a UTF-8 file |
| `--model`, `-m TEXT` | `AIPIPE_MODEL` | `gpt-4o-mini` | Model to use |
| `--temperature`, `-t FLOAT` | `AIPIPE_TEMPERATURE` | | Output randomness (0-1); omitted from the request when unset |
| `--max-tokens INT` | `AIPIPE_MAX_TOKENS` | | Maximum output tokens (>= 1); omitted from the request when unset |
| `--system-prompt TEXT` | `AIPIPE_SYSTEM_PROMPT` | built-in | System prompt |
| `--batch`, `-b` | | false | Process stdin line by line |
| `--concurrency`, `-c INT` | `AIPIPE_CONCURRENCY` | `4` | Concurrent requests in batch mode (>= 1) |
| `--timeout FLOAT` | `AIPIPE_TIMEOUT` | `120` | Request timeout in seconds |
| `--version`, `-V` | | | Show version |
| `--help`, `-h` | | | Show help |

Pass exactly one prompt source: the positional `PROMPT`, `--prompt`, or
`--prompt-file`. Providing more than one is an error.

The prompt is sent first, followed by a blank line and the input data.

## Batch Mode

```bash
printf "First line\nSecond line\nThird line\n" | aipipe "Summarize the following text" --batch
```

- Input and output lines correspond one-to-one. Empty input lines produce empty
  output lines without calling the API.
- Requests run concurrently, up to `--concurrency`, and output order matches
  input order.
- A failed line produces an empty output line, with the error written to stderr.
- If any line fails, the command exits with status 1.
- If a response is truncated by the token limit, a warning is written to stderr.

## Examples

### Full-text processing

```bash
echo -e "First line\nSecond line" | aipipe "Translate the following text to English"
```

### Batch processing

```bash
printf "First line\nSecond line\nThird line\n" | aipipe "Summarize the following text" --batch
```

### With explicit parameters

```bash
cat input.txt | aipipe -m gpt-4o -t 0.2 --max-tokens 500 "Summarize the following text"
```

## Exit Status

- `0`: success
- `1`: processing or configuration error, or one or more batch lines failed
- `2`: invalid command-line usage

## Development

```bash
pip install -e ".[dev]"
pytest
```

## License

MIT
