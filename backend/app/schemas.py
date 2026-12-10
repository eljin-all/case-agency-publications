from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from .ml.sections import SECTION_IDS

SectionType = Literal["people_events", "official_info", "analytics", "education_services"]

SOURCE_LIMIT = 20000
FACT_LIMIT = 30
COMMENT_LIMIT = 1000
CORRECTIONS_LIMIT = 20


def _clean_list(values: list[str]) -> list[str]:
    return [value.strip() for value in values if value.strip()]


class FactIn(BaseModel):
    """Один факт: слоты раздела (словарь), дословная цитата и точные значения."""

    id: int
    fields: dict[str, str] = Field(default_factory=dict)
    evidence: str = ""
    exact_values: list[str] = Field(default_factory=list)


class SourceFields(BaseModel):
    section: SectionType
    source_text: str = Field(default="", max_length=SOURCE_LIMIT)
    prompt_comment: str = Field(default="", max_length=COMMENT_LIMIT)

    @field_validator("source_text", "prompt_comment")
    @classmethod
    def strip_text(cls, value: str) -> str:
        return value.strip()


class Preparation(SourceFields):
    subtype: str = ""
    instruction: str = Field(default="", max_length=COMMENT_LIMIT)
    facts: list[FactIn] = Field(default_factory=list, max_length=FACT_LIMIT)

    @field_validator("subtype", "instruction")
    @classmethod
    def strip_short(cls, value: str) -> str:
        return value.strip()


class MaterialInput(SourceFields):
    subtype: str = ""
    instruction: str = Field(default="", max_length=COMMENT_LIMIT)
    facts: list[FactIn] = Field(min_length=1, max_length=FACT_LIMIT)
    corrections: list[str] = Field(default_factory=list, max_length=CORRECTIONS_LIMIT)

    @field_validator("subtype", "instruction")
    @classmethod
    def strip_short(cls, value: str) -> str:
        return value.strip()

    @field_validator("facts")
    @classmethod
    def clean_facts(cls, value: list[FactIn]) -> list[FactIn]:
        for fact in value:
            fact.evidence = fact.evidence.strip()
            fact.exact_values = _clean_list(fact.exact_values)
            fact.fields = {k: v.strip() for k, v in fact.fields.items()}
        return value

    @field_validator("corrections")
    @classmethod
    def clean_corrections(cls, value: list[str]) -> list[str]:
        corrections = _clean_list(value)
        if any(len(item) > COMMENT_LIMIT for item in corrections):
            raise ValueError(f"Правка длиннее {COMMENT_LIMIT} символов")
        return corrections


class ExtractionIn(BaseModel):
    text: str = Field(min_length=10, max_length=SOURCE_LIMIT)


class ExtractionOut(BaseModel):
    section: SectionType
    subtype: str
    instruction: str
    facts: list[FactIn]
    notes: list[str] = Field(default_factory=list)
    source: str = "model"


class ManualVersionIn(BaseModel):
    selected_title: str = Field(min_length=1, max_length=300)
    text: str = Field(min_length=1, max_length=SOURCE_LIMIT)


class SubmitIn(BaseModel):
    publish_at: datetime | None = None


class WarningOut(BaseModel):
    code: str
    message: str


class FactCheckOut(BaseModel):
    passed: bool
    issues: list[str]
    checker: str
    attempts: int
    details: dict[str, Any] = Field(default_factory=dict)


class VersionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    number: int
    source: str
    title_variants: list[str]
    selected_title: str | None
    text: str
    warnings: list[WarningOut]
    fact_check: FactCheckOut | None
    model: str
    created_at: datetime


class MaterialOut(BaseModel):
    id: int
    title: str
    publication_type: str
    subtype: str
    status: str
    created_at: datetime
    updated_at: datetime
    publish_at: datetime | None
    published_at: datetime | None
    photo_name: str | None
    input: MaterialInput | None
    preparation: Preparation | None
    latest_version: VersionOut | None


class SectionsOut(BaseModel):
    sections: list[dict[str, Any]]
