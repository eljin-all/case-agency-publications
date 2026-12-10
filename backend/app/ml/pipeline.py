"""Оркестрация шагов ml для веб-интерфейса cite.

Извлечение фактов: шаг 1 (классификация) + шаг 2 (слоты раздела).
Генерация: агентская петля «шаг 3 → шаг 4» с проверкой exact_values,
затем шаг 5 (заголовки) при успехе судьи.
"""

import logging
from dataclasses import dataclass, field

from . import config, sections, steps

logger = logging.getLogger(__name__)


@dataclass
class ExtractionResult:
    """Результат извлечения фактов для экрана «Факты»."""

    section: str
    subtype: str
    instruction: str
    facts: list
    notes: list = field(default_factory=list)


def extract(source_text) -> ExtractionResult:
    """Шаг 1 + шаг 2: классификация и извлечение фактов по слотам раздела."""
    logger.info("Извлечение фактов: классификация + слоты")
    classified = steps.step1_classify(source_text)
    section_id = classified["section"]
    section = sections.SECTION_BY_ID[section_id]
    extracted = steps.step2_extract_facts(source_text, section)
    notes = list(classified.get("notes", []))
    return ExtractionResult(
        section=section_id,
        subtype=extracted["subtype"],
        instruction=extracted["instruction"],
        facts=extracted["facts"],
        notes=notes,
    )


def generate_post(facts, instruction, section, subtype, comment="", corrections=None):
    """Агентская петля: генерация текста и фактчек до MAX_ATTEMPTS попыток.

    Возвращает словарь: text (последняя версия), verdict (нормализованный вердикт
    судьи), attempts (число проходов), notes (предупреждения).
    """
    notes = []
    unavailable_slots = []
    if config.CHECK_REQUIRED_SLOTS:
        unavailable_slots = steps.missing_required_slots(facts, section)
        for slot in unavailable_slots:
            notes.append(f"в исходнике отсутствует: {slot}")

    text = ""
    verdict = None
    attempts = 0
    for attempt in range(1, config.MAX_ATTEMPTS + 1):
        attempts = attempt
        if attempt == 1:
            text = steps.step3_generate_post(
                facts, instruction, section, subtype,
                comment=comment, corrections=corrections,
            )
        else:
            text = steps.step3_generate_post(
                facts, instruction, section, subtype,
                prev_text=text,
                feedback=(verdict or {}).get("feedback", ""),
                attempt=attempt,
                comment=comment,
                corrections=corrections,
            )

        verdict = steps.step4_factcheck(
            facts, text, section, unavailable_slots=unavailable_slots
        )

        if config.CHECK_EXACT_VALUES:
            missing_values = steps.check_exact_values(facts, text)
            if missing_values:
                verdict = steps.apply_exact_values_to_verdict(verdict, missing_values)

        if verdict.get("passed"):
            logger.info("Фактчек пройден на попытке %d", attempt)
            break
        logger.info(
            "Фактчек не пройден (попытка %d): %s",
            attempt,
            verdict.get("feedback", ""),
        )

    return {
        "text": text,
        "verdict": verdict or {},
        "attempts": attempts,
        "notes": notes,
    }


def judge_text(facts, text, section):
    """Фактчек одного текста (для ручной правки): судья + проверка exact_values."""
    unavailable_slots = []
    if config.CHECK_REQUIRED_SLOTS:
        unavailable_slots = steps.missing_required_slots(facts, section)

    verdict = steps.step4_factcheck(
        facts, text, section, unavailable_slots=unavailable_slots
    )
    if config.CHECK_EXACT_VALUES:
        missing_values = steps.check_exact_values(facts, text)
        if missing_values:
            verdict = steps.apply_exact_values_to_verdict(verdict, missing_values)
    return verdict


def generate_titles(text, section):
    """Шаг 5: 3–5 заголовков длиной 40–100 символов."""
    return steps.step5_generate_titles(text, section)
