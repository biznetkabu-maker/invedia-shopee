"""Category_ID の自動解決（Master_Rules → キーワード → 既定値）。"""
from __future__ import annotations

import json
from functools import lru_cache
from typing import Any

from config.settings import CATEGORY_MAP_PATH, DEFAULT_CATEGORY_ID
from lib.sku import BrandMatcher, clean_product_title


@lru_cache(maxsize=1)
def _load_keyword_rules() -> tuple[str, list[tuple[frozenset[str], str]]]:
    default = DEFAULT_CATEGORY_ID
    rules: list[tuple[frozenset[str], str]] = []
    if not CATEGORY_MAP_PATH.exists():
        return default, rules
    data = json.loads(CATEGORY_MAP_PATH.read_text(encoding="utf-8"))
    default = str(data.get("default_category_id", default)).strip() or default
    for entry in data.get("keyword_rules", []):
        cid = str(entry.get("category_id", "")).strip()
        keys = entry.get("keywords", [])
        if cid and keys:
            rules.append((frozenset(str(k).upper() for k in keys), cid))
    return default, rules


def _from_rule(rule: dict[str, Any] | None) -> str:
    if not rule:
        return ""
    cid = str(rule.get("Category_ID", "")).strip()
    return "" if cid.lower() in ("", "nan", "none") else cid


def _from_row(row: dict[str, Any] | None) -> str:
    if not row:
        return ""
    for key in ("Category_ID", "Category ID", "category_id"):
        cid = str(row.get(key, "")).strip()
        if cid and cid.lower() not in ("nan", "none"):
            return cid
    return ""


def _from_keywords(text: str) -> str:
    _, rules = _load_keyword_rules()
    upper = text.upper()
    for keys, cid in rules:
        if any(k in upper for k in keys):
            return cid
    return ""


def resolve_category_id(
    query_or_title: str,
    *,
    matcher: BrandMatcher | None = None,
    matched_rule: dict[str, Any] | None = None,
    sourcing_row: dict[str, Any] | None = None,
    import_row: dict[str, Any] | None = None,
    title_en: str = "",
) -> str:
    """
    優先順位:
    1. Master_Rules マッチ（matched_rule または matcher）
    2. Sourcing / Research_Import 列
    3. 商品名キーワード（category_map.json）
    4. 既定 Category_ID
    """
    clean = clean_product_title(query_or_title)
    rule = matched_rule
    if rule is None and matcher is not None:
        rule = matcher.match(clean)

    for candidate in (
        _from_rule(rule),
        _from_row(sourcing_row),
        _from_row(import_row),
        _from_keywords(f"{clean} {title_en}"),
    ):
        if candidate:
            return candidate

    default, _ = _load_keyword_rules()
    return default
