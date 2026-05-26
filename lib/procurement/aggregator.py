"""Web / Amazon ソースの統合と Tier 割当。"""
from __future__ import annotations

from typing import Any

import pandas as pd

from config.settings import (
    PROCUREMENT_MIN_JIT_SCORE,
    PROCUREMENT_MIN_PO_SCORE,
    PROCUREMENT_PRICE_MODE,
    STOCK_SKU_COUNT,
)
from lib.procurement.amazon_manual import load_amazon_prices
from lib.procurement.models import (
    TIER_JIT,
    TIER_STOCK,
    AmazonOffer,
    EnrichedSourcing,
)
from lib.procurement.scoring import score_procurement_row, tier_from_score

PROCUREMENT_SOURCING_COLUMNS = [
    "Web_Price",
    "Web_Source",
    "Amazon_Price",
    "Amazon_URL",
    "Best_Price",
    "Best_Source",
    "Best_URL",
    "Procurement_Score",
    "Lead_Time_Days",
    "Fulfillment_Tier",
    "OpenLogi_Stock",
]


def _parse_int(value: Any, default: int = 0) -> int:
    try:
        return int(float(str(value).replace(",", "").strip() or default))
    except ValueError:
        return default


def _profit_price(web_price: int, amazon_price: int, amazon: AmazonOffer | None) -> int:
    if web_price <= 0 and amazon_price <= 0:
        return 0
    if web_price <= 0:
        return amazon_price
    if amazon_price <= 0 or amazon is None or not amazon.in_stock:
        return web_price
    if PROCUREMENT_PRICE_MODE == "conservative":
        return max(web_price, amazon_price)
    return min(web_price, amazon_price)


def enrich_row(row: dict[str, Any], amazon_by_jan: dict[str, AmazonOffer]) -> EnrichedSourcing:
    jan = str(row.get("JAN", "")).strip()
    query = str(row.get("Search_Query", "")).strip()
    weight_g = _parse_int(row.get("Weight_g") or row.get("Weight", 200), 200)

    web_price = _parse_int(
        row.get("Web_Price") or row.get("Cost_JPY") or row.get("Price", 0)
    )
    web_source = str(row.get("Web_Source") or row.get("Source", "")).strip()
    web_url = str(row.get("Web_URL") or row.get("URL", "")).strip()
    if web_price <= 0:
        web_price = _parse_int(row.get("Cost_JPY") or row.get("Price", 0))
        web_source = str(row.get("Source", web_source)).strip()
        web_url = str(row.get("URL", web_url)).strip()

    amazon = amazon_by_jan.get(jan)
    amazon_price = amazon.price_jpy if amazon and amazon.in_stock else 0
    amazon_url = amazon.url if amazon else ""

    best_price = _profit_price(web_price, amazon_price, amazon)
    if amazon and amazon.in_stock and amazon_price > 0:
        if best_price == amazon_price and (web_price <= 0 or amazon_price <= web_price):
            best_source = "Amazon"
            best_url = amazon_url
        elif web_price > 0 and (web_price <= amazon_price or amazon_price == 0):
            best_source = web_source or "Web"
            best_url = web_url
        else:
            best_source = "Amazon"
            best_url = amazon_url
    else:
        best_source = web_source or ("Web" if web_price > 0 else "")
        best_url = web_url

    lead_time = 3
    if amazon and amazon.in_stock:
        lead_time = min(lead_time, amazon.lead_days)
    if web_source and web_price > 0:
        lead_time = min(lead_time, 2)

    score = score_procurement_row(
        search_query=query,
        web_price=web_price,
        weight_g=weight_g,
        web_source=web_source,
        amazon_in_stock=bool(amazon and amazon.in_stock),
        amazon_lead_days=amazon.lead_days if amazon else 99,
    )
    tier = tier_from_score(
        score,
        min_jit_score=PROCUREMENT_MIN_JIT_SCORE,
        min_po_score=PROCUREMENT_MIN_PO_SCORE,
    )

    return EnrichedSourcing(
        sku=str(row.get("SKU", "")).strip(),
        jan=jan,
        search_query=query,
        weight_g=weight_g,
        category_id=str(row.get("Category_ID", "")).strip(),
        updated=str(row.get("Updated", "")).strip(),
        web_price=web_price,
        web_source=web_source,
        web_url=web_url,
        amazon_price=amazon_price,
        amazon_url=amazon_url,
        best_price=best_price,
        best_source=best_source,
        best_url=best_url,
        procurement_score=score,
        lead_time_days=lead_time,
        fulfillment_tier=tier,
        extra=dict(row),
    )


def assign_stock_tiers(rows: list[EnrichedSourcing]) -> list[EnrichedSourcing]:
    candidates = [
        r
        for r in rows
        if r.fulfillment_tier == TIER_JIT and r.best_price > 0 and r.procurement_score > 0
    ]
    candidates.sort(
        key=lambda r: (r.procurement_score, -r.best_price, -r.weight_g),
        reverse=True,
    )
    stock_skus = {r.sku for r in candidates[:STOCK_SKU_COUNT]}
    for row in rows:
        if row.sku in stock_skus:
            row.fulfillment_tier = TIER_STOCK
            row.openlogi_stock = "Y"
        else:
            row.openlogi_stock = ""
    return rows


def enriched_to_sourcing_row(base: dict[str, Any], enriched: EnrichedSourcing) -> list:
    from lib.research import SOURCING_HEADER

    values = {
        "SKU": enriched.sku or base.get("SKU", ""),
        "JAN": enriched.jan,
        "Search_Query": enriched.search_query,
        "Cost_JPY": enriched.best_price,
        "Weight_g": enriched.weight_g,
        "URL": enriched.best_url,
        "Source": enriched.best_source,
        "Category_ID": enriched.category_id or base.get("Category_ID", ""),
        "Updated": enriched.updated or base.get("Updated", ""),
        "Web_Price": enriched.web_price,
        "Web_Source": enriched.web_source,
        "Amazon_Price": enriched.amazon_price or "",
        "Amazon_URL": enriched.amazon_url,
        "Best_Price": enriched.best_price,
        "Best_Source": enriched.best_source,
        "Best_URL": enriched.best_url,
        "Procurement_Score": enriched.procurement_score,
        "Lead_Time_Days": enriched.lead_time_days,
        "Fulfillment_Tier": enriched.fulfillment_tier,
        "OpenLogi_Stock": enriched.openlogi_stock,
    }
    return [values.get(col, "") for col in SOURCING_HEADER]


def enrich_sourcing_records(records: list[dict[str, Any]]) -> tuple[list[EnrichedSourcing], list[list]]:
    amazon_by_jan = load_amazon_prices()
    enriched = [enrich_row(row, amazon_by_jan) for row in records]
    enriched = assign_stock_tiers(enriched)
    sheet_rows = [enriched_to_sourcing_row(rec, item) for rec, item in zip(records, enriched)]
    return enriched, sheet_rows


def enrich_sourcing_dataframe(df: pd.DataFrame) -> tuple[pd.DataFrame, list[EnrichedSourcing]]:
    records = df.to_dict("records")
    enriched, sheet_rows = enrich_sourcing_records(records)
    from lib.research import SOURCING_HEADER

    out_df = pd.DataFrame(sheet_rows, columns=SOURCING_HEADER)
    return out_df, enriched
