import os
from dataclasses import dataclass
from pathlib import Path

PROJECT_DIR = Path(__file__).resolve().parents[2]
BACKEND_DIR = Path(__file__).resolve().parents[1]


@dataclass(frozen=True)
class Settings:
    ml_mode: str = "pipeline"
    qwen_base_url: str = ""
    qwen_api_key: str = ""
    qwen_model: str = "qwen-plus"
    ml_timeout: float = 180.0
    database_url: str = f"sqlite:///{(BACKEND_DIR / 'data' / 'case2.db').as_posix()}"
    uploads_dir: Path = BACKEND_DIR / "data" / "uploads"
    frontend_dist: Path = PROJECT_DIR / "frontend" / "dist"

    @classmethod
    def from_env(cls) -> "Settings":
        return cls(
            ml_mode=os.getenv("ML_MODE", "pipeline"),
            qwen_base_url=os.getenv("QWEN_BASE_URL", ""),
            qwen_api_key=os.getenv("QWEN_API_KEY", ""),
            qwen_model=os.getenv("QWEN_MODEL", "qwen-plus"),
            ml_timeout=float(os.getenv("ML_TIMEOUT", "180")),
            database_url=os.getenv("DATABASE_URL", cls.database_url),
        )
