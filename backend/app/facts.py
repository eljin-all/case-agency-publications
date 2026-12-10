import re

MAX_FACTS = 8
MIN_FACTS = 3
MIN_SCORE = 2
MIN_WORDS = 6
MAX_WORDS = 45
SIMILARITY_LIMIT = 0.7
HEADING_MAX_LENGTH = 160
INSTRUCTION_STARTS = ("необходимо", "нужно", "требуется", "подготов", "просим", "прошу", "следует", "рекомендуется")

ABBREVIATIONS = ("г.", "ул.", "д.", "им.", "т.е.", "т.д.", "т.п.", "см.", "стр.", "ред.", "пр.", "гг.")
SENTENCE_BOUNDARY_RE = re.compile(r"(?<=[.!?])\s+(?=[А-ЯЁA-Z«\"])")
TERMINAL_RE = re.compile(r"[.!?…»\"')]$")
WORD_RE = re.compile(r"[А-ЯЁа-яёA-Za-z0-9]+")
NUMBER_RE = re.compile(r"\d")
MONTHS = r"январ|феврал|март|апрел|ма[йяе]|июн|июл|август|сентябр|октябр|ноябр|декабр"
DATE_RE = re.compile(
    rf"\b\d{{1,2}}\s+(?:{MONTHS})|\b(?:{MONTHS})\w*|\d{{1,2}}\.\d{{1,2}}\.\d{{2,4}}|\b(?:19|20)\d{{2}}\b",
    re.IGNORECASE,
)
KEYWORDS = (
    "мероприят", "обучен", "семинар", "конференц", "совещан", "конкурс", "проект", "провед",
    "состоял", "прош", "приняли", "участи", "награжд", "подписан", "утвержд", "запущ", "открыт",
    "внедр", "программ", "встреч", "поездк", "выступ", "назнач", "перевед", "присво", "итог",
    "заседан",
)


def _is_label(line: str) -> bool:
    letters = [char for char in line if char.isalpha()]
    return line.endswith(":") or (len(letters) >= 3 and all(char.isupper() for char in letters))


def _split_sentences(text: str) -> list[str]:
    sentences = []
    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line or _is_label(line):
            continue
        if not TERMINAL_RE.search(line) and len(line) <= HEADING_MAX_LENGTH and len(text.strip().splitlines()) > 1:
            continue
        protected = line
        for abbreviation in sorted(ABBREVIATIONS, key=len, reverse=True):
            protected = protected.replace(abbreviation, abbreviation.replace(".", "\x00"))
        for part in SENTENCE_BOUNDARY_RE.split(protected):
            sentence = part.replace("\x00", ".").strip()
            if sentence:
                sentences.append(sentence)
    return sentences


def _is_instruction(sentence: str) -> bool:
    return sentence.lower().startswith(INSTRUCTION_STARTS)


def _score(sentence: str) -> int:
    words = WORD_RE.findall(sentence)
    if len(words) < MIN_WORDS or _is_instruction(sentence):
        return -1
    lowered = sentence.lower()
    score = 0
    if DATE_RE.search(sentence):
        score += 3
    if NUMBER_RE.search(sentence):
        score += 1
    score += min(2, sum(1 for keyword in KEYWORDS if keyword in lowered))
    names = sum(1 for word in words[1:] if word[0].isupper() and len(word) > 3 and not word.isupper())
    score += min(2, names)
    if len(words) > MAX_WORDS:
        score -= 1
    return score


def _words(sentence: str) -> set[str]:
    return {word.lower() for word in WORD_RE.findall(sentence) if len(word) > 3}


def _similar(first: set[str], second: set[str]) -> bool:
    if not first or not second:
        return False
    return len(first & second) / len(first | second) >= SIMILARITY_LIMIT


def _normalize_spaces(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip().lower()


def is_verbatim(fact: str, source: str) -> bool:
    """Проверяет, что факт есть в исходном тексте дословно (с точностью до пробелов и регистра)."""
    normalized = _normalize_spaces(fact)
    return bool(normalized) and normalized in _normalize_spaces(source)


def extract_facts(text: str) -> list[str]:
    """Выделяет из исходного текста предложения, похожие на факты, в исходной формулировке.

    Предложения не переписываются: пользователь получает фрагменты своего текста
    и может убрать или добавить их перед генерацией.
    """
    sentences = _split_sentences(text)
    candidates = []
    for index, sentence in enumerate(sentences):
        score = _score(sentence)
        if score >= 1:
            candidates.append((score, index, sentence))

    if not candidates:
        return [
            sentence for sentence in sentences
            if not _is_instruction(sentence) and len(WORD_RE.findall(sentence)) >= 2
        ][:MIN_FACTS]

    selected = []
    for candidate in sorted(candidates, key=lambda item: (-item[0], item[1])):
        if candidate[0] < MIN_SCORE and len(selected) >= MIN_FACTS:
            break
        words = _words(candidate[2])
        if any(_similar(words, _words(other)) for _, _, other in selected):
            continue
        selected.append(candidate)
        if len(selected) == MAX_FACTS:
            break

    return [sentence for _, _, sentence in sorted(selected, key=lambda item: item[1])]
