from dataclasses import dataclass
from typing import Protocol

from ..checks import FactCheck
from ..schemas import MaterialInput, PublicationType


class MlError(Exception):
    """Ошибка обращения к ML-сервису."""


@dataclass(frozen=True)
class MlResult:
    title_variants: list[str]
    text: str
    model: str


class MlClient(Protocol):
    provider: str
    model: str

    def generate(self, data: MaterialInput, feedback: list[str]) -> MlResult: ...

    def judge(self, facts: list[str], source: str, texts: list[str]) -> FactCheck: ...

    def extract_facts(self, text: str) -> list[str]: ...

    def classify(self, text: str) -> PublicationType: ...


__all__ = ["FactCheck", "MlClient", "MlError", "MlResult"]
