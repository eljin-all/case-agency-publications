from app.checks import check_output, check_style, find_pii, rules_fact_check
from app.ml.qwen import parse_json_object


def codes(warnings):
    return [warning["code"] for warning in warnings]


def test_find_pii_detects_phone_email_and_passport():
    found = find_pii(["Звоните +7 913 123-45-67", "mail: ivanov@mirsud24.ru", "паспорт 0412 345678"])
    assert found == ["телефон", "email", "серия и номер паспорта"]


def test_find_pii_ignores_plain_news_text():
    assert find_pii(["Совещание состоялось 12 марта 2026 года, в нём приняли участие 25 человек."]) == []


def test_style_flags_exclamation_and_repeats():
    text = "Совещание прошло успешно и продуктивно. Совещание прошло успешно и продуктивно. Итоги хорошие!"
    assert set(codes(check_style(text * 3))) >= {"exclamation", "repeat"}


def test_check_output_does_not_compare_facts_automatically():
    text = "Мероприятие состоялось в 2027 году. " * 12
    assert "not_in_source" not in codes(check_output(["а", "б", "в"], text))


def test_check_output_flags_personal_data_in_text():
    text = "Контакт для справок: +7 913 123-45-67. " + "Текст публикации. " * 20
    assert "pii" in codes(check_output(["а", "б", "в"], text))


def test_check_output_flags_personal_data_and_length_in_selected_title():
    text = "Текст публикации. " * 20
    warnings = codes(check_output(["а", "б", "в"], text, "Заголовок ivanov@mirsud.ru " + "д" * 100))
    assert {"pii", "title_long"} <= set(warnings)


def test_rules_fact_check_requires_numbers_from_sources():
    facts = ["Совещание состоялось 12 марта 2026 года."]
    source = "В нём приняли участие 25 человек."
    ok = rules_fact_check(facts, source, ["Совещание состоялось 12 марта 2026 года, участие 25 человек."])
    bad = rules_fact_check(facts, source, ["Совещание собрало 40 человек."])
    assert ok.passed is True
    assert bad.passed is False
    assert "40" in bad.issues[0]


def test_parse_json_object_skips_think_block_and_fences():
    content = '<think>обдумываю {скобки}</think>```json\n{"title_variants": ["а", "б", "в"], "text": "Текст."}\n```'
    result = parse_json_object(content)
    assert result == {"title_variants": ["а", "б", "в"], "text": "Текст."}
