"""Step 2: 並列国内リサーチ + 失敗リトライ。"""
from __future__ import annotations

import logging
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime
from typing import Any

from config.settings import (
    P2_CONCURRENCY,
    P2_REQUEST_DELAY,
    P2_RETRY_DELAY,
    RETRY_FAILED_RESEARCH,
)
from lib.category import resolve_category_id
from lib.scraper import ScrapeResult, fetch_web_data
from lib.sku import BrandMatcher, clean_product_title, extract_3letter_code

logger = logging.getLogger("invedia")

SOURCING_HEADER = [
    "SKU",
    "JAN",
    "Search_Query",
    "Cost_JPY",
    "Weight_g",
    "URL",
    "Source",
    "Category_ID",
    "Updated",
    "Web_Price",
    "Web_Source",
    "Amazon_Price",
    "Amazon_URL",
    "Best_Price",
    "Best_Source",
    "Best_URL",
    "Procurement_Score",
    "Lead_Time_Days",
    "Fulfillment_Tier",
    "OpenLogi_Stock",
]

FAILED_HEADER = ["Search_Query", "Phase", "Status", "Note", "Updated"]


def dedupe_sourcing_rows(rows: list[list]) -> list[list]:
    """Search_Query ごとに最新1件（後勝ち）。"""
    by_query: dict[str, list] = {}
    for row in rows:
        if len(row) > 2:
            by_query[str(row[2])] = row
    return list(by_query.values())


