"""Единый реестр разделов ведомственного ресурса.

Один источник правды: из него собираются промпт классификатора, промпт
извлечения фактов, промпт судьи и блок тона генерации. Списки слотов нигде
больше не дублируются.
"""

import json
from dataclasses import dataclass


@dataclass(frozen=True)
class Slot:
    """Один слот (атрибут) факта.

    name — ключ в JSON фактов; description — что именно извлекать;
    required — влияет на проверку полноты судьёй.
    """

    name: str
    description: str
    required: bool = False


@dataclass(frozen=True)
class Section:
    """Раздел материала.

    id — идентификатор раздела; title — человекочитаемое название;
    subtypes — закрытый список подтипов; slots — tuple[Slot, ...];
    tone — тон и цель стиля; format_hint — объём и структура поста;
    title_hints — особенности заголовков раздела.
    """

    id: str
    title: str
    subtypes: tuple
    slots: tuple
    tone: str
    format_hint: str
    title_hints: str


# ---------------------------------------------------------------------------
# Определения разделов для классификатора (краткая расшифровка).
# ---------------------------------------------------------------------------

SECTION_DEFINITIONS = {
    "people_events": "Прошедшие события, встречи, поездки, обучение, награждения и поздравления.",
    "official_info": "Официальные объявления, изменения режима работы, анонсы предстоящих мероприятий.",
    "analytics": "Статистика, результаты, числовые показатели и сравнение периодов.",
    "education_services": "Разъяснения норм права и инструкции по электронным сервисам и услугам.",
}

SUBTYPE_LABELS = {
    "event": "Событие",
    "training": "Обучение",
    "congratulation": "Поздравление",
    "official": "Официальное сообщение",
    "announcement": "Анонс",
    "analytics": "Аналитика",
    "legal_education": "Правовое просвещение",
    "utility": "Сервис",
}

# ---------------------------------------------------------------------------
# Реестр разделов.
# ---------------------------------------------------------------------------

SECTIONS = (
    Section(
        id="people_events",
        title="События и люди",
        subtypes=("event", "training", "congratulation"),
        slots=(
            Slot("when", "дата или период события/обучения", required=True),
            Slot("who", "участники, организаторы, ФИО и должности", required=True),
            Slot("what", "что произошло", required=True),
            Slot("where", "место, организация, площадка"),
            Slot("occasion", "повод, название образовательной программы, праздник"),
            Slot("count", "количество участников, обучавшихся, награждённых"),
            Slot("significance", "значение события (только если есть в исходнике или в инструкции)"),
            Slot("results", "итоги, чему научились, что достигнуто"),
        ),
        tone=(
            "Тёплый, уважительный, человечный тон. Передай смысл события и его значение "
            "для сотрудников и мировой юстиции, а не просто перечисли факты. "
            "Для поздравлений — без пафоса и штампов."
        ),
        format_hint="2–4 абзаца, 900–1500 знаков.",
        title_hints="Заголовки передают суть события или его значимость, тёплые и уважительные, без канцеляризмов.",
    ),
    Section(
        id="official_info",
        title="Официальная информация",
        subtypes=("official", "announcement"),
        slots=(
            Slot("effective_from", "с какой даты/времени действует изменение либо когда состоится мероприятие", required=True),
            Slot("what", "что именно меняется, объявляется или проводится", required=True),
            Slot("scope", "кого касается, кто приглашён или участвует", required=True),
            Slot("place", "адрес, место проведения"),
            Slot("schedule", "время, график, часы приёма, перерыв"),
            Slot("procedure", "порядок действий, условия, документы"),
            Slot("contacts", "телефоны, ссылки, адреса для обращения"),
        ),
        tone="Лаконичный, точный, нейтральный тон, без оценок и двусмысленных формулировок.",
        format_hint="1–3 абзаца, 500–1100 знаков; дата, время и место — в первых двух предложениях.",
        title_hints="Заголовки точные и нейтральные, отражают суть изменения или анонса.",
    ),
    Section(
        id="analytics",
        title="Аналитика",
        subtypes=("analytics",),
        slots=(
            Slot("period", "период, за который приведены показатели", required=True),
            Slot("metrics", "список строк «название — значение — единица измерения»", required=True),
            Slot("comparison_base", "с чем сравнивается (период, год, база)", required=True),
            Slot("dynamics", "направление и величина изменения (рост/снижение, проценты)"),
            Slot("source", "источник данных, если указан"),
            Slot("conclusion", "вывод, строго только если он есть в исходнике"),
        ),
        tone="Содержательный, деловой, аналитический тон; без интерпретаций, которых нет в исходнике.",
        format_hint=(
            "2–4 абзаца, 800–1500 знаков; все числа — в исходном написании. "
            "Каждое число, процент и дата обязательно дублируются в exact_values."
        ),
        title_hints="Заголовки содержательные, с ключевыми показателями или трендом.",
    ),
    Section(
        id="education_services",
        title="Просвещение и сервисы",
        subtypes=("legal_education", "utility"),
        slots=(
            Slot("topic", "тема разъяснения, норма или название сервиса", required=True),
            Slot("audience", "кому адресовано", required=True),
            Slot("explanation", "что разъясняется или как работает сервис", required=True),
            Slot("norm_ref", "ссылка на норму (статья, закон), если есть в исходнике"),
            Slot("steps", "порядок действий"),
            Slot("documents", "необходимые документы"),
            Slot("contacts", "куда обращаться"),
        ),
        tone=(
            "Понятный, объяснительный, доброжелательный тон; сложное — простыми словами, "
            "без упрощения смысла нормы. Для utility — сухо-справочный, инструктивный тон."
        ),
        format_hint="2–4 абзаца, 700–1400 знаков; для utility допустим список шагов.",
        title_hints="Заголовки понятные и доброжелательные, отражают тему разъяснения или сервиса.",
    ),
)

