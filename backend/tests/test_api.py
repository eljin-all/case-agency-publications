import io
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta

import pytest
from docx import Document
from fastapi.testclient import TestClient

from app import services
from app.config import Settings
from app.main import create_app
from app.ml import pipeline as ml_pipeline

SOURCE_TEXT = (
    "В Агентстве прошло совещание с председателями судебных участков. "
    "Совещание состоялось 12 марта 2026 года, в нём приняли участие 25 человек."
)
PNG = b"\x89PNG\r\n\x1a\n" + b"0" * 64

PIPE_FACTS = [{
    "id": 1,
    "when": "12 марта 2026 года",
    "who": "председатели судебных участков",
    "what": "совещание",
    "evidence": "Совещание состоялось 12 марта 2026 года.",
    "exact_values": ["12 марта 2026 года", "25"],
}]

TEXT_OK = (
    "Совещание состоялось 12 марта 2026 года. "
    "В нём приняли участие 25 человек из аппарата мировых судей. "
    "Обсуждались вопросы организации делопроизводства на судебных участках. "
    "Участники рассмотрели итоги работы и наметили планы на следующий квартал. "
    "Решения совещания будут использованы при подготовке методических материалов."
)

VERDICT_OK = {
    "passed": True,
    "completeness": {"ok": True, "missing": []},
    "hallucinations": {"ok": True, "extra": []},
    "distortions": {"ok": True, "details": []},
    "feedback": "",
}

VERDICT_FAIL = {
    "passed": False,
    "completeness": {"ok": False, "missing": [{"slot": "when", "comment": "нет даты"}]},
    "hallucinations": {"ok": True, "extra": []},
    "distortions": {"ok": True, "details": []},
    "feedback": "добавь дату",
}

TITLES = ["А" * 50, "Б" * 55, "В" * 60]


def make_extraction():
    from app.ml.pipeline import ExtractionResult

    return ExtractionResult(
        section="people_events",
        subtype="event",
        instruction="",
        facts=PIPE_FACTS,
        notes=[],
    )


def fake_extract(source_text):
    return make_extraction()


def fake_generate_post(facts, instruction, section, subtype, comment="", corrections=None):
    return {"text": TEXT_OK, "verdict": VERDICT_OK, "attempts": 1, "notes": []}


def fake_generate_post_fail(facts, instruction, section, subtype, comment="", corrections=None):
    return {"text": TEXT_OK, "verdict": VERDICT_FAIL, "attempts": 3, "notes": []}


def fake_judge_text(facts, text, section):
    return VERDICT_OK


def fake_generate_titles(text, section):
    return list(TITLES)


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(ml_pipeline, "extract", fake_extract)
    monkeypatch.setattr(ml_pipeline, "generate_post", fake_generate_post)
    monkeypatch.setattr(ml_pipeline, "judge_text", fake_judge_text)
    monkeypatch.setattr(ml_pipeline, "generate_titles", fake_generate_titles)
    settings = Settings(
        database_url=f"sqlite:///{(tmp_path / 'test.db').as_posix()}",
        frontend_dist=tmp_path / "dist",
        uploads_dir=tmp_path / "uploads",
    )
    with TestClient(create_app(settings)) as test_client:
        yield test_client


def path(material_id):
    return f"/api/materials/{material_id}"


def headers_for(client, material_id):
    current = client.get(path(material_id)).json()
    return {"X-Version-Id": str(current["latest_version"]["id"])}


def preparation_body(text=SOURCE_TEXT):
    return {
        "section": "people_events",
        "subtype": "event",
        "source_text": text,
        "instruction": "",
        "prompt_comment": "",
        "facts": [{
            "id": 1,
            "fields": {"when": "12 марта 2026 года", "who": "председатели судебных участков", "what": "совещание"},
            "evidence": "Совещание состоялось 12 марта 2026 года.",
            "exact_values": ["12 марта 2026 года", "25"],
        }],
    }


def prepare(client, text=SOURCE_TEXT):
    response = client.post("/api/preparations", json=preparation_body(text))
    assert response.status_code == 201, response.text
    return response.json()


