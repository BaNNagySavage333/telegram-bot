"""Загрузка и валидация конфигурации из .env."""
from __future__ import annotations

import os
from dataclasses import dataclass

from dotenv import load_dotenv

load_dotenv()


@dataclass(frozen=True)
class Config:
    bot_token: str
    gemini_api_key: str
    gemini_model: str
    system_prompt: str
    max_history_messages: int
    proxy_url: str | None


def _require(name: str) -> str:
    value = os.getenv(name, "").strip()
    if not value:
        raise RuntimeError(
            f"Переменная окружения {name} не задана. "
            f"Создайте файл .env (см. .env.example) и заполните {name}."
        )
    return value


def _int_env(name: str, default: int) -> int:
    raw = os.getenv(name, "").strip()
    if not raw:
        return default
    try:
        return max(2, int(raw))
    except ValueError:
        return default


def load_config() -> Config:
    proxy = os.getenv("PROXY_URL", "").strip()
    return Config(
        bot_token=_require("BOT_TOKEN"),
        gemini_api_key=_require("GEMINI_API_KEY"),
        gemini_model=os.getenv("GEMINI_MODEL", "gemini-2.5-flash").strip(),
        system_prompt=os.getenv(
            "SYSTEM_PROMPT",
            "Ты дружелюбный и умный ассистент. Отвечай ясно, по делу "
            "и на языке пользователя. Помни контекст беседы.",
        ).strip(),
        max_history_messages=_int_env("MAX_HISTORY_MESSAGES", 20),
        proxy_url=proxy or None,
    )
