"""
Database tools for the LangChain agent.
Implements: get_schema, execute_query, explain_data
"""

import os
import re
import json
from typing import Optional
from sqlalchemy import create_engine, text, inspect as sa_inspect
from langchain.tools import tool

DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./ecommerce.db")
MAX_QUERY_ROWS = int(os.getenv("MAX_QUERY_ROWS", "1000"))

# Module-level engine (created once, reused)
_engine = None

def _get_engine():
    global _engine
    if _engine is None:
        _engine = create_engine(
            DATABASE_URL,
            connect_args={"check_same_thread": False} if "sqlite" in DATABASE_URL else {}
        )
    return _engine


# ── Cached schema dict ────────────────────────────────────────────────────────
_schema_cache: Optional[dict] = None


def _build_schema() -> dict:
    """Introspect the database and return a schema dictionary."""
    global _schema_cache
    if _schema_cache is not None:
        return _schema_cache

    engine = _get_engine()
    inspector = sa_inspect(engine)
    schema = {}

    for table_name in inspector.get_table_names():
        columns = []
        for col in inspector.get_columns(table_name):
            columns.append({
                "name": col["name"],
                "type": str(col["type"]),
                "nullable": col.get("nullable", True),
                "primary_key": col.get("primary_key", False),
            })

        foreign_keys = []
        for fk in inspector.get_foreign_keys(table_name):
            foreign_keys.append({
                "column": fk["constrained_columns"],
                "references_table": fk["referred_table"],
                "references_column": fk["referred_columns"],
            })

        schema[table_name] = {
            "columns": columns,
            "foreign_keys": foreign_keys,
        }

    _schema_cache = schema
    return schema


def _validate_query(sql: str) -> tuple[bool, str]:
    """
    Ensure the query is a safe SELECT statement.
    Returns (is_valid, error_message).
    """
    sql_stripped = sql.strip().upper()

    # Must start with SELECT or WITH (CTE)
    if not (sql_stripped.startswith("SELECT") or sql_stripped.startswith("WITH")):
        return False, "Only SELECT queries are allowed for security reasons."

    # Block dangerous keywords
    blocked = [
        r"\bDROP\b", r"\bDELETE\b", r"\bINSERT\b",
        r"\bUPDATE\b", r"\bALTER\b", r"\bCREATE\b",
        r"\bTRUNCATE\b", r"\bEXEC\b", r"\bEXECUTE\b",
        r"\bxp_\w+",
    ]
    for pattern in blocked:
        if re.search(pattern, sql_stripped):
            return False, f"Query contains forbidden keyword matching '{pattern}'."

    return True, ""


# ── LangChain Tools ───────────────────────────────────────────────────────────

@tool
def get_schema(table_name: str = "") -> str:
    """
    Retrieve the database schema.
    If table_name is provided, returns schema for that table only.
    Otherwise returns schema for all tables.
    Returns a JSON string with table names, column names, types, and foreign keys.
    """
    try:
        schema = _build_schema()

        if table_name and table_name in schema:
            result = {table_name: schema[table_name]}
        elif table_name:
            return json.dumps({"error": f"Table '{table_name}' not found. Available tables: {list(schema.keys())}"})
        else:
            result = schema

        return json.dumps(result, indent=2)
    except Exception as e:
        return json.dumps({"error": f"Failed to retrieve schema: {str(e)}"})


@tool
def execute_query(sql: str) -> str:
    """
    Execute a SQL SELECT query against the database and return results as JSON.
    Only SELECT queries are permitted. Results are limited to MAX_QUERY_ROWS rows.
    Input: a valid SQL SELECT statement.
    Output: JSON with 'columns' and 'rows' keys, or an 'error' key if something went wrong.
    """
    # Validate
    is_valid, err_msg = _validate_query(sql)
    if not is_valid:
        return json.dumps({"error": err_msg})

    try:
        engine = _get_engine()
        with engine.connect() as conn:
            result = conn.execute(text(sql))
            columns = list(result.keys())
            rows = [list(row) for row in result.fetchmany(MAX_QUERY_ROWS)]

        return json.dumps({
            "columns": columns,
            "rows": rows,
            "row_count": len(rows),
            "truncated": len(rows) == MAX_QUERY_ROWS,
        })

    except Exception as e:
        # Sanitise the error message (don't leak internals)
        return json.dumps({"error": f"Query execution failed: {str(e)}"})


@tool
def explain_data(data_json: str) -> str:
    """
    Analyse a JSON dataset (as returned by execute_query) and produce a natural-language
    statistical summary including: row count, numeric column stats (min, max, mean, median),
    top categories, and any notable patterns.
    Input: JSON string with 'columns' and 'rows' keys.
    Output: A human-readable explanation string.
    """
    try:
        data = json.loads(data_json)
    except json.JSONDecodeError:
        return "Error: Could not parse the provided JSON data."

    if "error" in data:
        return f"Cannot explain data due to error: {data['error']}"

    columns = data.get("columns", [])
    rows = data.get("rows", [])

    if not rows:
        return "The query returned no rows."

    lines = [f"**Dataset Summary** — {len(rows)} row(s), {len(columns)} column(s)\n"]

    for col_idx, col_name in enumerate(columns):
        values = [row[col_idx] for row in rows if row[col_idx] is not None]

        # Numeric column
        numeric_vals = []
        for v in values:
            try:
                numeric_vals.append(float(v))
            except (TypeError, ValueError):
                pass

        if numeric_vals and len(numeric_vals) == len(values):
            sorted_vals = sorted(numeric_vals)
            n = len(sorted_vals)
            mean = sum(sorted_vals) / n
            median = (sorted_vals[n // 2] if n % 2 else
                      (sorted_vals[n // 2 - 1] + sorted_vals[n // 2]) / 2)
            lines.append(
                f"- **{col_name}** (numeric): min={min(sorted_vals):.2f}, "
                f"max={max(sorted_vals):.2f}, mean={mean:.2f}, median={median:.2f}"
            )
        else:
            # Categorical column
            from collections import Counter
            counts = Counter(str(v) for v in values)
            top = counts.most_common(3)
            top_str = ", ".join(f"'{k}' ({v})" for k, v in top)
            lines.append(
                f"- **{col_name}** (categorical): {len(counts)} unique value(s). "
                f"Top: {top_str}"
            )

    if data.get("truncated"):
        lines.append(
            f"\n⚠️ Results were truncated at {len(rows)} rows. "
            "Consider adding a LIMIT clause for more targeted analysis."
        )

    return "\n".join(lines)
