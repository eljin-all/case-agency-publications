from collections.abc import Iterator
from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, Depends, File, Header, HTTPException, Request, Response, UploadFile
from fastapi.responses import FileResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from . import services
from .checks import find_pii
from .ml import config as ml_config
from .ml import pipeline as ml_pipeline
from .ml import sections as ml_sections
from .models import Material
from .schemas import (
    ExtractionIn,
    ExtractionOut,
    ManualVersionIn,
    MaterialInput,
    MaterialOut,
    Preparation,
    SectionsOut,
    SubmitIn,
)

router = APIRouter(prefix="/api")


def get_db(request: Request) -> Iterator[Session]:
    db: Session = request.app.state.session_factory()
    try:
        yield db
    finally:
        db.close()


def get_uploads_dir(request: Request) -> Path:
    return request.app.state.uploads_dir


DbSession = Annotated[Session, Depends(get_db)]
UploadsDir = Annotated[Path, Depends(get_uploads_dir)]
VersionId = Annotated[int, Header(alias="X-Version-Id", gt=0)]


@router.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@router.get("/ml/health")
def ml_health() -> dict[str, str]:
    return {"provider": "deepseek", "model": ml_config.MODEL}


@router.get("/sections", response_model=SectionsOut)
def sections() -> SectionsOut:
    return SectionsOut(sections=ml_sections.sections_out())


@router.post("/extractions", response_model=ExtractionOut)
def extract(payload: ExtractionIn) -> ExtractionOut:
    found = find_pii([payload.text])
    if found:
        raise HTTPException(
            422,
            f"В тексте найдены персональные данные: {', '.join(found)}. Уберите их, прежде чем выделять факты.",
        )
    try:
        result = ml_pipeline.extract(payload.text)
    except Exception as error:
        raise HTTPException(502, f"Ошибка модели: {error}") from error
    section = ml_sections.SECTION_BY_ID[result.section]
    return ExtractionOut(
        section=result.section,
        subtype=result.subtype,
        instruction=result.instruction,
        facts=services.facts_from_pipeline(result.facts, section),
        notes=result.notes,
    )


@router.post("/uploads/text")
def upload_text(file: UploadFile = File(...)) -> dict[str, str]:
    content = file.file.read(services.UPLOAD_LIMIT + 1)
    return {"text": services.extract_upload_text(file.filename or "", content)}


@router.get("/materials", response_model=list[MaterialOut])
def list_materials(db: DbSession, status: str | None = None, q: str = ""):
    materials = db.scalars(select(Material).order_by(Material.updated_at.desc())).all()
    needle = q.strip().lower()
    return [
        services.to_material_out(material)
        for material in materials
        if (status is None or material.status == status) and (not needle or services.matches(material, needle))
    ]


@router.post("/preparations", response_model=MaterialOut, status_code=201)
def create_preparation(data: Preparation, db: DbSession):
    return services.to_material_out(services.save_preparation(db, data))


@router.put("/materials/{material_id}/preparation", response_model=MaterialOut)
def update_preparation(material_id: int, version: VersionId, data: Preparation, db: DbSession):
    material = services.lock_version(db, material_id, version)
    return services.to_material_out(services.save_preparation(db, data, material))


@router.get("/materials/{material_id}", response_model=MaterialOut)
def get_material(material_id: int, db: DbSession):
    return services.to_material_out(services.find_material(db, material_id))


@router.post("/materials/{material_id}/generate", response_model=MaterialOut)
def regenerate(material_id: int, version: VersionId, data: MaterialInput, db: DbSession):
    return services.to_material_out(services.generate_material(db, material_id, version, data))


@router.post("/materials/{material_id}/versions", response_model=MaterialOut)
def save_version(material_id: int, version: VersionId, payload: ManualVersionIn, db: DbSession):
    material = services.lock_version(db, material_id, version)
    services.save_manual_version(db, material, payload)
    return services.to_material_out(material)


@router.post("/materials/{material_id}/submit", response_model=MaterialOut)
def submit(material_id: int, version: VersionId, db: DbSession, payload: SubmitIn | None = None):
    material = services.lock_version(db, material_id, version)
    services.submit(db, material, payload.publish_at if payload else None)
    return services.to_material_out(material)


@router.post("/materials/{material_id}/publish", response_model=MaterialOut)
def publish(material_id: int, version: VersionId, db: DbSession):
    material = services.lock_version(db, material_id, version)
    services.publish(db, material)
    return services.to_material_out(material)


@router.delete("/materials/{material_id}", status_code=204)
def delete_material(material_id: int, db: DbSession, uploads_dir: UploadsDir):
    services.delete(db, services.find_material(db, material_id), uploads_dir)
    return Response(status_code=204)


@router.get("/materials/{material_id}/photo")
def get_photo(material_id: int, db: DbSession, uploads_dir: UploadsDir):
    material = services.find_material(db, material_id)
    if not material.photo_path or not (uploads_dir / material.photo_path).is_file():
        raise HTTPException(404, "Фото не прикреплено")
    return FileResponse(uploads_dir / material.photo_path)


@router.put("/materials/{material_id}/photo", response_model=MaterialOut)
def upload_photo(material_id: int, version: VersionId, db: DbSession, uploads_dir: UploadsDir,
                 file: UploadFile = File(...)):
    material = services.lock_version(db, material_id, version)
    content = file.file.read(services.UPLOAD_LIMIT + 1)
    services.save_photo(db, material, uploads_dir, content, file.filename or "photo")
    return services.to_material_out(material)


@router.delete("/materials/{material_id}/photo", response_model=MaterialOut)
def remove_photo(material_id: int, version: VersionId, db: DbSession, uploads_dir: UploadsDir):
    material = services.lock_version(db, material_id, version)
    services.delete_photo(db, material, uploads_dir)
    return services.to_material_out(material)
