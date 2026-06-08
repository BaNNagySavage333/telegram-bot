"""Точка входа: логирование, прокси, меню команд, зависимости и запуск."""
from __future__ import annotations

import asyncio
import logging

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.client.session.aiohttp import AiohttpSession
from aiogram.enums import ParseMode
from aiogram.types import BotCommand

from config import load_config
from gemini_client import GeminiClient
from handlers import router
from memory import ConversationMemory
from middlewares import ThrottlingMiddleware
from settings_store import SettingsStore


def setup_logging() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
        handlers=[
            logging.StreamHandler(),
            logging.FileHandler("bot.log", encoding="utf-8"),
        ],
    )
    logging.getLogger("aiohttp").setLevel(logging.WARNING)


async def set_commands(bot: Bot) -> None:
    await bot.set_my_commands(
        [
            BotCommand(command="start", description="🚀 Запустить бота"),
            BotCommand(command="help", description="❓ Помощь"),
            BotCommand(command="mode", description="🎭 Режим работы"),
            BotCommand(command="model", description="🔀 Модель Gemini"),
            BotCommand(command="stats", description="📊 Статистика"),
            BotCommand(command="reset", description="🧹 Очистить диалог"),
        ]
    )


async def main() -> None:
    setup_logging()
    logger = logging.getLogger(__name__)

    config = load_config()

    # Прокси (опционально) — помогает, если api.telegram.org недоступен напрямую
    session = AiohttpSession(proxy=config.proxy_url) if config.proxy_url else None
    if config.proxy_url:
        logger.info("Используется прокси для Telegram API.")

    bot = Bot(
        token=config.bot_token,
        session=session,
        default=DefaultBotProperties(parse_mode=ParseMode.HTML),
    )
    gemini = GeminiClient(
        api_key=config.gemini_api_key,
        model=config.gemini_model,
        system_prompt=config.system_prompt,
    )
    memory = ConversationMemory(max_messages=config.max_history_messages)
    settings = SettingsStore(default_model=config.gemini_model)

    dp = Dispatcher()
    dp.include_router(router)

    # Анти-спам на входящие сообщения
    dp.message.middleware(ThrottlingMiddleware(cooldown=1.0))

    # Зависимости -> в обработчики по имени аргумента
    dp["gemini"] = gemini
    dp["memory"] = memory
    dp["settings"] = settings
    dp["base_prompt"] = config.system_prompt

    logger.info("Бот запускается (модель по умолчанию: %s)...", config.gemini_model)
    try:
        await bot.delete_webhook(drop_pending_updates=True)
        await set_commands(bot)
        await dp.start_polling(bot)
    finally:
        await gemini.close()
        await bot.session.close()
        logger.info("Бот остановлен.")


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except (KeyboardInterrupt, SystemExit):
        logging.getLogger(__name__).info("Остановка по Ctrl+C")
