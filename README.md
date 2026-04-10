# Support Agent Bot

Telegram-бот техподдержки с поиском ответа только по embeddings (без LLM-генерации).

## 1. Что делает проект

Бот принимает вопрос пользователя и:

1. Строит embedding вопроса через Ollama embedding model.
2. Ищет самый похожий вопрос в PostgreSQL (`pgvector`, cosine distance).
3. Считает similarity в процентах.
4. Если similarity >= порога (`EMBEDDING_MATCH_THRESHOLD_PERCENT`, по умолчанию 80), возвращает ответ из базы.
5. Если similarity < порога, сообщает, что не смог уверенно ответить по базе знаний.

Важно: никакой LLM-генерации в текущей версии нет.

---

## 2. Архитектура

### 2.1 Слои

- `infrastructure`:
  - Ollama client singleton
  - PostgreSQL engine/session factory
- `models`:
  - ORM-модели SQLAlchemy
- `repositories`:
  - векторный поиск по embedding
- `services`:
  - получение embeddings
- `main.py`:
  - Telegram handlers + orchestration

### 2.2 Поток запроса

1. Пользователь отправляет сообщение в Telegram.
2. `question_handler` в [src/app/main.py](/Users/valeryparkhomenko/Documents/pets/rtu_mirea_bot/src/app/main.py) запускает анимацию ожидания (`⌛/⏳`).
3. Вызывается `get_text_embedding(...)` из [src/app/services/embeddings.py](/Users/valeryparkhomenko/Documents/pets/rtu_mirea_bot/src/app/services/embeddings.py).
4. Вызывается `get_most_similar_object_with_score(...)` из [src/app/repositories/vector_search_repository.py](/Users/valeryparkhomenko/Documents/pets/rtu_mirea_bot/src/app/repositories/vector_search_repository.py).
5. Если score выше порога, пользователю отдается `best_match.answer`.
6. Иначе пользователю отдается fallback-сообщение.
7. Статус-сообщение ожидания удаляется.

---

## 3. Дерево проекта

```text
.
├── .env
├── .gitignore
├── Makefile
├── README.md
├── docker/
│   ├── docker-compose.yml
│   ├── app/
│   │   └── Dockerfile
│   └── postgres/
│       ├── Dockerfile
│       └── init-extensions.sql
└── src/
    └── app/
        ├── __init__.py
        ├── alembic.ini
        ├── main.py
        ├── pyproject.toml
        ├── settings.py
        ├── uv.lock
        ├── infrastructure/
        │   ├── __init__.py
        │   ├── ollama/
        │   │   ├── __init__.py
        │   │   └── client.py
        │   └── postgres/
        │       ├── __init__.py
        │       └── session.py
        ├── migrations/
        │   ├── README
        │   ├── env.py
        │   ├── script.py.mako
        │   └── versions/
        │       └── 0094241d9f78_initial.py
        ├── models/
        │   ├── __init__.py
        │   ├── base.py
        │   └── questions.py
        ├── repositories/
        │   ├── __init__.py
        │   └── vector_search_repository.py
        └── services/
            ├── __init__.py
            └── embeddings.py
```

---

## 4. Конфигурация (`.env`)

### 4.1 Docker

- `COMPOSE_PROJECT_NAME` — имя compose проекта.

### 4.2 PostgreSQL

- `POSTGRES_DB`
- `POSTGRES_USER`
- `POSTGRES_PASSWORD`
- `POSTGRES_HOST`
- `POSTGRES_PORT_EXTERNAL`
- `POSTGRES_PORT_INTERNAL`

### 4.3 Telegram

- `TELEGRAM_BOT_API_TOKEN`

### 4.4 Ollama

- `OLLAMA_BASE_URL` — OpenAI-compatible endpoint (`.../v1`).
- `OLLAMA_API_KEY`
- `OLLAMA_TIMEOUT`
- `OLLAMA_EMBEDDING_MODEL_NAME`
- `OLLAMA_EMBEDDING_MODEL_VECTOR_SIZE`

### 4.5 Retrieval

- `EMBEDDING_MATCH_THRESHOLD_PERCENT` — порог уверенности в процентах.
  - сейчас рекомендуется и по умолчанию используется `80.0`.

---

## 5. Запуск

