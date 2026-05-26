import json

import pandas as pd

from lib.intake_filters import load_intake_filters, parse_sold, passes_intake_filters


def test_parse_sold_k_suffix():
    assert parse_sold("1.2k sold") == 1200.0
    assert parse_sold("50") == 50.0
    assert parse_sold("999+ sold") == 999.0
    assert parse_sold("1,234 sold") == 1234.0
    assert parse_sold("terjual 50") == 50.0


def test_min_sold_filter(tmp_path, monkeypatch):
    path = tmp_path / "intake_filters.json"
    path.write_text(json.dumps({"min_sold": 100}), encoding="utf-8")
    monkeypatch.setattr("config.settings.INTAKE_FILTERS_PATH", path)
    monkeypatch.setattr("lib.intake_filters.INTAKE_FILTERS_PATH", path)
    from lib.intake_filters import clear_intake_filters_cache

    clear_intake_filters_cache()
    rules = load_intake_filters()
    ok, _ = passes_intake_filters(price=10, sold="50", filters=rules)
    assert not ok
    ok, _ = passes_intake_filters(price=10, sold="150", filters=rules)
    assert ok


def test_market_filter(tmp_path, monkeypatch):
    path = tmp_path / "intake_filters.json"
    path.write_text(json.dumps({"allowed_markets": ["sg"]}), encoding="utf-8")
    monkeypatch.setattr("config.settings.INTAKE_FILTERS_PATH", path)
    monkeypatch.setattr("lib.intake_filters.INTAKE_FILTERS_PATH", path)
    from lib.intake_filters import clear_intake_filters_cache

    clear_intake_filters_cache()
    rules = load_intake_filters()
    ok, _ = passes_intake_filters(price=10, sold=200, market="my", filters=rules)
    assert not ok
    ok, _ = passes_intake_filters(price=10, sold=200, market="sg", filters=rules)
    assert ok
