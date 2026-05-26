"""JAN 検索で Amazon.co.jp の価格・URL を取得し amazon_prices.csv を更新。"""
from __future__ import annotations

import argparse
import csv
import re
import sys
import time
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urljoin

import requests
from bs4 import BeautifulSoup

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from lib.console import setup_stdout  # noqa: E402

setup_stdout()

from config.settings import (  # noqa: E402
    AMAZON_PRICES_PATH,
    P2_REQUEST_DELAY,
    REQUEST_TIMEOUT,
    SCRAPER_USER_AGENT,
)
from lib.procurement.amazon_manual import clear_amazon_price_cache  # noqa: E402

HEADER = ["JAN", "price_jpy", "url", "in_stock", "lead_days", "seller_type", "notes"]
AMAZON_BASE = "https://www.amazon.co.jp"
_ASIN_RE = re.compile(r"/dp/([A-Z0-9]{10})")
_PRICE_RE = re.compile(r"(\d[\d,]*)\s*円|¥\s*([\d,]+)")


@dataclass
class AmazonLookup:
    price_jpy: int
    url: str
    in_stock: bool
    seller_type: str


def _parse_price(text: str) -> int:
    text = text.replace("\u00a5", "¥").strip()
    match = _PRICE_RE.search(text)
    if not match:
        digits = re.sub(r"\D", "", text)
        return int(digits) if digits else 0
    raw = match.group(1) or match.group(2) or ""
    return int(raw.replace(",", ""))


def _card_price(card: BeautifulSoup) -> int:
    for selector in (".a-price .a-offscreen", ".a-price-whole"):
        el = card.select_one(selector)
        if not el:
            continue
        price = _parse_price(el.get_text(" ", strip=True))
        if price > 0:
            return price
    return 0


def _card_url(card: BeautifulSoup) -> str:
    for anchor in card.select('a[href*="/dp/"]'):
        href = anchor.get("href", "")
        match = _ASIN_RE.search(href)
        if match:
            return f"{AMAZON_BASE}/dp/{match.group(1)}"
    return ""


def _card_seller(card: BeautifulSoup) -> str:
    text = card.get_text(" ", strip=True)
    if "Amazon.co.jp" in text or "Amazon 出品" in text:
        return "Amazon"
    return "ThirdParty"


def fetch_amazon_by_jan(jan: str, session: requests.Session) -> AmazonLookup | None:
    search_url = f"{AMAZON_BASE}/s?k={jan}"
    resp = session.get(search_url, timeout=REQUEST_TIMEOUT)
    if resp.status_code != 200:
        return None

    soup = BeautifulSoup(resp.text, "html.parser")
    cards = soup.select('[data-component-type="s-search-result"]')
    for card in cards:
        card_html = str(card)
        if jan not in card_html and jan not in card.get_text(" ", strip=True):
            continue
        price = _card_price(card)
        url = _card_url(card)
        if price <= 0 or not url:
            continue
        in_stock = "在庫切れ" not in card.get_text(" ", strip=True)
        return AmazonLookup(
            price_jpy=price,
            url=url,
            in_stock=in_stock,
            seller_type=_card_seller(card),
        )

    # JAN 一致が取れない場合は先頭結果を採用
    if cards:
        card = cards[0]
        price = _card_price(card)
        url = _card_url(card)
        if price > 0 and url:
            in_stock = "在庫切れ" not in card.get_text(" ", strip=True)
            return AmazonLookup(
                price_jpy=price,
                url=url,
                in_stock=in_stock,
                seller_type=_card_seller(card),
            )
    return None


def update_csv(
    *,
    csv_path: Path,
    only_missing: bool = False,
    delay_sec: float | None = None,
) -> tuple[int, int]:
    delay = P2_REQUEST_DELAY if delay_sec is None else delay_sec
    rows: list[dict[str, str]] = []
    with csv_path.open(encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        fieldnames = reader.fieldnames or HEADER
        rows = [dict(row) for row in reader]

    session = requests.Session()
    session.headers.update({"User-Agent": SCRAPER_USER_AGENT})

    ok = 0
    fail = 0
    for row in rows:
        jan = str(row.get("JAN", "")).strip()
        if len(jan) != 13 or not jan.isdigit():
            fail += 1
            continue
        if only_missing and str(row.get("seller_type", "")).strip() not in ("", "要確認"):
            if str(row.get("url", "")).startswith(AMAZON_BASE):
                ok += 1
                continue

        lookup = fetch_amazon_by_jan(jan, session)
        time.sleep(delay)
        if not lookup:
            print(f"  ⚠️ {jan}: 取得失敗")
            fail += 1
            continue

        row["price_jpy"] = str(lookup.price_jpy)
        row["url"] = lookup.url
        row["in_stock"] = "Y" if lookup.in_stock else "N"
        row["lead_days"] = "1" if lookup.in_stock else "3"
        row["seller_type"] = lookup.seller_type
        ok += 1
        print(f"  ✅ {jan}: ¥{lookup.price_jpy:,} ({lookup.seller_type})")

    with csv_path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)

    clear_amazon_price_cache()
    return ok, fail


def main() -> None:
    parser = argparse.ArgumentParser(description="Amazon JAN 検索で amazon_prices.csv を更新")
    parser.add_argument(
        "-f",
        "--file",
        type=Path,
        default=AMAZON_PRICES_PATH,
        help="対象 CSV",
    )
    parser.add_argument(
        "--only-missing",
        action="store_true",
        help="Amazon URL 未設定行のみ更新",
    )
    args = parser.parse_args()
    if not args.file.exists():
        print(f"❌ ファイルがありません: {args.file}")
        sys.exit(1)

    print(f"🔍 Amazon 価格取得: {args.file}")
    ok, fail = update_csv(csv_path=args.file, only_missing=args.only_missing)
    print(f"📄 完了: 成功 {ok} / 失敗 {fail} → {args.file}")


if __name__ == "__main__":
    main()
