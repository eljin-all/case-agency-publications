"""Переиспользуемый вызов модели deepseek-flash и устойчивый парсинг JSON."""

import json
import logging
import re

from openai import OpenAI

from . import config

logger = logging.getLogger(__name__)

_client = None


class LLMJSONError(RuntimeError):
    """Не удалось получить корректный JSON от модели после нескольких попыток."""


class LLMConfigurationError(RuntimeError):
    """Некорректная конфигурация (например, не задан API-ключ)."""


def get_client() -> OpenAI:
    """Возвращает переиспользуемый клиент OpenAI (создаётся один раз)."""
    global _client
    if _client is None:
        if not config.DEEPSEEK_API_KEY:
            raise LLMConfigurationError(
                "Переменная окружения DEEPSEEK_API_KEY не задана. "
                "Задай ключ перед запуском, например: "
                "set DEEPSEEK_API_KEY=sk-... (Windows) или "
                "export DEEPSEEK_API_KEY=sk-... (Linux/macOS)."
            )
        _client = OpenAI(
            api_key=config.DEEPSEEK_API_KEY,
            base_url=config.BASE_URL,
        )
    return _client


def call_model_messages(messages, temperature=None, use_reasoning=True):
    """Низкоуровневый вызов модели: принимает готовый список сообщений.

    Параметры:
    - temperature: если задано, передаётся в запрос;
    - use_reasoning: если True (по умолчанию), добавляются reasoning_effort
      и extra_body с включённым thinking — это «дорогой» режим шагов 2–5.
      Для шага 1 передаётся use_reasoning=False и temperature=0.
    """
    client = get_client()

    kwargs = {
        "model": config.MODEL,
        "messages": messages,
        "stream": False,
    }
    if use_reasoning:
        kwargs["reasoning_effort"] = config.REASONING_EFFORT
        kwargs["extra_body"] = {"thinking": {"type": "enabled"}}
    if temperature is not None:
        kwargs["temperature"] = temperature

    response = client.chat.completions.create(**kwargs)
    content = response.choices[0].message.content
    return content or ""


def call_model(system_prompt, user_prompt, temperature=None, use_reasoning=True):
    """Переиспользуемый вызов модели: system-промпт + пользовательский промпт.

    Каждый шаг пайплайна вызывает эту функцию со своим system-промптом.
    """
    messages = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": user_prompt},
    ]
    return call_model_messages(
        messages,
        temperature=temperature,
        use_reasoning=use_reasoning,
    )


# ---------------------------------------------------------------------------
# Устойчивый парсинг JSON.
# ---------------------------------------------------------------------------

_JSON_FENCE_RE = re.compile(r"```(?:json)?\s*(.*?)```", re.DOTALL)


def parse_json(text):
    """Извлекает JSON-объект или массив из ответа модели.

    Убирает markdown-обёртки, отбрасывает текст до/после JSON. Возвращает
    распарсенное значение или None, если JSON не найден.
    """
    if not text:
        return None

    s = text.strip()

    match = _JSON_FENCE_RE.search(s)
    if match:
        s = match.group(1).strip()

    try:
        return json.loads(s)
    except (json.JSONDecodeError, ValueError):
        pass

    start = s.find("{")
    end = s.rfind("}")
    if start != -1 and end != -1 and start < end:
        try:
            return json.loads(s[start:end + 1])
        except (json.JSONDecodeError, ValueError):
            pass

    start = s.find("[")
    end = s.rfind("]")
    if start != -1 and end != -1 and start < end:
        try:
            return json.loads(s[start:end + 1])
        except (json.JSONDecodeError, ValueError):
            pass

    return None


_JSON_RETRY_INSTRUCTION = (
    "Твой предыдущий ответ не является корректным JSON. "
    "Верни ТОЛЬКО корректный JSON без markdown-обёрток и без пояснений."
)


def call_model_json(system_prompt, user_prompt, max_retries=None, temperature=None, use_reasoning=True):
    """Вызывает модель и возвращает распарсенный JSON.

    При невалидном JSON отправляет повторный запрос с указанием на ошибку
    (не более max_retries дополнительных попыток). temperature и use_reasoning
    пробрасываются в каждый вызов (включая повторные).
    """
    if max_retries is None:
        max_retries = config.MAX_JSON_RETRIES

    messages = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": user_prompt},
    ]

    last_raw = ""
    for attempt in range(max_retries + 1):
        content = call_model_messages(
            messages,
            temperature=temperature,
            use_reasoning=use_reasoning,
        )
        last_raw = content

        parsed = parse_json(content)
        if parsed is not None:
            return parsed

        logger.warning(
            "Получен некорректный JSON (попытка %d из %d), повторный запрос.",
            attempt + 1,
            max_retries + 1,
        )
        messages.append({"role": "assistant", "content": content})
        messages.append({"role": "user", "content": _JSON_RETRY_INSTRUCTION})

    raise LLMJSONError(
        f"Не удалось получить корректный JSON после {max_retries + 1} попыток: "
        f"{last_raw!r}"
    )
