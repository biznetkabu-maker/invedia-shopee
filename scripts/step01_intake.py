"""Step 1: Shopee CSV 取込・翻訳・Research_Import へ書き込み。"""
from __future__ import annotations

import os
import sys
from pathlib import Path

import deepl

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from lib.cli import parse_pipeline_args  # noqa: E402
from lib.console import setup_stdout  # noqa: E402

setup_stdout()

from config.settings import DEEPL_BATCH_SIZE, get_deepl_auth_key  # noqa: E402
from lib.csv_io import latest_shopee_csv, read_csv  # noqa: E402
from lib.csv_validate import extract_intake_row, validate_shopee_csv  # noqa: E402
from lib.deepl_cache import DeeplCache  # noqa: E402
from lib.intake_filters import load_intake_filters, passes_intake_filters  # noqa: E402
from lib.intake_rules import load_exclude_rules  # noqa: E402
from lib.logging_setup import setup_logging  # noqa: E402
from lib.sheets import copy_sheet_data, write_table  # noqa: E402
from lib.sku import clean_search_query  # noqa: E402

setup_logging("step01")
EXCLUDE_KEYWORDS, SET_PATTERN = load_exclude_rules()
IMPORT_HEADER = [
    "Search_Query",
    "Title_EN",
    "Title_JP",
    "Price",
    "Sold",
    "Market",
    "Source_Keyword",
    "Item_URL",
    "Scraped_At",
    "Sort",
]
INTAKE_MAX_ROWS = int(os.environ.get("INTAKE_MAX_ROWS", "0"))


def _should_skip(title_en: str) -> bool:
    lower = title_en.lower()
    return any(kw in lower for kw in EXCLUDE_KEYWORDS) or bool(
        SET_PATTERN.search(title_en)
    )


def main() -> None:
    args = parse_pipeline_args("Step 1: Intake")
    print(f"\n🚀 Step 1: Intake\n{'-' * 40}")
    if args.dry_run:
        print("  ※ dry-run: シートへは書き込みません")

    target = latest_shopee_csv()
    if target is None:
        print("❌ Downloads に Shopee_*.csv がありません")
        return
    print(f"📂 {target.name}")

    df_src = read_csv(target)
    validation = validate_shopee_csv(df_src)
    for warn in validation.warnings:
        print(f"⚠️ {warn}")
    if not validation.ok:
        for err in validation.errors:
            print(f"❌ {err}")
        return
    print(
        f"✓ 列: Title={validation.title_col}, Price={validation.price_col or '-'}, "
        f"Sold={validation.sold_col or '-'}"
    )

    filters = load_intake_filters()
    if filters.min_sold > 0 or filters.allowed_markets:
        print(
            f"🔎 取込フィルタ: min_sold={filters.min_sold:g}"
            + (
                f", markets={','.join(sorted(filters.allowed_markets))}"
                if filters.allowed_markets
                else ""
            )
        )

    if not args.dry_run:
        try:
            copy_sheet_data("Research_Import", "Research_Import_backup")
            print("💾 Research_Import_backup に退避")
        except Exception as exc:
            print(f"⚠️ バックアップスキップ: {exc}")

    pending: list = []
    skipped_filter = 0
    skipped_exclude = 0
    for row in df_src.itertuples(index=False):
        parsed = extract_intake_row(row, validation)
        if not parsed.title_en or _should_skip(parsed.title_en):
            skipped_exclude += 1
            continue
        ok, reason = passes_intake_filters(
            price=parsed.price,
            sold=parsed.sold,
            market=parsed.market,
            filters=filters,
        )
        if not ok:
            skipped_filter += 1
            continue
        pending.append(parsed)

    if skipped_filter:
        print(f"  フィルタ除外: {skipped_filter} 件")
    if skipped_exclude:
        print(f"  除外ルール: {skipped_exclude} 件")

    if not pending:
        print("❌ 取込対象がありません")
        return

    if INTAKE_MAX_ROWS > 0:
        pending = pending[:INTAKE_MAX_ROWS]
        print(f"  ※ テスト: 先頭 {len(pending)} 件のみ")

    cache = DeeplCache()
    translator = deepl.Translator(get_deepl_auth_key())
    new_list: list[list] = []

    titles_en = [item.title_en for item in pending]
    titles_jp = cache.resolve_many(translator, titles_en, DEEPL_BATCH_SIZE)

    for item, title_jp in zip(pending, titles_jp):
        new_list.append(
            [
                clean_search_query(title_jp),
                item.title_en,
                title_jp,
                item.price,
                item.sold,
                item.market,
                item.source_keyword,
                item.item_url,
                item.scraped_at,
                item.sort,
            ]
        )

    cache.save()

    if cache.enabled:
        print(
            f"  翻訳: 計 {cache.stats.total} 件 "
            f"(キャッシュ {cache.stats.hits} / API {cache.stats.api_calls} / 新規保存 {cache.stats.new_entries})"
        )
    else:
        print(f"  翻訳: {len(pending)} 件（キャッシュ無効）")

    if args.dry_run:
        print(f"\n[dry-run] Research_Import に書き込む件数: {len(new_list)}")
        return

    write_table("Research_Import", IMPORT_HEADER, new_list)
    print(f"\n✅ 完了：{len(new_list)} 件")


if __name__ == "__main__":
    main()
