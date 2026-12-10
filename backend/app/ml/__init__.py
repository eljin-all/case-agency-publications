from ..config import Settings
from .base import MlClient, MlError, MlResult
from .pipeline import PipelineMlClient
from .qwen import QwenClient


def build_ml_client(settings: Settings) -> MlClient:
    if settings.ml_mode == "pipeline":
        return PipelineMlClient()
    if settings.ml_mode == "qwen":
        if not settings.qwen_base_url or not settings.qwen_api_key:
            raise RuntimeError("Для ML_MODE=qwen задайте переменные QWEN_BASE_URL и QWEN_API_KEY")
        return QwenClient(
            base_url=settings.qwen_base_url,
            api_key=settings.qwen_api_key,
            model=settings.qwen_model,
            timeout=settings.ml_timeout,
        )
    raise RuntimeError(f"Неизвестный ML_MODE: {settings.ml_mode}")


__all__ = ["MlClient", "MlError", "MlResult", "build_ml_client"]
