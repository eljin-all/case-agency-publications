"""Прогон всех тестовых примеров и печать результатов."""

import logging

from .examples import EXAMPLES
from .pipeline import run_pipeline

logger = logging.getLogger(__name__)

_SEPARATOR = "=" * 78
_SEPARATOR_THIN = "-" * 78

_MANUAL_REVIEW_PHRASE = "Требуется ручная проверка оператора"


def run_all_examples():
    """Прогоняет все примеры и возвращает список (example, PipelineResult)."""
    results = []
    for index, example in enumerate(EXAMPLES, start=1):
        print(f"\n{_SEPARATOR}")
        print(f"Пример {index}/{len(EXAMPLES)}: {example['name']}")
        print(f"Ожидаемый раздел: {example['expected_section']}")
        print(f"Ожидаемый статус: {example['expected']} — {example['comment']}")
        print(_SEPARATOR)

        result = run_pipeline(example["source_text"])
        results.append((example, result))

        print_single_result(result)

    _print_summary(results)
    return results


def print_single_result(result):
    """Печатает подробный результат одного прогона."""
    print(f"Раздел: {result.section}")
    print(f"Подтип: {result.subtype}")
    print(f"Статус: {result.status}")
    print(f"Число попыток: {result.attempts}")

    if result.notes:
        print("Примечания:")
        for note in result.notes:
            print(f"  • {note}")

    print_facts(result.facts)

    if result.status == "ok":
        print("Заголовки:")
        for title in result.titles:
            print(f"  • {title}  [{len(title)} симв.]")
        print("Текст поста:")
        print(result.text)
    else:
        print(_MANUAL_REVIEW_PHRASE)
        print("Последняя версия текста:")
        print(result.text)
        print("Вердикт судьи:")
        print_verdict(result.judge_verdict)


def print_facts(facts):
    """Печатает факты, по которым генерировался текст (слоты, цитата, точные значения)."""
    if not facts:
        print("Факты: (не извлечены)")
        return

    print("Факты:")
    for fact in facts:
        fact_id = fact.get("id")
        print(f"  • Факт #{fact_id}")
        for slot, value in fact.items():
            if slot in ("id", "evidence", "exact_values"):
                continue
            if value:
                print(f"      {slot}: {value}")
        evidence = fact.get("evidence")
        if evidence:
            print(f"      evidence: «{evidence}»")
        exact_values = fact.get("exact_values") or []
        if exact_values:
            print(f"      exact_values: {', '.join(str(v) for v in exact_values)}")


def print_verdict(verdict):
    """Печатает вердикт судьи в человекочитаемом виде."""
    if not verdict:
        print("  (вердикт отсутствует)")
        return

    completeness = verdict.get("completeness", {})
    hallucinations = verdict.get("hallucinations", {})
    distortions = verdict.get("distortions", {})

    print(f"  passed: {verdict.get('passed')}")
    print(f"  Полнота: ok={completeness.get('ok')}")
    missing = completeness.get("missing", [])
    if missing:
        for item in missing:
            if isinstance(item, dict):
                print(f"    - слот «{item.get('slot')}»: {item.get('comment')}")
            else:
                print(f"    - {item}")
    print(f"  Галлюцинации: ok={hallucinations.get('ok')}, лишнее={hallucinations.get('extra', [])}")
    print(f"  Искажения: ok={distortions.get('ok')}, детали={distortions.get('details', [])}")
    print(f"  Обратная связь: {verdict.get('feedback', '')}")


def _print_summary(results):
    """Печатает итоговую таблицу по всем примерам."""
    print(f"\n{_SEPARATOR}")
    print("ИТОГОВАЯ ТАБЛИЦА")
    print(_SEPARATOR)

    header = (
        f"{'Название':<46} {'Ожид.раздел':<18} {'Факт.раздел':<18} "
        f"{'Ожид.':<14} {'Факт':<14} {'Попытки':<8} {'Совпало'}"
    )
    print(header)
    print(_SEPARATOR_THIN)

    all_matched = True
    for example, result in results:
        expected_section = example["expected_section"]
        expected_status = example["expected"]
        actual_section = result.section
        actual_status = result.status
        matched = (expected_section == actual_section) and (expected_status == actual_status)
        if not matched:
            all_matched = False

        print(
            f"{example['name']:<46} {expected_section:<18} {actual_section:<18} "
            f"{expected_status:<14} {actual_status:<14} {result.attempts:<8} "
            f"{'да' if matched else 'НЕТ'}"
        )

    print(_SEPARATOR_THIN)
    print(f"Все ожидания совпали: {'да' if all_matched else 'НЕТ'}")
    print(_SEPARATOR)
