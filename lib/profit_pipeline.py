"""Step 3: 利益計算・Listing 同期（全件 / 部分）。"""
from __future__ import annotations

import pandas as pd

from lib.config_validate import validate_config
from lib.category import resolve_category_id
from lib.listing import LISTING_HEADER, sync_listing_ready
from lib.logging_setup import setup_logging
from lib.markets.shopee import MARKET_MY, MARKET_SG, calculate_for_market, load_market_params, market_config_ready
from lib.procurement.pipeline import enrich_for_profit_step, print_procurement_summary
from lib.research import SOURCING_HEADER
from lib.sheets import (
    clear_sheet_cache,
    write_table,
    worksheet_dataframe,
    worksheet_records,
)
from lib.sku import BrandMatcher, clean_product_title, resolve_sku_codes
from lib.sourcing_cost import cost_series
from lib.table_merge import merge_rows_by_key

PROFIT_HEADER = [
    "SKU",
    "Search_Query",
    "Price_SGD",
    "Rate",
    "Sales_JPY",
    "Cost_JPY",
    "Fee_JPY",
    "Shipping",
    "Others",
    "Profit",
    "Margin",
    "Signal",
    "Profit_Lock",
]


def _weight_column(df: pd.DataFrame) -> pd.Series:
    for col in ("Weight_g", "Weight", "weight"):
        if col in df.columns:
            return pd.to_numeric(df[col], errors="coerce").fillna(200)
    return pd.Series([200.0] * len(df))


def _filter_sourcing(
    sourcing_df: pd.DataFrame, partial_queries: list[str] | None
) -> pd.DataFrame:
    if not partial_queries:
        return sourcing_df
    allowed = {q.strip() for q in partial_queries if q.strip()}
    if "Search_Query" not in sourcing_df.columns:
        return sourcing_df.iloc[0:0]
    mask = sourcing_df["Search_Query"].astype(str).str.strip().isin(allowed)
    return sourcing_df.loc[mask].copy()


