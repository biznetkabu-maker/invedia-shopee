import pytest

from lib.ebay_category import resolve_ebay_category_id
from lib.ebay_export import build_description, row_to_draft, sgd_to_usd_price


def test_sgd_to_usd_price():
    assert sgd_to_usd_price(10.0) == "7.39"
    assert sgd_to_usd_price("12.5", rate=0.8) == "9.99"


def test_resolve_ebay_category_keyword():
    cid = resolve_ebay_category_id("Sensitive Skin Toner Lotion", title_jp="化粧水")
    assert cid == "11854"


def test_row_to_draft(monkeypatch):
    import lib.ebay_export as ebay_export

    monkeypatch.setattr(
        ebay_export,
        "EBAY_DEFAULT_IMAGE_URL",
        "https://example.com/item.jpg",
        raising=False,
    )
    draft = row_to_draft(
        {
            "SKU": "BEU-SHI-123",
            "Title_EN": "Shiseido Lotion",
            "Title_JP": "資生堂 化粧水",
            "Search_Query": "資生堂 化粧水",
            "Price_SGD": "15.9",
            "Weight_g": "250",
        }
    )
    assert draft.sku == "BEU-SHI-123"
    assert draft.currency == "USD"
    assert draft.image_urls == ["https://example.com/item.jpg"]
    assert draft.category_id == "11854"


def test_row_to_draft_requires_image(monkeypatch):
    import lib.ebay_export as ebay_export

    monkeypatch.setattr(ebay_export, "EBAY_DEFAULT_IMAGE_URL", "", raising=False)
    with pytest.raises(ValueError, match="EBAY_DEFAULT_IMAGE_URL"):
        row_to_draft({"SKU": "X", "Title_EN": "Test", "Price_SGD": "10"})


def test_build_description():
    text = build_description("English Title", "日本語タイトル")
    assert "English Title" in text
    assert "日本語タイトル" in text
