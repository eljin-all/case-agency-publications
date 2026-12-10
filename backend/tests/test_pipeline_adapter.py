from unittest import mock

import pytest

from app.ml import MlError
from app.ml.pipeline import PipelineMlClient
from app.schemas import MaterialInput

DATA = MaterialInput(
    publication_type="people_events",
    source_text="Совещание состоялось 12 марта 2026 года, в нём приняли участие 25 человек.",
    facts=["Совещание состоялось 12 марта 2026 года.", "В нём приняли участие 25 человек."],
    corrections=["Убрать вводное предложение"],
)

PASSED_VERDICT = {
    "passed": True,
    "completeness": {"ok": True, "missing": []},
    "hallucinations": {"ok": True, "extra": []},
    "distortions": {"ok": True, "details": []},
    "feedback": "",
}


def test_judge_passes_when_model_and_numbers_match():
    with mock.patch("app.ml.news_pipeline.steps.step4_factcheck", return_value=PASSED_VERDICT):
        check = PipelineMlClient().judge(DATA, ["Заголовок", "Совещание состоялось 12 марта 2026 года, участие 25 человек."])
    assert check.passed is True
    assert check.checker == "model"


def test_judge_ignores_required_slots_that_are_unavailable_in_source():
    verdict = {**PASSED_VERDICT, "passed": False, "completeness": {"ok": False, "missing": [{"slot": "when", "comment": ""}]}}
    with mock.patch("app.ml.news_pipeline.steps.step4_factcheck", return_value=verdict):
        check = PipelineMlClient().judge(DATA, ["Заголовок", "Совещание состоялось 12 марта 2026 года, участие 25 человек."])
    assert check.passed is True


def test_judge_fails_on_number_missing_from_source_even_if_model_passes():
    with mock.patch("app.ml.news_pipeline.steps.step4_factcheck", return_value=PASSED_VERDICT):
        check = PipelineMlClient().judge(DATA, ["Заголовок", "Совещание собрало 40 человек."])
    assert check.passed is False
    assert any("40" in issue for issue in check.issues)


def test_judge_reports_model_hallucinations_as_issues():
    verdict = {**PASSED_VERDICT, "passed": False, "hallucinations": {"ok": False, "extra": ["оценка без основания"]}}
    with mock.patch("app.ml.news_pipeline.steps.step4_factcheck", return_value=verdict):
        check = PipelineMlClient().judge(DATA, ["Заголовок", "Текст."])
    assert check.passed is False
    assert "оценка без основания" in " ".join(check.issues)


def test_judge_wraps_pipeline_errors():
    with mock.patch("app.ml.news_pipeline.steps.step4_factcheck", side_effect=RuntimeError("сеть")):
        with pytest.raises(MlError):
            PipelineMlClient().judge(DATA, ["Заголовок", "Текст."])


def test_extract_facts_uses_evidence_or_slot_values():
    raw = {
        "subtype": "event",
        "instruction": "",
        "facts": [
            {"evidence": "Совещание состоялось 12 марта 2026 года.", "when": "12 марта 2026 года"},
            {"evidence": "", "when": "12 марта", "what": "совещание"},
        ],
    }
    with mock.patch("app.ml.news_pipeline.steps.step2_extract_facts", return_value=raw):
        facts = PipelineMlClient().extract_facts("текст", "people_events")
    assert facts == ["Совещание состоялось 12 марта 2026 года.", "12 марта; совещание"]


def test_classify_returns_section_id():
    with mock.patch("app.ml.news_pipeline.steps.step1_classify", return_value={"section": "analytics", "notes": []}):
        assert PipelineMlClient().classify("текст") == "analytics"


def test_generate_passes_corrections_and_feedback_as_instruction():
    with mock.patch("app.ml.news_pipeline.steps.step3_generate_post", return_value="Новый текст.") as generate_post, \
            mock.patch("app.ml.news_pipeline.steps.step5_generate_titles", return_value=["Заголовок публикации о совещании"]):
        result = PipelineMlClient().generate(DATA, ["Дата не найдена в фактах"])
    instruction = generate_post.call_args.args[1]
    assert "Правка редактора: Убрать вводное предложение" in instruction
    assert "Дата не найдена в фактах" in instruction
    assert result.text == "Новый текст."
    assert result.title_variants == ["Заголовок публикации о совещании"]
