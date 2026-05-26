"""シート行の SKU マージ（Lock / Keep 列を尊重）。"""
from __future__ import annotations

from typing import Any

FLAG_VALUES = frozenset({"Y", "YES", "1", "TRUE", "ON"})


def is_flag_set(value: Any) -> bool:
    return str(value or "").strip().upper() in FLAG_VALUES


def record_to_row(header: list[str], record: dict[str, Any]) -> list:
    return [str(record.get(col, "") or "") for col in header]


def merge_rows_by_key(
    header: list[str],
    existing_records: list[dict[str, Any]],
    new_rows: list[list],
    *,
    key: str = "SKU",
    lock_column: str | None = None,
    keep_column: str | None = None,
    drop_unlocked_not_in_new: bool = True,
    preserve_all_existing: bool = False,
) -> list[list]:
    """既存行と新規行をキーでマージ。Lock/Keep 行は上書きしない。"""
    if key not in header:
        raise ValueError(f"header に {key} がありません")

    key_idx = header.index(key)
    lock_idx = header.index(lock_column) if lock_column and lock_column in header else None
    keep_idx = header.index(keep_column) if keep_column and keep_column in header else None

    by_key: dict[str, list] = {}
    for rec in existing_records:
        sku = str(rec.get(key, "")).strip()
        if not sku:
            continue
        row = record_to_row(header, rec)
        locked = lock_idx is not None and is_flag_set(row[lock_idx])
        kept = keep_idx is not None and is_flag_set(row[keep_idx])
        if preserve_all_existing or locked or kept:
            by_key[sku] = row

    new_keys: set[str] = set()
    for raw in new_rows:
        row = list(raw[: len(header)])
        if len(row) < len(header):
            row.extend([""] * (len(header) - len(row)))
        sku = str(row[key_idx]).strip()
        if not sku:
            continue
        new_keys.add(sku)
        old = by_key.get(sku)
        if old is not None:
            if lock_idx is not None and is_flag_set(old[lock_idx]):
                continue
            if keep_idx is not None and is_flag_set(old[keep_idx]):
                continue
        by_key[sku] = row

    if not drop_unlocked_not_in_new:
        for rec in existing_records:
            sku = str(rec.get(key, "")).strip()
            if sku and sku not in by_key:
                by_key[sku] = record_to_row(header, rec)

    return list(by_key.values())
