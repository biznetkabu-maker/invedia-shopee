"""Sourcing 原価列の読み取り（Cost_JPY / 旧 Price 互換）。"""
from __future__ import annotations

from typing import Any

import pandas as pd

COST_COLUMNS = ("Cost_JPY", "Price")


def parse_cost(value: Any, default: int = 0) -> int:
    try:
        return int(float(str(value or "").replace(",", "").strip() or default))
    except ValueError:
        return default


def cost_from_row(row: dict[str, Any], default: int = 0) -> int:
    for col in COST_COLUMNS:
        if col in row and str(row.get(col, "")).strip():
            parsed = parse_cost(row[col], default)
            if parsed > 0 or str(row.get(col, "")).strip() == "0":
                return parsed
    return default


def cost_series(df: pd.DataFrame) -> pd.Series:
    for col in COST_COLUMNS:
        if col in df.columns:
            return pd.to_numeric(df[col], errors="coerce").fillna(0)
    return pd.Series([0.0] * len(df))
