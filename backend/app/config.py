"""Настройки приложения.

Параметры модели DeepSeek лежат в app/ml/config.py (переменная окружения
DEEPSEEK_API_KEY или файл backend/.env). Здесь — пути базы, загрузок и
собранного фронтенда.
"""

import os
from dataclasses import dataclass, field
from pathlib import Path

PROJECT_DIR = Path(__file__).resolve().parents[2]
BACKEND_DIR = Path(__file__).resolve().parents[1]


@dataclass(frozen=True)
class Settings:
    database_url: str = f"sqlite:///{(BACKEND_DIR / 'data' / 'case2.db').as_posix()}"
    uploads_dir: Path = field(default_factory=lambda: BACKEND_DIR / "data" / "uploads")
    frontend_dist: Path = field(default_factory=lambda: PROJECT_DIR / "frontend" / "dist")

    @classmethod
    def from_env(cls) -> "Settings":
        return cls(
            database_url=os.getenv("DATABASE_URL", cls.database_url),
        )
