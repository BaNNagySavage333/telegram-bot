"""Обработчики команд, сообщений и кнопок Telegram-бота."""
from __future__ import annotations

import logging

from aiogram import F, Router
from aiogram.enums import ChatAction
from aiogram.filters import Command, CommandStart
from aiogram.types import CallbackQuery, Message

import personas
import texts
from gemini_client import GeminiClient, GeminiError
from keyboards import (
    answer_actions,
    back_menu,
    main_menu,
    modes_menu,
    models_menu,
)
from memory import ConversationMemory
from settings_store import SettingsStore

logger = logging.getLogger(__name__)
router = Router()

TG_MAX_LEN = 4096


def _split_message(text: str, limit: int = TG_MAX_LEN) -> list[str]:
    if len(text) <= limit:
        return [text]
    chunks: list[str] = []
    while text:
        chunks.append(text[:limit])
        text = text[limit:]
    return chunks


async def _send_answer(message: Message, placeholder: Message, answer: str) -> None:
    """Заменить плейсхолдер ответом, длинный текст разбить на части."""
    chunks = _split_message(answer)
    await placeholder.edit_text(
        chunks[0], parse_mode=None, reply_markup=answer_actions()
    )
    for chunk in chunks[1:]:
        await message.answer(chunk, parse_mode=None)


async def _ask_text(
    chat_id: int,
    user_text: str,
    gemini: GeminiClient,
    memory: ConversationMemory,
    settings: SettingsStore,
    base_prompt: str,
) -> str:
    """Прогнать текст через нейросеть с учётом памяти, режима и модели чата."""
    contents = memory.get_contents(chat_id)
    contents.append({"role": "user", "parts": [{"text": user_text}]})
    system_prompt = personas.resolve_prompt(settings.get_mode(chat_id), base_prompt)
    model = settings.get_model(chat_id)
    answer = await gemini.generate(contents, system_prompt=system_prompt, model=model)
    memory.add(chat_id, "user", user_text)
    memory.add(chat_id, "model", answer)
    return answer


# ---------------------------------------------------------------------------
# Команды
# ---------------------------------------------------------------------------
@router.message(CommandStart())
async def cmd_start(message: Message) -> None:
    name = message.from_user.first_name if message.from_user else "друг"
    await message.answer(texts.START_TEXT.format(name=name), reply_markup=main_menu())


@router.message(Command("help"))
async def cmd_help(message: Message) -> None:
    await message.answer(texts.HELP_TEXT, reply_markup=back_menu())


@router.message(Command("reset"))
async def cmd_reset(message: Message, memory: ConversationMemory) -> None:
    had = memory.message_count(message.chat.id) > 0
    memory.clear(message.chat.id)
    await message.answer(texts.RESET_DONE if had else texts.RESET_EMPTY)


@router.message(Command("mode"))
async def cmd_mode(message: Message, settings: SettingsStore) -> None:
    current = settings.get_mode(message.chat.id)
    await message.answer(
        texts.MODE_TEXT.format(current=personas.label(current)),
        reply_markup=modes_menu(current),
    )


@router.message(Command("model"))
async def cmd_model(message: Message, settings: SettingsStore) -> None:
    current = settings.get_model(message.chat.id)
    await message.answer(
        texts.MODEL_TEXT.format(current=current), reply_markup=models_menu(current)
    )


@router.message(Command("stats"))
async def cmd_stats(
    message: Message, settings: SettingsStore, memory: ConversationMemory
) -> None:
    chat_id = message.chat.id
    await message.answer(
        texts.STATS_TEXT.format(
            mode=personas.label(settings.get_mode(chat_id)),
            model=settings.get_model(chat_id),
            count=memory.message_count(chat_id),
        ),
        reply_markup=back_menu(),
    )


# ---------------------------------------------------------------------------
# Кнопки
# ---------------------------------------------------------------------------
@router.callback_query(F.data == "help")
async def cb_help(call: CallbackQuery) -> None:
    await call.message.edit_text(texts.HELP_TEXT, reply_markup=back_menu())
    await call.answer()


@router.callback_query(F.data == "about")
async def cb_about(call: CallbackQuery) -> None:
    await call.message.edit_text(texts.ABOUT_TEXT, reply_markup=back_menu())
    await call.answer()


@router.callback_query(F.data == "menu")
async def cb_menu(call: CallbackQuery) -> None:
    name = call.from_user.first_name if call.from_user else "друг"
    await call.message.edit_text(
        texts.START_TEXT.format(name=name), reply_markup=main_menu()
    )
    await call.answer()


