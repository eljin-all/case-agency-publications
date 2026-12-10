from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse

from . import models  # noqa: F401  регистрирует таблицы в metadata
from .api import router
from .config import Settings
from .db import Base, make_session_factory
from .ml import build_ml_client


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or Settings.from_env()

    if settings.database_url.startswith("sqlite:///"):
        Path(settings.database_url.removeprefix("sqlite:///")).parent.mkdir(parents=True, exist_ok=True)

    engine, session_factory = make_session_factory(settings.database_url)
    Base.metadata.create_all(engine)

    app = FastAPI(title="Подготовка информационных материалов Агентства", version="2.0")
    app.state.session_factory = session_factory
    app.state.ml = build_ml_client(settings)
    app.state.uploads_dir = settings.uploads_dir
    app.include_router(router)
    _mount_frontend(app, settings.frontend_dist)
    return app


def _mount_frontend(app: FastAPI, dist: Path) -> None:
    @app.get("/{full_path:path}", include_in_schema=False)
    def serve_frontend(full_path: str):
        if full_path.startswith("api/"):
            raise HTTPException(404, "Не найдено")
        if full_path:
            candidate = (dist / full_path).resolve()
            if candidate.is_file() and dist.resolve() in candidate.parents:
                return FileResponse(candidate)
        index = dist / "index.html"
        if not index.is_file():
            raise HTTPException(404, "Фронтенд не собран: выполните npm run build в папке frontend")
        return FileResponse(index)
