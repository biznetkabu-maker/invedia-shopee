import json

import pandas as pd

from lib.channel_gate import (
    CHANNEL_EBAY_US,
    CHANNEL_SHOPEE_MY,
    CHANNEL_SHOPEE_SG,
    channel_allowed,
    evaluate_gates,
    row_channel_eligibility,
)


def _listing(go: int = 14, margin: float = 18.0, profit: int = 12000) -> pd.DataFrame:
    rows = []
    for i in range(go):
        rows.append(
            {
                "Decision": "Go",
                "Margin": f"{margin:.1f}%",
                "Profit": profit // go if go else 0,
                "JAN": f"490997813284{i % 10}",
                "Fulfillment_Tier": "STOCK" if i < 5 else "JIT",
            }
        )
    return pd.DataFrame(rows)


def test_shopee_sg_always_allowed(monkeypatch):
    monkeypatch.setattr("config.settings.ACTIVE_CHANNELS", ("shopee_sg",))
    report = evaluate_gates(_listing(go=14))
    assert channel_allowed(CHANNEL_SHOPEE_SG, report)
    assert not channel_allowed(CHANNEL_EBAY_US, report)


def test_my_unlock_when_gates_pass(tmp_path, monkeypatch):
    gate_path = tmp_path / "channel_gates.json"
    gate_path.write_text(
        json.dumps(
            {
                "gate_thresholds": {
                    "min_go_skus": 10,
                    "min_avg_margin_pct": 15.0,
                    "min_amazon_coverage_pct": 0.0,
                    "min_stock_skus": 5,
                },
                "channels": {
                    "shopee_sg": {"requires_gates": []},
                    "shopee_my": {
                        "requires_gates": [
                            "min_go_skus",
                            "min_avg_margin_pct",
                            "min_amazon_coverage_pct",
                            "min_stock_skus",
                        ]
                    },
                    "ebay_us": {"requires_gates": ["min_go_skus"]},
                },
            }
        ),
        encoding="utf-8",
    )
    monkeypatch.setattr("config.settings.CHANNEL_GATES_PATH", gate_path)
    monkeypatch.setattr("lib.channel_gate.CHANNEL_GATES_PATH", gate_path)
    from lib.channel_gate import clear_gate_config_cache

    clear_gate_config_cache()
    monkeypatch.setattr(
        "config.settings.ACTIVE_CHANNELS", ("shopee_sg", "shopee_my")
    )
    report = evaluate_gates(_listing(go=14, margin=18.0))
    assert report.channel_unlocked(CHANNEL_SHOPEE_MY)
    assert channel_allowed(CHANNEL_SHOPEE_MY, report)


def test_row_eligibility_sg_only(monkeypatch):
    monkeypatch.setattr("config.settings.ACTIVE_CHANNELS", ("shopee_sg",))
    monkeypatch.setattr("lib.channel_gate.LAUNCH_MODE", False)
    report = evaluate_gates(pd.DataFrame())
    elig = row_channel_eligibility(
        decision="Go",
        margin=20.0,
        fulfillment_tier="STOCK",
        jan="4909978132842",
        report=report,
    )
    assert elig["Eligible_Shopee_SG"] == "Y"
    assert elig["Eligible_Shopee_MY"] == ""
    assert elig["Eligible_EBay"] == ""
