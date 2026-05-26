"""利益・送料計算。"""
from __future__ import annotations

import math
from typing import Any


def calculate_sls_shipping(weight: float) -> int:
    if weight <= 500:
        return 800
    extra = math.ceil((weight - 500) / 100)
    return 800 + extra * 150


def get_signal(margin_percent: float) -> str:
    if margin_percent >= 15.0:
        return "🔵"
    if margin_percent >= 5.0:
        return "🟡"
    return "🔴"


def calculate_listing(
    purchase_price: float,
    weight_g: float,
    *,
    ex_rate: float,
    comm_rate: float,
    target_profit: float,
    outbound_fee: float,
    material_fee: float,
    price_offset: float = 0.1,
) -> dict[str, Any]:
    shipping = calculate_sls_shipping(weight_g)
    other_costs = outbound_fee + material_fee
    total_cost_jpy = purchase_price + shipping + other_costs + target_profit
    raw_local = (total_cost_jpy / (1 - comm_rate)) / ex_rate
    price_local = math.ceil(raw_local) - price_offset

    sales_jpy = price_local * ex_rate
    fee_jpy = sales_jpy * comm_rate
    actual_profit = sales_jpy - (purchase_price + fee_jpy + shipping + other_costs)
    margin = (actual_profit / sales_jpy) * 100 if sales_jpy > 0 else 0.0

    return {
        "price_sgd": price_local,
        "sales_jpy": sales_jpy,
        "fee_jpy": fee_jpy,
        "shipping": shipping,
        "other_costs": other_costs,
        "profit": actual_profit,
        "margin": margin,
        "signal": get_signal(margin),
    }
