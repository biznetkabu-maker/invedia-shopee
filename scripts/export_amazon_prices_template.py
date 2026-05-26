"""Sourcing から Amazon 手動価格 CSV（Phase B テンプレ）を生成。"""
from __future__ import annotations

import argparse
import csv
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from lib.console import setup_stdout  # noqa: E402

setup_stdout()

from config.settings import AMAZON_PRICES_PATH  # noqa: E402
from lib.sheets import worksheet_dataframe  # noqa: E402

HEADER = ["JAN", "price_jpy", "url", "in_stock", "lead_days", "seller_type", "notes"]


def _valid_jan(value: object) -> str:
    jan = str(value or "").strip()
    if len(jan) == 13 and jan.isdigit():
        return jan
    return ""


def _load_existing(path: Path) -> dict[str, dict[str, str]]:
    if not path.exists():
        return {}
    rows: dict[str, dict[str, str]] = {}
    with path.open(encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        for row in reader:
            jan = _valid_jan(row.get("JAN"))
            if jan:
                rows[jan] = {col: str(row.get(col, "") or "") for col in HEADER}
    return rows


def _sourcing_rows(*, go_only: bool) -> list[dict[str, str]]:
    sourcing = worksheet_dataframe("Sourcing", use_cache=False)
    if sourcing.empty or "JAN" not in sourcing.columns:
        return []

    go_skus: set[str] = set()
    if go_only:
        listing = worksheet_dataframe("Listing_Ready", use_cache=False)
        if not listing.empty and "Decision" in listing.columns and "SKU" in listing.columns:
            go = listing[listing["Decision"].astype(str).str.upper() == "GO"]
            go_skus = {str(s).strip() for s in go["SKU"] if str(s).strip()}

    rows: list[dict[str, str]] = []
    seen: set[str] = set()
    for record in sourcing.to_dict("records"):
        jan = _valid_jan(record.get("JAN"))
        if not jan or jan in seen:
            continue
        sku = str(record.get("SKU", "")).strip()
        if go_only and go_skus and sku not in go_skus:
            continue
        seen.add(jan)
        query = str(record.get("Search_Query", "") or sku).strip()
        note = query or sku
        if sku and sku not in note:
            note = f"{query} | {sku}" if query else sku
        rows.append(
            {
                "JAN": jan,
                "price_jpy": "",
                "url": "",
                "in_stock": "Y",
                "lead_days": "1",
                "seller_type": "",
                "notes": note[:120],
            }
        )
    return rows


def export_template(
    *,
    output_path: Path | None = None,
    merge: bool = True,
    go_only: bool = False,
) -> Path:
    path = output_path or AMAZON_PRICES_PATH
    existing = _load_existing(path) if merge else {}
    sourced = _sourcing_rows(go_only=go_only)

    merged = dict(existing)
    added = 0
    for row in sourced:
        jan = row["JAN"]
        if jan in merged:
            if not merged[jan].get("notes") and row.get("notes"):
                merged[jan]["notes"] = row["notes"]
            continue
        merged[jan] = row
        added += 1

    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=HEADER)
        writer.writeheader()
        for jan in sorted(merged):
            writer.writerow({col: merged[jan].get(col, "") for col in HEADER})

    priced = sum(1 for row in merged.values() if str(row.get("price_jpy", "")).strip())
    print(
        f"📄 Amazon 価格 CSV: {len(merged)} 件 "
        f"(新規 {added}, 価格入力済 {priced}) → {path}"
    )
    print("   price_jpy / url を手入力後、Step 3 を再実行してください")
    return path


def main() -> None:
    parser = argparse.ArgumentParser(description="Sourcing から amazon_prices.csv を生成")
    parser.add_argument(
        "-o",
        "--output",
        type=Path,
        default=None,
        help=f"出力先 (既定: {AMAZON_PRICES_PATH})",
    )
    parser.add_argument(
        "--no-merge",
        action="store_true",
        help="既存 CSV を上書き（入力済み価格を消す）",
    )
    parser.add_argument(
        "--go-only",
        action="store_true",
        help="Listing Go の JAN のみ",
    )
    args = parser.parse_args()
    export_template(
        output_path=args.output,
        merge=not args.no_merge,
        go_only=args.go_only,
    )


if __name__ == "__main__":
    main()
