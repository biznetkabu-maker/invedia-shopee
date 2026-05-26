"""チャネル拡張ゲート（Shopee SG → MY → eBay）。"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from functools import lru_cache
from typing import Any

import pandas as pd

from config.settings import (
    CHANNEL_GATES_PATH,
    EBAY_CLIENT_ID,
    EBAY_DEFAULT_IMAGE_URL,
    EBAY_FULFILLMENT_POLICY_ID,
    EBAY_PAYMENT_POLICY_ID,
    EBAY_RETURN_POLICY_ID,
    EBAY_TOKENS_PATH,
    LAUNCH_MODE,
)
from lib.procurement.amazon_manual import load_amazon_prices
from lib.procurement.models import LAUNCH_GO_TIERS

CHANNEL_SHOPEE_SG = "shopee_sg"
CHANNEL_SHOPEE_MY = "shopee_my"
CHANNEL_EBAY_US = "ebay_us"

ALL_CHANNELS = (CHANNEL_SHOPEE_SG, CHANNEL_SHOPEE_MY, CHANNEL_EBAY_US)


@dataclass
class GateResult:
    name: str
    label: str
    passed: bool
    actual: str
    required: str
    message: str


@dataclass
class ChannelGateReport:
    gate_results: dict[str, GateResult] = field(default_factory=dict)

    def gate_passed(self, name: str) -> bool:
        result = self.gate_results.get(name)
        return bool(result and result.passed)

    def channel_unlocked(self, channel: str) -> bool:
        cfg = _load_config()
        channel_cfg = cfg.get("channels", {}).get(channel, {})
        required = channel_cfg.get("requires_gates", [])
        if not required:
            return True
        return all(self.gate_passed(name) for name in required)

    def unlocked_channels(self) -> list[str]:
        return [ch for ch in ALL_CHANNELS if self.channel_unlocked(ch)]


@lru_cache(maxsize=1)
def _load_config() -> dict[str, Any]:
    if not CHANNEL_GATES_PATH.exists():
        return {"gate_thresholds": {}, "channels": {}}
    data = json.loads(CHANNEL_GATES_PATH.read_text(encoding="utf-8"))
    return data if isinstance(data, dict) else {}


def _threshold(name: str, default: Any) -> Any:
    thresholds = _load_config().get("gate_thresholds", {})
    return thresholds.get(name, default)


def _parse_margin(margin_str: str) -> float:
    try:
        return float(str(margin_str).replace("%", "").strip())
    except ValueError:
        return 0.0


def _launch_go_df(listing_df: pd.DataFrame) -> pd.DataFrame:
    if listing_df.empty or "Decision" not in listing_df.columns:
        return listing_df.iloc[0:0]
    go = listing_df[listing_df["Decision"].astype(str).str.upper() == "GO"].copy()
    if LAUNCH_MODE and "Fulfillment_Tier" in go.columns:
        go = go[go["Fulfillment_Tier"].astype(str).isin(LAUNCH_GO_TIERS)]
    return go


def _ebay_auth_ready() -> bool:
    if not EBAY_CLIENT_ID or not EBAY_DEFAULT_IMAGE_URL:
        return False
    if not all([EBAY_PAYMENT_POLICY_ID, EBAY_RETURN_POLICY_ID, EBAY_FULFILLMENT_POLICY_ID]):
        return False
    if not EBAY_TOKENS_PATH.exists():
        return False
    try:
        data = json.loads(EBAY_TOKENS_PATH.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return False
    return bool(str(data.get("refresh_token", "")).strip())


def evaluate_gates(
    listing_df: pd.DataFrame,
    *,
    amazon_jans_with_price: set[str] | None = None,
) -> ChannelGateReport:
    go_df = _launch_go_df(listing_df)
    go_count = len(go_df)

    margins: list[float] = []
    if not go_df.empty and "Margin" in go_df.columns:
        margins = [_parse_margin(v) for v in go_df["Margin"].tolist()]
    avg_margin = sum(margins) / len(margins) if margins else 0.0

    total_profit = 0
    if not go_df.empty and "Profit" in go_df.columns:
        total_profit = int(
            pd.to_numeric(go_df["Profit"], errors="coerce").fillna(0).sum()
        )

    stock_count = 0
    if not go_df.empty and "Fulfillment_Tier" in go_df.columns:
        stock_count = int((go_df["Fulfillment_Tier"].astype(str) == "STOCK").sum())

    amazon_coverage = 0.0
    if not go_df.empty and "JAN" in go_df.columns:
        jans = {str(j).strip() for j in go_df["JAN"] if str(j).strip()}
        if jans:
            offers = amazon_jans_with_price
            if offers is None:
                offers = set(load_amazon_prices().keys())
            amazon_coverage = len(jans & offers) / len(jans) * 100.0

    ebay_margin_min = float(_threshold("min_ebay_margin_pct", 12.0))
    ebay_eligible = sum(1 for m in margins if m >= ebay_margin_min)

    results: dict[str, GateResult] = {}

    def add(name: str, label: str, passed: bool, actual: str, required: str, message: str) -> None:
        results[name] = GateResult(name, label, passed, actual, required, message)

    min_go = int(_threshold("min_go_skus", 10))
    add(
        "min_go_skus",
        "Go SKU 数",
        go_count >= min_go,
        str(go_count),
        f">= {min_go}",
        f"Go {go_count}/{min_go} 件",
    )

    min_margin = float(_threshold("min_avg_margin_pct", 15.0))
    add(
        "min_avg_margin_pct",
        "Go 平均利益率",
        avg_margin >= min_margin,
        f"{avg_margin:.1f}%",
        f">= {min_margin:.1f}%",
        f"平均 Margin {avg_margin:.1f}%",
    )

    min_amazon = float(_threshold("min_amazon_coverage_pct", 80.0))
    add(
        "min_amazon_coverage_pct",
        "Amazon 価格入力率",
        amazon_coverage >= min_amazon,
        f"{amazon_coverage:.0f}%",
        f">= {min_amazon:.0f}%",
        f"Amazon CSV 一致 {amazon_coverage:.0f}%",
    )

    min_stock = int(_threshold("min_stock_skus", 5))
    add(
        "min_stock_skus",
        "STOCK Tier 数",
        stock_count >= min_stock,
        str(stock_count),
        f">= {min_stock}",
        f"STOCK {stock_count}/{min_stock} 件",
    )

    min_profit = int(_threshold("min_total_profit_jpy", 30000))
    add(
        "min_total_profit_jpy",
        "Go 合計利益（目安）",
        total_profit >= min_profit,
        f"{total_profit:,} 円",
        f">= {min_profit:,} 円",
        f"合計 Profit {total_profit:,} 円",
    )

    min_ebay_skus = int(_threshold("min_ebay_eligible_skus", 5))
    add(
        "min_ebay_eligible_skus",
        f"Margin>={ebay_margin_min:.0f}% の Go 数",
        ebay_eligible >= min_ebay_skus,
        str(ebay_eligible),
        f">= {min_ebay_skus}",
        f"eBay 候補 {ebay_eligible}/{min_ebay_skus} 件",
    )

    auth_ready = _ebay_auth_ready()
    add(
        "ebay_auth_ready",
        "eBay 認証・Policy",
        auth_ready,
        "OK" if auth_ready else "NG",
        "OAuth + Policy + 画像URL",
        "eBay 出品準備" if auth_ready else "ebay_auth_setup / Policy 未完了",
    )

    return ChannelGateReport(gate_results=results)


def channel_allowed(channel: str, report: ChannelGateReport | None = None) -> bool:
    from config.settings import ACTIVE_CHANNELS

    if channel not in ACTIVE_CHANNELS:
        return False
    if channel == CHANNEL_SHOPEE_SG:
        return True
    rep = report or evaluate_gates(pd.DataFrame())
    return rep.channel_unlocked(channel)


def require_channel(channel: str, report: ChannelGateReport | None = None) -> None:
    from config.settings import ACTIVE_CHANNELS

    cfg = _load_config().get("channels", {}).get(channel, {})
    label = cfg.get("label", channel)
    if channel not in ACTIVE_CHANNELS:
        raise RuntimeError(
            f"{label} は ACTIVE_CHANNELS に含まれていません。"
            f" 現在: {', '.join(ACTIVE_CHANNELS)}"
        )
    if channel == CHANNEL_SHOPEE_SG:
        return
    rep = report or evaluate_gates(pd.DataFrame())
    if rep.channel_unlocked(channel):
        return
    missing = []
    for gate_name in cfg.get("requires_gates", []):
        result = rep.gate_results.get(gate_name)
        if result and not result.passed:
            missing.append(result.message)
    detail = " / ".join(missing) if missing else "ゲート未達"
    raise RuntimeError(f"{label} はロック中です: {detail}")


def row_channel_eligibility(
    *,
    decision: str,
    margin: float,
    fulfillment_tier: str,
    jan: str,
    report: ChannelGateReport,
    margin_my: float | None = None,
) -> dict[str, str]:
    from config.settings import LISTING_MIN_MARGIN

    notes: list[str] = []
    is_go = decision == "Go"

    sg = "Y" if is_go and channel_allowed(CHANNEL_SHOPEE_SG, report) else ""

    my = ""
    if is_go and channel_allowed(CHANNEL_SHOPEE_MY, report):
        if margin_my is None:
            my = "Y"
        elif margin_my >= LISTING_MIN_MARGIN:
            my = "Y"
        else:
            notes.append(f"my: margin<{LISTING_MIN_MARGIN:.0f}%")
    elif is_go:
        notes.append("my: channel locked")

    ebay = ""
    ebay_margin = float(_threshold("min_ebay_margin_pct", 12.0))
    if (
        is_go
        and channel_allowed(CHANNEL_EBAY_US, report)
        and margin >= ebay_margin
        and _ebay_auth_ready()
        and len(jan) == 13
    ):
        ebay = "Y"
    elif is_go and channel_allowed(CHANNEL_EBAY_US, report) and margin < ebay_margin:
        notes.append(f"ebay: margin<{ebay_margin:.0f}%")
    elif is_go and not channel_allowed(CHANNEL_EBAY_US, report):
        notes.append("ebay: channel locked")

    if LAUNCH_MODE and is_go and fulfillment_tier and fulfillment_tier not in LAUNCH_GO_TIERS:
        sg = ""
        my = ""
        ebay = ""
        notes.append(f"launch: tier={fulfillment_tier}")

    return {
        "Eligible_Shopee_SG": sg,
        "Eligible_Shopee_MY": my,
        "Eligible_EBay": ebay,
        "Gate_Notes": "; ".join(dict.fromkeys(notes)),
    }


def clear_gate_config_cache() -> None:
    _load_config.cache_clear()


def print_channel_summary(report: ChannelGateReport) -> None:
    from config.settings import ACTIVE_CHANNELS

    cfg = _load_config().get("channels", {})
    print("🌐 チャネル拡張ステータス")
    print(f"   ACTIVE_CHANNELS: {', '.join(ACTIVE_CHANNELS)}")
    for channel in ALL_CHANNELS:
        meta = cfg.get(channel, {})
        label = meta.get("label", channel)
        if channel not in ACTIVE_CHANNELS:
            status = "未設定"
        elif report.channel_unlocked(channel):
            status = "利用可"
        else:
            status = "ロック"
        print(f"   - {label}: {status}")
    print("   詳細: python scripts/channel_status.py")
