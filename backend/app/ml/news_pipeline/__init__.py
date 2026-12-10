"""LLM-пайплайн ведомственного ресурса мировой юстиции.

Пятишаговая схема: классификация → извлечение фактов → генерация поста →
фактчек (LLM-судья, агентская петля) → финальный вывод (заголовки или
ручная проверка).
"""

from .pipeline import PipelineResult, run_pipeline
from .runner import run_all_examples

__all__ = ["PipelineResult", "run_pipeline", "run_all_examples"]
