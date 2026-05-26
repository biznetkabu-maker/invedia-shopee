"""Shopee マーケット別利益計算（SG / MY）。"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from lib.profit import calculate_listing

MARKET_SG = "sg"
MARKET_MY = "my"

CONFIG_KEYS = {
    MARKET_SG: ("FX_SG", "Fee_SG", "MinProfit_SG"),
    MARKET_MY: ("FX_MY", "Fee_MY", "MinProfit_MY"),
}

CHANNEL_BY_MARKET = {
    MARKET_SG: "shopee_sg",
    MARKET_MY: "shopee_my",
}


@dataclass(frozen=True)
class ShopeeMarketParams:
    code: str
    fx_rate: float
    fee_rate: float
    target_profit: float
    price_offset: float = 0.1


def market_config_ready(conf: dict[str, float], market: str) -> bool:
    keys = CONFIG_KEYS.get(market, ())
    return all(key in conf for key in keys)


def load_market_params(conf: dict[str, float], market: str) -> ShopeeMarketParams:
    keys = CONFIG_KEYS[market]
    fx_key, fee_key, profit_key = keys
    for key in keys:
        if key not in conf:
            raise KeyError(key)
    offset = 0.1 if market == MARKET_SG else 0.01
    return ShopeeMarketParams(
        code=market,
        fx_rate=float(conf[fx_key]),
        fee_rate=float(conf[fee_key]),
        target_profit=float(conf[profit_key]),
        price_offset=offset,
    )


def calculate_for_market(
    purchase_price: float,
    weight_g: float,
    params: ShopeeMarketParams,
    *,
    outbound_fee: float,
    material_fee: float,
) -> dict[str, Any]:
    result = calculate_listing(
        purchase_price,
        weight_g,
        ex_rate=params.fx_rate,
        comm_rate=params.fee_rate,
        target_profit=params.target_profit,
        outbound_fee=outbound_fee,
        material_fee=material_fee,
        price_offset=params.price_offset,
    )
    if params.code == MARKET_MY:
        result["price_myr"] = result["price_sgd"]
    return result


def active_shopee_markets(conf: dict[str, float]) -> list[str]:
    from config.settings import ACTIVE_CHANNELS

    markets: list[str] = []
    if MARKET_SG in _markets_from_channels(ACTIVE_CHANNELS) and market_config_ready(conf, MARKET_SG):
        markets.append(MARKET_SG)
    if MARKET_MY in _markets_from_channels(ACTIVE_CHANNELS) and market_config_ready(conf, MARKET_MY):
        markets.append(MARKET_MY)
    return markets


def _markets_from_channels(channels: tuple[str, ...]) -> set[str]:
    out: set[str] = set()
    if "shopee_sg" in channels:
        out.add(MARKET_SG)
    if "shopee_my" in channels:
        out.add(MARKET_MY)
    return out