@router.callback_query(F.data == "reset")
async def cb_reset(call: CallbackQuery, memory: ConversationMemory) -> None:
    memory.clear(call.message.chat.id)
    await call.answer("Диалог очищен 🧹")


@router.callback_query(F.data == "open_mode")
async def cb_open_mode(call: CallbackQuery, settings: SettingsStore) -> None:
    current = settings.get_mode(call.message.chat.id)
    await call.message.edit_text(
        texts.MODE_TEXT.format(current=personas.label(current)),
        reply_markup=modes_menu(current),
    )
    await call.answer()


@router.callback_query(F.data == "open_model")
async def cb_open_model(call: CallbackQuery, settings: SettingsStore) -> None:
    current = settings.get_model(call.message.chat.id)
    await call.message.edit_text(
        texts.MODEL_TEXT.format(current=current), reply_markup=models_menu(current)
    )
    await call.answer()


@router.callback_query(F.data == "stats")
async def cb_stats(
    call: CallbackQuery, settings: SettingsStore, memory: ConversationMemory
) -> None:
    chat_id = call.message.chat.id
    await call.message.edit_text(
        texts.STATS_TEXT.format(
            mode=personas.label(settings.get_mode(chat_id)),
            model=settings.get_model(chat_id),
            count=memory.message_count(chat_id),
        ),
        reply_markup=back_menu(),
    )
    await call.answer()


@router.callback_query(F.data.startswith("mode:"))
async def cb_set_mode(call: CallbackQuery, settings: SettingsStore) -> None:
    key = call.data.split(":", 1)[1]
    if key not in personas.PERSONAS:
        await call.answer("Неизвестный режим")
        return
    settings.set(call.message.chat.id, mode=key)
    await call.message.edit_text(
        texts.MODE_TEXT.format(current=personas.label(key)),
        reply_markup=modes_menu(key),
    )
    await call.answer(f"Режим: {personas.label(key)}")


@router.callback_query(F.data.startswith("model:"))
async def cb_set_model(call: CallbackQuery, settings: SettingsStore) -> None:
    name = call.data.split(":", 1)[1]
    settings.set(call.message.chat.id, model=name)
    await call.message.edit_text(
        texts.MODEL_TEXT.format(current=name), reply_markup=models_menu(name)
    )
    await call.answer(f"Модель: {name}")


@router.callback_query(F.data == "regen")
async def cb_regen(
    call: CallbackQuery,
    gemini: GeminiClient,
    memory: ConversationMemory,
    settings: SettingsStore,
    base_prompt: str,
) -> None:
    chat_id = call.message.chat.id
    memory.pop_last_model(chat_id)  # убираем прошлый ответ
    contents = memory.get_contents(chat_id)
    if not contents or contents[-1]["role"] != "user":
        await call.answer("Нечего перегенерировать", show_alert=True)
        return
    await call.answer("Генерирую новый вариант…")
    system_prompt = personas.resolve_prompt(settings.get_mode(chat_id), base_prompt)
    model = settings.get_model(chat_id)
    try:
        answer = await gemini.generate(contents, system_prompt=system_prompt, model=model)
    except GeminiError as exc:
        await call.message.answer(f"⚠️ {exc}")
        return
    except Exception:  # noqa: BLE001
        logger.exception("Ошибка при перегенерации")
        await call.message.answer(texts.UNEXPECTED)
        return
    memory.add(chat_id, "model", answer)
    chunks = _split_message(answer)
    await call.message.edit_text(
        chunks[0], parse_mode=None, reply_markup=answer_actions()
    )
    for chunk in chunks[1:]:
        await call.message.answer(chunk, parse_mode=None)


