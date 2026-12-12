import json
import re


class AIDisabledError(RuntimeError):
    """Raised when AI endpoints are called while no AI provider is configured."""


async def stream(system, text):
    raise AIDisabledError("AI features are currently disabled.")
    yield  # pragma: no cover


async def complete(system, text):
    raise AIDisabledError("AI features are currently disabled.")


def parse_json(text):
    m = re.search(r"\{.*\}", text, re.S)
    if not m:
        return None
    try:
        return json.loads(m.group(0))
    except json.JSONDecodeError:
        return None
