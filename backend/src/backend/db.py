"""Optional PostgreSQL access for the agent.

Everything the model writes passes through prepare() before it touches the database:
one SELECT only, allow-listed tables only, no risky functions, a row cap, and it runs
in a read-only transaction with a timeout.
"""
import datetime
import decimal

import psycopg
import sqlglot
from sqlglot import exp

from .config import settings


class UnsafeSQL(Exception):
    """Raised when generated SQL fails a safety check."""


def enabled() -> bool:
    return bool(settings.database_url)


def status() -> bool | None:
    """None = not configured, True = reachable, False = configured but unreachable."""
    if not enabled():
        return None
    try:
        with psycopg.connect(settings.database_url, connect_timeout=3) as conn:
            conn.execute("SELECT 1")
        return True
    except Exception:
        return False


# ------------------------------------------------------------------ schema for the prompt
_COLUMNS_SQL = """
SELECT c.table_name, c.column_name, c.data_type, d.description
FROM information_schema.columns c
LEFT JOIN pg_catalog.pg_statio_all_tables st
       ON st.schemaname = c.table_schema AND st.relname = c.table_name
LEFT JOIN pg_catalog.pg_description d
       ON d.objoid = st.relid AND d.objsubid = c.ordinal_position
WHERE c.table_schema = 'public' AND c.table_name = ANY(%s)
ORDER BY c.table_name, c.ordinal_position
"""

_FOREIGN_KEYS_SQL = """
SELECT conrelid::regclass::text, pg_get_constraintdef(oid)
FROM pg_constraint
WHERE contype = 'f' AND conrelid::regclass::text = ANY(%s)
"""

_schema_cache: str | None = None


def schema_text() -> str:
    """Describe the allowed tables (columns, types, comments, foreign keys) for the LLM."""
    global _schema_cache
    if _schema_cache:
        return _schema_cache
    with psycopg.connect(settings.database_url, connect_timeout=5) as conn:
        cols = conn.execute(_COLUMNS_SQL, (settings.db_allowed_tables,)).fetchall()
        fks = conn.execute(_FOREIGN_KEYS_SQL, (settings.db_allowed_tables,)).fetchall()
    tables: dict[str, list[str]] = {}
    for table, column, dtype, comment in cols:
        line = f"  {column} {dtype}" + (f"  -- {comment}" if comment else "")
        tables.setdefault(table, []).append(line)
    for table, definition in fks:
        tables.setdefault(table, []).append(f"  {definition}")
    if not tables:
        raise RuntimeError("None of DB_ALLOWED_TABLES were found in the database's public schema.")
    _schema_cache = "\n\n".join(f"TABLE {t} (\n" + ",\n".join(lines) + "\n)" for t, lines in tables.items())
    return _schema_cache


# ------------------------------------------------------------------ safety checks
_BLOCKED = (
    exp.Insert, exp.Update, exp.Delete, exp.Merge, exp.Drop, exp.Create, exp.Alter,
    exp.Command, exp.Into, exp.Copy, exp.Grant, exp.TruncateTable, exp.Set, exp.Lock,
)
_BLOCKED_FUNCTION_PREFIXES = ("pg_", "lo_", "dblink")
_BLOCKED_FUNCTIONS = {"set_config", "query_to_xml", "table_to_xml", "database_to_xml"}


def prepare(sql: str) -> str:
    """Validate the model's SQL and return a safe, normalised version (with a row limit)."""
    try:
        statements = [s for s in sqlglot.parse(sql, read="postgres") if s is not None]
    except sqlglot.errors.SqlglotError as e:
        raise UnsafeSQL(f"could not parse the SQL ({str(e).splitlines()[0]})")
    if len(statements) != 1:
        raise UnsafeSQL("exactly one statement is allowed")
    tree = statements[0]
    if not isinstance(tree, (exp.Select, exp.SetOperation)):
        raise UnsafeSQL("only SELECT statements are allowed")
    if tree.find(*_BLOCKED):
        raise UnsafeSQL("data-changing or administrative statements are not allowed")

    for func in tree.find_all(exp.Func):
        name = (func.name if isinstance(func, exp.Anonymous) else func.sql_name()).lower()
        if name.startswith(_BLOCKED_FUNCTION_PREFIXES) or name in _BLOCKED_FUNCTIONS:
            raise UnsafeSQL(f"function {name}() is not allowed")

    cte_names = {c.alias.lower() for c in tree.find_all(exp.CTE)}
    allowed = set(settings.db_allowed_tables)
    for table in tree.find_all(exp.Table):
        if not isinstance(table.this, exp.Identifier):
            raise UnsafeSQL("table-returning functions are not allowed")
        name = table.name.lower()
        if table.catalog or (table.db and table.db.lower() != "public"):
            raise UnsafeSQL(f"table {table.sql()} is outside the public schema")
        if name in cte_names and not table.db:
            continue
        if name not in allowed:
            raise UnsafeSQL(f"table '{name}' is not allowed (allowed: {', '.join(sorted(allowed))})")

    limit = tree.args.get("limit")
    current = None
    if limit is not None:
        try:
            current = int(limit.expression.name)
        except (ValueError, AttributeError):
            current = None
    if current is None or current > settings.db_max_rows:
        tree = tree.limit(settings.db_max_rows)
    return tree.sql(dialect="postgres")


# ------------------------------------------------------------------ running queries
def _plain(value):
    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    if isinstance(value, bytes):
        return value.decode("utf-8", "replace")
    if isinstance(value, (datetime.datetime, datetime.date)):
        return value.isoformat(sep=" ", timespec="minutes") if isinstance(value, datetime.datetime) else value.isoformat()
    if isinstance(value, decimal.Decimal):
        return float(value)
    return str(value)


def run_query(sql: str) -> tuple[str, dict]:
    """Validate, then run read-only. Returns (the SQL that ran, {'columns': [...], 'rows': [[...]]})."""
    safe_sql = prepare(sql)
    with psycopg.connect(settings.database_url, connect_timeout=5) as conn:
        conn.read_only = True
        with conn.cursor() as cur:
            cur.execute(f"SET LOCAL statement_timeout = {int(settings.db_timeout_ms)}")
            cur.execute(safe_sql)
            columns = [d.name for d in cur.description]
            rows = [[_plain(v) for v in r] for r in cur.fetchmany(settings.db_max_rows)]
    return safe_sql, {"columns": columns, "rows": rows}


def format_rows(result: dict) -> str:
    """Turn a result into a compact text table for the answer prompt."""
    if not result["rows"]:
        return "(no rows)"
    lines = [" | ".join(result["columns"])]
    lines += [" | ".join("" if v is None else str(v) for v in row) for row in result["rows"]]
    return "\n".join(lines)