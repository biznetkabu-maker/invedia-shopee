"""調達 Tier と enriched 行のモデル。"""
from __future__ import annotations

from dataclasses import dataclass, field

TIER_STOCK = "STOCK"
TIER_JIT = "JIT"
TIER_PO_ONLY = "PO_ONLY"
TIER_BLOCK = "BLOCK"

LAUNCH_GO_TIERS = frozenset({TIER_STOCK, TIER_JIT})


@dataclass
class AmazonOffer:
    jan: str
    price_jpy: int
    url: str = ""
    in_stock: bool = True
    lead_days: int = 1
    seller_type: str = ""


@dataclass
class EnrichedSourcing:
    sku: str = ""
    jan: str = ""
    search_query: str = ""
    weight_g: int = 200
    category_id: str = ""
    updated: str = ""
    web_price: int = 0
    web_source: str = ""
    web_url: str = ""
    amazon_price: int = 0
    amazon_url: str = ""
    best_price: int = 0
    best_source: str = ""
    best_url: str = ""
    procurement_score: int = 0
    lead_time_days: int = 3
    fulfillment_tier: str = TIER_BLOCK
    openlogi_stock: str = ""
    extra: dict = field(default_factory=dict)
