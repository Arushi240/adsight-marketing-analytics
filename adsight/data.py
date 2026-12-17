"""Load the project's CSV data, generating it first if it is missing."""
from __future__ import annotations

import importlib.util
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT / "data"
FILES = {
    "marketing": ("marketing_daily.csv", ["date"]),
    "orders": ("orders.csv", ["order_date"]),
    "customers": ("customers.csv", ["first_order_date"]),
    "ab_tests": ("ab_tests.csv", ["date"]),
}


def ensure_data() -> None:
    if all((DATA_DIR / name).exists() for name, _ in FILES.values()):
        return
    spec = importlib.util.spec_from_file_location("generate_data", ROOT / "scripts" / "generate_data.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    module.main()


def load_all() -> dict[str, pd.DataFrame]:
    ensure_data()
    return {key: pd.read_csv(DATA_DIR / name, parse_dates=dates) for key, (name, dates) in FILES.items()}
