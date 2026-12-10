# Разработка

## Требования

- Python 3.9+;
- Node.js 18+ и npm;
- Windows (скрипты написаны для PowerShell).

## Быстрый старт

```powershell
cd C:\programming\projects\интенсив\cite

# 1. Ключ DeepSeek
Copy-Item backend\.env.example backend\.env
# вставь ключ в backend\.env: DEEPSEEK_API_KEY=sk-...

# 2. Запуск (ставит зависимости, собирает фронтенд, поднимает сервер)
.\scripts\run_demo.ps1
```

Сайт: http://127.0.0.1:8000

Остановка:

```powershell
.\scripts\stop.ps1
```

## Переменные окружения

| Переменная | По умолчанию | Назначение |
| --- | --- | --- |
| `DEEPSEEK_API_KEY` | — | ключ DeepSeek (обязательно) |
| `DEEPSEEK_MODEL` | `deepseek-flash` | модель |
| `DEEPSEEK_BASE_URL` | `https://api.deepseek.com` | адрес API |
| `DATABASE_URL` | `sqlite:///backend/data/case2.db` | база данных |

Ключ можно задать в `backend/.env` (рекомендуется) или переменной окружения.
Значения из `backend/.env` не перекрывают уже заданные переменные окружения.

## Установка зависимостей вручную

Backend:

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

Frontend:

```powershell
cd frontend
npm install
npm run build
```

## Тесты

```powershell
.\scripts\test.ps1
```

или вручную:

```powershell
cd backend
.\.venv\Scripts\python.exe -m pytest -q
cd ..\frontend
npm run build
```

Тесты офлайн-безопасные: вызовы модели подменяются заглушками, сеть и
ключ не используются.

## Полезное

- Архитектура и модель: `docs/ARCHITECTURE.md`;
- Маршруты API: `docs/API.md`;
- История изменений: `CHANGELOG.md`.
