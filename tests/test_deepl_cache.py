from pathlib import Path

from lib.deepl_cache import DeeplCache


class FakeTranslator:
    def __init__(self):
        self.calls = 0

    def translate_text(self, texts, target_lang="JA"):
        self.calls += 1
        if isinstance(texts, list):
            return [type("R", (), {"text": f"訳:{t[:10]}"})() for t in texts]
        return type("R", (), {"text": f"訳:{texts[:10]}"})()


def test_cache_hit_skips_api(tmp_path):
    path = tmp_path / "cache.json"
    cache = DeeplCache(path)
    cache.set("Hello Product", "こんにちは商品")
    cache.save()

    cache2 = DeeplCache(path)
    tr = FakeTranslator()
    out = cache2.resolve_many(tr, ["Hello Product", "New Item"], batch_size=10)
    assert out[0] == "こんにちは商品"
    assert out[1].startswith("訳:")
    assert tr.calls == 1
    assert cache2.stats.hits == 1
    assert cache2.stats.api_calls == 1


def test_cache_persists(tmp_path):
    path = tmp_path / "cache.json"
    c1 = DeeplCache(path)
    c1.set("ABC", "あいう")
    c1.save()
    c2 = DeeplCache(path)
    assert c2.get("ABC") == "あいう"
