from .schemas import PUBLICATION_TYPES, PublicationType

KEYWORDS: dict[str, tuple[str, ...]] = {
    "event": ("мероприят", "обучен", "семинар", "конференц", "совещан", "конкурс", "заседан", "встреч", "состоял", "проходил", "награжд"),
    "hr_news": ("назнач", "перевед", "присво", "увольн", "отпуск", "надбавк", "кадров", "аттестац", "приказ", "классн"),
    "project": ("проект", "запуст", "внедр", "инициатив", "реализ"),
}


def suggest_publication_type(text: str) -> PublicationType:
    lowered = text.lower()
    scores = {kind: sum(lowered.count(word) for word in words) for kind, words in KEYWORDS.items()}
    return max(PUBLICATION_TYPES, key=lambda kind: scores.get(kind, 0))