# ---------------------------------------------------------------------------
# Фото -> анализ изображения (Gemini Vision)
# ---------------------------------------------------------------------------
@router.message(F.photo)
async def handle_photo(
    message: Message,
    gemini: GeminiClient,
    memory: ConversationMemory,
    settings: SettingsStore,
    base_prompt: str,
) -> None:
    chat_id = message.chat.id
    caption = (message.caption or "").strip()
    prompt = caption or "Опиши подробно, что изображено на этом фото."

    await message.bot.send_chat_action(chat_id, ChatAction.TYPING)
    placeholder = await message.answer(texts.ANALYZING)

    try:
        photo = message.photo[-1]  # лучшее качество
        buf = await message.bot.download(photo)
        image_bytes = buf.read()
        system_prompt = personas.resolve_prompt(settings.get_mode(chat_id), base_prompt)
        model = settings.get_model(chat_id)
        answer = await gemini.generate_vision(
            prompt=prompt,
            image_bytes=image_bytes,
            mime_type="image/jpeg",
            system_prompt=system_prompt,
            model=model,
        )
    except GeminiError as exc:
        await placeholder.edit_text(f"⚠️ {exc}")
        return
    except Exception:  # noqa: BLE001
        logger.exception("Ошибка при анализе фото")
        await placeholder.edit_text(texts.UNEXPECTED)
        return

    # В память кладём текстовый след, чтобы сохранить контекст беседы
    memory.add(chat_id, "user", f"[Пользователь прислал фото] {prompt}")
    memory.add(chat_id, "model", answer)
    await _send_answer(message, placeholder, answer)


# ---------------------------------------------------------------------------
# Голосовые и аудио -> распознавание речи (Gemini) -> ответ
# ---------------------------------------------------------------------------
@router.message(F.voice | F.audio)
async def handle_voice(
    message: Message,
    gemini: GeminiClient,
    memory: ConversationMemory,
    settings: SettingsStore,
    base_prompt: str,
) -> None:
    chat_id = message.chat.id
    media = message.voice or message.audio
    mime = (getattr(media, "mime_type", None) or "audio/ogg")
    size = getattr(media, "file_size", 0) or 0

    # Инлайн-лимит Gemini — 20 МБ на весь запрос
    if size > 19 * 1024 * 1024:
        await message.answer(texts.VOICE_TOO_BIG)
        return

    await message.bot.send_chat_action(chat_id, ChatAction.TYPING)
    placeholder = await message.answer(texts.RECOGNIZING)

    # 1) Распознаём речь
    try:
        buf = await message.bot.download(media)
        audio_bytes = buf.read()
        model = settings.get_model(chat_id)
        transcript = (await gemini.transcribe_audio(audio_bytes, mime, model)).strip()
    except GeminiError as exc:
        await placeholder.edit_text(f"⚠️ {exc}")
        return
    except Exception:  # noqa: BLE001
        logger.exception("Ошибка при распознавании голосового")
        await placeholder.edit_text(texts.UNEXPECTED)
        return

    if not transcript:
        await placeholder.edit_text(texts.VOICE_EMPTY)
        return

    # Показываем распознанный текст и отдельным сообщением готовим ответ
    await placeholder.edit_text(texts.VOICE_HEARD.format(text=transcript))
    answer_placeholder = await message.answer(texts.THINKING)

    # 2) Отправляем распознанный текст в нейросеть (с памятью/режимом/моделью)
    try:
        answer = await _ask_text(
            chat_id, transcript, gemini, memory, settings, base_prompt
        )
    except GeminiError as exc:
        await answer_placeholder.edit_text(f"⚠️ {exc}")
        return
    except Exception:  # noqa: BLE001
        logger.exception("Ошибка при ответе на голосовое")
        await answer_placeholder.edit_text(texts.UNEXPECTED)
        return

    await _send_answer(message, answer_placeholder, answer)


# ---------------------------------------------------------------------------
# Текст -> нейросеть (с памятью, режимом и моделью чата)
# ---------------------------------------------------------------------------
@router.message(F.text)
async def handle_text(
    message: Message,
    gemini: GeminiClient,
    memory: ConversationMemory,
    settings: SettingsStore,
    base_prompt: str,
) -> None:
    user_text = message.text.strip()
    if not user_text:
        await message.answer(texts.NON_TEXT)
        return

    chat_id = message.chat.id
    await message.bot.send_chat_action(chat_id, ChatAction.TYPING)
    placeholder = await message.answer(texts.THINKING)

    try:
        answer = await _ask_text(
            chat_id, user_text, gemini, memory, settings, base_prompt
        )
    except GeminiError as exc:
        logger.warning("GeminiError chat=%s: %s", chat_id, exc)
        await placeholder.edit_text(f"⚠️ {exc}")
        return
    except Exception:  # noqa: BLE001
        logger.exception("Непредвиденная ошибка при обработке сообщения")
        await placeholder.edit_text(texts.UNEXPECTED)
        return

    await _send_answer(message, placeholder, answer)


# Прочие типы (стикеры, голосовые и т.п.)
@router.message()
async def handle_other(message: Message) -> None:
    await message.answer(texts.NON_TEXT)
