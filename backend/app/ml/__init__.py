"""ML-слой cite: архитектура модели из ml (DeepSeek).

Пятишаговая схема: классификация → извлечение фактов по слотам → генерация
поста → фактчек (LLM-судья, агентская петля) → заголовки.
"""

from . import config, llm, pipeline, prompts, sections, steps
from .llm import LLMConfigurationError, LLMJSONError

__all__ = [
    "config",
    "llm",
    "pipeline",
    "prompts",
    "sections",
    "steps",
    "LLMConfigurationError",
    "LLMJSONError",
]
