import json

import httpx
import pytest

from app.ml import MlError
from app.ml.qwen import QwenClient
from app.schemas import MaterialInput

DATA = MaterialInput(
    publication_type="project",
    source_text="Агентство запускает проект по обновлению сайта.",
    facts=["Проект рассчитан на 2026 год.", "Ответственный отдел: отдел информационного обеспечения."],
)


def make_client(handler) -> QwenClient:
    client = QwenClient(base_url="https://qwen.example/v1", api_key="test-key", model="qwen-test", timeout=10)
    client._http = httpx.Client(
        base_url="https://qwen.example/v1/",
        headers={"Authorization": "Bearer test-key"},
        transport=httpx.MockTransport(handler),
    )
    return client


def completion(content: str) -> httpx.Response:
    return httpx.Response(200, json={"choices": [{"message": {"content": content}}]})


def test_generate_parses_json_answer_and_sends_auth_and_feedback():
    seen = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["auth"] = request.headers["Authorization"]
        seen["url"] = str(request.url)
        seen["body"] = json.loads(request.content)
        answer = json.dumps({"title_variants": ["А", "Б", "В"], "text": "Текст публикации."}, ensure_ascii=False)
        return completion(f"```json\n{answer}\n```")

    result = make_client(handler).generate(DATA, ["Дата не найдена в источниках"])

    user_prompt = seen["body"]["messages"][1]["content"]
    assert seen["auth"] == "Bearer test-key"
    assert seen["url"] == "https://qwen.example/v1/chat/completions"
    assert seen["body"]["model"] == "qwen-test"
    assert "Агентство запускает проект" in user_prompt
    assert "Дата не найдена в источниках" in user_prompt
    assert result.title_variants == ["А", "Б", "В"]
    assert result.text == "Текст публикации."
    assert result.model == "qwen-test"


def test_generate_raises_on_http_error():
    client = make_client(lambda request: httpx.Response(401, text="invalid key"))
    with pytest.raises(MlError, match="401"):
        client.generate(DATA, [])


def test_extract_facts_parses_model_list():
    def handler(request: httpx.Request) -> httpx.Response:
        answer = json.dumps({"facts": ["Совещание состоялось 12 марта 2026 года.", "  ", "В нём приняли участие 25 человек."]}, ensure_ascii=False)
        return completion(answer)

    facts = make_client(handler).extract_facts("Текст новости.")
    assert facts == ["Совещание состоялось 12 марта 2026 года.", "В нём приняли участие 25 человек."]


def test_extract_facts_rejects_wrong_structure():
    client = make_client(lambda request: completion('{"facts": "не список"}'))
    with pytest.raises(MlError):
        client.extract_facts("Текст новости.")


def test_generate_raises_on_answer_without_text():
    client = make_client(lambda request: completion('{"title_variants": ["А"]}'))
    with pytest.raises(MlError):
        client.generate(DATA, [])


def test_judge_returns_model_verdict_with_issues():
    client = make_client(lambda request: completion('{"passed": false, "issues": ["Дата не совпадает"]}'))
    check = client.judge(["Факт."], "Исходный текст.", ["Публикация."])
    assert check.passed is False
    assert check.issues == ["Дата не совпадает"]
    assert check.checker == "model"


def test_judge_rejects_wrong_structure():
    client = make_client(lambda request: completion('{"passed": "да"}'))
    with pytest.raises(MlError):
        client.judge(["Факт."], "Исходный текст.", ["Публикация."])


def test_classify_accepts_known_type_only():
    assert make_client(lambda request: completion('{"publication_type": "hr_news"}')).classify("Текст.") == "hr_news"
    with pytest.raises(MlError):
        make_client(lambda request: completion('{"publication_type": "other"}')).classify("Текст.")
