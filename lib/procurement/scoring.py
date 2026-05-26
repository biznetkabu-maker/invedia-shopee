"""調達スコア（0–100）。"""
from __future__ import annotations

import re

_VARIANT_PATTERN = re.compile(
    r"/|／|色|カラー|号|サイズ|\d+\s?ml|\d+\s?g|枚|本|セット",
    re.IGNORECASE,
)


def score_procurement_row(
    *,
    search_query: str,
    web_price: int,
    weight_g: int,
    web_source: str = "",
    amazon_in_stock: bool = False,
    amazon_lead_days: int = 99,
) -> int:
    score = 0

    if web_source and web_price > 0:
        score += 30
    elif amazon_in_stock:
        score += 25

    if 0 < web_price <= 1500:
        score += 15
    elif 0 < web_price <= 2500:
        score += 8

    if weight_g <= 300:
        score += 10
    elif weight_g <= 500:
        score += 5

    words = search_query.split()
    if 1 <= len(words) <= 8:
        score += 10
    elif len(words) <= 12:
        score += 5

    if amazon_in_stock and amazon_lead_days <= 1:
        score += 20
    elif amazon_in_stock and amazon_lead_days <= 2:
        score += 10

    if _VARIANT_PATTERN.search(search_query):
        score -= 20

    if web_price > 3000:
        score -= 10

    return max(0, min(100, score))


def tier_from_score(score: int, *, min_jit_score: int, min_po_score: int) -> str:
    from lib.procurement.models import TIER_BLOCK, TIER_JIT, TIER_PO_ONLY

    if score >= min_jit_score:
        return TIER_JIT
    if score >= min_po_score:
        return TIER_PO_ONLY
    return TIER_BLOCK
