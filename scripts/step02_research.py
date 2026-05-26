"""Step 2: 国内リサーチ（並列）・Sourcing クリア・失敗リトライ。"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from lib.cli import parse_pipeline_args  # noqa: E402
from lib.console import setup_stdout  # noqa: E402

setup_stdout()

from config.settings import CLEAR_SOURCING  # noqa: E402
from lib.logging_setup import setup_logging  # noqa: E402
from lib.research import FAILED_HEADER, SOURCING_HEADER, ResearchBatch  # noqa: E402
from lib.sheets import (  # noqa: E402
    clear_worksheet_table,
    clear_sheet_cache,
    get_workbook,
    write_table,
    worksheet_dataframe,
    worksheet_records,
)
from lib.sku import BrandMatcher  # noqa: E402

setup_logging("step02")


def main() -> None:
    args = parse_pipeline_args("Step 2: Research")
    print(f"\n{'=' * 60}\n🚀 Step 2: Research (parallel)\n{'=' * 60}")
    if args.dry_run:
        print("  ※ dry-run: シートへは書き込みません")

    clear_sheet_cache()

    import_data = worksheet_records("Research_Import")
    if not import_data:
        print("❌ Research_Import が空です。Step 1 を先に実行してください。")
        return

    if not args.dry_run:
        if CLEAR_SOURCING:
            clear_worksheet_table("Sourcing", SOURCING_HEADER)
            print("🗑️ Sourcing をクリア")
        else:
            print("📎 Sourcing 追記モード")
    else:
        print(f"  [dry-run] 対象 {len(import_data)} 件")

    matcher = BrandMatcher(worksheet_dataframe("Master_Rules"))
    batch = ResearchBatch(matcher)
    batch.run(import_data)

    if args.dry_run:
        print(
            f"[dry-run] Sourcing {len(batch.sourcing_rows)} 件, "
            f"失敗 {len(batch.failed_queries)} 件"
        )
        return

    write_table("Sourcing", SOURCING_HEADER, batch.sourcing_rows)
    print(f"✅ Sourcing {len(batch.sourcing_rows)} 件（重複クエリは1件に集約）")

    wb = get_workbook()
    if batch.new_rules:
        wb.worksheet("Master_Rules").append_rows(batch.new_rules)
        print(f"📖 Master_Rules +{len(batch.new_rules)} 件")

    write_table("Research_Failed", FAILED_HEADER, batch.failed_rows_for_sheet())
    if batch.failed_queries:
        print(f"⚠️ Research_Failed {len(batch.failed_queries)} 件 → [R] で再試行可")
    else:
        print("✅ 全件成功。次は Step 3")


if __name__ == "__main__":
    main()
