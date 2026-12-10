from app.classify import suggest_publication_type


def test_event_text_is_classified_as_event():
    assert suggest_publication_type("Совещание состоялось 12 марта 2026 года, в мероприятии приняли участие 25 человек.") == "event"


def test_personnel_text_is_classified_as_hr_news():
    assert suggest_publication_type("Приказом назначен новый председатель участка. Отпуск предоставлен с 1 июля.") == "hr_news"


def test_project_text_is_classified_as_project():
    assert suggest_publication_type("Агентство запускает проект по обновлению сайта и внедряет новую инициативу.") == "project"


def test_unknown_text_defaults_to_event():
    assert suggest_publication_type("Просто текст без ключевых слов.") == "event"
