from lib.markets.shopee import MARKET_MY, MARKET_SG, calculate_for_market, load_market_params


def test_myr_price_differs_from_sgd():
    conf = {
        "FX_SG": 124.3,
        "Fee_SG": 0.15,
        "MinProfit_SG": 300,
        "FX_MY": 32.0,
        "Fee_MY": 0.15,
        "MinProfit_MY": 300,
        "OpenLogi_Outbound": 380,
        "OpenLogi_Material": 80,
    }
    sg = load_market_params(conf, MARKET_SG)
    my = load_market_params(conf, MARKET_MY)
    purchase = 1000.0
    weight = 200.0
    outbound = 380.0
    material = 80.0

    result_sg = calculate_for_market(
        purchase, weight, sg, outbound_fee=outbound, material_fee=material
    )
    result_my = calculate_for_market(
        purchase, weight, my, outbound_fee=outbound, material_fee=material
    )

    assert result_sg["price_sgd"] > 0
    assert result_my["price_myr"] > 0
    assert result_sg["price_sgd"] != result_my["price_myr"]
    assert result_sg["signal"] in ("🔵", "🟡", "🔴")
