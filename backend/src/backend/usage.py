"""Per-request token and cost counting.

service.ask() calls start() once per question. Every LLM call then adds its token
counts to that request's Usage object through record().
"""
import contextvars
from dataclasses import dataclass

from .config import settings


@dataclass
class Usage:
    calls: int = 0
    tokens_in: int = 0
    tokens_out: int = 0

    @property
    def cost_usd(self) -> float:
        return round(
            self.tokens_in / 1e6 * settings.cost_per_million_input
            + self.tokens_out / 1e6 * settings.cost_per_million_output,
            6,
        )


_current: contextvars.ContextVar[Usage | None] = contextvars.ContextVar("usage", default=None)


def start() -> Usage:
    u = Usage()
    _current.set(u)
    return u


def record(tokens_in: int | None, tokens_out: int | None) -> None:
    u = _current.get()
    if u is None:
        return
    u.calls += 1
    u.tokens_in += tokens_in or 0
    u.tokens_out += tokens_out or 0
