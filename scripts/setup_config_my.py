"""Config シートに Shopee MY 用キーを追記（既存行は保持）。"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from lib.console import setup_stdout  # noqa: E402

setup_stdout()

from lib.sheets import get_workbook  # noqa: E402

MY_DEFAULTS = {
    "FX_MY": 32.0,
    "Fee_MY": 0.15,
    "MinProfit_MY": 300,
}


def main() -> None:
    ws = get_workbook().worksheet("Config")
    rows = ws.get_all_values()
    existing = {row[0]: row[1] for row in rows if len(row) >= 2}
    added = []
    for key, value in MY_DEFAULTS.items():
        if key in existing:
            continue
        ws.append_row([key, value])
        added.append(key)
    if added:
        print(f"✅ Config に追加: {', '.join(added)}")
    else:
        print("ℹ️ MY 用 Config キーは既に存在します")


if __name__ == "__main__":
    main()
