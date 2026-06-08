"""Мидлвари: простой анти-спам (троттлинг) по пользователю."""
from __future__ import annotations

import time
from collections.abc import Awaitable, Callable
from typing import Any

from aiogram import BaseMiddleware
from aiogram.types import TelegramObject


class ThrottlingMiddleware(BaseMiddleware):
    """Не чаще одного сообщения в `cooldown` секунд от одного пользователя."""

    def __init__(self, cooldown: float = 1.0) -> None:
        self._cooldown = cooldown
        self._last: dict[int, float] = {}

    async def __call__(
        self,
        handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: dict[str, Any],
    ) -> Any:
        user = data.get("event_from_user")
        if user is not None:
            now = time.monotonic()
            last = self._last.get(user.id, 0.0)
            if now - last < self._cooldown:
                return None  # слишком часто — игнорируем
            self._last[user.id] = now
        return await handler(event, data)
