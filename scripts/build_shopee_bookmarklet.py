"""config/shopee_scrape_selectors.json からブックマークレット URL を生成。"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path
from urllib.parse import quote

ROOT = Path(__file__).resolve().parent.parent
SRC = Path(__file__).resolve().parent / "shopee_bookmarklet.src.js"
CONFIG = ROOT / "config" / "shopee_scrape_selectors.json"
OUT_JS = ROOT / "scripts" / "shopee_bookmarklet.built.js"
OUT_URL = ROOT / "docs" / "shopee_bookmarklet.url.txt"
OUT_README = ROOT / "docs" / "shopee_bookmarklet.md"


def _minify_js(code: str) -> str:
    code = re.sub(r"/\*.*?\*/", "", code, flags=re.S)
    code = re.sub(r"(^|\s)//.*$", "", code, flags=re.M)
    lines = [line.strip() for line in code.splitlines() if line.strip()]
    return " ".join(lines)


def main() -> None:
    if not SRC.exists():
        print(f"❌ ソースがありません: {SRC}")
        sys.exit(1)
    if not CONFIG.exists():
        print(f"❌ 設定がありません: {CONFIG}")
        sys.exit(1)

    config = json.loads(CONFIG.read_text(encoding="utf-8"))
    src = SRC.read_text(encoding="utf-8")
    if "__CONFIG_JSON__" not in src:
        print("❌ shopee_bookmarklet.src.js に __CONFIG_JSON__ プレースホルダがありません")
        sys.exit(1)

    built = src.replace("__CONFIG_JSON__", json.dumps(config, ensure_ascii=False))
    minified = _minify_js(built)
    bookmarklet = "javascript:" + quote(minified, safe="")

    OUT_JS.write_text(built, encoding="utf-8")
    OUT_URL.write_text(bookmarklet + "\n", encoding="utf-8")
    OUT_README.write_text(
        "\n".join(
            [
                "# Shopee 競合収集ブックマークレット",
                "",
                "## 更新手順",
                "",
                "1. `config/shopee_scrape_selectors.json` を編集",
                "2. `python scripts/build_shopee_bookmarklet.py` を実行",
                "3. `docs/shopee_bookmarklet.url.txt` の内容をブックマーク URL に登録",
                "",
                "## 運用ルール（推奨）",
                "",
                "- Shopee 検索結果を **売上順** に並べ替えてから実行",
                "- 1 キーワード = 1 CSV（Keyword プロンプトを統一）",
                "- SG / MY は **国別に分けて** 収集",
                "- 保存 CSV を Downloads に置き Step 1 実行",
                "",
                "## 設定",
                "",
                "- スクレイパー DOM: `config/shopee_scrape_selectors.json`",
                "- Step 1 フィルタ: `config/intake_filters.json`（例: min_sold=50）",
                "",
            ]
        ),
        encoding="utf-8",
    )

    print(f"built: {OUT_JS}")
    print(f"url:   {OUT_URL}")
    print(f"doc:   {OUT_README}")


if __name__ == "__main__":
    main()
