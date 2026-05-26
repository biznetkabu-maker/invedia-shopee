"""DeepL 翻訳キャッシュ（同一 Title_EN の再翻訳を省略）。"""
from __future__ import annotations

import json
import logging
from dataclasses import dataclass
from pathlib import Path

from config.settings import DEEPL_CACHE_ENABLED, DEEPL_CACHE_PATH

logger = logging.getLogger("invedia")


@dataclass
class CacheStats:
    hits: int = 0
    api_calls: int = 0
    new_entries: int = 0

    @property
    def total(self) -> int:
        return self.hits + self.api_calls


class DeeplCache:
    def __init__(self, path: Path | None = None):
        self.path = path or DEEPL_CACHE_PATH
        self.enabled = DEEPL_CACHE_ENABLED
        self._entries: dict[str, str] = {}
        self.stats = CacheStats()
        if self.enabled:
            self._load()

    def _load(self) -> None:
        if not self.path.exists():
            return
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
            raw = data.get("entries", {})
            if isinstance(raw, dict):
                self._entries = {str(k): str(v) for k, v in raw.items()}
        except (json.JSONDecodeError, OSError) as exc:
            logger.warning("deepl cache load failed: %s", exc)

    def save(self) -> None:
        if not self.enabled:
            return
        self.path.parent.mkdir(parents=True, exist_ok=True)
        payload = {"version": 1, "entries": self._entries}
        self.path.write_text(
            json.dumps(payload, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

    def _key(self, text: str) -> str:
        return text.strip()

    def get(self, text_en: str) -> str | None:
        if not self.enabled:
            return None
        key = self._key(text_en)
        val = self._entries.get(key)
        if val:
            self.stats.hits += 1
            return val
        return None

    def set(self, text_en: str, text_jp: str) -> None:
        if not self.enabled:
            return
        key = self._key(text_en)
        if key and text_jp.strip():
            if key not in self._entries:
                self.stats.new_entries += 1
            self._entries[key] = text_jp.strip()

    def resolve_many(
        self, translator, texts: list[str], batch_size: int
    ) -> list[str]:
        """順序を保ちつべて日本語を返す。API が必要な分だけ呼ぶ。"""
        if not texts:
            return []

        results: list[str | None] = [None] * len(texts)
        api_indices: list[int] = []
        api_texts: list[str] = []

        for i, text in enumerate(texts):
            cached = self.get(text)
            if cached is not None:
                results[i] = cached
            else:
                api_indices.append(i)
                api_texts.append(text)

        for start in range(0, len(api_texts), batch_size):
            batch = api_texts[start : start + batch_size]
            translated = translator.translate_text(batch, target_lang="JA")
            if isinstance(translated, list):
                batch_jp = [r.text for r in translated]
            else:
                batch_jp = [translated.text]

            self.stats.api_calls += len(batch)
            for offset, jp in enumerate(batch_jp):
                idx = api_indices[start + offset]
                results[idx] = jp
                self.set(texts[idx], jp)

        return [r or "" for r in results]
