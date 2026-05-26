import pandas as pd

from lib.csv_validate import extract_intake_row, validate_shopee_csv


def test_validate_ok():
    df = pd.DataFrame(
        {"item_name": ["ABC"], "price": [10], "sales": [1]}
    )
    v = validate_shopee_csv(df)
    assert v.ok
    assert v.title_col == "item_name"


def test_extract_meta_columns():
    df = pd.DataFrame(
        {
            "Title": ["ABC"],
            "Price": [12.5],
            "Sold": [200],
            "Market": ["sg"],
            "Source_Keyword": ["eyeliner"],
            "Item_URL": ["https://shopee.sg/x"],
            "Scraped_At": ["2026-01-01"],
            "Sort": ["sales"],
        }
    )
    v = validate_shopee_csv(df)
    row = next(df.itertuples(index=False))
    parsed = extract_intake_row(row, v)
    assert parsed.market == "sg"
    assert parsed.source_keyword == "eyeliner"
    assert parsed.item_url.startswith("https://")


def test_validate_missing_title():
    df = pd.DataFrame({"price": [10]})
    v = validate_shopee_csv(df)
    assert not v.ok
