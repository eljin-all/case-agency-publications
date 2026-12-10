"""Сценарии: подготовка фактов, генерация, фактчек, статусы, фото, расписание."""

import io
import uuid
from datetime import datetime
from pathlib import Path

from docx import Document
from fastapi import HTTPException
from sqlalchemy import update
from sqlalchemy.orm import Session

from . import checks
from .ml import config as ml_config
from .ml import pipeline as ml_pipeline
from .ml import sections as ml_sections
from .ml import steps as ml_steps
from .ml.llm import LLMConfigurationError, LLMJSONError
from .models import Material, MaterialVersion, now
from .schemas import (
    SOURCE_LIMIT,
    FactIn,
    ManualVersionIn,
    MaterialInput,
    MaterialOut,
    Preparation,
    VersionOut,
)

MAX_ATTEMPTS = ml_config.MAX_ATTEMPTS
UPLOAD_LIMIT = 5 * 1024 * 1024
PHOTO_SIGNATURES = {".jpg": b"\xff\xd8\xff", ".png": b"\x89PNG\r\n\x1a\n"}


def latest_version(material: Material) -> MaterialVersion | None:
    return material.versions[-1] if material.versions else None


def find_material(db: Session, material_id: int) -> Material:
    material = db.get(Material, material_id)
    if material is None:
        raise HTTPException(404, "Материал не найден")
    return material


def lock_version(db: Session, material_id: int, expected: int) -> Material:
    # SQLite has no SELECT FOR UPDATE. Acquire the write lock before reading
    # the current version/status, and hold it until the operation commits.
    result = db.execute(update(Material).where(Material.id == material_id).values(status=Material.status))
    if not result.rowcount:
        raise HTTPException(404, "Материал не найден")
    db.expire_all()
    material = db.get(Material, material_id)
    if latest_version(material).id != expected:
        raise HTTPException(409, "У материала появилась новая версия. Откройте её для проверки.")
    return material


def ensure_editable(material: Material) -> None:
    if material.status == "published":
        raise HTTPException(409, "Опубликованную новость нельзя изменять")


def ensure_no_pii(texts: list[str]) -> None:
    found = checks.find_pii(texts)
    if found:
        raise HTTPException(422, f"Уберите персональные данные: {', '.join(found)}")


# ---------------------------------------------------------------------------
# Преобразование фактов между API-моделью и пайплайном ml.
# ---------------------------------------------------------------------------

def facts_to_pipeline(facts: list[FactIn], section) -> list[dict]:
    slot_names = [slot.name for slot in section.slots]
    result = []
    for fact in facts:
        item = {"id": fact.id}
        for name in slot_names:
            item[name] = fact.fields.get(name, "").strip()
        item["evidence"] = fact.evidence.strip()
        item["exact_values"] = [v.strip() for v in fact.exact_values if v.strip()]
        result.append(item)
    return result


def facts_from_pipeline(facts: list[dict], section) -> list[FactIn]:
    slot_names = [slot.name for slot in section.slots]
    result = []
    for index, item in enumerate(facts, start=1):
        if not isinstance(item, dict):
            continue
        result.append(
            FactIn(
                id=int(item.get("id") or index),
                fields={name: str(item.get(name) or "").strip() for name in slot_names},
                evidence=str(item.get("evidence") or "").strip(),
                exact_values=[
                    str(v).strip() for v in (item.get("exact_values") or []) if str(v).strip()
                ],
            )
        )
    return result


def _input_texts(data) -> list[str]:
    texts = [data.source_text, data.prompt_comment, getattr(data, "instruction", "")]
    for fact in data.facts:
        texts.extend(fact.fields.values())
        texts.append(fact.evidence)
        texts.extend(fact.exact_values)
    texts.extend(getattr(data, "corrections", []) or [])
    return texts


# ---------------------------------------------------------------------------
# Фактчек и статусы.
# ---------------------------------------------------------------------------

