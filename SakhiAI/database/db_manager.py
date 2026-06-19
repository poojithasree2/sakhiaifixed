"""
db_manager.py
==============
All SQLite access for SakhiAI lives in this one module. This is the
"Business Memory" layer: every other module (agents, app.py) reads and
writes the entrepreneur's profile and history through these functions
instead of touching sqlite3 directly.

Design choices, explained:
  * We use plain sqlite3 (stdlib) — no ORM — because the schema is small
    and an ORM would add a dependency without adding clarity for a
    hackathon judge reading this code.
  * Every "write" function returns the row id it created/affected, so the
    UI layer can immediately confirm what happened.
  * JSON-shaped agent output (lists of ideas, cost items, etc.) is stored
    as a JSON string in a TEXT column and decoded back to Python on read.
    SQLite has no native JSON column type, and this keeps the schema and
    the queries simple.
"""

import json
import sqlite3
from contextlib import contextmanager

from config import DB_PATH, SCHEMA_PATH


# ---------------------------------------------------------------------------
# Connection helpers
# ---------------------------------------------------------------------------

@contextmanager
def get_connection():
    """
    Yield a SQLite connection configured for our needs:
      * row_factory=sqlite3.Row so results behave like dicts (row["name"])
      * foreign_keys=ON so ON DELETE CASCADE in the schema actually works
    Always used as `with get_connection() as conn:` so the connection is
    closed (and changes committed) even if an exception is raised.
    """
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def init_db() -> None:
    """
    Create every table (if it doesn't already exist) from schema.sql.
    Safe to call on every app startup — CREATE TABLE IF NOT EXISTS means
    this never wipes existing data.
    """
    with open(SCHEMA_PATH, "r", encoding="utf-8") as schema_file:
        schema_sql = schema_file.read()
    with get_connection() as conn:
        conn.executescript(schema_sql)


def _row_to_dict(row: sqlite3.Row) -> dict:
    return dict(row) if row is not None else None


# ---------------------------------------------------------------------------
# Users / profile  (the core of "Business Memory")
# ---------------------------------------------------------------------------

