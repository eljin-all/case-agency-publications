"""Офлайн-тесты слоёв ml: шаги, проверки, нормализация (без сети)."""

from app.ml import config, sections, steps


def test_registry_has_four_sections():
    assert set(sections.SECTION_BY_ID) == {
        "people_events", "official_info", "analytics", "education_services",
    }


def test_required_slots_are_marked():
    for section in sections.SECTIONS:
        assert any(slot.required for slot in section.slots)


def test_normalize_facts_keeps_all_slots():
    section = sections.SECTION_BY_ID["official_info"]
    facts = steps.normalize_facts([{"id": 1, "effective_from": "11 января 2027 года"}], section)
    slot_names = {slot.name for slot in section.slots}
    assert slot_names.issubset(facts[0].keys())
    assert facts[0]["effective_from"] == "11 января 2027 года"
    assert facts[0]["exact_values"] == []


def test_missing_required_slots():
    section = sections.SECTION_BY_ID["people_events"]
    assert set(steps.missing_required_slots([{"id": 1, "when": "вчера"}], section)) == {"who", "what"}


def test_exact_values_number_word_variant_matches():
    facts = [{"id": 1, "exact_values": ["312 тысяч"]}]
    assert steps.check_exact_values(facts, "рассмотрено 312 000 дел") == []


def test_exact_values_distorted_number_is_missing():
    facts = [{"id": 1, "exact_values": ["312 тысяч"]}]
    assert "312 тысяч" in steps.check_exact_values(facts, "рассмотрено 313 тысяч дел")


def test_initial_variant_matches():
    facts = [{"id": 1, "exact_values": ["Иван Сергеевич Волков"]}]
    assert steps.check_exact_values(facts, "выступил И. С. Волков") == []


def test_titles_filtered_and_deduped():
    good = "А" * 50
    short = "Б" * 10
    long_ = "В" * 120
    with_dash = "Г" * 45 + "\u2014" + "Д" * 5
    with_quote = "Е" * 45 + '"' + "Ж" * 5

    accepted, rejected = steps.filter_titles([good, short, long_, with_dash, with_quote, good])
    assert accepted == [good]
    reasons = [reason for _, reason in rejected]
    assert any("дубликат" in r for r in reasons)
    assert any("короткий" in r for r in reasons)
    assert any("длинный" in r for r in reasons)
    assert any("тире" in r for r in reasons)
    assert any("кавычки" in r for r in reasons)


def test_normalize_verdict_forces_false_on_missing_criteria():
    verdict = steps.normalize_verdict({"passed": True, "completeness": {"ok": False, "missing": []}})
    assert verdict["passed"] is False
    assert verdict["completeness"]["ok"] is False


def test_normalize_verdict_rejects_extra_with_ok_true():
    verdict = steps.normalize_verdict({
        "passed": True,
        "completeness": {"ok": True, "missing": []},
        "hallucinations": {"ok": True, "extra": ["лишний факт"]},
        "distortions": {"ok": True, "details": []},
    })
    assert verdict["passed"] is False


def test_no_hardcoded_key():
    assert config.DEEPSEEK_API_KEY == "" or config.DEEPSEEK_API_KEY.startswith("sk-")