def verdict_to_fact_check(verdict: dict, attempts: int) -> dict:
    """Вердикт судьи ml → JSON фактчека версии материала."""
    issues: list[str] = []

    missing = (verdict.get("completeness") or {}).get("missing") or []
    for item in missing:
        if isinstance(item, dict):
            slot = str(item.get("slot") or "")
            comment = str(item.get("comment") or "")
        else:
            slot, comment = str(item), ""
        message = f"Слот «{slot}» не выражен в тексте"
        if comment:
            message += f": {comment}"
        issues.append(message)

    extra = (verdict.get("hallucinations") or {}).get("extra") or []
    for item in extra:
        issues.append(f"В тексте есть сведения, которых нет в источниках: {item}")

    details = (verdict.get("distortions") or {}).get("details") or []
    for item in details:
        issues.append(str(item))

    feedback = str(verdict.get("feedback") or "").strip()
    if feedback and not bool(verdict.get("passed")) and feedback not in issues:
        issues.append(feedback)

    return {
        "passed": bool(verdict.get("passed")),
        "issues": issues,
        "checker": "model",
        "attempts": attempts,
        "details": dict(verdict),
    }


def has_pii_warning(version: MaterialVersion) -> bool:
    return any(warning["code"] == "pii" for warning in version.warnings)


def is_ready(version: MaterialVersion | None) -> bool:
    if version is None or version.source == "preparation" or not version.fact_check:
        return False
    if not version.fact_check["passed"]:
        return False
    if has_pii_warning(version):
        return False
    return len(version.title_variants) >= ml_config.TITLE_MIN_COUNT


def _set_status(material: Material, version: MaterialVersion) -> None:
    material.status = "draft" if is_ready(version) else "needs_revision"
    material.publish_at = None
    material.updated_at = now()


def _title_from(source_text: str) -> str:
    return source_text.splitlines()[0][:120]


# ---------------------------------------------------------------------------
# Подготовка фактов (экраны «Исходный текст» и «Факты»).
# ---------------------------------------------------------------------------

def _validate_section_subtype(data) -> None:
    section = ml_sections.SECTION_BY_ID[data.section]
    if data.subtype and data.subtype not in section.subtypes:
        raise HTTPException(422, f"Подтип {data.subtype!r} не принадлежит разделу {section.id!r}")


def save_preparation(db: Session, data: Preparation, material: Material | None = None) -> Material:
    if not data.source_text:
        raise HTTPException(422, "Введите исходный текст")
    _validate_section_subtype(data)
    ensure_no_pii(_input_texts(data))
    snapshot = data.model_dump()
    if material is None:
        material = Material(
            publication_type=data.section,
            subtype=data.subtype,
            title=_title_from(data.source_text),
            status="draft",
        )
        material.versions.append(MaterialVersion(
            number=1, source="preparation", input_snapshot=snapshot, title_variants=[], selected_title=None,
            text="", warnings=[], fact_check=None, model="",
        ))
    else:
        current = latest_version(material)
        if current.source != "preparation":
            raise HTTPException(409, "Проект публикации уже создан")
        current.input_snapshot = snapshot
    material.publication_type = data.section
    material.subtype = data.subtype
    material.title = _title_from(data.source_text)
    material.updated_at = now()
    db.add(material)
    db.commit()
    return material


# ---------------------------------------------------------------------------
# Генерация и фактчек.
# ---------------------------------------------------------------------------