### 5.1 Через Makefile

```sh
make build
make start
```

Остановка:

```sh
make down
```

### 5.2 Что делает контейнер `app`

Команда в [docker/docker-compose.yml](/Users/valeryparkhomenko/Documents/pets/rtu_mirea_bot/docker/docker-compose.yml):

```sh
uv run --active --no-sync alembic -c alembic.ini upgrade head && uv run --active --no-sync python -m app.main
```

Сначала миграции, потом запуск бота.

---

## 6. Схема данных

Таблица: `public.questions`

- `id` UUID PK
- `question` TEXT
- `answer` TEXT
- `embedding` VECTOR(1024)

Источник:

- ORM: [src/app/models/questions.py](/Users/valeryparkhomenko/Documents/pets/rtu_mirea_bot/src/app/models/questions.py)
- миграция: [src/app/migrations/versions/0094241d9f78_initial.py](/Users/valeryparkhomenko/Documents/pets/rtu_mirea_bot/src/app/migrations/versions/0094241d9f78_initial.py)

Важное требование: размерность embeddings модели должна совпадать с размерностью колонки `Vector(1024)`.

---

## 7. Файл-за-файлом и функция-за-функцией

## 7.1 Корень

### [Makefile](/Users/valeryparkhomenko/Documents/pets/rtu_mirea_bot/Makefile)

Назначение: shortcut-команды для `docker compose`.

Таргеты:

- `build`
- `up`
- `start`
- `down`
- `postgres-up`

Функций Python нет.

### [.env](/Users/valeryparkhomenko/Documents/pets/rtu_mirea_bot/.env)

Назначение: переменные окружения проекта.

Функций нет.

### [.gitignore](/Users/valeryparkhomenko/Documents/pets/rtu_mirea_bot/.gitignore)

Назначение: исключение env/venv/caches и локальных артефактов из Git.

Функций нет.

## 7.2 Docker

### [docker/docker-compose.yml](/Users/valeryparkhomenko/Documents/pets/rtu_mirea_bot/docker/docker-compose.yml)

Определяет сервисы:

- `postgres`
- `app`

`postgres`:

- сборка из `docker/postgres/Dockerfile`
- volume `../data/postgres`
- healthcheck `pg_isready`

`app`:

- сборка из `docker/app/Dockerfile`
- прогон миграций и запуск бота
- передача env-переменных для Postgres, Telegram, Ollama, Retrieval threshold

### [docker/app/Dockerfile](/Users/valeryparkhomenko/Documents/pets/rtu_mirea_bot/docker/app/Dockerfile)

- базовый образ `python:3.14-slim`
- установка `uv`
- `uv sync --frozen --no-dev`
- копирование исходников `src/app`

### [docker/postgres/Dockerfile](/Users/valeryparkhomenko/Documents/pets/rtu_mirea_bot/docker/postgres/Dockerfile)

- базовый образ `postgres:16.2`
- установка зависимостей для сборки pgvector
- сборка/установка `pgvector v0.8.2`
- копирование init SQL

### [docker/postgres/init-extensions.sql](/Users/valeryparkhomenko/Documents/pets/rtu_mirea_bot/docker/postgres/init-extensions.sql)

Создает расширения:

- `vector`
- `uuid-ossp`

## 7.3 Python приложение

### [src/app/main.py](/Users/valeryparkhomenko/Documents/pets/rtu_mirea_bot/src/app/main.py)

Назначение: точка входа бота и обработка сообщений.

Глобальные объекты:

- `dp: Dispatcher`
- `logger`
- `WAITING_FRAMES`
- `WAITING_ANIMATION_INTERVAL_SEC`

Функции:

- `_animate_waiting(status_message: Message) -> None`
  - бесконечно редактирует текст статуса `⌛/⏳`.

- `command_start_handler(message: Message) -> None`
  - обрабатывает `/start`, отправляет приветствие и примеры тем.

- `question_handler(message: Message) -> None`
  - валидирует что пришел текст;
  - показывает анимацию ожидания;
  - получает embedding;
  - достает лучший match + similarity;
  - сравнивает similarity с `settings.retrieval.match_threshold_percent`;
  - возвращает либо `best_match.answer`, либо отказ по низкой уверенности.

