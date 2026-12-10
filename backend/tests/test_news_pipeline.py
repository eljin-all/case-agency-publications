"""Офлайн-тесты пайплайна: модель подменяется заглушками, сеть не используется."""

import unittest
from unittest import mock

from app.ml.news_pipeline import config, llm, sections
from app.ml.news_pipeline.pipeline import run_pipeline
from app.ml.news_pipeline.steps import (
    check_exact_values,
    check_titles,
    filter_titles,
    normalize_facts,
    step1_classify,
)


# ---------------------------------------------------------------------------
# Заглушки вызова модели.
# ---------------------------------------------------------------------------

def _json_dispatcher(classify, extract, factcheck, titles=None):
    """Возвращает side_effect для llm.call_model_json с диспетчеризацией по промпту."""
    def dispatcher(system_prompt, user_prompt, **kwargs):
        if "классификатор" in system_prompt:
            return classify
        if "Слоты раздела" in system_prompt:
            return extract
        if "фактчекер" in system_prompt:
            return factcheck
        if "варианты заголовков" in system_prompt:
            return titles if titles is not None else {"titles": []}
        raise AssertionError(f"Неизвестный system-промпт: {system_prompt[:80]!r}")

    return dispatcher


def _text_dispatcher(text):
    """Возвращает side_effect для llm.call_model (генерация текста)."""
    def dispatcher(system_prompt, user_prompt, **kwargs):
        return text

    return dispatcher


_PEOPLE_EVENTS_FACTS = {
    "subtype": "event",
    "instruction": "",
    "facts": [
        {
            "id": 1,
            "when": "15 декабря 2026 года",
            "who": "мировые судьи Красноярского края",
            "what": "итоговое совещание",
            "exact_values": [],
        }
    ],
}

_PASSED_VERDICT = {
    "passed": True,
    "completeness": {"ok": True, "missing": []},
    "hallucinations": {"ok": True, "extra": []},
    "distortions": {"ok": True, "details": []},
    "feedback": "",
}


# ---------------------------------------------------------------------------
# Тесты.
# ---------------------------------------------------------------------------

class ClassifyTest(unittest.TestCase):
    def test_invalid_section_falls_back_to_default(self):
        """Невалидный раздел после повторного запроса -> раздел по умолчанию."""
        responses = iter([
            {"section": "nonsense", "reason": "", "confidence": 0.5},
            {"section": "nonsense", "reason": "", "confidence": 0.5},
        ])

        def dispatcher(system_prompt, user_prompt, **kwargs):
            return next(responses)

        with mock.patch("app.ml.news_pipeline.llm.call_model_json", side_effect=dispatcher):
            result = step1_classify("текст")

        self.assertEqual(result["section"], config.DEFAULT_SECTION)
        self.assertTrue(any("по умолчанию" in n for n in result["notes"]))

    def test_valid_section_returned(self):
        """Валидный раздел возвращается без fallback."""
        with mock.patch(
            "app.ml.news_pipeline.llm.call_model_json",
            return_value={"section": "analytics", "reason": "числа", "confidence": 0.8},
        ):
            result = step1_classify("текст")
        self.assertEqual(result["section"], "analytics")
        self.assertEqual(result["notes"], [])


class NormalizeTest(unittest.TestCase):
    def test_new_slots_not_lost(self):
        """Слоты metrics/effective_from проходят нормализацию без потери ключей."""
        analytics = sections.SECTION_BY_ID["analytics"]
        raw = [
            {
                "id": 1,
                "period": "девять месяцев 2026 года",
                "metrics": "гражданские дела — 312 — штук",
                "comparison_base": "аналогичный период 2025 года",
                "exact_values": ["312"],
            }
        ]
        facts = normalize_facts(raw, analytics)
        self.assertEqual(facts[0]["metrics"], "гражданские дела — 312 — штук")

        official = sections.SECTION_BY_ID["official_info"]
        raw2 = [
            {
                "id": 1,
                "effective_from": "11 января 2027 года",
                "what": "изменение режима приёма",
                "scope": "граждане",
                "exact_values": [],
            }
        ]
        facts2 = normalize_facts(raw2, official)
        self.assertEqual(facts2[0]["effective_from"], "11 января 2027 года")

    def test_all_registry_slots_present(self):
        """Нормализованный факт содержит все слоты раздела (даже пустые)."""
        analytics = sections.SECTION_BY_ID["analytics"]
        facts = normalize_facts([{"id": 1}], analytics)
        slot_names = {slot.name for slot in analytics.slots}
        self.assertTrue(slot_names.issubset(facts[0].keys()))
        self.assertIn("exact_values", facts[0])


