"""Research_Failed のクエリだけ再リサーチし、成功分は部分 Step3 を実行。"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from config.settings import AUTO_PARTIAL_STEP3  # noqa: E402
from lib.cli import parse_pipeline_args  # noqa: E402
from lib.console import setup_stdout  # noqa: E402
from lib.logging_setup import setup_logging  # noqa: E402
from lib.profit_pipeline import run_profit_step  # noqa: E402
from lib.research import FAILED_HEADER, ResearchBatch  # noqa: E402
from lib.sheets import get_workbook, write_table, worksheet_dataframe, worksheet_records  # noqa: E402
from lib.sku import BrandMatcher  # noqa: E402

setup_stdout()
setup_logging("retry_failed")


def main() -> None:
    args = parse_pipeline_args("Retry failed research")
    print("🔁 Research_Failed のみ再実行")
    if args.dry_run:
        print("  ※ dry-run: シートへは書き込みません")

    try:
        failed_records = worksheet_records("Research_Failed")
    except Exception:
        print("❌ Research_Failed がありません")
        return

    queries = [
        str(r.get("Search_Query", "")).strip()
        for r in failed_records
        if str(r.get("Search_Query", "")).strip()
    ]
    if not queries:
        print("✅ 対象なし")
        return

    matcher = BrandMatcher(worksheet_dataframe("Master_Rules"))
    batch = ResearchBatch(matcher)
    still_failed = batch.run_retry(queries)

    if args.dry_run:
        print(
            f"[dry-run] Sourcing +{len(batch.sourcing_rows)} 件, "
            f"回復 {len(batch.recovered_queries)} 件"
        )
        return

    if batch.sourcing_rows:
        get_workbook().worksheet("Sourcing").append_rows(
            batch.sourcing_rows, value_input_option="RAW"
        )
        print(f"✅ Sourcing +{len(batch.sourcing_rows)} 件")

    write_table("Research_Failed", FAILED_HEADER, batch.failed_rows_for_sheet())
    print(f"残り失敗 {len(still_failed)} 件")

    if batch.recovered_queries:
        if AUTO_PARTIAL_STEP3:
            print(f"\n▶ 部分 Step3（{len(batch.recovered_queries)} 件）")
            run_profit_step(
                partial_queries=batch.recovered_queries,
                dry_run=False,
            )
            print("💡 続けて Step 4 を実行してください")
        else:
            joined = ";".join(batch.recovered_queries)
            print("💡 部分 Step3:")
            print(f'   python scripts/step03_profit.py --partial-queries "{joined}"')
    else:
        print("💡 回復なし。Step 3 は不要です")


if __name__ == "__main__":
    main()
