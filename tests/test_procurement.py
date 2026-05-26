from lib.listing import decide_action
from lib.procurement.amazon_manual import load_amazon_prices
from lib.procurement.models import TIER_JIT, TIER_STOCK
from lib.procurement.scoring import score_procurement_row, tier_from_score
from lib.procurement.aggregator import enrich_row, assign_stock_tiers
from lib.procurement.amazon_manual import clear_amazon_price_cache


def test_score_high_for_cheap_light_item():
    score = score_procurement_row(
        search_query="Shiseido lotion toner",
        web_price=980,
        weight_g=200,
        web_source="Yahoo",
    )
    assert score >= 60


def test_score_penalty_for_variants():
    plain = score_procurement_row(
        search_query="Shiseido lotion toner",
        web_price=980,
        weight_g=200,
        web_source="Yahoo",
    )
    variant = score_procurement_row(
        search_query="Excel brush SB01 / SB02 color",
        web_price=980,
        weight_g=200,
        web_source="Yahoo",
    )
    assert variant < plain


def test_tier_from_score():
    assert tier_from_score(70, min_jit_score=60, min_po_score=40) == TIER_JIT
    assert tier_from_score(50, min_jit_score=60, min_po_score=40) == "PO_ONLY"
    assert tier_from_score(30, min_jit_score=60, min_po_score=40) == "BLOCK"


def test_amazon_merge_lowers_best_price(tmp_path, monkeypatch):
    csv_path = tmp_path / "amazon_prices.csv"
    csv_path.write_text(
        "JAN,price_jpy,url,in_stock,lead_days\n"
        "4901301336262,900,https://amazon.co.jp/dp/x,Y,1\n",
        encoding="utf-8",
    )
    clear_amazon_price_cache()
    monkeypatch.setattr("config.settings.AMAZON_PRICES_PATH", csv_path)
    clear_amazon_price_cache()
    row = {
        "SKU": "BEU-KAO-4901301336262",
        "JAN": "4901301336262",
        "Search_Query": "キュレル ハンドクリーム",
        "Cost_JPY": 1632,
        "Weight_g": 70,
        "URL": "https://rakuten.example",
        "Source": "Rakuten",
    }
    enriched = enrich_row(row, load_amazon_prices(csv_path))
    assert enriched.amazon_price == 900
    assert enriched.best_price == 900
    assert enriched.best_source == "Amazon"


def test_assign_stock_top_n():
    rows = []
    for idx, score in enumerate([90, 80, 70, 65, 62, 61], start=1):
        from lib.procurement.models import EnrichedSourcing

        rows.append(
            EnrichedSourcing(
                sku=f"SKU-{idx}",
                search_query=f"q{idx}",
                best_price=1000,
                procurement_score=score,
                fulfillment_tier=TIER_JIT,
            )
        )
    assign_stock_tiers(rows)
    stock = [r for r in rows if r.fulfillment_tier == TIER_STOCK]
    assert len(stock) == 5
    assert stock[0].sku == "SKU-1"
    assert all(r.openlogi_stock == "Y" for r in stock)


def test_launch_mode_blocks_po_only_go():
    assert decide_action(20, "🔵", 15, fulfillment_tier="PO_ONLY", launch_mode=True) == "Review"
    assert decide_action(20, "🔵", 15, fulfillment_tier="JIT", launch_mode=True) == "Go"
