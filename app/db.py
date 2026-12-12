from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone
from typing import Any, Optional

from .config import DB_PATH

VALID_STATUSES = ("New", "Preparing", "Delivered", "Cancelled")

_CREATE_TABLE = """
CREATE TABLE IF NOT EXISTS orders (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    created_at TEXT NOT NULL,
    customer_name TEXT NOT NULL,
    phone TEXT NOT NULL,
    address TEXT NOT NULL,
    items_json TEXT NOT NULL,
    total INTEGER NOT NULL,
    status TEXT NOT NULL DEFAULT 'New'
)
"""


def _connect() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH, timeout=10)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    return conn


def init_db() -> None:
    with _connect() as conn:
        conn.execute(_CREATE_TABLE)


def create_order(
    customer_name: str,
    phone: str,
    address: str,
    items: list[dict[str, Any]],
    total: int,
) -> int:
    created_at = datetime.now(timezone.utc).isoformat(timespec="seconds")
    with _connect() as conn:
        cursor = conn.execute(
            """
            INSERT INTO orders (created_at, customer_name, phone, address, items_json, total, status)
            VALUES (?, ?, ?, ?, ?, ?, 'New')
            """,
            (
                created_at,
                customer_name,
                phone,
                address,
                json.dumps(items, ensure_ascii=False),
                total,
            ),
        )
        return int(cursor.lastrowid)


def _row_to_dict(row: sqlite3.Row) -> dict[str, Any]:
    data = dict(row)
    try:
        data["items"] = json.loads(data.pop("items_json"))
    except (json.JSONDecodeError, TypeError):
        data["items"] = data.pop("items_json", [])
    return data


def list_orders() -> list[dict[str, Any]]:
    with _connect() as conn:
        rows = conn.execute("SELECT * FROM orders ORDER BY id DESC").fetchall()
    return [_row_to_dict(row) for row in rows]


def get_order(order_id: int) -> Optional[dict[str, Any]]:
    with _connect() as conn:
        row = conn.execute("SELECT * FROM orders WHERE id = ?", (order_id,)).fetchone()
    return _row_to_dict(row) if row else None


def update_order_status(order_id: int, status: str) -> bool:
    if status not in VALID_STATUSES:
        return False
    with _connect() as conn:
        cursor = conn.execute(
            "UPDATE orders SET status = ? WHERE id = ?", (status, order_id)
        )
        return cursor.rowcount > 0
