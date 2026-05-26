import pandas as pd

from lib.listing import LISTING_HEADER, sync_listing_ready


def test_keep_row_preserved_on_full_sync(monkeypatch):
    written = {}

    def fake_write(name, header, rows):
        written["rows"] = rows

    monkeypatch.setattr("lib.listing.write_table", fake_write)

    existing = pd.DataFrame(
        [
            {
                "SKU": "OLD-1",
                "Title_EN": "en",
                "Title_JP": "jp",
                "Search_Query": "q",
                "Price_SGD": "1",
                "Weight_g": "200",
                "Category_ID": "1",
                "Margin": "10%",
                "Signal": "🟡",
                "Decision": "Review",
                "Decision_Lock": "",
                "Keep": "Y",
            }
        ]
    )
    count = sync_listing_ready(
        [],
        pd.DataFrame(),
        pd.DataFrame(),
        existing_df=existing,
        dry_run=False,
    )
    assert count == 1
    assert written["rows"][0][LISTING_HEADER.index("Decision")] == "Review"
