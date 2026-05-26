"""再構築後の稼働確認（接続・シート・ロジック・任意でライブテスト）。"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from lib.console import setup_stdout  # noqa: E402

setup_stdout()

from config.settings import SHEET_NAME, get_deepl_auth_key, get_service_account_info  # noqa: E402
from config.settings import SCRAPER_SELECTORS_PATH  # noqa: E402
from lib.config_validate import validate_config  # noqa: E402
from lib.scraper_config import load_scraper_config  # noqa: E402
from lib.csv_io import latest_shopee_csv  # noqa: E402
from lib.research import FAILED_HEADER  # noqa: E402
from lib.listing import LISTING_HEADER, decide_action, parse_margin  # noqa: E402
from lib.profit import calculate_listing  # noqa: E402
from lib.sheets import ensure_worksheet, get_workbook, list_spreadsheet_titles  # noqa: E402

REQUIRED_SHEETS = (
    "Research_Import",
    "Sourcing",
    "Research_Failed",
    "Master_Rules",
    "Config",
    "Profit_Calculator",
    "Listing_Ready",
)


def check_static() -> list[str]:
    errors: list[str] = []
    try:
        get_service_account_info()
    except (RuntimeError, ValueError) as exc:
        errors.append(str(exc))
    try:
        get_deepl_auth_key()
    except RuntimeError as exc:
        errors.append(str(exc))
    csv = latest_shopee_csv()
    if csv is None:
        errors.append("Downloads に Shopee_*.csv がありません")
    else:
        print(f"  CSV: {csv.name}")
    return errors


def check_sheets() -> list[str]:
    errors: list[str] = []
    titles = list_spreadsheet_titles()
    print(f"  接続可能: {titles}")
    if SHEET_NAME not in titles:
        errors.append(f"'{SHEET_NAME}' が共有されていません")
        return errors

    wb = get_workbook()
    existing = {ws.title for ws in wb.worksheets()}
    for name in REQUIRED_SHEETS:
        if name not in existing:
            if name == "Listing_Ready":
                ensure_worksheet(name, LISTING_HEADER)
                print(f"  作成: {name}")
            elif name == "Research_Failed":
                ensure_worksheet(name, FAILED_HEADER)
                print(f"  作成: {name}")
            else:
                errors.append(f"シート '{name}' がありません")
    return errors


def check_logic() -> None:
    assert decide_action(16.0, "🔵", 15.0) == "Go"
    assert decide_action(3.0, "🔴", 15.0) is None
    r = calculate_listing(
        1000, 200, ex_rate=124.3, comm_rate=0.15, target_profit=300,
        outbound_fee=380, material_fee=80,
    )
    assert r["price_sgd"] > 0
    print("  利益・出品判定ロジック: OK")


def run_live_step1() -> None:
    import subprocess

    script = Path(__file__).parent / "step01_intake.py"
    subprocess.run([sys.executable, str(script)], check=True)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--live-step1",
        action="store_true",
        help="Step1 を実際に実行（Research_Import を上書き）",
    )
    args = parser.parse_args()

    print(f"=== Invedia 稼働確認 ===\n対象: {SHEET_NAME}\n")

    print("[1] 静的チェック")
    errs = check_static()
    if errs:
        for e in errs:
            print(f"  NG: {e}")
        sys.exit(1)
    print("  OK")

    print("\n[2] Google スプレッドシート")
    errs = check_sheets()
    if errs:
        for e in errs:
            print(f"  NG: {e}")
        sys.exit(1)
    print("  OK")

    print("\n[3] Config 必須キー")
    try:
        validate_config(strict=True)
        print("  OK")
    except RuntimeError as exc:
        print(f"  NG: {exc}")
        sys.exit(1)

    print("\n[4] スクレイパー設定")
    if not SCRAPER_SELECTORS_PATH.exists():
        print(f"  NG: {SCRAPER_SELECTORS_PATH} がありません")
        sys.exit(1)
    cfg = load_scraper_config()
    print(f"  sources: {[s.name for s in cfg.sources]}")
    print("  OK")

    print("\n[5] ロジック")
    check_logic()

    if args.live_step1:
        print("\n[6] Step1 ライブ実行")
        run_live_step1()
    else:
        print("\n[6] Step1 ライブ実行: スキップ")
        print("  実行する場合: python scripts/verify_pipeline.py --live-step1")

    print("\n=== 確認完了 ===")


if __name__ == "__main__":
    main()