def run_profit_step(
    *,
    partial_queries: list[str] | None = None,
    dry_run: bool = False,
) -> bool:
    setup_logging("step03")
    label = "部分" if partial_queries else "全件"
    print(f"🚀 Step 3: Profit + Listing ({label})")
    if dry_run:
        print("  ※ dry-run: シートへは書き込みません")

    clear_sheet_cache()
    conf = validate_config(strict=True)
    sg_params = load_market_params(conf, MARKET_SG)
    my_params = None
    if market_config_ready(conf, MARKET_MY):
        my_params = load_market_params(conf, MARKET_MY)
    else:
        from config.settings import ACTIVE_CHANNELS

        if "shopee_my" in ACTIVE_CHANNELS:
            print("⚠️ Shopee MY: Config に FX_MY / Fee_MY / MinProfit_MY がありません")
    outbound_fee = conf["OpenLogi_Outbound"]
    material_fee = conf["OpenLogi_Material"]

    sourcing_df = worksheet_dataframe("Sourcing", use_cache=True)
    if sourcing_df.empty:
        print("❌ Sourcing が空です")
        return False

    sourcing_df = _filter_sourcing(sourcing_df, partial_queries)
    if sourcing_df.empty:
        print("❌ 対象の Sourcing 行がありません")
        return False

    sourcing_df, enriched_rows = enrich_for_profit_step(sourcing_df)
    enriched_by_sku = {row.sku: row for row in enriched_rows if row.sku}
    enriched_by_query = {row.search_query: row for row in enriched_rows if row.search_query}
    print_procurement_summary(enriched_rows)

    import_df = worksheet_dataframe("Research_Import", use_cache=True)
    existing_listing = worksheet_dataframe("Listing_Ready", use_cache=True)
    existing_profit = worksheet_records("Profit_Calculator")
    matcher = BrandMatcher(worksheet_dataframe("Master_Rules", use_cache=True))

    prices = cost_series(sourcing_df)
    weights = _weight_column(sourcing_df)

    output: list[list] = []
    profit_meta: list[dict] = []
    imp_by_q = {
        str(r.get("Search_Query", "")): r for r in import_df.to_dict("records")
    }

    for idx, row in enumerate(sourcing_df.to_dict("records")):
        query = row.get("Search_Query", "Unknown")
        jan = str(row.get("JAN", "0000000000000")).strip()
        clean_name = clean_product_title(str(query))
        sku, _, _, matched = resolve_sku_codes(clean_name, matcher, jan)
        enriched = enriched_by_sku.get(sku) or enriched_by_query.get(str(query))
        imp = imp_by_q.get(str(query), {})
        title_en = str(imp.get("Title_EN", "") or query).strip()
        category_id = resolve_category_id(
            query,
            matcher=matcher,
            matched_rule=matched,
            sourcing_row=row,
            import_row=imp,
            title_en=title_en,
        )

        try:
            result = calculate_for_market(
                float(prices.iloc[idx]),
                float(weights.iloc[idx]),
                sg_params,
                outbound_fee=outbound_fee,
                material_fee=material_fee,
            )
            my_result = None
            if my_params is not None:
                my_result = calculate_for_market(
                    float(prices.iloc[idx]),
                    float(weights.iloc[idx]),
                    my_params,
                    outbound_fee=outbound_fee,
                    material_fee=material_fee,
                )
            margin_str = f"{result['margin']:.1f}%"
            margin_my_str = (
                f"{my_result['margin']:.1f}%" if my_result is not None else ""
            )
            output.append(
                [
                    sku,
                    query,
                    f"{result['price_sgd']:.2f}",
                    sg_params.fx_rate,
                    round(result["sales_jpy"]),
                    float(prices.iloc[idx]),
                    round(result["fee_jpy"]),
                    result["shipping"],
                    result["other_costs"],
                    round(result["profit"]),
                    margin_str,
                    result["signal"],
                    "",
                ]
            )
            profit_meta.append(
                {
                    "sku": sku,
                    "search_query": query,
                    "jan": jan,
                    "price_sgd": f"{result['price_sgd']:.2f}",
                    "price_myr": (
                        f"{my_result['price_myr']:.2f}" if my_result is not None else ""
                    ),
                    "cost_jpy": round(float(prices.iloc[idx])),
                    "profit": round(result["profit"]),
                    "margin": margin_str,
                    "margin_my": margin_my_str,
                    "margin_my_value": my_result["margin"] if my_result is not None else None,
                    "signal": result["signal"],
                    "category_id": category_id,
                    "procurement_score": enriched.procurement_score if enriched else "",
                    "fulfillment_tier": enriched.fulfillment_tier if enriched else "",
                    "openlogi_stock": enriched.openlogi_stock if enriched else "",
                    "best_source": enriched.best_source if enriched else "",
                }
            )
        except (TypeError, ValueError) as exc:
            print(f"❌ {sku}: {exc}")

    if not output:
        print("❌ 出力なし")
        return False

    is_partial = partial_queries is not None
    merged_profit = merge_rows_by_key(
        PROFIT_HEADER,
        existing_profit,
        output,
        key="SKU",
        lock_column="Profit_Lock",
        keep_column=None,
        drop_unlocked_not_in_new=not is_partial,
        preserve_all_existing=is_partial,
    )

    print(f"✅ Profit_Calculator: 計算 {len(output)} 件 → マージ後 {len(merged_profit)} 件")

    if not dry_run:
        write_table("Profit_Calculator", PROFIT_HEADER, merged_profit)
        write_table("Sourcing", SOURCING_HEADER, sourcing_df.values.tolist())
        sync_listing_ready(
            profit_meta,
            sourcing_df,
            import_df,
            existing_df=existing_listing,
            matcher=matcher,
            partial_queries=partial_queries,
        )
    else:
        print(f"  [dry-run] Listing 更新対象: {len(profit_meta)} 件")

    empty_cat = sum(1 for p in profit_meta if not p.get("category_id"))
    if empty_cat:
        print(f"⚠️ Category_ID 未設定: {empty_cat} 件")
    elif not dry_run:
        print("✅ Category_ID を全件付与")

    return True
