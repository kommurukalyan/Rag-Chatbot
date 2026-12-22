"""LLM access layer: Ollama (local), Claude, OpenAI or Groq, chosen via .env flags.

Embeddings always use local Ollama so the knowledge base stays valid when you
switch chat providers. Every call reports its token usage to usage.record().
"""
import json
import re
from typing import Type, TypeVar

import ollama
from pydantic import BaseModel

from . import usage
from .config import settings

T = TypeVar("T", bound=BaseModel)

PROVIDER = settings.provider
MODEL = settings.model

# Ollama client: chat in local mode, embeddings in every mode
_ollama = ollama.Client(host=settings.ollama_host, timeout=300)

_anthropic = None
_openai_like = None

if PROVIDER == "anthropic":
    import anthropic

    _anthropic = anthropic.Anthropic(api_key=settings.anthropic_api_key)
elif PROVIDER in ("openai", "groq"):
    from openai import OpenAI

    if PROVIDER == "openai":
        _openai_like = OpenAI(api_key=settings.openai_api_key)
    else:  # Groq exposes an OpenAI-compatible endpoint
        _openai_like = OpenAI(
            api_key=settings.groq_api_key, base_url="https://api.groq.com/openai/v1"
        )


def _extract_json(text: str) -> str:
    text = re.sub(r"^```(?:json)?|```$", "", text.strip(), flags=re.M).strip()
    start, end = text.find("{"), text.rfind("}")
    return text[start : end + 1] if start != -1 and end != -1 else text


def _ollama_extra() -> dict:
    return {"think": False} if settings.think == "false" else {}


# ------------------------------------------------------------------ text
def chat_text(system: str, user: str, temperature: float = 0.2) -> str:
    if PROVIDER == "ollama":
        r = _ollama.chat(
            model=MODEL,
            messages=[{"role": "system", "content": system}, {"role": "user", "content": user}],
            options={"temperature": temperature},
            **_ollama_extra(),
        )
        usage.record(getattr(r, "prompt_eval_count", None), getattr(r, "eval_count", None))
        return (r.message.content or "").strip()

    if PROVIDER == "anthropic":
        r = _anthropic.messages.create(
            model=MODEL,
            max_tokens=1500,
            system=system,
            messages=[{"role": "user", "content": user}],
            temperature=temperature,
        )
        usage.record(r.usage.input_tokens, r.usage.output_tokens)
        return "".join(b.text for b in r.content if b.type == "text").strip()

    return _openai_chat(system, user, temperature, json_mode=False)


# ------------------------------------------------------------------ json
def chat_json(system: str, user: str, schema: Type[T]) -> T:
    if PROVIDER == "ollama":
        r = _ollama.chat(
            model=MODEL,
            messages=[{"role": "system", "content": system}, {"role": "user", "content": user}],
            format=schema.model_json_schema(),
            options={"temperature": 0},
            **_ollama_extra(),
        )
        usage.record(getattr(r, "prompt_eval_count", None), getattr(r, "eval_count", None))
        return schema.model_validate_json(r.message.content)

    if PROVIDER == "anthropic":
        # Force a tool call so the reply is guaranteed to match the schema
        r = _anthropic.messages.create(
            model=MODEL,
            max_tokens=500,
            system=system,
            messages=[{"role": "user", "content": user}],
            tools=[
                {
                    "name": "decision",
                    "description": "Return the structured decision.",
                    "input_schema": schema.model_json_schema(),
                }
            ],
            tool_choice={"type": "tool", "name": "decision"},
        )
        usage.record(r.usage.input_tokens, r.usage.output_tokens)
        block = next(b for b in r.content if b.type == "tool_use")
        return schema.model_validate(block.input)

    sys_json = (
        f"{system}\n\nRespond ONLY with a JSON object matching this JSON schema:\n"
        f"{json.dumps(schema.model_json_schema())}"
    )
    raw = _openai_chat(sys_json, user, 0, json_mode=True)
    return schema.model_validate_json(_extract_json(raw))


def _openai_chat(system: str, user: str, temperature: float, json_mode: bool) -> str:
    kwargs = dict(
        model=MODEL,
        messages=[{"role": "system", "content": system}, {"role": "user", "content": user}],
    )
    if json_mode:
        kwargs["response_format"] = {"type": "json_object"}
    try:
        r = _openai_like.chat.completions.create(temperature=temperature, **kwargs)
    except Exception as e:  # some models only accept the default temperature
        if "temperature" not in str(e).lower():
            raise
        r = _openai_like.chat.completions.create(**kwargs)
    u = getattr(r, "usage", None)
    usage.record(getattr(u, "prompt_tokens", None), getattr(u, "completion_tokens", None))
    return (r.choices[0].message.content or "").strip()


# ------------------------------------------------------------------ embeddings (always local)
def embed(texts: list[str]) -> list[list[float]]:
    out: list[list[float]] = []
    for i in range(0, len(texts), 32):
        out.extend(_ollama.embed(model=settings.embedding_model, input=texts[i : i + 32]).embeddings)
    return out


def is_up() -> bool:
    try:
        _ollama.list()
        return True
    except Exception:
        return False
