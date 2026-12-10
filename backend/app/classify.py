from .schemas import PUBLICATION_TYPES, PublicationType

DEFAULT_TYPE: PublicationType = "official_info"

KEYWORDS: dict[str, tuple[str, ...]] = {
    "people_events": ("мероприят", "обучен", "семинар", "конференц", "совещан", "состоял", "проходил", "награжд", "поздравл", "встреч", "поездк"),
    "official_info": ("объявля", "изменен", "режим", "график", "часы приёма", "вступ", "анонс", "приглаша", "предстоящ"),
    "analytics": ("показател", "статист", "процент", "увелич", "снижен", "сравн", "тысяч", "млн"),
    "education_services": ("разъясн", "норм", "закон", "стать", "сервис", "услуг", "инструкц", "документ", "обратит"),
}


def suggest_publication_type(text: str) -> PublicationType:
    lowered = text.lower()
    scores = {kind: sum(lowered.count(word) for word in words) for kind, words in KEYWORDS.items()}
    best = max(PUBLICATION_TYPES, key=lambda kind: scores.get(kind, 0))
    return best if scores.get(best, 0) else DEFAULT_TYPE
