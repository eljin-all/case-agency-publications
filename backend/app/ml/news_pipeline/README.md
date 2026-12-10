# news_pipeline

LLM-пайплайн ведомственного ресурса мировой юстиции (государственный орган):
из наброска новости готовит пост для социальной сети с заголовками и контролем
фактов. Консольная обвязка без веб-интерфейса.

## Пятишаговая схема

1. **Классификация** — отнесение текста к одному из четырёх разделов.
2. **Извлечение фактов** — по слотам раздела (реестр `sections.py`).
3. **Генерация текста** — по фактам, с тоном и форматом раздела.
4. **Фактчек** — агентская петля с LLM-судьёй (максимум `MAX_ATTEMPTS` проходов).
5. **Финальный вывод** — 3–5 заголовков (40–100 символов) и текст; при неудаче —
   «Требуется ручная проверка оператора», последний текст и вердикт судьи.

## Установка и запуск

Требуется Python 3.9+ и пакет `openai`.

```bash
pip install -r requirements.txt
```

Модель: `deepseek-flash`, API: `https://api.deepseek.com`.

API-ключ задаётся только через переменную окружения (в коде ключа нет):

```bash
# Windows (cmd)
set DEEPSEEK_API_KEY=sk-...

# Windows (PowerShell)
$env:DEEPSEEK_API_KEY = "sk-..."

# Linux / macOS
export DEEPSEEK_API_KEY=sk-...
```

Запуск (исходный пример из задания + все тестовые примеры + итоговая таблица):

```bash
python -m news_pipeline.main
```

Без ключа программа печатает понятное сообщение об ошибке и завершается.

## Тесты (офлайн, без сети)

```bash
python -m unittest discover -s tests -q
```

Модель в тестах подменяется заглушками (`unittest.mock`), сетевые вызовы не
выполняются.

## Структура

```
news_pipeline/
  __init__.py     публичные экспорты (run_pipeline, PipelineResult, run_all_examples)
  config.py       MODEL, BASE_URL, ключ из env, MAX_ATTEMPTS, лимиты заголовков,
                  MAX_JSON_RETRIES, CLASSIFY_RETRIES, DEFAULT_SECTION, флаги проверок
  sections.py     реестр разделов: Slot, Section, SECTION_BY_ID, текст разделов для
                  классификатора, сборка блоков слотов/тона/рубрики судьи
  prompts.py      константы и шаблоны всех промптов + сборщики (только форматирование)
  llm.py          клиент, call_model (параметры reasoning/thinking/temperature),
                  parse_json, call_model_json с перезапросом, LLMJSONError
  steps.py        step1_classify, step2_extract_facts, step3_generate_post,
                  step4_factcheck, step5_generate_titles + нормализация и проверки
  pipeline.py     PipelineResult, run_pipeline
  examples.py     SOURCE_EXAMPLE + EXAMPLES
  runner.py       run_all_examples, печать результата, итоговая таблица
  main.py         точка входа
tests/
  test_pipeline_offline.py   unittest, модель подменяется заглушками
requirements.txt   openai
.env.example       DEEPSEEK_API_KEY=
```

## Разделы

| id | Название | Подтипы |
|---|---|---|
| `people_events` | События и люди | `event`, `training`, `congratulation` |
| `official_info` | Официальная информация | `official`, `announcement` |
| `analytics` | Аналитика | `analytics` |
| `education_services` | Просвещение и сервисы | `legal_education`, `utility` |

## Как добавить новый раздел

Всё описание разделов находится в одном месте — файле `news_pipeline/sections.py`.
Списки слотов нигде больше не дублируются: промпты классификатора, извлечения
фактов, генерации и судьи собираются из реестра автоматически.

Чтобы добавить раздел:

1. Добавьте новый `Section(...)` в кортеж `SECTIONS`:
   - `id` — уникальный идентификатор;
   - `title` — человекочитаемое название;
   - `subtypes` — закрытый список подтипов;
   - `slots` — кортеж `Slot(name, description, required)` (обязательные слоты
     отмечаются `required=True`, они влияют на проверку полноты судьёй);
   - `tone`, `format_hint`, `title_hints` — тон/формат/особенности заголовков.
2. Добавьте краткое определение раздела в словарь `SECTION_DEFINITIONS`
   (используется промптом классификатора).

После этого классификация, извлечение фактов, генерация и фактчек нового раздела
работают без изменений в остальном коде.

## Проверки кодом

- Обязательные слоты, пустые в исходнике, попадают в `notes` и не требуются судьёй.
- `exact_values` сверяются с текстом (с нормализацией пробелов, тире, чисел со
  словами «тысяч/млн», процентов и инициалов); ненайденные значения валят попытку.
- Заголовки: 3–5 штук, длина 40–100 символов, без длинного тире и прямых кавычек,
  дубли снимаются по нормализованному ключу.
- `status="ok"` ставится только если судья пройден И заголовков 3–5.
