"""eBay Category_ID の解決（Shopee カテゴリとは別体系）。"""
from __future__ import annotations

import json
from functools import lru_cache

from config.settings import EBAY_CATEGORY_MAP_PATH, EBAY_DEFAULT_CATEGORY_ID


@lru_cache(maxsize=1)
def _load_keyword_rules() -> tuple[str, list[tuple[frozenset[str], str]]]:
    default = EBAY_DEFAULT_CATEGORY_ID
    rules: list[tuple[frozenset[str], str]] = []
    if not EBAY_CATEGORY_MAP_PATH.exists():
        return default, rules
    data = json.loads(EBAY_CATEGORY_MAP_PATH.read_text(encoding="utf-8"))
    default = str(data.get("default_category_id", default)).strip() or default
    for entry in data.get("keyword_rules", []):
        cid = str(entry.get("category_id", "")).strip()
        keys = entry.get("keywords", [])
        if cid and keys:
            rules.append((frozenset(str(k).upper() for k in keys), cid))
    return default, rules


def resolve_ebay_category_id(title_en: str, title_jp: str = "", search_query: str = "") -> str:
    text = f"{title_en} {title_jp} {search_query}".upper()
    _, rules = _load_keyword_rules()
    for keys, cid in rules:
        if any(k in text for k in keys):
            return cid
    default, _ = _load_keyword_rules()
    return default