def generate(client, material_id, corrections=()):
    current = client.get(path(material_id)).json()
    source = current["preparation"] or current["input"]
    previous = current["input"]["corrections"] if current["input"] else []
    body = {
        "section": source["section"],
        "subtype": source["subtype"],
        "source_text": source["source_text"],
        "instruction": source["instruction"],
        "prompt_comment": source["prompt_comment"],
        "facts": source["facts"],
        "corrections": [*previous, *corrections],
    }
    response = client.post(f"{path(material_id)}/generate", json=body, headers=headers_for(client, material_id))
    assert response.status_code == 200, response.text
    return response.json()


def generated(client):
    return generate(client, prepare(client)["id"])


def test_health_and_sections(client):
    assert client.get("/api/health").json() == {"status": "ok"}
    ml = client.get("/api/ml/health").json()
    assert ml["provider"] == "deepseek"
    assert ml["model"]
    sections = client.get("/api/sections").json()["sections"]
    assert {item["id"] for item in sections} == {
        "people_events", "official_info", "analytics", "education_services",
    }


def test_extraction_returns_section_and_facts(client):
    body = client.post("/api/extractions", json={"text": SOURCE_TEXT}).json()
    assert body["section"] == "people_events"
    assert body["subtype"] == "event"
    assert body["source"] == "model"
    assert body["facts"][0]["fields"]["when"] == "12 марта 2026 года"
    assert body["facts"][0]["exact_values"] == ["12 марта 2026 года", "25"]


def test_extraction_blocks_personal_data(client):
    response = client.post("/api/extractions", json={"text": "Совещание 12 марта 2026 года. Телефон +7 913 123-45-67."})
    assert response.status_code == 422
    assert "телефон" in response.json()["detail"]


def test_generation_passes_factcheck_and_schedules_then_publishes(client):
    material = generated(client)
    material_id = material["id"]
    assert material["status"] == "draft"
    assert material["subtype"] == "event"
    assert material["latest_version"]["source"] == "generated"
    assert material["latest_version"]["fact_check"]["passed"] is True
    assert material["latest_version"]["fact_check"]["checker"] == "model"
    assert len(material["latest_version"]["title_variants"]) == 3

    future = (datetime.now() + timedelta(days=3)).replace(second=0, microsecond=0).isoformat()
    scheduled = client.post(f"{path(material_id)}/submit", json={"publish_at": future},
                            headers=headers_for(client, material_id)).json()
    assert scheduled["status"] == "scheduled"

    published = client.post(f"{path(material_id)}/publish", headers=headers_for(client, material_id)).json()
    assert published["status"] == "published"
    assert published["published_at"]

    archive = client.get("/api/materials", params={"status": "published", "q": "совещан"}).json()
    assert [item["id"] for item in archive] == [material_id]
    assert client.post(f"{path(material_id)}/versions", json={"selected_title": "Заголовок", "text": "Текст."},
                       headers=headers_for(client, material_id)).status_code == 409


def test_failed_factcheck_gives_needs_revision_and_no_titles(client, monkeypatch):
    monkeypatch.setattr(ml_pipeline, "generate_post", fake_generate_post_fail)
    material = generated(client)
    assert material["status"] == "needs_revision"
    assert material["latest_version"]["fact_check"]["passed"] is False
    assert material["latest_version"]["fact_check"]["attempts"] == 3
    assert material["latest_version"]["title_variants"] == []

    # Публикацию можно добавить даже при непройденном фактчеке (с предупреждением).
    added = client.post(f"{path(material['id'])}/submit", json={},
                        headers=headers_for(client, material["id"]))
    assert added.status_code == 200
    assert added.json()["status"] == "ready"


