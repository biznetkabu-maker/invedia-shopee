"""初回 eBay User Token 取得（refresh token を config/ebay_tokens.json に保存）。"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path
from urllib.parse import parse_qs, urlparse

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from lib.console import setup_stdout  # noqa: E402

setup_stdout()

from lib.ebay_auth import (  # noqa: E402
    build_authorization_url,
    exchange_authorization_code,
    validate_credentials,
)
from config.settings import EBAY_SANDBOX, EBAY_TOKENS_PATH  # noqa: E402


def _extract_code(raw: str) -> str:
    value = raw.strip()
    if not value:
        raise ValueError("空入力です")
    if value.startswith("http"):
        parsed = urlparse(value)
        code = parse_qs(parsed.query).get("code", [""])[0]
        if not code:
            raise ValueError("URL から code を取得できませんでした")
        return code
    return value


def main() -> None:
    parser = argparse.ArgumentParser(description="eBay OAuth 初回セットアップ")
    parser.add_argument(
        "--code",
        default="",
        help="Authorization code（リダイレクト URL または code 文字列）",
    )
    args = parser.parse_args()

    validate_credentials()
    env = "Sandbox" if EBAY_SANDBOX else "Production"
    print(f"\n{'=' * 60}\neBay OAuth Setup ({env})\n{'=' * 60}")

    if args.code.strip():
        code = _extract_code(args.code)
        payload = exchange_authorization_code(code)
        print(f"\n✅ refresh token を保存しました: {EBAY_TOKENS_PATH}")
        print(f"   access token 有効秒数: {payload.get('expires_in', '?')}")
        print("\n次: python scripts/ebay_list_policies.py で Policy ID を確認し .env に設定")
        print("    python scripts/step05_ebay_export.py --dry-run")
        return

    print("\n1. 次の URL をブラウザで開き、eBay セラーアカウントで同意してください:\n")
    print(build_authorization_url())
    print(
        "\n2. リダイレクト先 URL の `code=` 部分、または code 文字列を貼り付けて Enter\n"
        "   （RuName の Auth Accepted URL は localhost 等で OK）\n"
        "   または: python scripts/ebay_auth_setup.py --code \"<URL または code>\"\n"
    )
    raw = input("Authorization code: ")
    code = _extract_code(raw)
    payload = exchange_authorization_code(code)
    print(f"\n✅ refresh token を保存しました: {EBAY_TOKENS_PATH}")
    print(f"   access token 有効秒数: {payload.get('expires_in', '?')}")
    print("\n次: python scripts/ebay_list_policies.py で Policy ID を確認し .env に設定")
    print("    python scripts/step05_ebay_export.py --dry-run")


if __name__ == "__main__":
    main()
