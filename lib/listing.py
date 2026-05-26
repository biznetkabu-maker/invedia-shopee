"""Profit_Calculator から Listing_Ready への自動転記（手動 Decision / Keep 保護）。"""
from __future__ import annotations

from typing import Any

import pandas as pd

from config.settings import LAUNCH_MODE, LISTING_MIN_MARGIN
from lib.category import resolve_category_id
from lib.channel_gate import ChannelGateReport, evaluate_gates, print_channel_summary, row_channel_eligibility
from lib.sheets import write_table
from lib.sku import BrandMatcher, clean_product_title
from lib.table_merge import is_flag_set

LISTING_HEADER = [
    "SKU",
    "JAN",
    "Title_EN",
    "Title_JP",
    "Search_Query",
    "Price_SGD",
    "Price_MYR",
    "Cost_JPY",
    "Profit",
    "Weight_g",
    "Category_ID",
    "Margin",
    "Margin_MY",
    "Signal",
    "Decision",
    "Procurement_Score",
    "Fulfillment_Tier",
    "OpenLogi_Stock",
    "Best_Source",
    "Eligible_Shopee_SG",
    "Eligible_Shopee_MY",
    "Eligible_EBay",
    "Gate_Notes",
    "Decision_Lock",
    "Keep",
]


def filter_go_export_rows(df: pd.DataFrame, *, channel: str = "shopee_sg") -> pd.DataFrame:
    """Step4 / launch_plan 用: Go 行 + チャネル Eligible。"""
    if df.empty or "Decision" not in df.columns:
        return df.iloc[0:0]
    go = df[df["Decision"].astype(str).str.upper() == "GO"].copy()
    if LAUNCH_MODE and "Fulfillment_Tier" in go.columns:
        from lib.procurement.models import LAUNCH_GO_TIERS

        go = go[go["Fulfillment_Tier"].astype(str).isin(LAUNCH_GO_TIERS)]
    eligible_col = {
        "shopee_sg": "Eligible_Shopee_SG",
        "shopee_my": "Eligible_Shopee_MY",
        "ebay_us": "Eligible_EBay",
    }.get(channel)
    if eligible_col and eligible_col in go.columns:
        go = go[go[eligible_col].astype(str).str.upper() == "Y"]
    return go


def parse_margin(margin_str: str) -> float:
    try:
        return float(str(margin_str).replace("%", "").strip())
    except ValueError:
        return 0.0


def decide_action(
    margin: float,
    signal: str,
    min_go_margin: float,
    *,
    fulfillment_tier: str = "",
    launch_mode: bool | None = None,
) -> str | None:
    if signal == "🔴":
        return None
    decision: str | None = None
    if signal == "🔵" and margin >= min_go_margin:
        decision = "Go"
    elif signal == "🟡" or margin >= 5.0:
        decision = "Review"

    if decision != "Go":
        return decision

    use_launch = LAUNCH_MODE if launch_mode is None else launch_mode
    if use_launch and fulfillment_tier:
        from lib.procurement.models import LAUNCH_GO_TIERS

        if fulfillment_tier not in LAUNCH_GO_TIERS:
            return "Review"
    return "Go"


def _is_locked(record: dict[str, str]) -> bool:
    return is_flag_set(record.get("Decision_Lock", ""))


def _is_kept(record: dict[str, str]) -> bool:
    return is_flag_set(record.get("Keep", ""))


def _index_by_column(df: pd.DataFrame, key_col: str) -> dict[str, dict[str, str]]:
    if df.empty or key_col not in df.columns:
        return {}
    index: dict[str, dict[str, str]] = {}
    for row in df.to_dict("records"):
        key = str(row.get(key_col, "")).strip()
        if key:
            index[key] = row
    return index


def _row_to_list(row: dict[str, str]) -> list:
    return [
        row.get("SKU", ""),
        row.get("JAN", ""),
        row.get("Title_EN", ""),
        row.get("Title_JP", ""),
        row.get("Search_Query", ""),
        row.get("Price_SGD", ""),
        row.get("Price_MYR", ""),
        row.get("Cost_JPY", ""),
        row.get("Profit", ""),
        row.get("Weight_g", row.get("Weight", "200")),
        row.get("Category_ID", ""),
        row.get("Margin", ""),
        row.get("Margin_MY", ""),
        row.get("Signal", ""),
        row.get("Decision", ""),
        row.get("Procurement_Score", ""),
        row.get("Fulfillment_Tier", ""),
        row.get("OpenLogi_Stock", ""),
        row.get("Best_Source", ""),
        row.get("Eligible_Shopee_SG", ""),
        row.get("Eligible_Shopee_MY", ""),
        row.get("Eligible_EBay", ""),
        row.get("Gate_Notes", ""),
        row.get("Decision_Lock", ""),
        row.get("Keep", ""),
    ]


