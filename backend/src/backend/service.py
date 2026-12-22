"""One function that answers a question: guardrails -> agent -> guardrails -> metrics.

Both the API (main.py) and the eval runner (evals.py) call ask(), so they test the same thing.
"""
import logging
import time

from . import db, guardrails, store, usage, workflow
from .config import settings

log = logging.getLogger("copilot")

BLOCKED_TEMPLATE = "I can't help with that request. {reason} Please ask a question about IT support."


def _evidence(state: dict) -> str:
    """The text the answer was supposed to be based on (used by the groundedness check)."""
    source = state.get("source_used")
    if source == "private_kb":
        return "\n\n".join(d["text"] for d in state.get("kb_docs", []))
    if source == "web":
        return "\n\n".join(d["text"] for d in state.get("web_docs", []))
    if source == "database":
        return f"SQL: {state.get('db_sql', '')}\n{db.format_rows(state['db_result'])}"
    return ""


def ask(question: str, user: str, record: bool = True) -> dict:
    t0 = time.time()
    used = usage.start()
    stored_question = guardrails.redact_for_logs(question)[:300]
    blocked, error = False, ""
    try:
        check = guardrails.check_input(question)
        if not check.allowed:
            blocked = True
            if record:
                store.log_guardrail(user, "input_blocked", check.reason)
            result = {
                "answer": BLOCKED_TEMPLATE.format(reason=check.reason),
                "source_used": "blocked",
                "trace": [f"Guardrail → blocked: {check.reason}"],
                "citations": [],
                "_evidence": "",
            }
        else:
            trace: list[str] = []
            if check.flags:
                trace.append(f"Guardrail → input redacted ({', '.join(check.flags)})")
                if record:
                    store.log_guardrail(user, "input_redacted", ", ".join(check.flags))
            else:
                trace.append("Guardrail → input passed")

            state = workflow.run(check.text)
            trace += state["trace"]
            answer, source = state["answer"], state["source_used"]

            out = guardrails.check_output(answer)
            if out.withheld or out.flags:
                kind = "output withheld" if out.withheld else f"output redacted ({', '.join(out.flags)})"
                trace.append(f"Guardrail → {kind}")
                if record:
                    store.log_guardrail(user, "output_withheld" if out.withheld else "output_redacted", ", ".join(out.flags))
            else:
                trace.append("Guardrail → output passed")
            answer = out.text

            evidence = _evidence(state)
            if settings.groundedness_check and not out.withheld and evidence:
                verdict = guardrails.check_grounded(check.text, answer, evidence)
                if verdict.supported:
                    trace.append("Groundedness → SUPPORTED by the sources")
                else:
                    trace.append(f"Groundedness → UNSUPPORTED ({verdict.unsupported[:120]})")
                    answer += "\n\n⚠️ *Some details may not be fully supported by the sources. Please verify before acting.*"
                    if record:
                        store.log_guardrail(user, "ungrounded", verdict.unsupported)

            result = {
                "answer": answer,
                "source_used": source,
                "trace": trace,
                "citations": state.get("citations", []),
                "_evidence": evidence,
            }
    except Exception as e:
        error = type(e).__name__
        log.exception("question failed")
        if record:
            store.log_request(user, "error", int((time.time() - t0) * 1000), used, False, error, stored_question)
        raise

    latency_ms = int((time.time() - t0) * 1000)
    result["request_id"] = (
        store.log_request(user, result["source_used"], latency_ms, used, blocked, error, stored_question) if record else None
    )
    result["latency_ms"] = latency_ms
    result["usage"] = {"llm_calls": used.calls, "tokens_in": used.tokens_in, "tokens_out": used.tokens_out}
    return result
