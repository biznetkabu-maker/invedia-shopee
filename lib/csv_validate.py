"""Shopee 取込 CSV の列チェック。"""
from __future__ import annotations

from dataclasses import dataclass

import pandas as pd

TITLE_COLUMNS = ("Title", "item_name")
PRICE_COLUMNS = ("Price", "price")
SOLD_COLUMNS = ("Sold", "sold", "sales")
MARKET_COLUMNS = ("Market", "market")
SOURCE_KEYWORD_COLUMNS = ("Source_Keyword", "source_keyword")
ITEM_URL_COLUMNS = ("Item_URL", "item_url", "URL", "url")
SCRAPED_AT_COLUMNS = ("Scraped_At", "scraped_at")
SORT_COLUMNS = ("Sort", "sort")


@dataclass
class CsvValidation:
    ok: bool
    title_col: str | None
    price_col: str | None
    sold_col: str | None
    market_col: str | None
    source_keyword_col: str | None
    item_url_col: str | None
    scraped_at_col: str | None
    sort_col: str | None
    errors: list[str]
    warnings: list[str]


@dataclass
class IntakeCsvRow:
    title_en: str
    price: float
    sold: str
    market: str
    source_keyword: str
    item_url: str
    scraped_at: str
    sort: str


def _pick_column(columns: list[str], candidates: tuple[str, ...]) -> str | None:
    lower_map = {c.lower(): c for c in columns}
    for name in candidates:
        if name.lower() in lower_map:
            return lower_map[name.lower()]
    return None


def validate_shopee_csv(df: pd.DataFrame) -> CsvValidation:
    cols = [str(c) for c in df.columns]
    errors: list[str] = []
    warnings: list[str] = []

    title_col = _pick_column(cols, TITLE_COLUMNS)
    price_col = _pick_column(cols, PRICE_COLUMNS)
    sold_col = _pick_column(cols, SOLD_COLUMNS)
    market_col = _pick_column(cols, MARKET_COLUMNS)
    source_keyword_col = _pick_column(cols, SOURCE_KEYWORD_COLUMNS)
    item_url_col = _pick_column(cols, ITEM_URL_COLUMNS)
    scraped_at_col = _pick_column(cols, SCRAPED_AT_COLUMNS)
    sort_col = _pick_column(cols, SORT_COLUMNS)

    if not title_col:
        errors.append(
            f"商品名列がありません（必須: {', '.join(TITLE_COLUMNS)} のいずれか）"
        )
    if not price_col:
        warnings.append(
            f"価格列が見つかりません（{', '.join(PRICE_COLUMNS)}）。Price は 0 になります"
        )
    if not sold_col:
        warnings.append(
            f"販売数列が見つかりません（{', '.join(SOLD_COLUMNS)}）。Sold は 0 になります"
        )
    if not market_col:
        warnings.append("Market 列がありません（任意）")
    if df.empty:
        errors.append("CSV にデータ行がありません")

    return CsvValidation(
        ok=not errors,
        title_col=title_col,
        price_col=price_col,
        sold_col=sold_col,
        market_col=market_col,
        source_keyword_col=source_keyword_col,
        item_url_col=item_url_col,
        scraped_at_col=scraped_at_col,
        sort_col=sort_col,
        errors=errors,
        warnings=warnings,
    )


def _cell(row, col: str | None, default: str = "") -> str:
    if not col:
        return default
    return str(getattr(row, col, "") or default).strip()


def extract_intake_row(row, validation: CsvValidation) -> IntakeCsvRow:
    title_en = _cell(row, validation.title_col)

    price = 0.0
    if validation.price_col:
        try:
            raw = str(getattr(row, validation.price_col, 0) or 0).replace(",", "")
            price = float(raw)
        except (TypeError, ValueError):
            price = 0.0

    sold = _cell(row, validation.sold_col, "0") or "0"

    return IntakeCsvRow(
        title_en=title_en,
        price=price,
        sold=sold,
        market=_cell(row, validation.market_col).lower(),
        source_keyword=_cell(row, validation.source_keyword_col),
        item_url=_cell(row, validation.item_url_col),
        scraped_at=_cell(row, validation.scraped_at_col),
        sort=_cell(row, validation.sort_col),
    )


def extract_intake_fields(row, validation: CsvValidation) -> tuple[str, float, str]:
    parsed = extract_intake_row(row, validation)
    return parsed.title_en, parsed.price, parsed.sold
