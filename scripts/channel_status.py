"""チャネル拡張ゲートの達成状況を表示。"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from lib.console import setup_stdout  # noqa: E402

setup_stdout()

from config.settings import ACTIVE_CHANNELS  # noqa: E402
from lib.channel_gate import (  # noqa: E402
    ALL_CHANNELS,
    CHANNEL_EBAY_US,
    CHANNEL_SHOPEE_MY,
    CHANNEL_SHOPEE_SG,
    _load_config,
    channel_allowed,
    evaluate_gates,
)
from lib.sheets import worksheet_dataframe  # noqa: E402


def main() -> None:
    listing = worksheet_dataframe("Listing_Ready", use_cache=False)
    report = evaluate_gates(listing)
    cfg = _load_config().get("channels", {})

    print("=== チャネル拡張ゲート ===\n")
    print(f"ACTIVE_CHANNELS: {', '.join(ACTIVE_CHANNELS)}\n")

    for channel in ALL_CHANNELS:
        meta = cfg.get(channel, {})
        label = meta.get("label", channel)
        desc = meta.get("description", "")
        in_active = channel in ACTIVE_CHANNELS
        unlocked = report.channel_unlocked(channel)
        operational = channel_allowed(channel, report)

        if operational:
            state = "✅ 利用可"
        elif in_active:
            state = "🔒 ロック（ゲート未達）"
        else:
            state = "⏸ 未設定（ACTIVE_CHANNELS に未追加）"

        print(f"【{label}】 {state}")
        if desc:
            print(f"  {desc}")
        required = meta.get("requires_gates", [])
        if required:
            print("  必要ゲート:")
            for gate_name in required:
                gate = report.gate_results.get(gate_name)
                if not gate:
                    continue
                mark = "✅" if gate.passed else "❌"
                print(f"    {mark} {gate.label}: {gate.actual} ({gate.required})")
        print()

    print("--- 全ゲート一覧 ---")
    for gate in report.gate_results.values():
        mark = "✅" if gate.passed else "❌"
        print(f"{mark} {gate.label}: {gate.actual} / {gate.required} — {gate.message}")

    print("\n--- 次のステップ ---")
    if not channel_allowed(CHANNEL_SHOPEE_MY, report):
        print("Shopee MY: 上記ゲートを満たしたら .env に shopee_my を追加")
        print("  ACTIVE_CHANNELS=shopee_sg,shopee_my")
    if not channel_allowed(CHANNEL_EBAY_US, report):
        print("eBay US: ゲート達成 + ACTIVE_CHANNELS に ebay_us を追加")
        print("  ACTIVE_CHANNELS=shopee_sg,shopee_my,ebay_us")
    if channel_allowed(CHANNEL_EBAY_US, report):
        print("eBay: python scripts/step05_ebay_export.py --dry-run")
    if channel_allowed(CHANNEL_SHOPEE_SG, report):
        print("Shopee SG: python scripts/step04_export.py")


if __name__ == "__main__":
    main()
