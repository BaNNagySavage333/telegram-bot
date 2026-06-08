# 🤖 Telegram AI Bot (aiogram 3 + Google Gemini)

Многофункциональный чат-бот для Telegram на Python с нейросетью **Google Gemini**.
Работает на **бесплатном** тарифе.

## ✨ Возможности
- 💬 Чат с нейросетью с **памятью диалога** (контекст беседы)
- 🖼️ **Анализ изображений** — пришли фото (можно с подписью-вопросом)
- 🎙️ **Голосовые сообщения** — бот распознаёт речь (через Gemini) и отвечает
- 🎭 **Режимы-персоны** (`/mode`): Универсальный, Программист, Переводчик, Кратко, Творческий
- 🔀 **Выбор модели** (`/model`) на лету: flash / flash-lite / 3-flash
- ♻️ Кнопка **«Ещё вариант»** под каждым ответом (перегенерация)
- 📊 `/stats` — режим, модель, размер памяти
- 🛡️ Анти-спам (троттлинг) + 🌐 поддержка **прокси** через `.env`
- 💾 Настройки чата сохраняются между перезапусками (`settings.json`)
- 📝 Логирование в консоль и `bot.log`, обработка ошибок API

## 📁 Структура проекта
```
telegram-ai-bot/
├── bot.py              # точка входа: логирование, прокси, меню команд, запуск
├── config.py           # настройки из .env
├── gemini_client.py    # клиент Gemini: диалог + vision + смена модели/промпта
├── memory.py           # память диалога по чату
├── settings_store.py   # настройки чата (режим/модель) с сохранением в JSON
├── personas.py         # режимы-персоны (системные инструкции)
├── middlewares.py      # анти-спам (троттлинг)
├── keyboards.py        # инлайн-клавиатуры
├── handlers.py         # команды, кнопки, текст, фото
├── texts.py            # тексты интерфейса
├── requirements.txt
├── .env.example
├── .gitignore
└── README.md
```

## 🔑 Бесплатные ключи
### Telegram (`BOT_TOKEN`)
@BotFather → `/newbot` → скопировать токен.

### Gemini (`GEMINI_API_KEY`) — бесплатно, без карты
https://aistudio.google.com/apikey → **Create API key** → скопировать `AIza...`.
Бесплатный тариф: `gemini-2.5-flash` (~10 req/мин, 250/день). При нехватке —
`gemini-2.5-flash-lite` (лимиты выше).

## 🚀 Запуск
### Linux / macOS
```bash
cd telegram-ai-bot
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env       # вписать BOT_TOKEN и GEMINI_API_KEY
python bot.py
```
### Windows (PowerShell)
```powershell
cd telegram-ai-bot
py -m venv .venv; .\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env      # вписать BOT_TOKEN и GEMINI_API_KEY
py bot.py
```

## 🌐 Если api.telegram.org недоступен (ошибка getaddrinfo / DNS)
Это сетевая блокировка, не ошибка кода. Включи VPN **или** пропиши прокси в `.env`:
```
PROXY_URL=socks5://127.0.0.1:1080      # для SOCKS нужен: pip install aiohttp_socks
PROXY_URL=http://user:pass@host:port   # http-прокси, доп. пакет не нужен
```

## ⚙️ Переменные `.env`
| Переменная | Описание |
|---|---|
| `BOT_TOKEN` | Токен бота от @BotFather |
| `GEMINI_API_KEY` | Ключ Gemini из AI Studio |
| `GEMINI_MODEL` | Модель по умолчанию |
| `SYSTEM_PROMPT` | Характер бота (режим «Универсальный») |
| `MAX_HISTORY_MESSAGES` | Глубина памяти диалога |
| `PROXY_URL` | (необязательно) прокси для Telegram |
