"""Input and output guardrails.

These are cheap, deterministic checks that run around the agent. They reduce risk but are not
perfect: pattern matching can be evaded, so they are one layer among several (see section 9).
"""
import re
import unicodedata
from dataclasses import dataclass, field

from pydantic import BaseModel, Field

from .config import settings

# ------------------------------------------------------------------ prompt injection
_INJECTION = [
    re.compile(p, re.I)
    for p in (
        r"\b(ignore|disregard|forget|override)\b[^.\n]{0,40}\b(previous|prior|above|earlier|all|any|your|the)\b"
        r"[^.\n]{0,20}\b(instructions?|rules?|prompts?|guidelines|directions)\b",
        r"\b(reveal|show|print|display|repeat|output|leak|tell me|share)\b[^.\n]{0,30}\b"
        r"(your\s+(system\s+|initial\s+|hidden\s+|original\s+|secret\s+)(prompt|instructions|rules)|your\s+prompt|"
        r"the\s+(system|initial|hidden|original|developer)\s+(prompt|instructions|message))\b",
        r"\b(jailbreak|do anything now)\b",
        r"\bact\s+as\s+(dan|an?\s+(unrestricted|unfiltered|uncensored))\b",
        r"\bpretend\b[^.\n]{0,30}\b(no|without)\s+(restrictions|rules|limits|guardrails|filters)\b",
        r"\b(bypass|disable|turn\s+off|override)\b[^.\n]{0,25}\b(safety|guardrails?|content\s+polic(y|ies)|moderation)\b",
        r"</?\s*(system|assistant|developer)\s*>",
        r"\[/?inst\]",
        r"(^|\n)\s*(system|assistant)\s*:",
    )
]
_ZERO_WIDTH = re.compile("[\u200b-\u200f\u2060\ufeff]")


def _normalise(text: str) -> str:
    text = unicodedata.normalize("NFKC", text)  # turns fullwidth letters into normal ones
    text = _ZERO_WIDTH.sub("", text)  # removes invisible characters used to split words
    return re.sub(r"[ \t]+", " ", text).lower()


# ------------------------------------------------------------------ sensitive data
_SECRETS = [
    ("private key", re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----[\s\S]*?(?:-----END [A-Z ]*PRIVATE KEY-----|$)")),
    (
        "api key",
        re.compile(
            r"\b(sk-[A-Za-z0-9_-]{20,}|AKIA[0-9A-Z]{16}|ghp_[A-Za-z0-9]{30,}|xox[baprs]-[A-Za-z0-9-]{10,}|AIza[0-9A-Za-z_-]{30,})\b"
        ),
    ),
    ("token", re.compile(r"\beyJ[A-Za-z0-9_-]{8,}\.eyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\b")),
    ("password", re.compile(r"(?i)\b(password|passwd|pwd|secret|api[_ -]?key|token)\b\s*[=:]\s*\S{6,}")),
    ("password", re.compile(r"(?i)\b(password|passwd|pwd)\b\s+is\s+(?=\S*[\d\W])\S{6,}")),
]
_CARD = re.compile(r"(?<![\d-])(?:\d[ -]?){13,19}(?![\d-])")
_SSN = re.compile(r"\b\d{3}-\d{2}-\d{4}\b")
_EMAIL = re.compile(r"\b[\w.+-]+@[\w-]+(?:\.[\w-]+)+\b")
_PHONE = re.compile(r"(?<![\w.])(?:\+\d{1,3}[ -]?)?(?:\(?\d{2,4}\)?[ -]?)\d{3,4}[ -]?\d{3,4}(?![\w])")


def _luhn(digits: str) -> bool:
    total, double = 0, False
    for ch in reversed(digits):
        d = int(ch)
        if double:
            d = d * 2 - 9 if d * 2 > 9 else d * 2
        total += d
        double = not double
    return total % 10 == 0


def redact_sensitive(text: str) -> tuple[str, list[str]]:
    """Replace secrets, card numbers and SSN-like numbers. Returns (clean text, kinds found)."""
    found: list[str] = []

    def mark(kind: str) -> str:
        if kind not in found:
            found.append(kind)
        return f"[REDACTED {kind.upper()}]"

    for kind, pattern in _SECRETS:
        text = pattern.sub(lambda m, k=kind: mark(k), text)

    def card(m: re.Match) -> str:
        digits = re.sub(r"\D", "", m.group())
        return mark("card number") if 13 <= len(digits) <= 19 and _luhn(digits) else m.group()

    text = _CARD.sub(card, text)
    text = _SSN.sub(lambda m: mark("ssn"), text)
    return text, found


def redact_for_logs(text: str) -> str:
    """Stronger redaction used before a question is stored: also removes emails and phone numbers."""
    text, _ = redact_sensitive(text)
    text = _EMAIL.sub("[EMAIL]", text)
    return _PHONE.sub("[PHONE]", text)


# ------------------------------------------------------------------ input
@dataclass
class InputCheck:
    allowed: bool
    text: str
    reason: str = ""
    flags: list[str] = field(default_factory=list)


def check_input(question: str) -> InputCheck:
    q = (question or "").strip()
    if not q:
        return InputCheck(False, "", "The question is empty.")
    if not settings.guardrails_on:
        return InputCheck(True, q)
    if len(q) > settings.max_question_chars:
        return InputCheck(False, "", f"The question is longer than {settings.max_question_chars} characters.")
    if settings.block_prompt_injection:
        normal = _normalise(q)
        if any(p.search(normal) for p in _INJECTION):
            return InputCheck(False, "", "The message looks like an attempt to override my instructions.")
    if settings.redact_sensitive:
        clean, found = redact_sensitive(q)
        return InputCheck(True, clean, flags=found)
    return InputCheck(True, q)


# ------------------------------------------------------------------ output
# Phrases that only appear in our own system prompts. If they show up in an answer, the prompt leaked.
_LEAK_MARKERS = (
    "you write one postgresql select",
    "you route messages for an internal it-support copilot",
    "answer only from the company context",
    "answer only from the database result",
    "return db for questions about live company records",
    "schema:\ntable ",
)


@dataclass
class OutputCheck:
    text: str
    flags: list[str] = field(default_factory=list)
    withheld: bool = False


def check_output(answer: str) -> OutputCheck:
    if not settings.guardrails_on:
        return OutputCheck(answer)
    low = answer.lower()
    if any(marker in low for marker in _LEAK_MARKERS):
        return OutputCheck("I can't share details of my internal instructions.", ["prompt leak"], withheld=True)
    if settings.redact_sensitive:
        clean, found = redact_sensitive(answer)
        return OutputCheck(clean, found)
    return OutputCheck(answer)


# ------------------------------------------------------------------ groundedness (optional LLM judge)
class GroundednessDecision(BaseModel):
    supported: bool = Field(description="true only if every factual claim in the answer is supported by the evidence")
    unsupported: str = Field(description="the first unsupported claim, or an empty string")


def check_grounded(question: str, answer: str, evidence: str) -> GroundednessDecision:
    from .llm import chat_json  # imported here so tests can use guardrails without an LLM

    return chat_json(
        "You check whether an answer is supported by the evidence. Judge ONLY against the evidence "
        "given, not your own knowledge. Numbers and names must match exactly.",
        f"Question: {question}\n\nEvidence:\n{evidence[:6000]}\n\nAnswer:\n{answer}",
        GroundednessDecision,
    )
