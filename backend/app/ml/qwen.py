import json
import re

import httpx

from ..checks import FactCheck
from ..schemas import PUBLICATION_TYPES, MaterialInput, PublicationType
from .base import MlError, MlResult
from .prompts import (
    CLASSIFY_SYSTEM_PROMPT,
    FACTS_SYSTEM_PROMPT,
    JUDGE_SYSTEM_PROMPT,
    SYSTEM_PROMPT,
    build_judge_prompt,
    build_user_prompt,
)

MAX_FACTS = 12


def parse_json_object(content: str) -> dict:
    cleaned = re.sub(r"<think>.*?</think>", "", content, flags=re.DOTALL)
    match = re.search(r"\{.*\}", cleaned, flags=re.DOTALL)
    if match is None:
        raise MlError("В ответе модели не найден JSON")
    try:
        result = json.loads(match.group(0))
    except json.JSONDecodeError as error:
        raise MlError("Не удалось разобрать JSON из ответа модели") from error
    if not isinstance(result, dict):
        raise MlError("Ответ модели имеет неожиданную структуру")
    return result


class QwenClient:
    """Клиент OpenAI-совместимого API (chat/completions), через который подключается Qwen."""

    provider = "qwen"

    def __init__(self, base_url: str, api_key: str, model: str, timeout: float):
        self.model = model
        self._http = httpx.Client(
            base_url=base_url.rstrip("/") + "/",
            headers={"Authorization": f"Bearer {api_key}"},
            timeout=timeout,
        )

    def _chat(self, system: str, user: str, temperature: float) -> str:
        body = {
            "model": self.model,
            "temperature": temperature,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
        }
        try:
            response = self._http.post("chat/completions", json=body)
            response.raise_for_status()
            content = response.json()["choices"][0]["message"]["content"]
        except httpx.HTTPStatusError as error:
            raise MlError(
                f"Qwen API вернул ошибку {error.response.status_code}: {error.response.text[:300]}"
            ) from error
        except (httpx.HTTPError, ValueError, KeyError, IndexError, TypeError) as error:
            raise MlError("Не удалось получить ответ от Qwen API") from error

        if not isinstance(content, str):
            raise MlError("Qwen API вернул пустой ответ")
        return content

    def generate(self, data: MaterialInput, feedback: list[str]) -> MlResult:
        content = self._chat(SYSTEM_PROMPT, build_user_prompt(data, feedback), temperature=0.3)
        result = parse_json_object(content)
        titles = result.get("title_variants")
        text = result.get("text")
        if (
            not isinstance(titles, list)
            or not all(isinstance(title, str) for title in titles)
            or not isinstance(text, str)
            or not text.strip()
        ):
            raise MlError("Модель вернула ответ без заголовков или текста")

        return MlResult(
            title_variants=[title.strip() for title in titles if title.strip()],
            text=text.strip(),
            model=self.model,
        )

    def judge(self, data: MaterialInput, texts: list[str]) -> FactCheck:
        content = self._chat(JUDGE_SYSTEM_PROMPT, build_judge_prompt(data.facts, data.source_text, texts), temperature=0.0)
        result = parse_json_object(content)
        passed = result.get("passed")
        issues = result.get("issues", [])
        if not isinstance(passed, bool) or not isinstance(issues, list) or not all(isinstance(i, str) for i in issues):
            raise MlError("Фактчек вернул ответ в неожиданном формате")
        return FactCheck(passed=passed and not issues, issues=[issue.strip() for issue in issues if issue.strip()], checker="model")

    def extract_facts(self, text: str, publication_type: PublicationType) -> list[str]:
        content = self._chat(FACTS_SYSTEM_PROMPT, text, temperature=0.1)
        result = parse_json_object(content)
        facts = result.get("facts")
        if not isinstance(facts, list) or not all(isinstance(fact, str) for fact in facts):
            raise MlError("Модель вернула список фактов в неожиданном формате")
        return [fact.strip() for fact in facts if fact.strip()][:MAX_FACTS]

    def classify(self, text: str) -> PublicationType:
        content = self._chat(CLASSIFY_SYSTEM_PROMPT, text, temperature=0.0)
        result = parse_json_object(content)
        section = result.get("section")
        if section not in PUBLICATION_TYPES:
            raise MlError("Модель вернула неизвестный раздел публикации")
        return section
