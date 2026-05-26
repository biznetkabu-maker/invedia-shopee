"""サービスアカウントから見えるスプレッドシート一覧を表示。"""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from config.settings import CREDENTIALS_PATH, RESALE_SHEET_NAME, SHEET_NAME  # noqa: E402
from lib.sheets import list_spreadsheet_titles  # noqa: E402


def main() -> None:
    creds = json.loads(CREDENTIALS_PATH.read_text(encoding="utf-8"))
    email = creds.get("client_email", "")

    print(f"Shopee 用:  {SHEET_NAME}")
    print(f"Resale 用:  {RESALE_SHEET_NAME}")
    if SHEET_NAME == RESALE_SHEET_NAME:
        print("  ※ 同一スプレッドシート（別冊にする場合は config/resale_sheet_name.txt を編集）")
    print(f"サービスアカウント: {email}")
    print("-" * 50)
    titles = list_spreadsheet_titles()
    if not titles:
        print("（共有されているスプレッドシートがありません）")
        print("\nコピーしたシートを上記メールアドレスに「編集者」で共有してください。")
        return
    for i, title in enumerate(titles, 1):
        marks: list[str] = []
        if title == SHEET_NAME:
            marks.append("Shopee")
        if title == RESALE_SHEET_NAME:
            marks.append("Resale")
        mark = f" ← {', '.join(marks)}" if marks else ""
        print(f"  {i}. {title}{mark}")
    print("\n名前を変える場合:")
    print("  Shopee: config/sheet_name.txt または INVIDIA_SHEET_NAME")
    print("  Resale: config/resale_sheet_name.txt または INVIDIA_RESALE_SHEET_NAME")


if __name__ == "__main__":
    main()