- `main() -> None`
  - инициализирует Ollama client;
  - инициализирует Postgres session factory;
  - запускает polling aiogram.

### [src/app/settings.py](/Users/valeryparkhomenko/Documents/pets/rtu_mirea_bot/src/app/settings.py)

Назначение: типизированные настройки приложения.

Классы:

- `PostgresConfig`
  - `sync_url`, `async_url`

- `TelegramBotAPIConfig`
  - `token`

- `OllamaConfig`
  - `base_url`, `api_key`, `timeout`, `embedding_model`, `embedding_model_vector_size`

- `RetrievalConfig`
  - `match_threshold_percent` (0..100, default 80.0)

- `ServiceConfig`
  - агрегирует все конфиги

Глобальный объект:

- `settings = ServiceConfig.model_validate({})`

### [src/app/services/embeddings.py](/Users/valeryparkhomenko/Documents/pets/rtu_mirea_bot/src/app/services/embeddings.py)

Назначение: получение embedding через Ollama.

Функции:

- `get_text_embedding(text: Union[str, List[str]], normalize: bool = True) -> np.ndarray`
  - вызывает `ollama_client.embeddings.create(...)`;
  - собирает numpy-вектор(ы) `float32`;
  - опционально L2-нормализует.

### [src/app/repositories/vector_search_repository.py](/Users/valeryparkhomenko/Documents/pets/rtu_mirea_bot/src/app/repositories/vector_search_repository.py)

Назначение: векторные запросы в Postgres.

Функции:

- `get_similar_objects(model, reference_embedding, top_k=10) -> Sequence[T]`
  - универсальный top-k поиск по `cosine_distance`.

- `get_most_similar_object_with_score(model, reference_embedding) -> tuple[Optional[T], float]`
  - возвращает один лучший объект;
  - переводит cosine distance в similarity `%` по формуле `similarity = (1 - distance) * 100`;
  - ограничивает результат в диапазон `[0, 100]`.

### [src/app/infrastructure/ollama/client.py](/Users/valeryparkhomenko/Documents/pets/rtu_mirea_bot/src/app/infrastructure/ollama/client.py)

Назначение: singleton-клиент для Ollama через `AsyncOpenAI`.

Функции:

- `init_ollama_async_client(base_url, api_key, timeout=120) -> AsyncOpenAI`
- `get_ollama_async_client() -> AsyncOpenAI`

### [src/app/infrastructure/postgres/session.py](/Users/valeryparkhomenko/Documents/pets/rtu_mirea_bot/src/app/infrastructure/postgres/session.py)

Назначение: engine + фабрика async sessions + контекстный менеджер.

Функции:

- `init_postgres_engine(url: str) -> AsyncEngine`
- `init_postgres_session_factory(url: str) -> async_scoped_session`
- `get_postgres_async_session() -> AsyncGenerator[AsyncSession, Any]`

### [src/app/models/base.py](/Users/valeryparkhomenko/Documents/pets/rtu_mirea_bot/src/app/models/base.py)

- `BaseModel(DeclarativeBase)` — базовый declarative класс SQLAlchemy.

### [src/app/models/questions.py](/Users/valeryparkhomenko/Documents/pets/rtu_mirea_bot/src/app/models/questions.py)

- `Question(BaseModel)`:
  - `id`
  - `question`
  - `answer`
  - `embedding`

### [src/app/migrations/env.py](/Users/valeryparkhomenko/Documents/pets/rtu_mirea_bot/src/app/migrations/env.py)

Назначение: runtime-конфигурация Alembic.

Функции:

- `run_migrations_offline() -> None`
- `run_migrations_online() -> None`

Дополнительно:

- грузит `.env`
- подставляет `sqlalchemy.url`
- использует `BaseModel.metadata` для autogenerate

### [src/app/migrations/versions/0094241d9f78_initial.py](/Users/valeryparkhomenko/Documents/pets/rtu_mirea_bot/src/app/migrations/versions/0094241d9f78_initial.py)

Функции:

- `upgrade() -> None` — создает `questions`
- `downgrade() -> None` — удаляет `questions`

### [src/app/alembic.ini](/Users/valeryparkhomenko/Documents/pets/rtu_mirea_bot/src/app/alembic.ini)

Назначение: конфигурация Alembic (script location, logging и т.д.).

