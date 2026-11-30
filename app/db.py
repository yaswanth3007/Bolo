"""SQLite storage for the price list and finished bills.

Only final bills are stored. Draft bills live in the browser until the
shopkeeper says "done".
"""
from __future__ import annotations

import json
import os
import sqlite3
from contextlib import contextmanager

from .catalog import SEED_ITEMS

SCHEMA = """
CREATE TABLE IF NOT EXISTS items (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    unit TEXT NOT NULL,
    price REAL NOT NULL,
    max_qty REAL NOT NULL DEFAULT 50,
    te_name TEXT NOT NULL DEFAULT '',
    hi_name TEXT NOT NULL DEFAULT '',
    aliases TEXT NOT NULL DEFAULT '[]'
);
CREATE TABLE IF NOT EXISTS bills (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    bill_no TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL,
    lines TEXT NOT NULL,
    subtotal REAL NOT NULL,
    discount REAL NOT NULL,
    final_amount REAL NOT NULL,
    payment TEXT,
    language TEXT NOT NULL DEFAULT ''
);
"""


def db_path() -> str:
    return os.environ.get("DB_PATH") or os.path.join("data", "bolo.db")


@contextmanager
def session():
    path = db_path()
    folder = os.path.dirname(path)
    if folder:
        os.makedirs(folder, exist_ok=True)
    con = sqlite3.connect(path, timeout=10)
    con.row_factory = sqlite3.Row
    try:
        yield con
        con.commit()
    finally:
        con.close()


def init() -> None:
    with session() as con:
        con.executescript(SCHEMA)
        if con.execute("SELECT COUNT(*) FROM items").fetchone()[0] == 0:
            for it in SEED_ITEMS:
                con.execute(
                    "INSERT INTO items (name, unit, price, max_qty, te_name, hi_name, aliases)"
                    " VALUES (?, ?, ?, ?, ?, ?, ?)",
                    (it["name"], it["unit"], it["price"], it["max_qty"], it["te_name"], it["hi_name"],
                     json.dumps(it["aliases"], ensure_ascii=False)))


def _item(row: sqlite3.Row) -> dict:
    d = dict(row)
    d["aliases"] = json.loads(d["aliases"])
    return d


def list_items() -> list[dict]:
    with session() as con:
        return [_item(r) for r in con.execute("SELECT * FROM items ORDER BY id")]


def get_item(item_id: int) -> dict | None:
    with session() as con:
        row = con.execute("SELECT * FROM items WHERE id = ?", (item_id,)).fetchone()
        return _item(row) if row else None


def add_item(name: str, unit: str, price: float, aliases: list[str]) -> dict:
    with session() as con:
        cur = con.execute(
            "INSERT INTO items (name, unit, price, max_qty, aliases) VALUES (?, ?, ?, ?, ?)",
            (name, unit, price, 50, json.dumps(aliases, ensure_ascii=False)))
        item_id = cur.lastrowid
    return get_item(item_id)


def update_item(item_id: int, price: float | None = None, aliases: list[str] | None = None) -> dict | None:
    with session() as con:
        if price is not None:
            con.execute("UPDATE items SET price = ? WHERE id = ?", (price, item_id))
        if aliases is not None:
            con.execute("UPDATE items SET aliases = ? WHERE id = ?",
                        (json.dumps(aliases, ensure_ascii=False), item_id))
    return get_item(item_id)


def _bill(row: sqlite3.Row) -> dict:
    d = dict(row)
    d["lines"] = json.loads(d["lines"])
    return d


def add_bill(created_at: str, lines: list[dict], subtotal: float, discount: float, final_amount: float,
             payment: str | None, language: str) -> dict:
    with session() as con:
        cur = con.execute(
            "INSERT INTO bills (created_at, lines, subtotal, discount, final_amount, payment, language)"
            " VALUES (?, ?, ?, ?, ?, ?, ?)",
            (created_at, json.dumps(lines, ensure_ascii=False), subtotal, discount, final_amount, payment,
             language))
        bill_id = cur.lastrowid
        con.execute("UPDATE bills SET bill_no = ? WHERE id = ?", (f"B{bill_id:04d}", bill_id))
    return get_bill(bill_id)


def replace_bill(bill_id: int, lines: list[dict], subtotal: float, discount: float, final_amount: float,
                 payment: str | None) -> dict | None:
    """The newest final version of a reopened bill replaces the old one, so nothing is counted twice."""
    with session() as con:
        con.execute("UPDATE bills SET lines = ?, subtotal = ?, discount = ?, final_amount = ?, payment = ? WHERE id = ?",
                    (json.dumps(lines, ensure_ascii=False), subtotal, discount, final_amount, payment, bill_id))
    return get_bill(bill_id)


def get_bill(bill_id: int) -> dict | None:
    with session() as con:
        row = con.execute("SELECT * FROM bills WHERE id = ?", (bill_id,)).fetchone()
        return _bill(row) if row else None


def set_payment(bill_id: int, payment: str) -> dict | None:
    with session() as con:
        con.execute("UPDATE bills SET payment = ? WHERE id = ?", (payment, bill_id))
    return get_bill(bill_id)


def bills_on(day: str) -> list[dict]:
    """Bills created on a local date, given as YYYY-MM-DD."""
    with session() as con:
        rows = con.execute("SELECT * FROM bills WHERE created_at LIKE ? ORDER BY id", (day + "%",))
        return [_bill(r) for r in rows]