SECTION_BY_ID = {section.id: section for section in SECTIONS}

# Все допустимые id разделов (для валидации классификатора).
SECTION_IDS = tuple(SECTION_BY_ID.keys())


def section_out(section: Section) -> dict:
    """Данные раздела для фронтенда (без тона/формата)."""
    return {
        "id": section.id,
        "title": section.title,
        "subtypes": [
            {"id": subtype, "label": SUBTYPE_LABELS.get(subtype, subtype)}
            for subtype in section.subtypes
        ],
        "slots": [
            {"name": slot.name, "description": slot.description, "required": slot.required}
            for slot in section.slots
        ],
    }


def sections_out() -> list[dict]:
    """Все разделы для фронтенда."""
    return [section_out(section) for section in SECTIONS]


# ---------------------------------------------------------------------------
# Сборка текстовых блоков (только форматирование; используется в prompts.py).
# ---------------------------------------------------------------------------

def slots_text(section):
    """Список слотов раздела для промпта извлечения фактов."""
    lines = []
    for slot in section.slots:
        mark = "обяз." if slot.required else "опц."
        lines.append(f"- {slot.name} ({mark}): {slot.description}")
    return "\n".join(lines)


def required_slots_text(section):
    """Список обязательных слотов раздела для промпта судьи."""
    lines = []
    for slot in section.slots:
        if slot.required:
            lines.append(f"- {slot.name}: {slot.description}")
    return "\n".join(lines)


def tone_block(section):
    """Блок тона и формата раздела для промпта генерации."""
    return f"Тон: {section.tone}\nФормат: {section.format_hint}"


def classifier_sections_block():
    """Список разделов (id, title, определение, подтипы) для классификатора."""
    lines = []
    for section in SECTIONS:
        definition = SECTION_DEFINITIONS.get(section.id, "")
        subtypes = ", ".join(section.subtypes)
        lines.append(
            f"- {section.id} — «{section.title}»: {definition} "
            f"Подтипы: {subtypes}."
        )
    return "\n".join(lines)


def fact_schema_example(section):
    """Пример JSON факта с ключами-слотами раздела (для промпта шага 2)."""
    fact = {"id": 1}
    for slot in section.slots:
        fact[slot.name] = ""
    fact["evidence"] = "дословная цитата из исходника"
    fact["exact_values"] = ["даты, числа, фамилии, должности, названия"]

    first_subtype = section.subtypes[0] if section.subtypes else "event"
    example = {
        "subtype": first_subtype,
        "instruction": "служебная инструкция из текста или пустая строка",
        "facts": [fact],
    }
    return json.dumps(example, ensure_ascii=False, indent=2)
