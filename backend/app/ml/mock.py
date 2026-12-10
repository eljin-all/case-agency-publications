from ..checks import FactCheck, rules_fact_check
from ..classify import suggest_publication_type
from ..facts import extract_facts
from ..schemas import MaterialInput, PublicationType
from .base import MlResult


class MockMlClient:
    """Детерминированная заглушка для проверки интерфейса без модели."""

    provider = "mock"
    model = "mock-template"

    def generate(self, data: MaterialInput, feedback: list[str]) -> MlResult:
        facts = [fact.rstrip(".") for fact in data.facts]
        titles = [
            facts[0][:90],
            f"Агентство: {facts[min(1, len(facts) - 1)][:80]}",
            f"Итоги: {facts[-1][:80]}",
        ]
        text = " ".join(f"{fact}." for fact in facts)
        return MlResult(title_variants=titles, text=text, model=self.model)

    def judge(self, facts: list[str], source: str, texts: list[str]) -> FactCheck:
        return rules_fact_check(facts, source, texts)

    def extract_facts(self, text: str) -> list[str]:
        return extract_facts(text)

    def classify(self, text: str) -> PublicationType:
        return suggest_publication_type(text)