class ResearchBatch:
    def __init__(self, matcher: BrandMatcher):
        self.matcher = matcher
        self._lock = threading.Lock()
        self.sourcing_rows: list[list] = []
        self.new_rules: list[list] = []
        self._seen_brands: set[str] = set()
        self.ok = 0
        self.ng = 0
        self.failed_queries: list[str] = []
        self.failed_notes: dict[str, str] = {}
        self.recovered_queries: list[str] = []

    def process_query(self, query: str, now: str) -> bool:
        result: ScrapeResult = fetch_web_data(str(query))
        if not result.success or not result.data:
            with self._lock:
                self.failed_notes[query] = result.error or "不明"
            return False

        data = result.data
        clean_name = clean_product_title(str(query))

        with self._lock:
            matched = self.matcher.match(clean_name)
            if matched is not None:
                b_code = str(matched.get("Item_Code", "")).strip()[:3].upper() or "GEN"
                t_code = str(matched.get("Target_Code", "")).strip()[:3].upper() or "NEW"
            else:
                b_code = extract_3letter_code(clean_name)
                t_code = "NEW"
                first_word = clean_name.split()[0] if clean_name.split() else "Unknown"
                if first_word not in self._seen_brands:
                    default_cat = resolve_category_id(
                        query, matcher=self.matcher, matched_rule=None
                    )
                    self.new_rules.append(
                        [first_word, b_code, default_cat, data["weight"], t_code]
                    )
                    self._seen_brands.add(first_word)
                    self.matcher.add_rule(
                        first_word, b_code, t_code, category_id=default_cat
                    )

            category_id = resolve_category_id(
                query, matcher=self.matcher, matched_rule=matched
            )
            sku = f"{t_code}-{b_code}-{data['jan']}"
            self.sourcing_rows.append(
                [
                    sku,
                    data["jan"],
                    query,
                    data["price"],
                    data["weight"],
                    data["url"],
                    data["source"],
                    category_id,
                    now,
                ]
            )
            self.ok += 1
            print(f"  ✨ {sku} ({data['source']})")
        return True

    def _worker(self, query: str, now: str) -> None:
        time.sleep(P2_REQUEST_DELAY)
        if not self.process_query(query, now):
            with self._lock:
                self.ng += 1
                if query not in self.failed_queries:
                    self.failed_queries.append(query)

    def run_parallel(self, import_data: list[dict[str, Any]]) -> list[str]:
        tasks = []
        for row in import_data:
            query = row.get("Search_Query") or row.get("Title_JP")
            if query:
                tasks.append(str(query))
        if not tasks:
            return []

        now = datetime.now().strftime("%Y-%m-%d %H:%M")
        total = len(tasks)
        est_sec = total * (P2_REQUEST_DELAY + 3.0) / max(P2_CONCURRENCY, 1)
        est_min = max(1, int(est_sec / 60))
        print(f"⚡ 並列数 {P2_CONCURRENCY} / {total} 件（目安 {est_min} 分）")
        logger.info("research start total=%s est_min=%s", total, est_min)
        started = time.monotonic()

        with ThreadPoolExecutor(max_workers=P2_CONCURRENCY) as executor:
            futures = {
                executor.submit(self._worker, query, now): query for query in tasks
            }
            for i, future in enumerate(as_completed(futures), 1):
                query = futures[future]
                try:
                    future.result()
                except Exception as exc:
                    with self._lock:
                        self.ng += 1
                        self.failed_notes[query] = str(exc)
                        if query not in self.failed_queries:
                            self.failed_queries.append(query)
                    logger.exception("research worker %s", query[:40])
                    print(f"  ❌ {query[:40]}: {exc}")
                if i % 10 == 0 or i == total:
                    elapsed = time.monotonic() - started
                    pct = int(i * 100 / total)
                    if i > 0 and i < total:
                        remain = int((elapsed / i) * (total - i))
                        eta = f" 残り約 {max(1, remain // 60)} 分"
                    else:
                        eta = ""
                    print(f"  進捗 {i}/{total} ({pct}%){eta}")
                    logger.info("research progress %s/%s pct=%s", i, total, pct)

        print(f"\n📊 初回: 成功 {self.ok} / 失敗 {len(self.failed_queries)}")
        return tasks

    def run_retry(self, queries: list[str] | None = None) -> list[str]:
        pending = list(queries if queries is not None else self.failed_queries)
        if not RETRY_FAILED_RESEARCH or not pending:
            return pending

        self.failed_queries = []
        self.recovered_queries = []
        still_failed: list[str] = []
        now = datetime.now().strftime("%Y-%m-%d %H:%M")
        recovered = 0
        retry_started = time.monotonic()

        print(f"\n🔁 リトライ {len(pending)} 件（順次・間隔 {P2_RETRY_DELAY}s）")
        for i, query in enumerate(pending, 1):
            time.sleep(P2_RETRY_DELAY)
            try:
                if self.process_query(query, now):
                    recovered += 1
                    self.recovered_queries.append(query)
                    self.failed_notes.pop(query, None)
                else:
                    still_failed.append(query)
            except Exception as exc:
                still_failed.append(query)
                self.failed_notes[query] = str(exc)
                print(f"  ❌ {query[:40]}: {exc}")
            if i % 5 == 0 or i == len(pending):
                elapsed = time.monotonic() - retry_started
                pct = int(i * 100 / len(pending))
                if i < len(pending) and i > 0:
                    remain = int((elapsed / i) * (len(pending) - i))
                    eta = f" 残り約 {max(1, remain)} 秒"
                else:
                    eta = ""
                print(f"  リトライ進捗 {i}/{len(pending)} ({pct}%){eta}")

        self.failed_queries = still_failed
        print(f"🔁 リトライ結果: 回復 {recovered} / 残り {len(still_failed)}")
        return still_failed

    def run(self, import_data: list[dict[str, Any]]) -> list[str]:
        self.run_parallel(import_data)
        self.run_retry()
        self.sourcing_rows = dedupe_sourcing_rows(self.sourcing_rows)
        return self.failed_queries

    def failed_rows_for_sheet(self) -> list[list]:
        now = datetime.now().strftime("%Y-%m-%d %H:%M")
        return [
            [
                q,
                "retry",
                "failed",
                self.failed_notes.get(q, "JAN/価格が取得できませんでした"),
                now,
            ]
            for q in self.failed_queries
        ]