def sync_listing_ready(
    profit_rows: list[dict[str, Any]],
    sourcing_df: pd.DataFrame,
    import_df: pd.DataFrame,
    existing_df: pd.DataFrame | None = None,
    *,
    matcher: BrandMatcher | None = None,
    min_go_margin: float | None = None,
    partial_queries: list[str] | None = None,
    gate_report: ChannelGateReport | None = None,
    dry_run: bool = False,
) -> int:
    """自動転記。Decision_Lock / Keep=Y の行は上書きしない。"""
    threshold = min_go_margin if min_go_margin is not None else LISTING_MIN_MARGIN
    by_sku = _index_by_column(sourcing_df, "SKU")
    by_query = _index_by_column(sourcing_df, "Search_Query")
    import_by_query = _index_by_column(import_df, "Search_Query")

    existing_by_sku = _index_by_column(existing_df, "SKU") if existing_df is not None else {}
    merged_by_sku: dict[str, list] = {}
    partial = partial_queries is not None
    allowed_queries = {q.strip() for q in (partial_queries or []) if q.strip()}

    if partial:
        for sku, old in existing_by_sku.items():
            merged_by_sku[sku] = _row_to_list(old)
    else:
        for sku, old in existing_by_sku.items():
            if _is_locked(old) or _is_kept(old):
                merged_by_sku[sku] = _row_to_list(old)

    pending: list[dict[str, Any]] = []
    for item in profit_rows:
        sku = str(item["sku"])
        query = str(item["search_query"])
        if partial and query not in allowed_queries:
            continue

        signal = str(item["signal"])
        margin = parse_margin(str(item["margin"]))
        tier = str(item.get("fulfillment_tier", "")).strip()
        decision = decide_action(margin, signal, threshold, fulfillment_tier=tier)
        if decision is None:
            continue

        old = existing_by_sku.get(sku, {})
        if _is_locked(old) or _is_kept(old):
            continue

        src = by_sku.get(sku) or by_query.get(query) or {}
        imp = import_by_query.get(query) or {}
        title_en = str(imp.get("Title_EN", "") or query).strip()
        title_jp = str(imp.get("Title_JP", "") or query).strip()
        jan = str(src.get("JAN", "") or item.get("jan", "")).strip()
        weight = str(
            src.get("Weight_g") or src.get("Weight") or src.get("weight") or "200"
        )
        category = str(item.get("category_id", "")).strip() or resolve_category_id(
            query,
            matcher=matcher,
            sourcing_row=src,
            import_row=imp,
            title_en=title_en,
        )
        pending.append(
            {
                "item": item,
                "sku": sku,
                "query": query,
                "signal": signal,
                "margin": margin,
                "margin_my_value": item.get("margin_my_value"),
                "tier": tier,
                "decision": decision,
                "jan": jan,
                "title_en": title_en,
                "title_jp": title_jp,
                "weight": weight,
                "category": category,
                "old": old,
            }
        )

    preview = [
        {
            "Decision": row["decision"],
            "Margin": row["item"]["margin"],
            "Profit": row["item"].get("profit", ""),
            "JAN": row["jan"],
            "Fulfillment_Tier": row["tier"],
        }
        for row in pending
    ]
    report = gate_report or evaluate_gates(
        pd.DataFrame(preview) if preview else (existing_df if existing_df is not None else pd.DataFrame())
    )

    go_count = 0
    review_count = 0
    locked_kept = sum(
        1 for old in existing_by_sku.values() if _is_locked(old) or _is_kept(old)
    )
    updated = 0

    for row in pending:
        item = row["item"]
        sku = row["sku"]
        decision = row["decision"]
        elig = row_channel_eligibility(
            decision=decision,
            margin=row["margin"],
            margin_my=row.get("margin_my_value"),
            fulfillment_tier=row["tier"],
            jan=row["jan"],
            report=report,
        )
        keep_val = str(row["old"].get("Keep", "")) if row["old"] else ""
        merged_by_sku[sku] = [
            sku,
            row["jan"],
            row["title_en"],
            row["title_jp"],
            row["query"],
            item["price_sgd"],
            str(item.get("price_myr", "")),
            str(item.get("cost_jpy", "")),
            str(item.get("profit", "")),
            row["weight"],
            row["category"],
            item["margin"],
            str(item.get("margin_my", "")),
            row["signal"],
            decision,
            str(item.get("procurement_score", "")),
            row["tier"],
            str(item.get("openlogi_stock", "")),
            str(item.get("best_source", "")),
            elig["Eligible_Shopee_SG"],
            elig["Eligible_Shopee_MY"],
            elig["Eligible_EBay"],
            elig["Gate_Notes"],
            str(row["old"].get("Decision_Lock", "")),
            keep_val,
        ]
        updated += 1
        if decision == "Go":
            go_count += 1
        else:
            review_count += 1

    listing_rows = list(merged_by_sku.values())
    mode = "部分" if partial else "全件"
    print(
        f"📋 Listing_Ready ({mode}): {len(listing_rows)} 件 "
        f"(Go={go_count}, Review={review_count}, 更新={updated}, 保護={locked_kept})"
    )
    print("💡 Keep=Y … 行を残す / Decision_Lock=Y … Decision を固定")
    print_channel_summary(report)

    if listing_rows and not dry_run:
        write_table("Listing_Ready", LISTING_HEADER, listing_rows)

    return len(listing_rows)