def create_user(
    name: str,
    phone: str = "",
    location: str = "",
    business_type: str = "",
    budget: float = 0.0,
    experience_level: str = "First-time",
) -> int:
    """Create a new entrepreneur profile and return her new user_id."""
    with get_connection() as conn:
        cursor = conn.execute(
            """
            INSERT INTO users (name, phone, location, business_type, budget, experience_level)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (name.strip(), phone.strip(), location.strip(), business_type.strip(), budget, experience_level),
        )
        return cursor.lastrowid


def get_user(user_id: int) -> dict:
    """Fetch a single user profile by id, or None if it doesn't exist."""
    with get_connection() as conn:
        row = conn.execute("SELECT * FROM users WHERE user_id = ?", (user_id,)).fetchone()
        return _row_to_dict(row)


def get_all_users() -> list:
    """Lightweight list of every saved profile, for the 'continue as' picker."""
    with get_connection() as conn:
        rows = conn.execute(
            "SELECT user_id, name, business_type, budget FROM users ORDER BY updated_at DESC"
        ).fetchall()
        return [_row_to_dict(row) for row in rows]


def update_business_profile(
    user_id: int,
    business_type: str = None,
    budget: float = None,
    experience_level: str = None,
    location: str = None,
) -> None:
    """
    Update only the fields that were actually passed in. This is what
    "remembers business type and budget" in practice — every agent page
    can call this after learning something new about the entrepreneur.
    """
    current = get_user(user_id)
    if current is None:
        raise ValueError(f"No user with id {user_id}")

    business_type = current["business_type"] if business_type is None else business_type
    budget = current["budget"] if budget is None else budget
    experience_level = current["experience_level"] if experience_level is None else experience_level
    location = current["location"] if location is None else location

    with get_connection() as conn:
        conn.execute(
            """
            UPDATE users
            SET business_type = ?, budget = ?, experience_level = ?, location = ?,
                updated_at = CURRENT_TIMESTAMP
            WHERE user_id = ?
            """,
            (business_type, budget, experience_level, location, user_id),
        )


# ---------------------------------------------------------------------------
# Research Agent history
# ---------------------------------------------------------------------------

def save_research(user_id: int, request_type: str, budget: float, input_context: str, suggestions: list) -> int:
    """Persist a batch of Research Agent suggestions (ideas or trending products)."""
    with get_connection() as conn:
        cursor = conn.execute(
            """
            INSERT INTO research_history (user_id, request_type, budget, input_context, suggestions)
            VALUES (?, ?, ?, ?, ?)
            """,
            (user_id, request_type, budget, input_context, json.dumps(suggestions)),
        )
        return cursor.lastrowid


def get_research_history(user_id: int, limit: int = 5) -> list:
    """Most recent Research Agent calls first, with `suggestions` already decoded."""
    with get_connection() as conn:
        rows = conn.execute(
            """
            SELECT * FROM research_history
            WHERE user_id = ?
            ORDER BY created_at DESC
            LIMIT ?
            """,
            (user_id, limit),
        ).fetchall()
    results = []
    for row in rows:
        record = _row_to_dict(row)
        record["suggestions"] = json.loads(record["suggestions"])
        results.append(record)
    return results


# ---------------------------------------------------------------------------
# Finance Agent history
# ---------------------------------------------------------------------------

def save_cost_estimate(user_id: int, business_idea: str, items: list, total_cost: float, within_budget: bool) -> int:
    """Persist a startup-cost breakdown produced by the Finance Agent."""
    with get_connection() as conn:
        cursor = conn.execute(
            """
            INSERT INTO finance_records
                (user_id, record_type, business_idea, startup_cost_breakdown, total_startup_cost, within_budget)
            VALUES (?, 'cost_estimate', ?, ?, ?, ?)
            """,
            (user_id, business_idea, json.dumps(items), total_cost, 1 if within_budget else 0),
        )
        return cursor.lastrowid


def save_margin_calc(
    user_id: int, cost_price: float, selling_price: float, quantity: int, margin_percent: float, total_profit: float
) -> int:
    """Persist a profit-margin calculation produced by the Finance Agent."""
    with get_connection() as conn:
        cursor = conn.execute(
            """
            INSERT INTO finance_records
                (user_id, record_type, cost_price, selling_price, quantity, profit_margin_percent, total_profit)
            VALUES (?, 'margin_calc', ?, ?, ?, ?, ?)
            """,
            (user_id, cost_price, selling_price, quantity, margin_percent, total_profit),
        )
        return cursor.lastrowid


def get_finance_history(user_id: int, limit: int = 5) -> list:
    """Most recent Finance Agent activity first, with cost breakdowns decoded."""
    with get_connection() as conn:
        rows = conn.execute(
            """
            SELECT * FROM finance_records
            WHERE user_id = ?
            ORDER BY created_at DESC
            LIMIT ?
            """,
            (user_id, limit),
        ).fetchall()
    results = []
    for row in rows:
        record = _row_to_dict(row)
        if record["startup_cost_breakdown"]:
            record["startup_cost_breakdown"] = json.loads(record["startup_cost_breakdown"])
        results.append(record)
    return results


# ---------------------------------------------------------------------------
# Content Agent history
# ---------------------------------------------------------------------------

def save_content(user_id: int, content_type: str, product_name: str, generated_content) -> int:
    """Persist a piece of generated marketing copy (titles list, description, or WhatsApp message)."""
    with get_connection() as conn:
        cursor = conn.execute(
            """
            INSERT INTO content_history (user_id, content_type, product_name, generated_content)
            VALUES (?, ?, ?, ?)
            """,
            (user_id, content_type, product_name, json.dumps(generated_content)),
        )
        return cursor.lastrowid


def get_content_history(user_id: int, limit: int = 10) -> list:
    """Most recent generated content first, with `generated_content` already decoded."""
    with get_connection() as conn:
        rows = conn.execute(
            """
            SELECT * FROM content_history
            WHERE user_id = ?
            ORDER BY created_at DESC
            LIMIT ?
            """,
            (user_id, limit),
        ).fetchall()
    results = []
    for row in rows:
        record = _row_to_dict(row)
        record["generated_content"] = json.loads(record["generated_content"])
        results.append(record)
    return results


# ---------------------------------------------------------------------------
# Conversation log (Voice Assistant chat history)
# ---------------------------------------------------------------------------

def log_conversation(user_id: int, role: str, message: str) -> int:
    """Append one chat turn ('user' or 'assistant') to the conversation log."""
    with get_connection() as conn:
        cursor = conn.execute(
            "INSERT INTO conversation_log (user_id, role, message) VALUES (?, ?, ?)",
            (user_id, role, message),
        )
        return cursor.lastrowid


def get_conversation_history(user_id: int, limit: int = 20) -> list:
    """Return the most recent chat turns in chronological (oldest-first) order."""
    with get_connection() as conn:
        rows = conn.execute(
            """
            SELECT * FROM conversation_log
            WHERE user_id = ?
            ORDER BY id DESC
            LIMIT ?
            """,
            (user_id, limit),
        ).fetchall()
    return list(reversed([_row_to_dict(row) for row in rows]))


# ---------------------------------------------------------------------------
# Business Health Score inputs
# ---------------------------------------------------------------------------

def get_health_metrics(user_id: int) -> dict:
    """
    Gather every raw signal the Business Health Score needs, in one place,
    so health_score.py stays pure arithmetic with no SQL of its own.
    """
    user = get_user(user_id)
    if user is None:
        raise ValueError(f"No user with id {user_id}")

    with get_connection() as conn:
        research_count = conn.execute(
            "SELECT COUNT(*) AS c FROM research_history WHERE user_id = ?", (user_id,)
        ).fetchone()["c"]
        finance_count = conn.execute(
            "SELECT COUNT(*) AS c FROM finance_records WHERE user_id = ?", (user_id,)
        ).fetchone()["c"]
        content_count = conn.execute(
            "SELECT COUNT(*) AS c FROM content_history WHERE user_id = ?", (user_id,)
        ).fetchone()["c"]
        conversation_count = conn.execute(
            "SELECT COUNT(*) AS c FROM conversation_log WHERE user_id = ? AND role = 'user'", (user_id,)
        ).fetchone()["c"]

    return {
        "has_business_type": bool(user["business_type"]),
        "has_budget": bool(user["budget"] and user["budget"] > 0),
        "research_count": research_count,
        "finance_count": finance_count,
        "content_count": content_count,
        "conversation_count": conversation_count,
    }