def test_manual_edit_is_rechecked_and_titles_regenerated(client, monkeypatch):
    material_id = generated(client)["id"]
    headers = headers_for(client, material_id)

    monkeypatch.setattr(ml_pipeline, "judge_text", lambda facts, text, section: VERDICT_FAIL)
    wrong = client.post(f"{path(material_id)}/versions", headers=headers, json={
        "selected_title": "Совещание",
        "text": "Совещание состоялось 12 марта 2026 года. Участие приняли 40 человек.",
    }).json()
    assert wrong["latest_version"]["source"] == "manual"
    assert wrong["status"] == "needs_revision"
    assert wrong["latest_version"]["title_variants"] == []

    monkeypatch.setattr(ml_pipeline, "judge_text", fake_judge_text)
    fixed = client.post(f"{path(material_id)}/versions", headers=headers_for(client, material_id), json={
        "selected_title": "Совещание",
        "text": TEXT_OK,
    }).json()
    assert fixed["status"] == "draft"
    assert len(fixed["latest_version"]["title_variants"]) == 3


def test_preparation_can_be_edited(client):
    draft = prepare(client)
    material_id = draft["id"]
    headers = headers_for(client, material_id)
    body = preparation_body()
    body["prompt_comment"] = "Коротко"
    body["subtype"] = "congratulation"
    body["facts"][0]["fields"]["who"] = "судьи"
    updated = client.put(f"{path(material_id)}/preparation", headers=headers, json=body).json()
    assert updated["preparation"]["prompt_comment"] == "Коротко"
    assert updated["subtype"] == "congratulation"
    assert updated["preparation"]["facts"][0]["fields"]["who"] == "судьи"

    result = generate(client, material_id)
    assert result["preparation"] is None
    assert result["input"]["prompt_comment"] == "Коротко"


def test_stale_editor_cannot_save_over_new_version(client):
    material_id = generated(client)["id"]
    stale = headers_for(client, material_id)
    generate(client, material_id)
    response = client.post(f"{path(material_id)}/versions", headers=stale,
                           json={"selected_title": "Заголовок", "text": "Новый текст"})
    assert response.status_code == 409


def test_two_writers_cannot_both_replace_the_same_version(client):
    material_id = generated(client)["id"]
    headers = headers_for(client, material_id)

    def save(number):
        return client.post(f"{path(material_id)}/versions", headers=headers,
                           json={"selected_title": str(number), "text": TEXT_OK}).status_code

    with ThreadPoolExecutor(max_workers=2) as pool:
        assert sorted(pool.map(save, [1, 2])) == [200, 409]


def test_upload_accepts_txt_and_docx_and_rejects_other_formats(client):
    txt = client.post("/api/uploads/text", files={"file": ("news.txt", SOURCE_TEXT.encode("utf-8"), "text/plain")})
    assert txt.status_code == 200
    assert txt.json()["text"] == SOURCE_TEXT

    buffer = io.BytesIO()
    document = Document()
    document.add_paragraph(SOURCE_TEXT)
    document.save(buffer)
    docx = client.post("/api/uploads/text", files={"file": ("news.docx", buffer.getvalue(), "application/octet-stream")})
    assert docx.json()["text"] == SOURCE_TEXT

    pdf = client.post("/api/uploads/text", files={"file": ("news.pdf", b"%PDF-1.4", "application/pdf")})
    assert pdf.status_code == 422


def test_photo_is_attached_served_and_removed(client):
    material_id = generated(client)["id"]
    uploaded = client.put(f"{path(material_id)}/photo", headers=headers_for(client, material_id),
                          files={"file": ("cover.png", PNG, "image/png")})
    assert uploaded.status_code == 200
    assert uploaded.json()["photo_name"] == "cover.png"
    served = client.get(f"{path(material_id)}/photo")
    assert served.status_code == 200
    assert served.content == PNG

    fake = client.put(f"{path(material_id)}/photo", headers=headers_for(client, material_id),
                      files={"file": ("cover.png", b"not an image", "image/png")})
    assert fake.status_code == 422

    removed = client.delete(f"{path(material_id)}/photo", headers=headers_for(client, material_id)).json()
    assert removed["photo_name"] is None
    assert client.get(f"{path(material_id)}/photo").status_code == 404


def test_delete_removes_material(client):
    material_id = prepare(client)["id"]
    assert client.delete(path(material_id)).status_code == 204
    assert client.get(path(material_id)).status_code == 404


def test_unknown_material_returns_404(client):
    assert client.get("/api/materials/999").status_code == 404
