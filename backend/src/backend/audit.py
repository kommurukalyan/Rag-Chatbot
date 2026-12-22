import json
import sqlite3
import time

from .config import settings


def _conn():
    c = sqlite3.connect(settings.audit_db)
    c.execute(
        "CREATE TABLE IF NOT EXISTS audit (ts REAL, question TEXT, source_used TEXT, trace TEXT, latency REAL)"
    )
    return c


def log(question: str, source_used: str, trace: list[str], latency: float):
    with _conn() as c:
        c.execute(
            "INSERT INTO audit VALUES (?,?,?,?,?)",
            (time.time(), question, source_used, json.dumps(trace), latency),
        )