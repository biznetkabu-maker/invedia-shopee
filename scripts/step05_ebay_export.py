"""Step 5: Listing_Ready (Go) から eBay Inventory API で出品。"""
from __future__ import annotations

import json
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from lib.console import setup_stdout  # noqa: E402

setup_stdout()

from config.settings import EBAY_SANDBOX, OUTPUT_DIR  # noqa: E402
from lib.channel_gate import CHANNEL_EBAY_US, evaluate_gates, require_channel  # noqa: E402
from lib.cli import parse_pipeline_args  # noqa: E402
from lib.ebay_client import EbayClient, validate_listing_policies  # noqa: E402
from lib.ebay_export import EbayListingDraft, row_to_draft  # noqa: E402
from lib.listing import LISTING_HEADER, filter_go_export_rows  # noqa: E402
from lib.logging_setup import setup_logging  # noqa: E402
from lib.sheets import ensure_worksheet, worksheet_dataframe  # noqa: E402

setup_logging("step05")


def _publish_draft(client: EbayClient, draft: EbayListingDraft) -> dict:
    client.upsert_inventory_item(
        sku=draft.sku,
        title=draft.title,
        description=draft.description,
        image_urls=draft.image_urls,
        quantity=draft.quantity,
    )
    offers = client.get_offers_for_sku(draft.sku)
    offer_id = ""
    if offers:
        offer_id = str(offers[0].get("offerId", "")).strip()
    if not offer_id:
        offer_id = client.create_offer(
            sku=draft.sku,
            category_id=draft.category_id,
            price_value=draft.price_value,
            currency=draft.currency,
            description=draft.description,
            quantity=draft.quantity,
        )
    published = client.publish_offer(offer_id)
    listing_id = str(published.get("listingId", "")).strip()
    return {"offer_id": offer_id, "listing_id": listing_id}


def main() -> None:
    args = parse_pipeline_args("Step 5: eBay Export")
    env = "Sandbox" if EBAY_SANDBOX else "Production"
    print(f"\n{'=' * 60}\n🚀 Step 5: eBay Listing ({env})\n{'=' * 60}")
    if args.dry_run:
        print("  ※ dry-run: eBay API は呼び出しません")

    ensure_worksheet("Listing_Ready", LISTING_HEADER)
    data = worksheet_dataframe("Listing_Ready")
    if "Decision" not in data.columns:
        print("❌ Decision 列がありません")
        return

    gate_report = evaluate_gates(data)
    try:
        require_channel(CHANNEL_EBAY_US, gate_report)
    except RuntimeError as exc:
        print(f"❌ {exc}")
        print("   進捗確認: python scripts/channel_status.py")
        return

    targets = filter_go_export_rows(data, channel=CHANNEL_EBAY_US)
    if targets.empty:
        print("❌ Eligible_EBay=Y の Go 行がありません")
        return

    drafts: list[EbayListingDraft] = []
    prep_errors: list[str] = []
    for row in targets.to_dict("records"):
        sku = str(row.get("SKU", "")).strip()
        try:
            drafts.append(row_to_draft(row))
        except ValueError as exc:
            prep_errors.append(f"{sku or '?'}: {exc}")

    if prep_errors:
        print(f"⚠️ 準備エラー {len(prep_errors)} 件:")
        for msg in prep_errors[:10]:
            print(f"  - {msg}")

    if not drafts:
        print("❌ 出品可能な行がありません")
        return

    if args.dry_run:
        print(f"[dry-run] 出品予定: {len(drafts)} 件")
        for draft in drafts[:5]:
            print(
                f"  - {draft.sku} | ${draft.price_value} | cat={draft.category_id} | {draft.title[:40]}"
            )
        if len(drafts) > 5:
            print(f"  ... 他 {len(drafts) - 5} 件")
        return

    validate_listing_policies()
    client = EbayClient()
    client.ensure_location()

    results: list[dict] = []
    ok = 0
    ng = 0
    for draft in drafts:
        try:
            published = _publish_draft(client, draft)
            ok += 1
            results.append(
                {
                    "sku": draft.sku,
                    "status": "published",
                    "price_usd": draft.price_value,
                    "category_id": draft.category_id,
                    **published,
                }
            )
            print(f"✅ {draft.sku} → listing {published.get('listing_id', '?')}")
        except Exception as exc:  # noqa: BLE001 — 1件失敗でも続行
            ng += 1
            results.append({"sku": draft.sku, "status": "error", "error": str(exc)})
            print(f"❌ {draft.sku}: {exc}")

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    log_path = OUTPUT_DIR / f"ebay_export_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
    log_path.write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\n🎉 成功 {ok} / 失敗 {ng} → ログ: {log_path}")


if __name__ == "__main__":
    main()
