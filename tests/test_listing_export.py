import pandas as pd

from lib.listing import LISTING_HEADER, filter_go_export_rows, sync_listing_ready


def test_filter_go_launch_mode(monkeypatch):
    monkeypatch.setattr("lib.listing.LAUNCH_MODE", True)
    df = pd.DataFrame(
        [
            {"Decision": "Go", "Fulfillment_Tier": "STOCK", "SKU": "A"},
            {"Decision": "Go", "Fulfillment_Tier": "PO_ONLY", "SKU": "B"},
            {"Decision": "Review", "Fulfillment_Tier": "JIT", "SKU": "C"},
        ]
    )
    out = filter_go_export_rows(df)
    assert len(out) == 1
    assert out.iloc[0]["SKU"] == "A"


def test_listing_includes_jan_cost_profit(monkeypatch):
    written: dict = {}

    def fake_write(name, header, rows):
        written["header"] = header
        written["rows"] = rows

    monkeypatch.setattr("lib.listing.write_table", fake_write)

    sourcing = pd.DataFrame(
        [
            {
                "SKU": "BEU-TSB-4909978132842",
                "JAN": "4909978132842",
                "Search_Query": "test item",
                "Weight_g": "100",
            }
        ]
    )
    sync_listing_ready(
        [
            {
                "sku": "BEU-TSB-4909978132842",
                "search_query": "test item",
                "jan": "4909978132842",
                "price_sgd": "27.90",
                "cost_jpy": 1045,
                "profit": 512,
                "margin": "18.8%",
                "signal": "🔵",
                "category_id": "11027421",
                "procurement_score": 85,
                "fulfillment_tier": "STOCK",
                "openlogi_stock": "Y",
                "best_source": "Amazon",
            }
        ],
        sourcing,
        pd.DataFrame([{"Search_Query": "test item", "Title_EN": "EN", "Title_JP": "JP"}]),
        existing_df=pd.DataFrame(),
        dry_run=False,
    )
    row = written["rows"][0]
    assert written["header"] == LISTING_HEADER
    assert row[LISTING_HEADER.index("JAN")] == "4909978132842"
    assert row[LISTING_HEADER.index("Cost_JPY")] == "1045"
    assert row[LISTING_HEADER.index("Profit")] == "512"
    assert row[LISTING_HEADER.index("Eligible_Shopee_SG")] == "Y"
