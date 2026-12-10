# API

Все маршруты доступны под префиксом `/api`. Изменения существующего материала
требуют заголовок `X-Version-Id` со значением `latest_version.id` прочитанной
версии; при несовпадении возвращается `409`.

## Служебные

| Метод | Путь | Ответ |
| --- | --- | --- |
| GET | `/api/health` | `{"status": "ok"}` |
| GET | `/api/ml/health` | `{"provider": "deepseek", "model": "..."}` |
| GET | `/api/sections` | реестр разделов, подтипов и слотов |

## Работа с текстом

| Метод | Путь | Тело | Назначение |
| --- | --- | --- | --- |
| POST | `/api/extractions` | `{"text": "..."}` | классификация и факты по слотам |
| POST | `/api/uploads/text` | `multipart/form-data`, поле `file` | текст из `.txt` / `.docx` до 5 МБ |

Ответ `/api/extractions`:

```json
{
  "section": "people_events",
  "subtype": "event",
  "instruction": "",
  "facts": [
    {
      "id": 1,
      "fields": {"when": "...", "who": "...", "what": "..."},
      "evidence": "дословная цитата",
      "exact_values": ["даты", "числа", "фамилии"]
    }
  ],
  "notes": [],
  "source": "model"
}
```

## Материалы

| Метод | Путь | Назначение |
| --- | --- | --- |
| GET | `/api/materials?status=&q=` | список; фильтр по статусу, поиск по заголовку и тексту |
| GET | `/api/materials/{id}` | материал с последней версией |
| POST | `/api/preparations` | создать черновик исходного материала |
| PUT | `/api/materials/{id}/preparation` | сохранить раздел, факты и комментарий |
| POST | `/api/materials/{id}/generate` | генерация текста, фактчек, заголовки |
| POST | `/api/materials/{id}/versions` | ручная правка: фактчек + новые заголовки |
| POST | `/api/materials/{id}/submit` | добавить в очередь (`ready` / `scheduled`) |
| POST | `/api/materials/{id}/publish` | отметить опубликованной |
| DELETE | `/api/materials/{id}` | удалить материал |
| PUT | `/api/materials/{id}/photo` | загрузить фото JPG/PNG до 5 МБ |
| GET | `/api/materials/{id}/photo` | открыть фото |
| DELETE | `/api/materials/{id}/photo` | убрать фото |

### Тело подготовки и генерации

```json
{
  "section": "official_info",
  "subtype": "official",
  "source_text": "исходный текст",
  "instruction": "",
  "prompt_comment": "",
  "facts": [{"id": 1, "fields": {}, "evidence": "", "exact_values": []}]
}
```

Для генерации дополнительно передаётся `corrections: ["правка 1", ...]` —
правки редактора добавляются к промпту.

### Фактчек версии

```json
{
  "passed": true,
  "issues": [],
  "checker": "model",
  "attempts": 1,
  "details": {
    "completeness": {"ok": true, "missing": []},
    "hallucinations": {"ok": true, "extra": []},
    "distortions": {"ok": true, "details": []},
    "feedback": ""
  }
}
```

## Ошибки

| Код | Случай |
| --- | --- |
| `404` | материал или фото не найдены |
| `409` | конфликт версий, изменение опубликованного материала, ПДн в тексте |
| `422` | невалидные данные, ПДн во входных данных, неверный подтип, дата в прошлом |
| `502` | ошибка модели: нет ключа, невалидный JSON, сбой API DeepSeek |

Генерация синхронная: запрос может выполняться несколько минут.
