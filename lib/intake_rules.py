"""Step1 除外ルール（config/exclude_rules.json）。"""
from __future__ import annotations

import json
import re

from config.settings import EXCLUDE_RULES_PATH

_DEFAULT = {
    "exclude_keywords": ["Chocolate", "Snack", "Candy", "Food", "eSIM"],
    "set_pattern": r"(\d+\s?(pcs|pack|set)|x\s?\d+|BUNDLE)",
}


def load_exclude_rules() -> tuple[frozenset[str], re.Pattern[str]]:
    if EXCLUDE_RULES_PATH.exists():
        data = json.loads(EXCLUDE_RULES_PATH.read_text(encoding="utf-8"))
    else:
        data = _DEFAULT
    keywords = frozenset(k.lower() for k in data.get("exclude_keywords", []))
    pattern = re.compile(data.get("set_pattern", _DEFAULT["set_pattern"]), re.I)
    return keywords, pattern
