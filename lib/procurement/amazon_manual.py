"""Amazon 手動価格 CSV（Phase B）。"""
from __future__ import annotations

import csv
from functools import lru_cache
from pathlib import Path

from config.settings import AMAZON_PRICES_PATH
from lib.procurement.models import AmazonOffer


def _parse_bool(value: str) -> bool:
    return str(value).strip().upper() in ("Y", "YES", "1", "TRUE", "在庫あり")


def _parse_int(value: str, default: int = 0) -> int:
    try:
        return int(float(str(value).replace(",", "").strip() or default))
    except ValueError:
        return default


@lru_cache(maxsize=1)
def load_amazon_prices(path: Path | None = None) -> dict[str, AmazonOffer]:
    csv_path = path or AMAZON_PRICES_PATH
    if not csv_path.exists():
        return {}

    offers: dict[str, AmazonOffer] = {}
    with csv_path.open(encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        for row in reader:
            jan = str(row.get("JAN", "") or row.get("jan", "")).strip()
            if len(jan) != 13 or not jan.isdigit():
                continue
            price = _parse_int(row.get("price_jpy", "") or row.get("Price", ""))
            if price <= 0:
                continue
            offers[jan] = AmazonOffer(
                jan=jan,
                price_jpy=price,
                url=str(row.get("url", "") or row.get("URL", "")).strip(),
                in_stock=_parse_bool(row.get("in_stock", "") or row.get("In_Stock", "Y")),
                lead_days=_parse_int(row.get("lead_days", "") or row.get("Lead_Days", ""), 1),
                seller_type=str(
                    row.get("seller_type", "") or row.get("Seller_Type", "")
                ).strip(),
            )
    return offers


def clear_amazon_price_cache() -> None:
    load_amazon_prices.cache_clear()
