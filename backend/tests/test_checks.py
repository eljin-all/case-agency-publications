from app.checks import check_output, check_style, check_titles, find_pii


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


def test_titles_require_three_to_five():
    assert any("число заголовков" in warning["message"] for warning in check_titles(["А" * 50]))


def test_titles_reject_em_dash_and_straight_quotes():
    warnings = check_titles(["А" * 40 + "—" + "Б" * 5, "В" * 45 + '"' + "Г" * 5, "Д" * 50])
    messages = " ".join(warning["message"] for warning in warnings)
    assert "длинное тире" in messages
    assert "прямые кавычки" in messages


def test_check_output_flags_personal_data_in_text():
    text = "Контакт для справок: +7 913 123-45-67. " + "Текст публикации. " * 20
    assert "pii" in codes(check_output(["а" * 50, "б" * 50, "в" * 50], text))


def test_check_output_flags_personal_data_in_selected_title():
    text = "Текст публикации. " * 20
    warnings = codes(check_output(["а" * 50, "б" * 50, "в" * 50], text, "Заголовок ivanov@mirsud.ru " + "д" * 100))
    assert {"pii", "title_long"} <= set(warnings)
