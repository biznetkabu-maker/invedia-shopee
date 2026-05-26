"""Step 1 取込フィルタ（config/intake_filters.json）。"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass
from functools import lru_cache
from typing import Any

from config.settings import INTAKE_FILTERS_PATH

_SOLD_PATTERNS = (
    re.compile(
        r"([0-9][0-9.,]*\+?)\s*([kKmM]?)\s*(?:sold|terjual|已售|dibeli|件售出)?",
        re.I,
    ),
    re.compile(
        r"(?:sold|terjual|已售|dibeli)\s*:?\s*([0-9][0-9.,]*\+?)\s*([kKmM]?)",
        re.I,
    ),
)


@dataclass(frozen=True)
class IntakeFilters:
    min_sold: float = 0.0
    min_price: float = 0.0
    max_price: float = 0.0
    allowed_markets: frozenset[str] = frozenset()


@dataclass(frozen=True)
class IntakeRowMeta:
    market: str = ""
    source_keyword: str = ""
    item_url: str = ""
    scraped_at: str = ""
    sort: str = ""


@lru_cache(maxsize=1)
def load_intake_filters() -> IntakeFilters:
    if not INTAKE_FILTERS_PATH.exists():
        return IntakeFilters()
    data = json.loads(INTAKE_FILTERS_PATH.read_text(encoding="utf-8"))
    allowed = data.get("allowed_markets", [])
    markets = frozenset(str(m).strip().lower() for m in allowed if str(m).strip())
    return IntakeFilters(
        min_sold=float(data.get("min_sold", 0) or 0),
        min_price=float(data.get("min_price", 0) or 0),
        max_price=float(data.get("max_price", 0) or 0),
        allowed_markets=markets,
    )


def parse_sold(value: Any) -> float:
    text = str(value or "0").strip().lower().replace(",", "")
    if not text:
        return 0.0
    for pattern in _SOLD_PATTERNS:
        match = pattern.search(text)
        if not match:
            continue
        number = match.group(1)
        suffix = (match.group(2) or "").lower()
        try:
            count = float(number.replace("+", ""))
        except ValueError:
            continue
        if suffix == "k":
            count *= 1000.0
        elif suffix == "m":
            count *= 1000000.0
        return count
    try:
        return float(text.replace("+", ""))
    except ValueError:
        return 0.0


def passes_intake_filters(
    *,
    price: float,
    sold: Any,
    market: str = "",
    filters: IntakeFilters | None = None,
) -> tuple[bool, str]:
    rules = filters or load_intake_filters()
    sold_num = parse_sold(sold)

    if rules.allowed_markets:
        mk = market.strip().lower()
        if mk and mk not in rules.allowed_markets:
            return False, f"market={mk}"

    if sold_num < rules.min_sold:
        return False, f"sold<{rules.min_sold:g}"

    if rules.min_price > 0 and price < rules.min_price:
        return False, f"price<{rules.min_price:g}"

    if rules.max_price > 0 and price > rules.max_price:
        return False, f"price>{rules.max_price:g}"

    return True, ""


def clear_intake_filters_cache() -> None:
    load_intake_filters.cache_clear()
