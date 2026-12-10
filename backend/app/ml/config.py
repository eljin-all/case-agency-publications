"""Конфигурация модели (перенесено из ml/news_pipeline).

Модель DeepSeek и параметры вызовов, лимиты заголовков, число попыток.
Ключ читается только из переменной окружения или файла backend/.env.
"""

import os
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[2]

# ---------------------------------------------------------------------------
# Модель и доступ к API DeepSeek.
# ---------------------------------------------------------------------------
MODEL = os.environ.get("DEEPSEEK_MODEL", "deepseek-flash")
BASE_URL = os.environ.get("DEEPSEEK_BASE_URL", "https://api.deepseek.com")

# API-ключ читается из окружения или из backend/.env. Захардкоженного ключа нет.
DEEPSEEK_API_KEY = os.environ.get("DEEPSEEK_API_KEY", "")

_ENV_FILE = BACKEND_DIR / ".env"
if not DEEPSEEK_API_KEY and _ENV_FILE.is_file():
    try:
        for _line in _ENV_FILE.read_text(encoding="utf-8").splitlines():
            _line = _line.strip()
            if not _line or _line.startswith("#") or "=" not in _line:
                continue
            _key, _value = _line.split("=", 1)
            os.environ.setdefault(_key.strip(), _value.strip().strip('"').strip("'"))
        DEEPSEEK_API_KEY = os.environ.get("DEEPSEEK_API_KEY", "")
    except OSError:
        pass

# Параметры «дорогого» вызова (шаги 2–5).
REASONING_EFFORT = "high"

# ---------------------------------------------------------------------------
# Агентская петля фактчека.
# ---------------------------------------------------------------------------
MAX_ATTEMPTS = 3

# ---------------------------------------------------------------------------
# Заголовки (шаг 5).
# ---------------------------------------------------------------------------
TITLE_MIN_LENGTH = 40
TITLE_MAX_LENGTH = 100
TITLE_MIN_COUNT = 3
TITLE_MAX_COUNT = 5
# Сколько раз перезапрашивать заголовки, если часть из них не проходит по длине.
TITLE_GENERATION_MAX_ATTEMPTS = 4

# ---------------------------------------------------------------------------
# Устойчивый парсинг JSON.
# ---------------------------------------------------------------------------
# Сколько дополнительных запросов выполнить, если модель вернула невалидный JSON.
MAX_JSON_RETRIES = 2

# ---------------------------------------------------------------------------
# Классификация (шаг 1).
# ---------------------------------------------------------------------------
# Сколько повторных запросов выполнить при невалидном значении раздела.
CLASSIFY_RETRIES = 1
# Раздел по умолчанию, если классификатор не смог вернуть валидное значение.
DEFAULT_SECTION = "official_info"

# ---------------------------------------------------------------------------
# Флаги проверок кодом (до/после судьи).
# ---------------------------------------------------------------------------
CHECK_REQUIRED_SLOTS = True
CHECK_EXACT_VALUES = True
CHECK_TITLES = True
