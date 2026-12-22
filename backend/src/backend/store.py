"""SQLite storage for users, usage metrics, guardrail events, feedback and eval results."""
import datetime as dt
import json
import sqlite3
import statistics
from contextlib import contextmanager

from .config import settings
from .usage import Usage

_SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    username      TEXT NOT NULL UNIQUE COLLATE NOCASE,
    password_hash TEXT NOT NULL,
    role          TEXT NOT NULL CHECK (role IN ('user', 'admin')),
    active        INTEGER NOT NULL DEFAULT 1,
    created_at    TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS requests (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    ts          TEXT NOT NULL,
    username    TEXT NOT NULL,
    source_used TEXT NOT NULL,
    latency_ms  INTEGER NOT NULL,
    llm_calls   INTEGER NOT NULL DEFAULT 0,
    tokens_in   INTEGER NOT NULL DEFAULT 0,
    tokens_out  INTEGER NOT NULL DEFAULT 0,
    cost_usd    REAL NOT NULL DEFAULT 0,
    blocked     INTEGER NOT NULL DEFAULT 0,
    error       TEXT NOT NULL DEFAULT '',
    question    TEXT NOT NULL DEFAULT ''
);
CREATE INDEX IF NOT EXISTS idx_requests_ts ON requests(ts);
CREATE TABLE IF NOT EXISTS guardrail_events (
    id       INTEGER PRIMARY KEY AUTOINCREMENT,
    ts       TEXT NOT NULL,
    username TEXT NOT NULL,
    kind     TEXT NOT NULL,
    detail   TEXT NOT NULL DEFAULT ''
);
CREATE TABLE IF NOT EXISTS feedback (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    ts         TEXT NOT NULL,
    username   TEXT NOT NULL,
    request_id INTEGER NOT NULL REFERENCES requests(id),
    rating     INTEGER NOT NULL CHECK (rating IN (-1, 1)),
    comment    TEXT NOT NULL DEFAULT '',
    UNIQUE (request_id, username)
);
CREATE TABLE IF NOT EXISTS eval_runs (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    ts           TEXT NOT NULL,
    label        TEXT NOT NULL,
    provider     TEXT NOT NULL,
    model        TEXT NOT NULL,
    total        INTEGER NOT NULL,
    passed       INTEGER NOT NULL,
    results_json TEXT NOT NULL
);
"""


def _now() -> dt.datetime:
    return dt.datetime.now(dt.timezone.utc)


def _stamp(t: dt.datetime | None = None) -> str:
    return (t or _now()).strftime("%Y-%m-%d %H:%M:%S")


@contextmanager
def _conn():
    c = sqlite3.connect(settings.usage_db, timeout=10)
    c.row_factory = sqlite3.Row
    c.execute("PRAGMA journal_mode=WAL")
    c.execute("PRAGMA foreign_keys=ON")
    try:
        yield c
        c.commit()
    finally:
        c.close()


def init() -> None:
    with _conn() as c:
        c.executescript(_SCHEMA)


# ------------------------------------------------------------------ users
def user_count() -> int:
    with _conn() as c:
        return c.execute("SELECT count(*) FROM users").fetchone()[0]


def create_user(username: str, password_hash: str, role: str = "user") -> None:
    with _conn() as c:
        c.execute(
            "INSERT INTO users (username, password_hash, role, created_at) VALUES (?, ?, ?, ?)",
            (username, password_hash, role, _stamp()),
        )


def get_user(username: str) -> sqlite3.Row | None:
    with _conn() as c:
        return c.execute("SELECT * FROM users WHERE username = ?", (username,)).fetchone()


# ------------------------------------------------------------------ requests, guardrails, feedback
def log_request(
    username: str, source_used: str, latency_ms: int, usage: Usage, blocked: bool, error: str, question: str
) -> int:
    with _conn() as c:
        cur = c.execute(
            "INSERT INTO requests (ts, username, source_used, latency_ms, llm_calls, tokens_in, tokens_out,"
            " cost_usd, blocked, error, question) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
            (
                _stamp(), username, source_used, latency_ms, usage.calls, usage.tokens_in, usage.tokens_out,
                usage.cost_usd, int(blocked), error, question if settings.store_questions else "",
            ),
        )
        return cur.lastrowid


def log_guardrail(username: str, kind: str, detail: str = "") -> None:
    with _conn() as c:
        c.execute(
            "INSERT INTO guardrail_events (ts, username, kind, detail) VALUES (?,?,?,?)",
            (_stamp(), username, kind, detail[:300]),
        )


def add_feedback(username: str, request_id: int, rating: int, comment: str = "") -> None:
    """Record a thumbs up/down. A user can only rate their own requests; re-rating replaces the old rating."""
    with _conn() as c:
        owner = c.execute("SELECT username FROM requests WHERE id = ?", (request_id,)).fetchone()
        if owner is None or owner["username"] != username:
            raise ValueError("request not found")
        c.execute(
            "INSERT INTO feedback (ts, username, request_id, rating, comment) VALUES (?,?,?,?,?) "
            "ON CONFLICT(request_id, username) DO UPDATE SET rating = excluded.rating, comment = excluded.comment, ts = excluded.ts",
            (_stamp(), username, request_id, rating, comment[:500]),
        )


# ------------------------------------------------------------------ evals
def save_eval_run(label: str, provider: str, model: str, results: list[dict]) -> int:
    passed = sum(1 for r in results if r["passed"])
    with _conn() as c:
        cur = c.execute(
            "INSERT INTO eval_runs (ts, label, provider, model, total, passed, results_json) VALUES (?,?,?,?,?,?,?)",
            (_stamp(), label, provider, model, len(results), passed, json.dumps(results)),
        )
        return cur.lastrowid


def _eval_summary(row: sqlite3.Row, with_results: bool) -> dict:
    results = json.loads(row["results_json"])
    by_cat: dict[str, dict] = {}
    for r in results:
        cat = by_cat.setdefault(r.get("category", "other"), {"total": 0, "passed": 0})
        cat["total"] += 1
        cat["passed"] += int(r["passed"])
    out = {
        "id": row["id"], "ts": row["ts"], "label": row["label"], "provider": row["provider"],
        "model": row["model"], "total": row["total"], "passed": row["passed"],
        "pass_rate": round(row["passed"] / row["total"], 3) if row["total"] else 0.0,
        "by_category": by_cat,
    }
    if with_results:
        out["failures"] = [r for r in results if not r["passed"]]
    return out


def list_eval_runs(limit: int = 10) -> list[dict]:
    with _conn() as c:
        rows = c.execute("SELECT * FROM eval_runs ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
    return [_eval_summary(r, with_results=(i == 0)) for i, r in enumerate(rows)]


# ------------------------------------------------------------------ dashboard metrics
def _percentile(values: list[int], pct: float) -> int:
    if not values:
        return 0
    ordered = sorted(values)
    return ordered[min(len(ordered) - 1, int(round(pct * (len(ordered) - 1))))]


def metrics(days: int = 7) -> dict:
    days = max(1, min(days, 90))
    since = _now() - dt.timedelta(days=days)
    with _conn() as c:
        rows = [dict(r) for r in c.execute(
            "SELECT * FROM requests WHERE ts >= ? AND username != 'eval' ORDER BY id", (_stamp(since),)
        )]
        guard = [dict(r) for r in c.execute(
            "SELECT kind, count(*) AS count FROM guardrail_events WHERE ts >= ? GROUP BY kind ORDER BY count DESC",
            (_stamp(since),),
        )]
        fb = c.execute(
            "SELECT sum(rating = 1) AS up, sum(rating = -1) AS down FROM feedback WHERE ts >= ?", (_stamp(since),)
        ).fetchone()

    latencies = [r["latency_ms"] for r in rows if not r["blocked"]]
    totals = {
        "questions": len(rows),
        "users": len({r["username"] for r in rows}),
        "blocked": sum(r["blocked"] for r in rows),
        "errors": sum(1 for r in rows if r["error"]),
        "avg_latency_ms": int(statistics.mean(latencies)) if latencies else 0,
        "p95_latency_ms": _percentile(latencies, 0.95),
        "tokens_in": sum(r["tokens_in"] for r in rows),
        "tokens_out": sum(r["tokens_out"] for r in rows),
        "llm_calls": sum(r["llm_calls"] for r in rows),
        "cost_usd": round(sum(r["cost_usd"] for r in rows), 4),
    }

    day_list = [(_now() - dt.timedelta(days=i)).strftime("%Y-%m-%d") for i in range(days - 1, -1, -1)]
    per_day = {d: {"day": d, "questions": 0, "blocked": 0, "errors": 0} for d in day_list}
    for r in rows:
        d = per_day.get(r["ts"][:10])
        if d:
            d["questions"] += 1
            d["blocked"] += r["blocked"]
            d["errors"] += 1 if r["error"] else 0

    by_source: dict[str, int] = {}
    lat_by_source: dict[str, list[int]] = {}
    users: dict[str, dict] = {}
    for r in rows:
        by_source[r["source_used"]] = by_source.get(r["source_used"], 0) + 1
        if not r["blocked"]:
            lat_by_source.setdefault(r["source_used"], []).append(r["latency_ms"])
        u = users.setdefault(r["username"], {"username": r["username"], "questions": 0, "tokens": 0})
        u["questions"] += 1
        u["tokens"] += r["tokens_in"] + r["tokens_out"]

    return {
        "days": days,
        "totals": totals,
        "by_day": list(per_day.values()),
        "by_source": sorted(({"source": k, "count": v} for k, v in by_source.items()), key=lambda x: -x["count"]),
        "latency_by_source": [{"source": k, "avg_ms": int(statistics.mean(v))} for k, v in lat_by_source.items()],
        "top_users": sorted(users.values(), key=lambda u: -u["questions"])[:10],
        "guardrails": guard,
        "feedback": {"up": int(fb["up"] or 0), "down": int(fb["down"] or 0)},
        "recent": [
            {"ts": r["ts"], "username": r["username"], "source": r["source_used"],
             "latency_ms": r["latency_ms"], "question": r["question"]}
            for r in reversed(rows[-15:])
        ],
        "evals": list_eval_runs(10),
    }
