"""Хранилище настроек чата (режим, модель) с сохранением в JSON-файл."""
from __future__ import annotations

import json
import logging
import os
import threading

logger = logging.getLogger(__name__)

# Бесплатные модели Gemini (только Flash/Flash-Lite)
AVAILABLE_MODELS = ["gemini-2.5-flash", "gemini-2.5-flash-lite", "gemini-3-flash"]


class SettingsStore:
    def __init__(self, default_model: str, path: str = "settings.json") -> None:
        self._default_model = default_model
        self._path = path
        self._lock = threading.Lock()
        self._data: dict[str, dict] = self._load()

    def _load(self) -> dict:
        if os.path.exists(self._path):
            try:
                with open(self._path, encoding="utf-8") as f:
                    return json.load(f)
            except Exception as exc:  # noqa: BLE001
                logger.warning("Не удалось прочитать %s: %s", self._path, exc)
        return {}

    def _save(self) -> None:
        tmp = self._path + ".tmp"
        try:
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(self._data, f, ensure_ascii=False, indent=2)
            os.replace(tmp, self._path)
        except Exception as exc:  # noqa: BLE001
            logger.warning("Не удалось сохранить настройки: %s", exc)

    def _chat(self, chat_id: int) -> dict:
        return self._data.get(str(chat_id), {})

    def get_mode(self, chat_id: int) -> str:
        return self._chat(chat_id).get("mode", "default")

    def get_model(self, chat_id: int) -> str:
        return self._chat(chat_id).get("model", self._default_model)

    def set(self, chat_id: int, **kwargs) -> None:
        with self._lock:
            cur = self._data.setdefault(str(chat_id), {})
            cur.update(kwargs)
            self._save()
