"""Инлайн-клавиатуры бота."""
from __future__ import annotations

from aiogram.types import InlineKeyboardMarkup
from aiogram.utils.keyboard import InlineKeyboardBuilder

import personas
from settings_store import AVAILABLE_MODELS


def main_menu() -> InlineKeyboardMarkup:
    kb = InlineKeyboardBuilder()
    kb.button(text="🎭 Режим", callback_data="open_mode")
    kb.button(text="🔀 Модель", callback_data="open_model")
    kb.button(text="📊 Статистика", callback_data="stats")
    kb.button(text="🧹 Очистить диалог", callback_data="reset")
    kb.button(text="❓ Помощь", callback_data="help")
    kb.button(text="ℹ️ О боте", callback_data="about")
    kb.adjust(2, 2, 2)
    return kb.as_markup()


def back_menu() -> InlineKeyboardMarkup:
    kb = InlineKeyboardBuilder()
    kb.button(text="⬅️ В меню", callback_data="menu")
    return kb.as_markup()


def answer_actions() -> InlineKeyboardMarkup:
    """Кнопки под ответом нейросети."""
    kb = InlineKeyboardBuilder()
    kb.button(text="♻️ Ещё вариант", callback_data="regen")
    return kb.as_markup()


def modes_menu(current: str) -> InlineKeyboardMarkup:
    kb = InlineKeyboardBuilder()
    for key in personas.ORDER:
        mark = "✅ " if key == current else ""
        kb.button(text=mark + personas.label(key), callback_data=f"mode:{key}")
    kb.button(text="⬅️ В меню", callback_data="menu")
    kb.adjust(1)
    return kb.as_markup()


def models_menu(current: str) -> InlineKeyboardMarkup:
    kb = InlineKeyboardBuilder()
    for name in AVAILABLE_MODELS:
        mark = "✅ " if name == current else ""
        kb.button(text=mark + name, callback_data=f"model:{name}")
    kb.button(text="⬅️ В меню", callback_data="menu")
    kb.adjust(1)
    return kb.as_markup()
