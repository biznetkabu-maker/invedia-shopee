"""Step 4: Listing_Ready (Go) から Shopee Mass Upload CSV を出力。"""
from __future__ import annotations

import argparse
import sys
from datetime import datetime
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from lib.console import setup_stdout  # noqa: E402

setup_stdout()

from config.settings import LAUNCH_MODE, OUTPUT_DIR  # noqa: E402
from lib.channel_gate import CHANNEL_SHOPEE_MY, CHANNEL_SHOPEE_SG, evaluate_gates, require_channel  # noqa: E402
from lib.cli import add_pipeline_args  # noqa: E402
from lib.listing import LISTING_HEADER, filter_go_export_rows  # noqa: E402
from lib.logging_setup import setup_logging  # noqa: E402
from lib.markets.shopee import MARKET_MY, MARKET_SG  # noqa: E402
from lib.sheets import ensure_worksheet, worksheet_dataframe  # noqa: E402

setup_logging("step04")

MARKET_CHANNELS = {
    MARKET_SG: CHANNEL_SHOPEE_SG,
    MARKET_MY: CHANNEL_SHOPEE_MY,
}
PRICE_COLUMNS = {
    MARKET_SG: "Price_SGD",
    MARKET_MY: "Price_MYR",
}


def parse_export_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Step 4: Shopee CSV Export")
    add_pipeline_args(parser)
    parser.add_argument(
        "--market",
        choices=[MARKET_SG, MARKET_MY],
        default=MARKET_SG,
        help="Shopee マーケット (sg / my)",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_export_args()
    market = args.market
    channel = MARKET_CHANNELS[market]
    price_col = PRICE_COLUMNS[market]
    label = market.upper()

    print(f"\n{'=' * 60}\n🚀 Step 4: Shopee CSV Export ({label})\n{'=' * 60}")
    if args.dry_run:
        print("  ※ dry-run: CSV は出力しません")

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    ensure_worksheet("Listing_Ready", LISTING_HEADER)
    data = worksheet_dataframe("Listing_Ready")

    try:
        require_channel(channel, evaluate_gates(data))
    except RuntimeError as exc:
        print(f"❌ {exc}")
        return

    if "Decision" not in data.columns:
        print("❌ Decision 列がありません")
        return

    export_targets = filter_go_export_rows(data, channel=channel)
    if export_targets.empty:
        print(f"❌ {label} 向け Eligible=Go 行がありません")
        return

    if price_col not in export_targets.columns or (
        export_targets[price_col].astype(str).str.strip() == ""
    ).all():
        print(f"❌ {price_col} が空です。Config に MY 設定があるか Step 3 を再実行してください")
        return

    if LAUNCH_MODE:
        print("  ※ LAUNCH_MODE: STOCK/JIT の Go のみ出力")

    if "Category_ID" in export_targets.columns:
        missing_cat = export_targets["Category_ID"].astype(str).str.strip() == ""
        if missing_cat.any():
            print(f"⚠️ Category_ID 空欄: {int(missing_cat.sum())} 件（要確認）")

    weight_col = "Weight_g" if "Weight_g" in export_targets.columns else "Weight"
    weights_kg = (
        pd.to_numeric(export_targets[weight_col], errors="coerce").fillna(200) / 1000
    ).round(2)

    shopee_csv = pd.DataFrame(
        {
            "Parent SKU": export_targets["SKU"],
            "Product Name": export_targets["Title_EN"],
            "Price": export_targets[price_col],
            "Stock": "20",
            "Weight": weights_kg,
            "Category ID": export_targets.get("Category_ID", ""),
            "Product Description": export_targets["Title_EN"]
            + " - High quality item from Japan.",
        }
    )

    if args.dry_run:
        print(f"[dry-run] 出力予定: {len(shopee_csv)} 件 ({label})")
        return

    save_path = OUTPUT_DIR / f"Shopee_Upload_{label}_{datetime.now().strftime('%Y%m%d_%H%M')}.csv"
    shopee_csv.to_csv(save_path, index=False, encoding="utf-8-sig")
    print(f"🎉 {len(shopee_csv)} 件 → {save_path}")


if __name__ == "__main__":
    main()
