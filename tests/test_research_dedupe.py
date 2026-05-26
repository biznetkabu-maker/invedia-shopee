from lib.research import dedupe_sourcing_rows


def test_dedupe_keeps_latest():
    rows = [
        ["SKU-1", "111", "query A", 100, 200, "u1", "Yahoo", "cat", "t1"],
        ["SKU-2", "222", "query A", 90, 200, "u2", "Rakuten", "cat", "t2"],
    ]
    out = dedupe_sourcing_rows(rows)
    assert len(out) == 1
    assert out[0][3] == 90
