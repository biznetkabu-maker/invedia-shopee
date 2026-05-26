"""Config シート必須キー検証。"""
from __future__ import annotations

from config.settings import MY_CONFIG_KEYS, REQUIRED_CONFIG_KEYS
from lib.sheets import load_config


def validate_config(*, strict: bool = True) -> dict[str, float]:
    from config.settings import ACTIVE_CHANNELS

    conf = load_config()
    required = list(REQUIRED_CONFIG_KEYS)
    if "shopee_my" in ACTIVE_CHANNELS:
        required.extend(MY_CONFIG_KEYS)
    missing = [k for k in required if k not in conf]
    if missing and strict:
        raise RuntimeError(
            f"Config シートに必須キーがありません: {', '.join(missing)}"
        )
    if missing:
        return conf
    return conf
