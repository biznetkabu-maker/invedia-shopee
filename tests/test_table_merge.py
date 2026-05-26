from lib.table_merge import merge_rows_by_key


def test_merge_respects_profit_lock():
    header = ["SKU", "Margin", "Profit_Lock"]
    existing = [{"SKU": "A-1", "Margin": "10%", "Profit_Lock": "Y"}]
    new_rows = [["A-1", "20%", ""]]
    merged = merge_rows_by_key(
        header, existing, new_rows, lock_column="Profit_Lock"
    )
    assert merged[0][1] == "10%"


def test_merge_partial_preserves_other_rows():
    header = ["SKU", "Margin", "Profit_Lock"]
    existing = [
        {"SKU": "A-1", "Margin": "10%", "Profit_Lock": ""},
        {"SKU": "B-2", "Margin": "5%", "Profit_Lock": ""},
    ]
    new_rows = [["A-1", "22%", ""]]
    merged = merge_rows_by_key(
        header,
        existing,
        new_rows,
        lock_column="Profit_Lock",
        preserve_all_existing=True,
        drop_unlocked_not_in_new=False,
    )
    by_sku = {r[0]: r for r in merged}
    assert by_sku["A-1"][1] == "22%"
    assert by_sku["B-2"][1] == "5%"
