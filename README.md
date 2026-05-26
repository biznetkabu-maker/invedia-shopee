# Invedia Shopee

Shopee 越境出品の 4 段階パイプライン（Google スプレッドシート連携）。

**取扱説明書:** [docs/取扱説明書.md](docs/取扱説明書.md)

## 使い方

```bash
pip install -e ".[dev]"
pytest
```

- 認証: `config/credentials.json` **または** `.env` の `GOOGLE_SERVICE_ACCOUNT_JSON`
- シート名: `config/sheet_name.txt` または `INVIDIA_SHEET_NAME`
- `.env`: `DEEPL_AUTH_KEY` 必須

**入口（bat）:** `invedia_shopee.bat`

| 日常操作 |
|----------|
| **[A]** Step1–3 → **[4]** Export |
| **[V]** 稼働確認 |

## ワークフロー

```
CSV → Step1 → Research_Import（backup あり）
     → Step2 → Sourcing（クリア・重複除去・リトライ）
     → Step3 → Profit + Listing_Ready（Decision_Lock 尊重）
     → Step4 → output_csv/
```

## フォルダ構成

```
invedia-shopee/
├── invedia_shopee.bat    # 入口
├── config/               # 設定
├── lib/                  # ロジック
│   ├── markets/shopee.py
│   └── procurement/      # 調達
├── scripts/              # step01〜05
├── tests/                # pytest
└── docs/
```

## テスト

```bash
pytest -q
```
