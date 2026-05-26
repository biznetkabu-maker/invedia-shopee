from lib.profit import calculate_listing, calculate_sls_shipping, get_signal


def test_shipping_500g():
    assert calculate_sls_shipping(400) == 800
    assert calculate_sls_shipping(600) > 800


def test_signal():
    assert get_signal(20) == "🔵"
    assert get_signal(10) == "🟡"
    assert get_signal(1) == "🔴"


def test_calculate_listing():
    r = calculate_listing(
        1000,
        200,
        ex_rate=124.0,
        comm_rate=0.15,
        target_profit=300,
        outbound_fee=380,
        material_fee=80,
    )
    assert r["price_sgd"] > 0
    assert r["profit"] > 0
