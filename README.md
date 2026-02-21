# Mythril Monitor

REST API для мониторинга домашних серверов с LLM-интеграцией и Telegram-ботом.

Стек: FastAPI, SQLAlchemy (async), aiosqlite, psutil, OpenAI-совместимый LLM, APScheduler, python-telegram-bot.


## Что делает

- Собирает метрики (CPU, RAM, диск, сеть) через psutil в фоновом цикле
- Хранит историю в SQLite с фильтрацией по периоду и серверу
- Переводит вопросы на естественном языке в SQL через LLM (NL -> SQL -> ответ)
- CRUD инвентаря серверов + NL-поиск по параметрам
- Telegram-бот: вебхук, автоопределение интента (метрики/дайджест/поиск/запрос)
- Ежедневный дайджест по крону с отправкой в Telegram


## Структура

```
app/
  main.py            -- точка входа, lifespan, подключение роутеров
  config.py          -- настройки из .env через pydantic-settings
  database.py        -- async engine и session
  models.py          -- Metric, Server (SQLAlchemy ORM)
  schemas.py         -- Pydantic-схемы запросов/ответов
  collectors/
    system.py        -- сбор метрик и информации о сервере (psutil)
  routers/
    metrics.py       -- GET /metrics, GET /metrics/history
    query.py         -- POST /query (NL -> SQL)
    inventory.py     -- GET/POST /inventory, POST /inventory/search
    telegram.py      -- POST /webhook/telegram
    digest.py        -- GET /digest
  services/
    llm.py           -- обертка над OpenAI-совместимым API
    digest.py        -- генерация дайджеста (агрегация метрик + LLM)
    scheduler.py     -- крон-задача утреннего дайджеста (APScheduler)
```


## Установка и запуск

Требуется Python 3.11+.

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

cp .env.example .env
# отредактировать .env -- как минимум LLM_API_KEY
```

Запуск:

```bash
uvicorn app.main:app --reload
```

При старте автоматически:
- создается БД (SQLite)
- запускается фоновый сбор метрик (интервал из COLLECT_INTERVAL)
- запускается шедулер дайджеста


## Переменные окружения (.env)

```
DATABASE_URL=sqlite+aiosqlite:///./mythril.db
LLM_API_KEY=your-api-key
LLM_BASE_URL=https://api.vsellm.ru/v1
LLM_MODEL=openai/gpt-4o
COLLECT_INTERVAL=60
TELEGRAM_BOT_TOKEN=your-telegram-bot-token
TELEGRAM_CHAT_ID=your-chat-id
DIGEST_HOUR=8
```

Telegram-настройки опциональны. Без них бот и дайджест не работают, но API метрик -- работает.


## API

После запуска: http://127.0.0.1:8880/docs (Swagger UI)

Основные эндпоинты:

- GET /             -- healthcheck
- GET /metrics      -- текущие метрики системы (realtime)
- GET /metrics/history?period=1h -- история из БД (5m, 15m, 1h, 6h, 24h, 7d)
- POST /query       -- NL-запрос к метрикам ({"question": "..."})
- GET /inventory    -- список серверов
- POST /inventory   -- добавить сервер
- POST /inventory/search -- NL-поиск серверов
- GET /digest       -- сгенерировать дайджест за 24ч
- POST /webhook/telegram -- вебхук для Telegram-бота


## Тесты

```bash
pytest
```


## Проверка работоспособности

1. Запустить сервер (uvicorn app.main:app --reload)
2. Открыть http://127.0.0.1:8880/ -- должен вернуть {"status": "ok"}
3. Открыть http://127.0.0.1:8880/metrics -- текущие метрики системы
4. Через Swagger (http://127.0.0.1:8880/docs) попробовать:
   - GET /metrics/history?period=5m (нужно подождать пока накопятся данные)
   - POST /query с телом {"question": "какой средний CPU за час?"}  (нужен LLM_API_KEY)
   - GET /digest (нужен LLM_API_KEY)