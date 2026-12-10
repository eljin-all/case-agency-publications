"""Оркестрация пайплайна: классификация → факты → петля → финальный вывод."""

import logging
from dataclasses import dataclass, field

from . import config, sections, steps

logger = logging.getLogger(__name__)


@dataclass
class PipelineResult:
    """Результат прогона пайплайна.

    status: "ok" либо "manual_review";
    section: id раздела; subtype: подтип материала;
    titles: варианты заголовков (пустые при неудаче);
    text: итоговый текст поста (при неудаче — последняя версия);
    judge_verdict: вердикт судьи на последнем проходе шага 4;
    attempts: сколько проходов «генерация → фактчек» выполнено;
    notes: список предупреждений/причин (пустые обязательные слоты, fallback и т.д.);
    facts: извлечённые на шаге 2 факты по слотам раздела.
    """

    status: str
    section: str = ""
    subtype: str = ""
    titles: list = field(default_factory=list)
    text: str = ""
    judge_verdict: dict = field(default_factory=dict)
    attempts: int = 0
    notes: list = field(default_factory=list)
    facts: list = field(default_factory=list)

    def to_dict(self):
        return {
            "status": self.status,
            "section": self.section,
            "subtype": self.subtype,
            "titles": list(self.titles),
            "text": self.text,
            "judge_verdict": dict(self.judge_verdict),
            "attempts": self.attempts,
            "notes": list(self.notes),
            "facts": list(self.facts),
        }


def run_pipeline(source_text):
    """Запускает весь пайплайн для одного исходного текста.

    Последовательность: шаг 1 (классификация) → шаг 2 (факты) → агентская петля
    «шаг 3 (генерация) → шаг 4 (фактчек)» → шаг 5 (заголовки при успехе).
    Возвращает PipelineResult.
    """
    logger.info("Запуск пайплайна")
    notes = []

    # Шаг 1 — классификация.
    classified = steps.step1_classify(source_text)
    section_id = classified["section"]
    notes.extend(classified.get("notes", []))
    section = sections.SECTION_BY_ID[section_id]

    # Шаг 2 — извлечение фактов.
    extracted = steps.step2_extract_facts(source_text, section)
    facts = extracted["facts"]
    subtype = extracted["subtype"]
    instruction = extracted["instruction"]

    # Проверка кодом: обязательные слоты, отсутствующие в исходнике.
    unavailable_slots = []
    if config.CHECK_REQUIRED_SLOTS:
        unavailable_slots = steps.missing_required_slots(facts, section)
        for slot in unavailable_slots:
            notes.append(f"в исходнике отсутствует: {slot}")

    # Агентская петля: шаг 3 (генерация) → шаг 4 (фактчек).
    text = ""
    verdict = None
    attempts = 0
    for attempt in range(1, config.MAX_ATTEMPTS + 1):
        attempts = attempt

        if attempt == 1:
            text = steps.step3_generate_post(facts, instruction, section, subtype)
        else:
            text = steps.step3_generate_post(
                facts,
                instruction,
                section,
                subtype,
                prev_text=text,
                feedback=(verdict or {}).get("feedback", ""),
                attempt=attempt,
            )

        verdict = steps.step4_factcheck(
            facts,
            text,
            section,
            unavailable_slots=unavailable_slots,
        )

        # Проверка кодом: exact_values против текста.
        if config.CHECK_EXACT_VALUES:
            missing_values = steps.check_exact_values(facts, text)
            if missing_values:
                verdict = steps.apply_exact_values_to_verdict(verdict, missing_values)

        if verdict.get("passed"):
            logger.info("Шаг 4 пройден на попытке %d", attempt)
            break
        logger.info(
            "Шаг 4 не пройден (попытка %d): %s",
            attempt,
            verdict.get("feedback", ""),
        )

    # Шаг 5 — финальный вывод.
    judge_passed = bool(verdict and verdict.get("passed"))
    titles = []
    if judge_passed:
        titles = steps.step5_generate_titles(text, section)

    # Проверка кодом: заголовки (3–5 штук, длина, тире, кавычки, дубли).
    title_problems = []
    if config.CHECK_TITLES:
        title_problems = steps.check_titles(titles)
        notes.extend(title_problems)

    if judge_passed and not title_problems:
        status = "ok"
        logger.info(
            "Пайплайн завершён успешно (раздел=%s, подтип=%s, попыток=%d, заголовков=%d)",
            section_id,
            subtype,
            attempts,
            len(titles),
        )
    else:
        status = "manual_review"
        if not judge_passed:
            notes.append("попытки исчерпаны, судья не пройден")
        elif title_problems:
            notes.append("судья пройден, но заголовки не соответствуют требованиям")
        logger.warning(
            "Пайплайн завершён неудачно (раздел=%s, подтип=%s, попыток=%d): %s",
            section_id,
            subtype,
            attempts,
            "; ".join(notes),
        )

    return PipelineResult(
        status=status,
        section=section_id,
        subtype=subtype,
        titles=titles,
        text=text,
        judge_verdict=verdict or {},
        attempts=attempts,
        notes=notes,
        facts=facts,
    )