### [src/app/pyproject.toml](/Users/valeryparkhomenko/Documents/pets/rtu_mirea_bot/src/app/pyproject.toml)

Назначение: зависимости и метаданные Python-проекта.

Ключевые runtime-зависимости:

- `aiogram`
- `openai`
- `SQLAlchemy`
- `asyncpg`
- `pgvector`
- `pydantic`
- `pydantic-settings`
- `alembic`

### [src/app/uv.lock](/Users/valeryparkhomenko/Documents/pets/rtu_mirea_bot/src/app/uv.lock)

Назначение: lockfile зависимостей для воспроизводимой сборки.

### `__init__.py` файлы

- [src/app/__init__.py](/Users/valeryparkhomenko/Documents/pets/rtu_mirea_bot/src/app/__init__.py)
- [src/app/infrastructure/__init__.py](/Users/valeryparkhomenko/Documents/pets/rtu_mirea_bot/src/app/infrastructure/__init__.py)
- [src/app/infrastructure/ollama/__init__.py](/Users/valeryparkhomenko/Documents/pets/rtu_mirea_bot/src/app/infrastructure/ollama/__init__.py)
- [src/app/infrastructure/postgres/__init__.py](/Users/valeryparkhomenko/Documents/pets/rtu_mirea_bot/src/app/infrastructure/postgres/__init__.py)
- [src/app/models/__init__.py](/Users/valeryparkhomenko/Documents/pets/rtu_mirea_bot/src/app/models/__init__.py)
- [src/app/repositories/__init__.py](/Users/valeryparkhomenko/Documents/pets/rtu_mirea_bot/src/app/repositories/__init__.py)
- [src/app/services/__init__.py](/Users/valeryparkhomenko/Documents/pets/rtu_mirea_bot/src/app/services/__init__.py)

Назначение: package markers.

---

## 8. Формула уверенности

В коде используется cosine distance из pgvector.

- `distance = cosine_distance(reference_embedding, stored_embedding)`
- `similarity = (1 - distance) * 100`

После этого similarity ограничивается диапазоном `[0, 100]`.

Порог:

- если `similarity < EMBEDDING_MATCH_THRESHOLD_PERCENT` -> отказ по низкой уверенности
- иначе -> возвращаем найденный ответ

---

## 9. Поведение бота

### `/start`

Отправляется приветствие + подсказка, какие темы поддерживаются.

### Любое текстовое сообщение

- показывается индикатор обработки
- выполняется retrieval
- отправляется либо найденный ответ, либо fallback

### Не текстовое сообщение

Пользователь получает ответ: `Отправьте, пожалуйста, вопрос текстом.`

---

## 10. Миграции

Из директории `src/app`:

```sh
uv run alembic -c alembic.ini upgrade head
uv run alembic -c alembic.ini revision --autogenerate -m "your message"
```

---

## 11. Проверка и отладка

### Быстрая проверка синтаксиса

```sh
.venv/bin/python -m py_compile \
  src/app/main.py \
  src/app/settings.py \
  src/app/services/embeddings.py \
  src/app/repositories/vector_search_repository.py
```

### Что проверять при проблемах с ответами

1. Заполнена ли таблица `public.questions`.
2. Есть ли embeddings у записей (`embedding is not null`).
3. Совпадает ли размерность embedding model и `Vector(1024)`.
4. Доступен ли Ollama по `OLLAMA_BASE_URL`.
5. Не слишком ли высокий порог `EMBEDDING_MATCH_THRESHOLD_PERCENT`.

---

## 12. Ограничения текущей реализации

- Используется только top-1 match.
- Нет reranking.
- Нет fallback на оператора/тикет-систему.
- Нет автозагрузки FAQ в БД в рантайме.
- Нет unit/integration тестов.

---

## 13. Куда расширять дальше

1. Добавить top-k + explainability (показывать confidence пользователю).
2. Добавить отдельные пороги для разных интентов.
3. Добавить историю диалога пользователя.
4. Добавить операторский fallback при low-confidence.
5. Добавить тесты репозитория и сервиса embeddings.

---

## 14. Кратко

Проект сейчас работает как deterministic retrieval-bot:

- без LLM,
- с четким порогом уверенности,
- с простым и предсказуемым поведением ответа.
