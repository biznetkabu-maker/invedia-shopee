"""eBay Business Policy ID 一覧（.env 設定用）。"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from lib.console import setup_stdout  # noqa: E402

setup_stdout()

from config.settings import EBAY_MARKETPLACE_ID, EBAY_SANDBOX  # noqa: E402
from lib.ebay_auth import validate_credentials  # noqa: E402
from lib.ebay_client import EbayClient  # noqa: E402


def _print_policies(title: str, policies: list[dict]) -> None:
    print(f"\n[{title}]")
    if not policies:
        print("  （なし — eBay セラーセントラルで Business Policy を作成してください）")
        return
    for item in policies:
        pid = item.get("fulfillmentPolicyId") or item.get("paymentPolicyId") or item.get("returnPolicyId")
        name = item.get("name", "")
        print(f"  - {pid}  {name}")


def main() -> None:
    validate_credentials()
    env = "Sandbox" if EBAY_SANDBOX else "Production"
    print(f"\n{'=' * 60}\neBay Business Policies ({env}, {EBAY_MARKETPLACE_ID})\n{'=' * 60}")
    client = EbayClient()
    _print_policies("Fulfillment", client.list_fulfillment_policies())
    _print_policies("Payment", client.list_payment_policies())
    _print_policies("Return", client.list_return_policies())
    print(
        "\n.env 例:\n"
        "EBAY_FULFILLMENT_POLICY_ID=...\n"
        "EBAY_PAYMENT_POLICY_ID=...\n"
        "EBAY_RETURN_POLICY_ID=...\n"
    )


if __name__ == "__main__":
    main()
