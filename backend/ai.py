import os
import json
import re
from emergentintegrations.llm.chat import LlmChat, UserMessage, TextDelta, StreamDone
from core import new_id

MODEL = ("gemini", "gemini-3.1-pro-preview")


def _chat(system):
    return LlmChat(api_key=os.environ["EMERGENT_LLM_KEY"], session_id=new_id("ai_"), system_message=system).with_model(*MODEL)


async def stream(system, text):
    async for ev in _chat(system).stream_message(UserMessage(text=text)):
        if isinstance(ev, TextDelta):
            yield ev.content
        elif isinstance(ev, StreamDone):
            break


async def complete(system, text):
    out = []
    async for chunk in stream(system, text):
        out.append(chunk)
    return "".join(out).strip()


def parse_json(text):
    m = re.search(r"\{.*\}", text, re.S)
    if not m:
        return None
    try:
        return json.loads(m.group(0))
    except json.JSONDecodeError:
        return None
