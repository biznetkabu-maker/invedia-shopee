from lib.category import resolve_category_id
from lib.sku import BrandMatcher
import pandas as pd


def test_from_master_rules():
    rules = pd.DataFrame(
        [{"Brand": "資生堂,SHISEIDO", "Item_Code": "SHI", "Category_ID": "99999", "Target_Code": "BEU"}]
    )
    matcher = BrandMatcher(rules)
    cid = resolve_category_id("資生堂 化粧水", matcher=matcher)
    assert cid == "99999"


def test_keyword_fallback():
    cid = resolve_category_id("敏感肌用 化粧水 ローション")
    assert cid == "11027421"


def test_default():
    cid = resolve_category_id("unknown product xyz")
    assert cid
