"""Listing_Ready 行を eBay Inventory API 用ペイロードへ変換。"""
from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any

from config.settings import (
    EBAY_DEFAULT_IMAGE_URL,
    EBAY_DEFAULT_QUANTITY,
    EBAY_MARKETPLACE_CURRENCY,
    EBAY_SGD_TO_USD,
)
from lib.ebay_category import resolve_ebay_category_id


@dataclass(frozen=True)
class EbayListingDraft:
    sku: str
    title: str
    description: str
    category_id: str
    price_value: str
    currency: str
    quantity: int
    image_urls: list[str]
    weight_g: int


def sgd_to_usd_price(price_sgd: Any, *, rate: float = EBAY_SGD_TO_USD) -> str:
    try:
        sgd = float(str(price_sgd).replace(",", "").strip())
    except ValueError as exc:
        raise ValueError(f"Price_SGD が数値ではありません: {price_sgd}") from exc
    usd = max(0.99, math.ceil(sgd * rate * 100) / 100 - 0.01)
    return f"{usd:.2f}"


def build_description(title_en: str, title_jp: str = "") -> str:
    lines = [title_en.strip()]
    if title_jp.strip() and title_jp.strip() != title_en.strip():
        lines.append(title_jp.strip())
    lines.append("High quality item shipped from Japan.")
    return "\n".join(lines)


def row_to_draft(row: dict[str, Any]) -> EbayListingDraft:
    sku = str(row.get("SKU", "")).strip()
    title_en = str(row.get("Title_EN", "")).strip()
    title_jp = str(row.get("Title_JP", "")).strip()
    search_query = str(row.get("Search_Query", "")).strip()
    if not sku:
        raise ValueError("SKU が空です")
    if not title_en:
        raise ValueError(f"Title_EN が空です (SKU={sku})")
    if not EBAY_DEFAULT_IMAGE_URL:
        raise ValueError(
            "EBAY_DEFAULT_IMAGE_URL が未設定です。"
            " eBay 出品には最低1枚の画像 URL が必要です。"
        )

    weight_raw = row.get("Weight_g", row.get("Weight", "200"))
    try:
        weight_g = int(float(str(weight_raw).strip() or "200"))
    except ValueError:
        weight_g = 200

    return EbayListingDraft(
        sku=sku,
        title=title_en[:80],
        description=build_description(title_en, title_jp),
        category_id=resolve_ebay_category_id(title_en, title_jp, search_query),
        price_value=sgd_to_usd_price(row.get("Price_SGD", "")),
        currency=EBAY_MARKETPLACE_CURRENCY,
        quantity=EBAY_DEFAULT_QUANTITY,
        image_urls=[EBAY_DEFAULT_IMAGE_URL],
        weight_g=weight_g,
    )