class ExactValuesTest(unittest.TestCase):
    def test_distorted_number_is_missing(self):
        facts = [{"id": 1, "exact_values": ["312 тысяч"]}]
        self.assertIn("312 тысяч", check_exact_values(facts, "рассмотрено 313 тысяч дел"))

    def test_number_word_variant_matches(self):
        facts = [{"id": 1, "exact_values": ["312 тысяч"]}]
        self.assertEqual(check_exact_values(facts, "рассмотрено 312 000 дел"), [])

    def test_initial_variant_matches(self):
        facts = [{"id": 1, "exact_values": ["Иван Сергеевич Волков"]}]
        self.assertEqual(check_exact_values(facts, "выступил И. С. Волков"), [])

    def test_declension_does_not_false_positive(self):
        """Падежные окончания («ноябрь/ноября») не должны считаться искажением."""
        facts = [{"id": 1, "exact_values": ["ноябрь 2026 года"]}]
        self.assertEqual(check_exact_values(facts, "состоялось в ноябре 2026 года"), [])


class TitlesTest(unittest.TestCase):
    def test_titles_filtered_and_deduped(self):
        good = "А" * 50
        short = "Б" * 10
        long_ = "В" * 120
        with_dash = "Г" * 45 + "\u2014" + "Д" * 5  # длинное тире
        with_quote = "Е" * 45 + '"' + "Ж" * 5  # прямые кавычки

        accepted, rejected = filter_titles([good, short, long_, with_dash, with_quote, good])
        self.assertEqual(accepted, [good])
        self.assertEqual(len(accepted), 1)

        reasons = [reason for _, reason in rejected]
        self.assertTrue(any("дубликат" in r for r in reasons))
        self.assertTrue(any("короткий" in r for r in reasons))
        self.assertTrue(any("длинный" in r for r in reasons))
        self.assertTrue(any("тире" in r for r in reasons))
        self.assertTrue(any("кавычки" in r for r in reasons))

    def test_less_than_three_titles_is_problem(self):
        self.assertTrue(check_titles(["А" * 50]))


class PipelineTest(unittest.TestCase):
    def _patch(self, classify, extract, factcheck, titles=None, text="Текст поста."):
        return (
            mock.patch(
                "app.ml.news_pipeline.llm.call_model_json",
                side_effect=_json_dispatcher(classify, extract, factcheck, titles),
            ),
            mock.patch(
                "app.ml.news_pipeline.llm.call_model",
                side_effect=_text_dispatcher(text),
            ),
        )

    def test_loop_gives_up(self):
        """Судья всегда проваливает -> manual_review с числом попыток MAX_ATTEMPTS."""
        classify = {"section": "people_events", "reason": "событие", "confidence": 0.9}
        factcheck = {
            "passed": False,
            "completeness": {"ok": False, "missing": [{"slot": "when", "comment": "нет даты"}]},
            "hallucinations": {"ok": True, "extra": []},
            "distortions": {"ok": True, "details": []},
            "feedback": "добавь дату",
        }

        p1, p2 = self._patch(classify, _PEOPLE_EVENTS_FACTS, factcheck)
        with p1, p2:
            result = run_pipeline("любой текст")

        self.assertEqual(result.status, "manual_review")
        self.assertEqual(result.attempts, config.MAX_ATTEMPTS)

    def test_success_path(self):
        """Судья пройден и есть 3+ заголовка -> ok."""
        classify = {"section": "people_events", "reason": "событие", "confidence": 0.9}
        titles = {"titles": ["А" * 50, "Б" * 55, "В" * 60]}

        p1, p2 = self._patch(classify, _PEOPLE_EVENTS_FACTS, _PASSED_VERDICT, titles)
        with p1, p2:
            result = run_pipeline("любой текст")

        self.assertEqual(result.status, "ok")
        self.assertEqual(result.section, "people_events")
        self.assertEqual(result.subtype, "event")
        self.assertEqual(len(result.titles), 3)

    def test_less_than_three_titles_manual_review(self):
        """Судья пройден, но валидных заголовков < 3 -> manual_review."""
        classify = {"section": "people_events", "reason": "событие", "confidence": 0.9}
        titles = {"titles": ["короткий"]}  # отфильтруется по длине

        p1, p2 = self._patch(classify, _PEOPLE_EVENTS_FACTS, _PASSED_VERDICT, titles)
        with p1, p2:
            result = run_pipeline("любой текст")

        self.assertEqual(result.status, "manual_review")
        self.assertTrue(any("заголовк" in n.lower() for n in result.notes))


class ConfigTest(unittest.TestCase):
    def test_no_hardcoded_key(self):
        """Ключ не задан по умолчанию (только из переменной окружения)."""
        with mock.patch.dict("os.environ", {}, clear=True):
            import importlib
            import app.ml.news_pipeline.config as cfg
            importlib.reload(cfg)
            self.assertEqual(cfg.DEEPSEEK_API_KEY, "")

    def test_missing_key_raises_clear_error(self):
        """get_client без ключа поднимает понятное исключение."""
        llm._client = None
        with mock.patch("app.ml.news_pipeline.config.DEEPSEEK_API_KEY", ""):
            with self.assertRaises(llm.LLMConfigurationError):
                llm.get_client()


if __name__ == "__main__":
    unittest.main()
