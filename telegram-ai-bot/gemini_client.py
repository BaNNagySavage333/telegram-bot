"""Асинхронный клиент для Google Gemini API (бесплатный тариф).

Поддерживает:
- многоходовой диалог (история contents);
- сменную системную инструкцию и модель на каждый запрос;
- анализ изображений (vision).
"""
from __future__ import annotations

import asyncio
import base64
import logging

import aiohttp

logger = logging.getLogger(__name__)

BASE_URL = "https://generativelanguage.googleapis.com/v1beta/models"
_RETRYABLE_STATUS = {429, 500, 502, 503, 504}


class GeminiError(Exception):
    """Ошибка обращения к Gemini API, понятная для показа пользователю."""


class GeminiClient:
    def __init__(
        self,
        api_key: str,
        model: str = "gemini-2.5-flash",
        system_prompt: str | None = None,
        request_timeout: int = 90,
    ) -> None:
        self._api_key = api_key
        self.default_model = model
        self.default_system_prompt = system_prompt
        self._timeout = aiohttp.ClientTimeout(total=request_timeout)
        self._session: aiohttp.ClientSession | None = None

    async def _get_session(self) -> aiohttp.ClientSession:
        if self._session is None or self._session.closed:
            self._session = aiohttp.ClientSession(timeout=self._timeout)
        return self._session

    async def close(self) -> None:
        if self._session and not self._session.closed:
            await self._session.close()

    def _build_payload(self, contents: list[dict], system_prompt: str | None) -> dict:
        payload: dict = {"contents": contents}
        sp = system_prompt if system_prompt is not None else self.default_system_prompt
        if sp:
            payload["system_instruction"] = {"parts": [{"text": sp}]}
        return payload

    @staticmethod
    def _extract_text(data: dict) -> str:
        feedback = data.get("promptFeedback", {})
        if feedback.get("blockReason"):
            raise GeminiError(
                "Запрос заблокирован фильтрами безопасности Gemini "
                f"({feedback['blockReason']}). Переформулируйте сообщение."
            )
        candidates = data.get("candidates")
        if not candidates:
            raise GeminiError("Gemini вернул пустой ответ. Попробуйте ещё раз.")
        candidate = candidates[0]
        parts = candidate.get("content", {}).get("parts", [])
        text = "".join(p.get("text", "") for p in parts).strip()
        if not text:
            reason = candidate.get("finishReason", "UNKNOWN")
            raise GeminiError(
                f"Gemini не вернул текст (finishReason={reason}). "
                "Попробуйте переформулировать запрос."
            )
        return text

    async def _post(self, model: str, payload: dict, max_retries: int = 3) -> str:
        url = f"{BASE_URL}/{model}:generateContent"
        headers = {
            "Content-Type": "application/json",
            "x-goog-api-key": self._api_key,
        }
        session = await self._get_session()
        last_error: Exception | None = None

        for attempt in range(1, max_retries + 1):
            try:
                async with session.post(url, json=payload, headers=headers) as resp:
                    text_body = await resp.text()
                    if resp.status == 200:
                        return self._extract_text(await _safe_json(resp, text_body))
                    if resp.status in (401, 403):
                        raise GeminiError(
                            "Неверный или недействительный GEMINI_API_KEY. "
                            "Проверьте ключ в .env."
                        )
                    if resp.status == 400:
                        logger.error("Gemini 400: %s", text_body)
                        raise GeminiError(
                            "Некорректный запрос к Gemini "
                            "(возможно, неверное имя модели)."
                        )
                    if resp.status == 429:
                        logger.warning("Достигнут лимит запросов Gemini (429).")
                    if resp.status in _RETRYABLE_STATUS:
                        last_error = GeminiError(
                            f"Временная ошибка Gemini (HTTP {resp.status})."
                        )
                        await asyncio.sleep(2 * attempt)
                        continue
                    logger.error("Gemini %s: %s", resp.status, text_body)
                    raise GeminiError(f"Ошибка Gemini API (HTTP {resp.status}).")
            except asyncio.TimeoutError:
                last_error = GeminiError("Превышено время ожидания ответа Gemini.")
                logger.warning("Таймаут Gemini, попытка %s/%s", attempt, max_retries)
                await asyncio.sleep(2 * attempt)
            except aiohttp.ClientError as exc:
                last_error = GeminiError("Сетевая ошибка при обращении к Gemini.")
                logger.warning("Сетевая ошибка: %s (попытка %s)", exc, attempt)
                await asyncio.sleep(2 * attempt)

        raise last_error or GeminiError("Не удалось получить ответ от Gemini.")

    async def generate(
        self,
        contents: list[dict],
        system_prompt: str | None = None,
        model: str | None = None,
    ) -> str:
        """Текстовый диалог: отправить историю contents и получить ответ."""
        payload = self._build_payload(contents, system_prompt)
        return await self._post(model or self.default_model, payload)

    async def generate_vision(
        self,
        prompt: str,
        image_bytes: bytes,
        mime_type: str = "image/jpeg",
        system_prompt: str | None = None,
        model: str | None = None,
    ) -> str:
        """Анализ изображения: текст-вопрос + картинка -> ответ."""
        b64 = base64.b64encode(image_bytes).decode("utf-8")
        contents = [
            {
                "role": "user",
                "parts": [
                    {"text": prompt or "Опиши, что изображено на картинке."},
                    {"inline_data": {"mime_type": mime_type, "data": b64}},
                ],
            }
        ]
        payload = self._build_payload(contents, system_prompt)
        return await self._post(model or self.default_model, payload)

    async def transcribe_audio(
        self,
        audio_bytes: bytes,
        mime_type: str = "audio/ogg",
        model: str | None = None,
    ) -> str:
        """Распознать речь из аудио и вернуть текст (без персоны)."""
        b64 = base64.b64encode(audio_bytes).decode("utf-8")
        prompt = (
            "Запиши текстом всё, что произнесено в этом аудио, дословно и на "
            "языке оригинала. Выведи только распознанный текст, без каких-либо "
            "комментариев, пояснений и кавычек."
        )
        contents = [
            {
                "role": "user",
                "parts": [
                    {"text": prompt},
                    {"inline_data": {"mime_type": mime_type, "data": b64}},
                ],
            }
        ]
        # system_prompt="" -> системная инструкция не добавляется
        payload = self._build_payload(contents, system_prompt="")
        return await self._post(model or self.default_model, payload)


async def _safe_json(resp: aiohttp.ClientResponse, raw_text: str) -> dict:
    try:
        return await resp.json()
    except Exception as exc:  # noqa: BLE001
        logger.error("Не удалось разобрать JSON ответа Gemini: %s", raw_text[:500])
        raise GeminiError("Получен некорректный ответ от Gemini.") from exc
