from app.classify import suggest_publication_type


def test_event_text_is_classified_as_people_events():
    assert suggest_publication_type("Совещание состоялось 12 марта 2026 года, в мероприятии приняли участие 25 человек.") == "people_events"


def test_announcement_is_classified_as_official_info():
    assert suggest_publication_type("Объявляем об изменении режима работы: с 11 января приём открыт с 9:00 до 17:00.") == "official_info"


def test_numbers_are_classified_as_analytics():
    assert suggest_publication_type("Рассмотрено 312 тысяч дел, рост на 4,2 процента по сравнению с прошлым годом.") == "analytics"


def test_explanation_is_classified_as_education_services():
    assert suggest_publication_type("Разъясняем норму закона о порядке обращения и необходимые документы для сервиса.") == "education_services"


def test_unknown_text_defaults_to_official_info():
    assert suggest_publication_type("Просто текст без ключевых слов.") == "official_info"
