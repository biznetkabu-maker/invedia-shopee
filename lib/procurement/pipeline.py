"""Step 3 向け Sourcing enrichment ラッパー。"""
from __future__ import annotations

import pandas as pd

from lib.procurement.aggregator import enrich_sourcing_dataframe
from lib.procurement.models import EnrichedSourcing, TIER_JIT, TIER_STOCK


def enrich_for_profit_step(sourcing_df: pd.DataFrame) -> tuple[pd.DataFrame, list[EnrichedSourcing]]:
    return enrich_sourcing_dataframe(sourcing_df)


def procurement_summary(enriched: list[EnrichedSourcing]) -> dict[str, int]:
    summary = {"STOCK": 0, "JIT": 0, "PO_ONLY": 0, "BLOCK": 0, "amazon_hits": 0}
    for row in enriched:
        tier = row.fulfillment_tier
        if tier in summary:
            summary[tier] += 1
        if row.amazon_price > 0:
            summary["amazon_hits"] += 1
    return summary


def print_procurement_summary(enriched: list[EnrichedSourcing]) -> None:
    stats = procurement_summary(enriched)
    print(
        "📦 調達 Tier: "
        f"STOCK={stats['STOCK']} JIT={stats['JIT']} "
        f"PO_ONLY={stats['PO_ONLY']} BLOCK={stats['BLOCK']} "
        f"| Amazon CSV 一致={stats['amazon_hits']}"
    )
    stock_rows = [r for r in enriched if r.fulfillment_tier == TIER_STOCK]
    if stock_rows:
        labels = ", ".join(f"{r.sku}({r.procurement_score})" for r in stock_rows[:8])
        print(f"   OpenLogi 在庫候補: {labels}")
