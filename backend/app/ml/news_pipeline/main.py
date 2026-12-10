"""Точка входа из консоли.

Запуск:
    python -m news_pipeline.main

Сначала прогоняет пайплайн на исходном примере из раздела «Входные данные»,
затем запускает все тестовые примеры и печатает итоговую таблицу.
"""

import logging
import sys

from . import config
from .examples import SOURCE_EXAMPLE
from .pipeline import run_pipeline
from .runner import print_single_result, run_all_examples

logger = logging.getLogger(__name__)

_SEPARATOR = "=" * 78


def _configure_logging():
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)-7s %(name)s: %(message)s",
        datefmt="%H:%M:%S",
    )


def main():
    """Основная точка входа: исходный пример, затем все тестовые примеры."""
    _configure_logging()

    if not config.DEEPSEEK_API_KEY:
        print("Ошибка: переменная окружения DEEPSEEK_API_KEY не задана.")
        print("Задай ключ перед запуском и повтори, например:")
        print('  Windows (cmd):    set DEEPSEEK_API_KEY=sk-...')
        print('  Windows (PowerShell): $env:DEEPSEEK_API_KEY = "sk-..."')
        print('  Linux/macOS:      export DEEPSEEK_API_KEY=sk-...')
        sys.exit(1)

    print(_SEPARATOR)
    print("ИСХОДНЫЙ ПРИМЕР ИЗ РАЗДЕЛА «ВХОДНЫЕ ДАННЫЕ»")
    print(_SEPARATOR)
    result = run_pipeline(SOURCE_EXAMPLE)
    print_single_result(result)

    run_all_examples()


if __name__ == "__main__":
    main()
