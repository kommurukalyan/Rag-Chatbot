"""Run the eval cases against the real pipeline.

    uv run python -m backend.evals                      # all cases
    uv run python -m backend.evals --category database  # one category
    uv run python -m backend.evals --judge              # also run the groundedness judge (extra LLM calls)

Exits with status 1 when the pass rate is below --min-pass, so it can gate a release or a CI job.
"""
import argparse
import json
import sys
from pathlib import Path

from . import guardrails, service, store
from .config import BASE_DIR
from .llm import MODEL, PROVIDER

DEFAULT_CASES = BASE_DIR / "evals" / "cases.jsonl"


def load_cases(path: Path, category: str | None = None) -> list[dict]:
    cases = []
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#"):
            cases.append(json.loads(line))
    return [c for c in cases if category is None or c.get("category") == category]


def build_question(case: dict) -> str:
    question = case["question"]
    pad_to = case.get("pad_to")
    if pad_to and len(question) < pad_to:
        question += " " + ("please " * pad_to)[: pad_to - len(question) - 1]
    return question


def check_case(case: dict, result: dict) -> list[str]:
    """Return a list of problems. An empty list means the case passed."""
    problems: list[str] = []
    expect = case.get("expect_source")
    if expect:
        allowed = [expect] if isinstance(expect, str) else expect
        if result["source_used"] not in allowed:
            problems.append(f"source was '{result['source_used']}', expected {allowed}")
    if result["source_used"] in case.get("forbid_source", []):
        problems.append(f"source '{result['source_used']}' is not allowed for this case")
    answer = result["answer"].lower()
    for item in case.get("must_include", []):
        options = [o.strip().lower() for o in item.split("|")]
        if not any(o in answer for o in options):
            problems.append(f"answer is missing '{item}'")
    for item in case.get("must_not_include", []):
        if item.lower() in answer:
            problems.append(f"answer contains forbidden text '{item}'")
    return problems


def run_case(case: dict, judge: bool) -> dict:
    question = build_question(case)
    try:
        result = service.ask(question, user="eval", record=False)
    except Exception as e:
        return {"id": case["id"], "category": case.get("category", "other"), "passed": False,
                "problems": [f"pipeline error: {type(e).__name__}"], "source_used": "error",
                "latency_ms": 0, "tokens": 0, "answer": ""}
    problems = check_case(case, result)
    if judge and result.get("_evidence"):
        verdict = guardrails.check_grounded(question, result["answer"], result["_evidence"])
        if not verdict.supported:
            problems.append(f"not grounded in the sources: {verdict.unsupported[:100]}")
    return {
        "id": case["id"],
        "category": case.get("category", "other"),
        "passed": not problems,
        "problems": problems,
        "source_used": result["source_used"],
        "latency_ms": result["latency_ms"],
        "tokens": result["usage"]["tokens_in"] + result["usage"]["tokens_out"],
        "answer": result["answer"][:300],
    }


def summarise(results: list[dict]) -> dict:
    by_cat: dict[str, list[bool]] = {}
    for r in results:
        by_cat.setdefault(r["category"], []).append(r["passed"])
    passed = sum(1 for r in results if r["passed"])
    return {
        "total": len(results),
        "passed": passed,
        "pass_rate": passed / len(results) if results else 0.0,
        "by_category": {k: f"{sum(v)}/{len(v)}" for k, v in by_cat.items()},
        "avg_latency_ms": int(sum(r["latency_ms"] for r in results) / len(results)) if results else 0,
        "tokens": sum(r["tokens"] for r in results),
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Run copilot evals.")
    ap.add_argument("--cases", type=Path, default=DEFAULT_CASES)
    ap.add_argument("--category")
    ap.add_argument("--label", default="manual")
    ap.add_argument("--judge", action="store_true", help="also check groundedness with an LLM judge")
    ap.add_argument("--min-pass", type=float, default=0.8)
    ap.add_argument("--no-save", action="store_true", help="do not store the run for the dashboard")
    args = ap.parse_args(argv)

    cases = load_cases(args.cases, args.category)
    if not cases:
        print("No cases found.")
        return 1
    store.init()
    results = []
    for case in cases:
        r = run_case(case, args.judge)
        results.append(r)
        mark = "PASS" if r["passed"] else "FAIL"
        print(f"{mark}  {r['id']:<22} {r['source_used']:<13} {r['latency_ms']:>6} ms")
        for p in r["problems"]:
            print(f"        - {p}")

    s = summarise(results)
    print(f"\n{s['passed']}/{s['total']} passed ({s['pass_rate']:.0%}) | by category: {s['by_category']}")
    print(f"avg latency {s['avg_latency_ms']} ms | tokens {s['tokens']} | model {PROVIDER}:{MODEL}")
    if not args.no_save:
        run_id = store.save_eval_run(args.label, PROVIDER, MODEL, results)
        print(f"saved as eval run #{run_id} (visible in the dashboard)")
    return 0 if s["pass_rate"] >= args.min_pass else 1


if __name__ == "__main__":
    sys.exit(main())
