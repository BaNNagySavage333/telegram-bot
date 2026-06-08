"""Память диалога: хранит историю переписки по каждому чату.

Формат хранения совместим с Gemini API: список элементов вида
{"role": "user" | "model", "parts": [{"text": "..."}]}.
"""
from __future__ import annotations

import time
from collections import defaultdict


class ConversationMemory:
    def __init__(self, max_messages: int = 20, ttl_seconds: int = 6 * 60 * 60) -> None:
        self._store: dict[int, list[dict]] = defaultdict(list)
        self._last_active: dict[int, float] = {}
        self._max_messages = max_messages
        self._ttl = ttl_seconds

    def _expire_if_stale(self, chat_id: int) -> None:
        last = self._last_active.get(chat_id)
        if last is not None and (time.time() - last) > self._ttl:
            self._store.pop(chat_id, None)
            self._last_active.pop(chat_id, None)

    def _trim(self, chat_id: int) -> None:
        history = self._store[chat_id]
        if len(history) > self._max_messages:
            del history[: len(history) - self._max_messages]
        while history and history[0]["role"] != "user":
            history.pop(0)

    def add(self, chat_id: int, role: str, text: str) -> None:
        self._expire_if_stale(chat_id)
        self._store[chat_id].append({"role": role, "parts": [{"text": text}]})
        self._trim(chat_id)
        self._last_active[chat_id] = time.time()

    def pop_last_model(self, chat_id: int) -> None:
        """Удалить последний ответ бота (для перегенерации)."""
        history = self._store.get(chat_id)
        if history and history[-1]["role"] == "model":
            history.pop()

    def get_contents(self, chat_id: int) -> list[dict]:
        self._expire_if_stale(chat_id)
        return [
            {"role": m["role"], "parts": [{"text": m["parts"][0]["text"]}]}
            for m in self._store.get(chat_id, [])
        ]

    def clear(self, chat_id: int) -> None:
        self._store.pop(chat_id, None)
        self._last_active.pop(chat_id, None)

    def message_count(self, chat_id: int) -> int:
        return len(self._store.get(chat_id, []))