def generate_material(db: Session, material_id: int, expected: int, data: MaterialInput) -> Material:
    """Генерация текста + агентская петля фактчека + заголовки (синхронно)."""
    material = find_material(db, material_id)
    current = latest_version(material)
    if current.id != expected:
        raise HTTPException(409, "У материала появилась новая версия. Откройте её для проверки.")
    ensure_editable(material)
    if not data.source_text:
        raise HTTPException(422, "Введите исходный текст")
    _validate_section_subtype(data)
    ensure_no_pii(_input_texts(data))

    section = ml_sections.SECTION_BY_ID[data.section]
    pipeline_facts = facts_to_pipeline(data.facts, section)

    # Не держим транзакцию чтения во время вызовов модели.
    db.rollback()

    try:
        gen = ml_pipeline.generate_post(
            pipeline_facts,
            data.instruction,
            section,
            data.subtype,
            comment=data.prompt_comment,
            corrections=data.corrections,
        )
    except LLMConfigurationError as error:
        raise HTTPException(502, str(error)) from error
    except LLMJSONError as error:
        raise HTTPException(502, f"Модель вернула некорректный ответ: {error}") from error
    except Exception as error:
        raise HTTPException(502, f"Ошибка модели: {error}") from error

    verdict = gen["verdict"]
    attempts = gen["attempts"]
    judge_passed = bool(verdict.get("passed"))

    titles: list[str] = []
    notes = list(gen["notes"])
    if judge_passed:
        try:
            titles = ml_pipeline.generate_titles(gen["text"], section)
        except Exception as error:
            raise HTTPException(502, f"Не удалось сгенерировать заголовки: {error}") from error
        if ml_config.CHECK_TITLES:
            title_problems = ml_steps.check_titles(titles)
            notes.extend(title_problems)

    material = lock_version(db, material_id, expected)
    current = latest_version(material)
    selected = titles[0] if titles else _title_from(data.source_text)
    version = MaterialVersion(
        number=current.number + 1,
        source="generated",
        input_snapshot=data.model_dump(),
        title_variants=titles,
        selected_title=selected,
        text=gen["text"],
        warnings=checks.check_output(titles, gen["text"], selected),
        fact_check=verdict_to_fact_check(verdict, attempts),
        model=ml_config.MODEL,
    )
    material.versions.append(version)
    material.title = selected
    material.publication_type = data.section
    material.subtype = data.subtype
    _set_status(material, version)
    db.commit()
    return material


def save_manual_version(db: Session, material: Material, payload: ManualVersionIn) -> None:
    """Ручная правка: фактчек текста и (при успехе) новые заголовки."""
    ensure_editable(material)
    current = latest_version(material)
    if current.source == "preparation":
        raise HTTPException(409, "Сначала подготовьте проект публикации")
    source = MaterialInput(**current.input_snapshot)
    section = ml_sections.SECTION_BY_ID[source.section]
    pipeline_facts = facts_to_pipeline(source.facts, section)

    try:
        verdict = ml_pipeline.judge_text(pipeline_facts, payload.text, section)
        titles: list[str] = []
        if verdict.get("passed"):
            titles = ml_pipeline.generate_titles(payload.text, section)
    except LLMConfigurationError as error:
        raise HTTPException(502, str(error)) from error
    except LLMJSONError as error:
        raise HTTPException(502, f"Модель вернула некорректный ответ: {error}") from error
    except Exception as error:
        raise HTTPException(502, f"Ошибка модели: {error}") from error

    version = MaterialVersion(
        number=current.number + 1,
        source="manual",
        input_snapshot=current.input_snapshot,
        title_variants=titles,
        selected_title=payload.selected_title,
        text=payload.text,
        warnings=checks.check_output(titles, payload.text, payload.selected_title),
        fact_check=verdict_to_fact_check(verdict, 1),
        model=ml_config.MODEL,
    )
    material.versions.append(version)
    material.title = payload.selected_title
    _set_status(material, version)
    db.commit()


# ---------------------------------------------------------------------------
# Публикация.
# ---------------------------------------------------------------------------

def submit(db: Session, material: Material, publish_at: datetime | None) -> None:
    ensure_editable(material)
    current = latest_version(material)
    if current.source == "preparation":
        raise HTTPException(409, "Сначала подготовьте проект публикации")
    if has_pii_warning(current):
        raise HTTPException(409, "Уберите персональные данные из текста перед публикацией")
    # Публикацию можно добавить, даже если фактчек не пройден: специалист увидит
    # предупреждение в интерфейсе и примет решение сам.
    if publish_at is not None and publish_at.tzinfo is not None:
        publish_at = publish_at.astimezone().replace(tzinfo=None)
    if publish_at is not None and publish_at <= now():
        raise HTTPException(422, "Дата публикации должна быть в будущем")
    material.publish_at = publish_at
    material.status = "scheduled" if publish_at else "ready"
    material.updated_at = now()
    db.commit()


