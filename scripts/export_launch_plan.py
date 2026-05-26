"""初月出品計画 CSV（STOCK / JIT の Go 行）。"""
from __future__ import annotations

import sys
from datetime import datetime
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from lib.console import setup_stdout  # noqa: E402

setup_stdout()

from config.settings import OUTPUT_DIR  # noqa: E402
from lib.listing import filter_go_export_rows  # noqa: E402
from lib.sheets import worksheet_dataframe  # noqa: E402


def main() -> None:
    df = worksheet_dataframe("Listing_Ready")
    if df.empty or "Decision" not in df.columns:
        print("❌ Listing_Ready が空、または Decision 列がありません")
        return

    go = filter_go_export_rows(df)
    if go.empty:
        print("❌ 出力対象の Go 行がありません")
        return

    if "Procurement_Score" in go.columns:
        go["_score"] = pd.to_numeric(go["Procurement_Score"], errors="coerce").fillna(0)
        go = go.sort_values("_score", ascending=False).drop(columns=["_score"])

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    ts = datetime.now().strftime("%Y%m%d_%H%M")
    path = OUTPUT_DIR / f"launch_plan_{ts}.csv"
    go.to_csv(path, index=False, encoding="utf-8-sig")

    stock = 0
    if "Fulfillment_Tier" in go.columns:
        stock = int((go["Fulfillment_Tier"].astype(str) == "STOCK").sum())
    print(f"🚀 出品計画: {len(go)} 件 (STOCK={stock}) → {path}")


if __name__ == "__main__":
    main()
