"""Run the saved SQL queries in ./sql against an in-memory SQLite copy of the data."""
from __future__ import annotations

import sqlite3
from pathlib import Path

import pandas as pd

SQL_DIR = Path(__file__).resolve().parents[1] / "sql"
TABLES = {"marketing_daily": "marketing", "orders": "orders", "customers": "customers", "ab_tests": "ab_tests"}


def connect(data: dict[str, pd.DataFrame]) -> sqlite3.Connection:
    con = sqlite3.connect(":memory:", check_same_thread=False)
    for table, key in TABLES.items():
        df = data[key].copy()
        for col in df.select_dtypes("datetime").columns:
            df[col] = df[col].dt.strftime("%Y-%m-%d")
        df.to_sql(table, con, index=False)
    return con


def saved_queries() -> dict[str, str]:
    """Title (from the file's first comment line) -> SQL text."""
    out = {}
    for path in sorted(SQL_DIR.glob("*.sql")):
        text = path.read_text(encoding="utf-8")
        first = text.splitlines()[0]
        title = first.lstrip("- ").strip() if first.startswith("--") else path.stem
        out[title] = text
    return out


def run(con: sqlite3.Connection, query: str) -> pd.DataFrame:
    return pd.read_sql_query(query, con)
