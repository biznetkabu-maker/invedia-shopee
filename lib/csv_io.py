"""ローカル CSV 読み込み。"""
from __future__ import annotations

from pathlib import Path

import pandas as pd

from config.settings import DOWNLOADS_DIR


def latest_shopee_csv(directory: Path | None = None) -> Path | None:
    folder = directory or DOWNLOADS_DIR
    candidates = sorted(folder.glob("Shopee_*.csv"), key=lambda p: p.stat().st_mtime)
    return candidates[-1] if candidates else None


def read_csv(path: Path) -> pd.DataFrame:
    for encoding in ("utf-8-sig", "cp932"):
        try:
            return pd.read_csv(path, encoding=encoding)
        except UnicodeDecodeError:
            continue
    return pd.read_csv(path, encoding="utf-8-sig", errors="replace")