def publish(db: Session, material: Material) -> None:
    if material.status not in ("ready", "scheduled"):
        raise HTTPException(409, "Опубликовать можно только подготовленную публикацию")
    material.status = "published"
    material.published_at = now()
    material.updated_at = now()
    db.commit()


def delete(db: Session, material: Material, uploads_dir: Path) -> None:
    photo = material.photo_path
    db.delete(material)
    db.commit()
    if photo:
        (uploads_dir / photo).unlink(missing_ok=True)


# ---------------------------------------------------------------------------
# Фото.
# ---------------------------------------------------------------------------

def _photo_extension(content: bytes) -> str:
    for extension, signature in PHOTO_SIGNATURES.items():
        if content.startswith(signature):
            return extension
    raise HTTPException(422, "Поддерживаются только изображения JPG и PNG")


def save_photo(db: Session, material: Material, uploads_dir: Path, content: bytes, filename: str) -> None:
    ensure_editable(material)
    if len(content) > UPLOAD_LIMIT:
        raise HTTPException(422, "Фото больше 5 МБ")
    extension = _photo_extension(content)
    _remove_photo(material, uploads_dir)
    uploads_dir.mkdir(parents=True, exist_ok=True)
    stored = f"{uuid.uuid4().hex}{extension}"
    (uploads_dir / stored).write_bytes(content)
    material.photo_path = stored
    material.photo_name = Path(filename).name[:255]
    material.updated_at = now()
    db.commit()


def delete_photo(db: Session, material: Material, uploads_dir: Path) -> None:
    ensure_editable(material)
    _remove_photo(material, uploads_dir)
    material.photo_path = None
    material.photo_name = None
    material.updated_at = now()
    db.commit()


def _remove_photo(material: Material, uploads_dir: Path) -> None:
    if material.photo_path:
        (uploads_dir / material.photo_path).unlink(missing_ok=True)


# ---------------------------------------------------------------------------
# Загрузка текста.
# ---------------------------------------------------------------------------

def extract_upload_text(filename: str, content: bytes) -> str:
    if len(content) > UPLOAD_LIMIT:
        raise HTTPException(422, "Файл больше 5 МБ")
    suffix = Path(filename).suffix.lower()
    if suffix == ".txt":
        text = _decode_txt(content)
    elif suffix == ".docx":
        text = _read_docx(content)
    else:
        raise HTTPException(422, "Поддерживаются файлы .txt и .docx")
    text = text.strip()
    if not text:
        raise HTTPException(422, "Файл не содержит текста")
    if len(text) > SOURCE_LIMIT:
        raise HTTPException(422, f"Текст длиннее {SOURCE_LIMIT} символов")
    return text


def _decode_txt(content: bytes) -> str:
    for encoding in ("utf-8-sig", "cp1251"):
        try:
            return content.decode(encoding)
        except UnicodeDecodeError:
            continue
    raise HTTPException(422, "Не удалось прочитать текст файла, сохраните его в кодировке UTF-8")


def _read_docx(content: bytes) -> str:
    try:
        document = Document(io.BytesIO(content))
    except Exception as error:
        raise HTTPException(422, "Не удалось прочитать файл .docx") from error
    return "\n".join(paragraph.text for paragraph in document.paragraphs)


# ---------------------------------------------------------------------------
# Поиск и сериализация.
# ---------------------------------------------------------------------------

def matches(material: Material, needle: str) -> bool:
    version = latest_version(material)
    haystack = f"{material.title} {version.text if version else ''}".lower()
    return needle in haystack


def to_material_out(material: Material) -> MaterialOut:
    current = latest_version(material)
    preparing = current is not None and current.source == "preparation"
    return MaterialOut(
        id=material.id,
        title=material.title,
        publication_type=material.publication_type,
        subtype=material.subtype,
        status=material.status,
        created_at=material.created_at,
        updated_at=material.updated_at,
        publish_at=material.publish_at,
        published_at=material.published_at,
        photo_name=material.photo_name,
        input=MaterialInput(**current.input_snapshot) if current and not preparing else None,
        preparation=Preparation(**current.input_snapshot) if preparing else None,
        latest_version=VersionOut.model_validate(current) if current else None,
    )
