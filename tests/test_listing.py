from lib.listing import decide_action, parse_margin


def test_parse_margin():
    assert parse_margin("15.5%") == 15.5


def test_decide_go():
    assert decide_action(16, "🔵", 15) == "Go"


def test_decide_review():
    assert decide_action(8, "🟡", 15) == "Review"


def test_decide_skip_red():
    assert decide_action(20, "🔴", 15) is None
