"""Проверки кодом: персональные данные, стиль, заголовки (по правилам ml)."""

import re
from collections import Counter

from .ml import config as ml_config
from .ml import steps as ml_steps

PII_PATTERNS: dict[str, re.Pattern[str]] = {
    "телефон": re.compile(r"(?<!\d)(?:\+7|8)[\s(-]*\d{3}[\s)-]*\d{3}[\s-]*\d{2}[\s-]*\d{2}(?!\d)"),
    "email": re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+"),
    "серия и номер паспорта": re.compile(r"(?<!\d)\d{4}\s\d{6}(?!\d)"),
    "СНИЛС": re.compile(r"(?<!\d)\d{3}-\d{3}-\d{3}\s?\d{2}(?!\d)"),
}

EMOJI_RE = re.compile("[\U0001F300-\U0001FAFF\u2600-\u27BF]")
SENTENCE_SPLIT_RE = re.compile(r"(?<=[.!?])\s+|\n+")
TITLE_LIMIT = ml_config.TITLE_MAX_LENGTH


def _warning(code: str, message: str) -> dict[str, str]:
    return {"code": code, "message": message}


def find_pii(texts: list[str]) -> list[str]:
    joined = "\n".join(texts)
    return [label for label, pattern in PII_PATTERNS.items() if pattern.search(joined)]


def check_style(text: str) -> list[dict[str, str]]:
    warnings = []
    length = len(text)
    if length < 300:
        warnings.append(_warning("too_short", f"Текст короче 300 символов ({length})"))
    if length > 3000:
        warnings.append(_warning("too_long", f"Текст длиннее 3000 символов ({length})"))
    if "!" in text:
        warnings.append(_warning("exclamation", "В тексте есть восклицательные знаки, для официальной публикации их лучше убрать"))
    if EMOJI_RE.search(text):
        warnings.append(_warning("emoji", "В тексте есть эмодзи, для официальной публикации их лучше убрать"))

    sentences = [
        sentence.strip().lower()
        for sentence in SENTENCE_SPLIT_RE.split(text)
        if len(sentence.strip()) >= 30
    ]
    repeated = [sentence for sentence, count in Counter(sentences).items() if count > 1]
    if repeated:
        warnings.append(_warning("repeat", f"Повторяющихся предложений: {len(repeated)}, проверьте текст"))
    return warnings


def check_titles(titles: list[str]) -> list[dict[str, str]]:
    """Проверка заголовков по правилам ml: 3–5 штук, 40–100 символов,
    без длинного тире и прямых кавычек."""
    warnings = []
    problems = ml_steps.check_titles(titles)
    if not titles and problems:
        warnings.append(_warning("title_count", "Заголовки не сгенерированы: фактчек не пройден"))
        return warnings
    for problem in problems:
        warnings.append(_warning("title", problem))
    return warnings


def check_output(titles: list[str], text: str, selected_title: str | None = None) -> list[dict[str, str]]:
    warnings = []

    checked = [text, *titles, *([selected_title] if selected_title else [])]
    pii = find_pii(checked)
    if pii:
        warnings.append(_warning("pii", f"В тексте найдены персональные данные: {', '.join(pii)}. Удалите их перед согласованием"))

    warnings += check_style(text)
    warnings += check_titles(titles)
    if selected_title and len(selected_title) > TITLE_LIMIT:
        warnings.append(_warning("title_long", f"Заголовок длиннее {TITLE_LIMIT} символов"))
    return warnings
