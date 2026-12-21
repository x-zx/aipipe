from types import SimpleNamespace


def make_response(text, finish_reason="stop"):
    return SimpleNamespace(
        choices=[
            SimpleNamespace(
                message=SimpleNamespace(content=text),
                finish_reason=finish_reason,
            )
        ]
    )


def extract_data(kwargs):
    user_content = kwargs["messages"][-1]["content"]
    return user_content.split("\n\n", 1)[-1]


def echo_handler(kwargs):
    return make_response(f"OUT:{extract_data(kwargs)}")


class FakeClient:
    """Minimal stand-in for openai.OpenAI used in tests."""

    def __init__(self, handler=None):
        self.calls = []
        self._handler = handler or echo_handler
        self.chat = SimpleNamespace(completions=SimpleNamespace(create=self._create))

    def _create(self, **kwargs):
        self.calls.append(kwargs)
        result = self._handler(kwargs)
        if isinstance(result, BaseException):
            raise result
        return result
