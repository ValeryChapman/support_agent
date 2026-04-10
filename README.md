# Support Agent (Telegram + Ollama + PostgreSQL + pgvector)

## 1. Что это за проект

Это Telegram-бот технической поддержки с RAG-логикой:

- пользователь задает вопрос в Telegram;
- бот строит embedding вопроса через Ollama;
- бот делает векторный поиск похожих вопросов/ответов в PostgreSQL (pgvector);
- бот отправляет top-5 найденных фрагментов в LLM (тоже через Ollama);
- бот возвращает пользователю сгенерированный ответ.

Проект запускается в Docker Compose и автоматически применяет миграции Alembic при старте приложения.

---

## 2. Технологический стек

- Python 3.14
- aiogram 3.x (Telegram Bot API)
- OpenAI Python SDK (как клиент к Ollama OpenAI-compatible API)
- PostgreSQL 16
- pgvector
- SQLAlchemy 2 (async)
- Alembic
- Docker / Docker Compose
- uv (управление зависимостями и запуск)

---

## 3. Архитектура на уровне модулей

`main.py` (бот + orchestration)

- инициализирует инфраструктуру (Ollama client, PostgreSQL session factory);
- обрабатывает Telegram-события;
- передает пользовательский вопрос в RAG-сервис;
- отправляет ответ пользователю.

`services/embeddings.py`

- инкапсулирует получение embeddings из Ollama;
- приводит данные к `numpy.ndarray`;
- опционально L2-нормализует.

`services/rag.py`

- строит полный RAG pipeline;
- получает top-k похожих записей;
- собирает контекст;
- вызывает LLM с системным промптом;
- извлекает текст ответа из ответа модели.

`repositories/vector_search_repository.py`

- общая функция векторного поиска через `cosine_distance`.

`models/questions.py`

- SQLAlchemy-модель таблицы `public.questions`.

`infrastructure/postgres/session.py`

- singleton-инициализация async engine/session factory;
- context manager для безопасной работы с сессией.

`infrastructure/ollama/client.py`

- singleton-инициализация OpenAI-клиента для Ollama.

`settings.py`

- чтение и валидация env-конфигов (Pydantic Settings).

---

## 4. Поток обработки запроса (end-to-end)

### 4.1 `/start`

1. Пользователь отправляет `/start`.
2. Вызывается `command_start_handler(...)`.
3. Бот отправляет приветственное сообщение и список типовых тем.

### 4.2 Любой текстовый вопрос

1. В `question_handler(...)` бот проверяет, что сообщение текстовое.
2. Бот отправляет статус `⌛ Ваш запрос обрабатывается` и запускает анимацию `⌛/⏳`.
3. Вызывается `generate_support_answer(user_question)`.
4. `generate_support_answer(...)`:
   - вызывает `get_text_embedding(...)`;
   - получает вектор вопроса;
   - дергает `get_similar_objects(..., top_k=5)`;
   - формирует контекст `Вопрос/Ответ` для top-5;
   - вызывает `ollama_client.chat.completions.create(...)` с `SYSTEM_PROMPT`;
   - возвращает текст ответа.
5. В `question_handler(...)` статус удаляется, пользователю отправляется итоговый ответ.
6. Если ошибка на любом шаге, логируется exception и пользователю возвращается fallback-сообщение.

---

## 5. Структура проекта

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
            ├── embeddings.py
            └── rag.py
```

---

## 6. Конфигурация окружения

Файл: `.env`

### 6.1 Docker

- `COMPOSE_PROJECT_NAME` — имя compose-проекта.

### 6.2 PostgreSQL

- `POSTGRES_DB` — имя БД.
- `POSTGRES_USER` — пользователь.
- `POSTGRES_PASSWORD` — пароль.
- `POSTGRES_HOST` — hostname сервиса postgres в docker-сети.
- `POSTGRES_PORT_EXTERNAL` — порт на хосте.
- `POSTGRES_PORT_INTERNAL` — порт внутри контейнера.

### 6.3 Telegram

- `TELEGRAM_BOT_API_TOKEN` — токен Telegram-бота.

### 6.4 Ollama

- `OLLAMA_BASE_URL` — базовый URL OpenAI-compatible API (`.../v1`).
- `OLLAMA_API_KEY` — ключ (для Ollama часто заглушка).
- `OLLAMA_TIMEOUT` — таймаут запросов в секундах.
- `OLLAMA_EMBEDDING_MODEL_NAME` — embedding-модель для retrieval.
- `OLLAMA_EMBEDDING_MODEL_VECTOR_SIZE` — ожидаемая размерность embedding.
- `OLLAMA_LARGE_LANGUAGE_MODEL_NAME` — LLM-модель для генерации финального ответа.

### 6.5 Важное соответствие размерности

`OLLAMA_EMBEDDING_MODEL_VECTOR_SIZE` должен совпадать с размерностью колонки `Vector(...)` в модели/миграции.

Сейчас в коде:

- `Question.embedding` -> `Vector(1024)`
- миграция `0094241d9f78_initial.py` -> `VECTOR(dim=1024)`

Если поменять embedding модель на другую размерность, надо:

1. изменить модель SQLAlchemy;
2. создать/применить новую миграцию;
3. пересчитать embeddings.

---

## 7. Запуск проекта

### 7.1 Через Makefile

- `make build` — build образов.
- `make up` — `docker compose up`.
- `make start` — `up --build`.
- `make down` — остановка.
- `make postgres-up` — поднять только postgres.

### 7.2 Что делает app-контейнер при старте

Команда в `docker/docker-compose.yml`:

```sh
uv run --active --no-sync alembic -c alembic.ini upgrade head && uv run --active --no-sync python -m app.main
```

Сначала накатываются миграции, потом запускается бот.

---

## 8. Подробно по каждому файлу и каждой функции

Ниже перечислены все файлы проекта, которые влияют на runtime-логику.

### 8.1 Корень проекта

#### `.gitignore`

Назначение:

- исключает из git рабочие артефакты и чувствительные файлы (`.env`, `.venv`, кэши, локальные CSV-данные).

Логика/функции:

- функций нет.

#### `Makefile`

Назначение:

- короткие алиасы для `docker compose` команд.

Переменные:

- `DOCKER_COMPOSE_PATH` — путь до `docker-compose.yml`.
- `ENV_FILE` — путь до `.env`.

Таргеты:

- `build`: build всех сервисов с `--no-cache`.
- `up`: поднять сервисы.
- `start`: поднять с пересборкой.
- `down`: остановить и удалить контейнеры/сети.
- `postgres-up`: поднять только postgres.

#### `.env`

Назначение:

- единая точка конфигурации для docker и приложения.

Логика/функции:

- функций нет.

#### `README.md`

Назначение:

- полная техническая документация проекта (этот файл).

---

### 8.2 `docker/`

#### `docker/docker-compose.yml`

Назначение:

- описывает два сервиса: `postgres` и `app`.

`postgres`:

- build из `docker/postgres/Dockerfile`;
- проброс портов;
- volume для персистентного хранения БД (`../data/postgres`);
- healthcheck через `pg_isready`.

`app`:

- build из `docker/app/Dockerfile`;
- `extra_hosts` для доступа к Ollama на хосте (`host.docker.internal`);
- передает переменные окружения в приложение;
- при старте делает `alembic upgrade` и запускает `python -m app.main`;
- зависит от healthy postgres.

Логика/функции:

- функций нет.

#### `docker/app/Dockerfile`

Назначение:

- образ приложения на `python:3.14-slim`.

Что делает:

- задает env для Python/uv;
- ставит `uv`;
- копирует `pyproject.toml` + `uv.lock`;
- выполняет `uv sync --frozen --no-dev`;
- копирует исходники `src/app`.

Логика/функции:

- функций нет.

#### `docker/postgres/Dockerfile`

Назначение:

- кастомный postgres-образ с pgvector.

Что делает:

- ставит сборочные зависимости;
- клонирует `pgvector` и компилирует;
- ставит `postgresql-contrib`;
- копирует SQL-инициализацию расширений в `docker-entrypoint-initdb.d`.

Логика/функции:

- функций нет.

#### `docker/postgres/init-extensions.sql`

Назначение:

- включает расширения при первом создании БД:
  - `vector`
  - `uuid-ossp`

Логика/функции:

- функций нет.

---

### 8.3 `src/app/`

#### `src/app/__init__.py`

Назначение:

- marker-файл Python-пакета `app`.

Логика/функции:

- отсутствуют.

#### `src/app/pyproject.toml`

Назначение:

- описание Python-проекта и зависимостей.

Ключевые секции:

- `[project]`:
  - `requires-python = ">=3.14"`;
  - зависимости: pydantic, pydantic-settings, SQLAlchemy, asyncpg, pgvector, alembic, aiogram, openai.
- `[tool.uv]`:
  - `package = false`.
- `[build-system]`:
  - `hatchling`.

Логика/функции:

- отсутствуют.

#### `src/app/uv.lock`

Назначение:

- lockfile зависимостей uv.

Логика/функции:

- отсутствуют.

#### `src/app/settings.py`

Назначение:

- централизованный слой конфигурации через Pydantic Settings.

Классы:

- `PostgresConfig`
  - поля: `sync_url`, `async_url`.
- `TelegramBotAPIConfig`
  - поле: `token`.
- `OllamaConfig`
  - поля: `base_url`, `api_key`, `timeout`, `embedding_model`, `embedding_model_vector_size`, `llm_name`.
- `ServiceConfig`
  - агрегирует все конфиги в единый объект.

Объект:

- `settings: ServiceConfig` — глобально инициализированный экземпляр с чтением env.

Функции:

- функций нет (используются Pydantic-модели).

#### `src/app/main.py`

Назначение:

- точка входа приложения и обработчики Telegram.

Глобальные объекты/константы:

- `dp = Dispatcher()` — aiogram dispatcher.
- `logger` — logger модуля.
- `WAITING_FRAMES` — кадры анимации ожидания (`⌛`, `⏳`).
- `WAITING_ANIMATION_INTERVAL_SEC` — задержка между кадрами.

Функции:

- `_animate_waiting(status_message: Message) -> None`
  - бесконечный цикл редактирования status-message для индикации обработки;
  - подавляет ошибки редактирования (например, если сообщение уже удалено).

- `command_start_handler(message: Message) -> None`
  - обработчик команды `/start`;
  - отправляет приветствие и перечень категорий вопросов.

- `question_handler(message: Message) -> None`
  - обработчик всех входящих сообщений;
  - отклоняет не-текстовые сообщения;
  - запускает анимацию ожидания;
  - вызывает `generate_support_answer(...)`;
  - удаляет статус-сообщение;
  - отправляет итоговый ответ;
  - логирует и обрабатывает исключения.

- `main() -> None`
  - инициализирует Ollama client;
  - инициализирует Postgres session factory;
  - создает объект `Bot`;
  - запускает `dp.start_polling(bot)`.

Точка входа:

- `if __name__ == "__main__": ... asyncio.run(main())`.

#### `src/app/infrastructure/__init__.py`

Назначение:

- marker-файл пакета `infrastructure`.

Логика/функции:

- отсутствуют.

#### `src/app/infrastructure/ollama/__init__.py`

Назначение:

- marker-файл пакета `infrastructure.ollama`.

Логика/функции:

- отсутствуют.

#### `src/app/infrastructure/ollama/client.py`

Назначение:

- singleton для `AsyncOpenAI` клиента, направленного на Ollama OpenAI-compatible endpoint.

Глобальное состояние:

- `_ollama_async_client: AsyncOpenAI | None`.

Функции:

- `init_ollama_async_client(base_url: str, api_key: str, timeout: int = 120) -> AsyncOpenAI`
  - создаёт клиента один раз;
  - возвращает созданный/существующий инстанс.

- `get_ollama_async_client() -> AsyncOpenAI`
  - возвращает ранее инициализированный клиент;
  - бросает `RuntimeError`, если клиент еще не инициализирован.

#### `src/app/infrastructure/postgres/__init__.py`

Назначение:

- marker-файл пакета `infrastructure.postgres`.

Логика/функции:

- отсутствуют.

#### `src/app/infrastructure/postgres/session.py`

Назначение:

- инициализация и выдача async SQLAlchemy session.

Глобальное состояние:

- `_postgres_async_engine`;
- `_postgres_async_session_factory`.

Функции:

- `init_postgres_engine(url: str) -> AsyncEngine`
  - singleton-инициализация async engine.

- `init_postgres_session_factory(url: str) -> async_scoped_session`
  - singleton-инициализация фабрики async-сессий;
  - scope на текущую asyncio task (`current_task`).

- `get_postgres_async_session() -> AsyncGenerator[AsyncSession, Any]`
  - async context manager для работы с сессией;
  - закрывает сессию в `finally`;
  - при `DBAPIError` делает rollback и пробрасывает исключение.

#### `src/app/models/__init__.py`

Назначение:

- marker-файл пакета `models`.

Логика/функции:

- отсутствуют.

#### `src/app/models/base.py`

Назначение:

- базовый декларативный класс SQLAlchemy.

Классы:

- `BaseModel(DeclarativeBase)` — общая база для ORM-моделей.

Функции:

- отсутствуют.

#### `src/app/models/questions.py`

Назначение:

- ORM-модель FAQ сущности.

Класс:

- `Question(BaseModel)`
  - `__tablename__ = "questions"`
  - `__table_args__ = {"schema": "public"}`
  - поля:
    - `id: UUID` (PK, default `uuid4`, index);
    - `question: TEXT`;
    - `answer: TEXT`;
    - `embedding: Vector(1024)`.

Функции:

- отсутствуют.

#### `src/app/repositories/__init__.py`

Назначение:

- marker-файл пакета `repositories`.

Логика/функции:

- отсутствуют.

#### `src/app/repositories/vector_search_repository.py`

Назначение:

- репозиторная функция векторного similarity-поиска.

Функции:

- `get_similar_objects(model: Type[T], reference_embedding: Union[List[float], np.ndarray], top_k: int = 10) -> Sequence[T]`
  - строит `distance_expr = model.embedding.cosine_distance(reference_embedding)`;
  - делает `SELECT ... ORDER BY distance ASC LIMIT top_k`;
  - возвращает список ORM-объектов.

#### `src/app/services/__init__.py`

Назначение:

- marker-файл пакета `services`.

Логика/функции:

- отсутствуют.

#### `src/app/services/embeddings.py`

Назначение:

- сервис генерации embedding через Ollama.

Функции:

- `get_text_embedding(text: Union[str, List[str]], normalize: bool = True) -> np.ndarray`
  - получает `AsyncOpenAI` клиент из инфраструктуры;
  - вызывает `ollama_client.embeddings.create(model=..., input=text)`;
  - сортирует элементы `response.data` по `index`;
  - собирает `numpy` массив (`float32`):
    - 1D для строки;
    - 2D для списка строк;
  - при `normalize=True` делает L2-нормализацию:
    - 1D: деление на scalar norm;
    - 2D: построчная нормализация с защитой от деления на ноль.

#### `src/app/services/rag.py`

Назначение:

- реализация retrieval + generation логики.

Константы:

- `RAG_TOP_K = 5`
- `SYSTEM_PROMPT` — детальная системная инструкция для LLM.

Функции:

- `_build_context(items: Sequence[Question]) -> str`
  - сериализует найденные `Question` в текстовый контекст вида `[i] Вопрос ... [i] Ответ ...`.

- `_extract_chat_content(response: object) -> str`
  - защищенно извлекает текст из `chat.completions` ответа;
  - поддерживает как `str`, так и список content parts;
  - возвращает fallback-текст при пустом/неожиданном ответе.

- `generate_support_answer(user_question: str) -> str`
  - строит embedding вопроса;
  - получает `top-5` похожих Q/A;
  - формирует `user_prompt`;
  - вызывает LLM `chat.completions.create(...)`;
  - возвращает итоговый текст ответа.

#### `src/app/alembic.ini`

Назначение:

- конфигурация Alembic.

Ключевые моменты:

- `script_location = %(here)s/migrations`;
- `prepend_sys_path = .`;
- `sqlalchemy.url` placeholder, фактически подставляется в `migrations/env.py`.

Функции:

- отсутствуют.

#### `src/app/migrations/README`

Назначение:

- краткая подсказка: single-database конфигурация.

Функции:

- отсутствуют.

#### `src/app/migrations/script.py.mako`

Назначение:

- шаблон генерации новых migration-скриптов Alembic.

Функции:

- template-файл, исполняемых функций нет.

#### `src/app/migrations/env.py`

Назначение:

- runtime Alembic environment script.

Что делает:

- загружает `.env`;
- добавляет путь к `src` в `sys.path`;
- импортирует ORM-модели;
- вычисляет `sqlalchemy.url`:
  - при наличии `POSTGRES_URL_SYNC` использует его;
  - иначе собирает URL из `POSTGRES_USER/PASSWORD/PORT/DB`;
- задает `target_metadata = BaseModel.metadata`.

Функции:

- `run_migrations_offline() -> None`
  - запускает миграции в offline режиме (SQL script generation mode).

- `run_migrations_online() -> None`
  - создает engine и выполняет миграции в online режиме.

#### `src/app/migrations/versions/0094241d9f78_initial.py`

Назначение:

- начальная миграция схемы.

Функции:

- `upgrade() -> None`
  - создает таблицу `public.questions`;
  - создает индекс `ix_public_questions_id`.

- `downgrade() -> None`
  - удаляет индекс;
  - удаляет таблицу `questions`.

---

## 9. RAG-логика в деталях

### 9.1 Retrieval

- Вектор вопроса пользователя вычисляется через embedding модель `OLLAMA_EMBEDDING_MODEL_NAME`.
- В БД хранится precomputed embedding для каждой FAQ записи.
- Поиск: сортировка по возрастанию cosine distance.
- Возвращается top-5 (`RAG_TOP_K`).

### 9.2 Prompting

`SYSTEM_PROMPT` задает жесткие правила:

- приоритет базы знаний;
- при прямом совпадении вопроса — опора на этот фрагмент;
- запрещены выдумки про правила/сроки/тарифы;
- при отсутствии надежного ответа — обязательная фраза:
  `Не нашел точного ответа в базе знаний.`

### 9.3 Generation

- В LLM передается:
  - вопрос пользователя;
  - сериализованный top-5 контекст.
- Параметр генерации: `temperature=0.2` (чтобы снизить «разброс» ответов).

---

## 10. Схема данных

Таблица: `public.questions`

- `id` UUID PK
- `question` TEXT NOT NULL
- `answer` TEXT NOT NULL
- `embedding` VECTOR(1024) NULL

Индекс:

- `ix_public_questions_id` по `id`

Примечание:

- для крупных данных имеет смысл добавить специализированные ANN-индексы pgvector (IVFFlat/HNSW) и tuned параметры поиска.

---

## 11. Управление зависимостями

Используется `uv`.

В Docker:

- lock-файл `uv.lock` + `uv sync --frozen --no-dev` гарантирует воспроизводимую установку.

Локально (пример):

```sh
cd src/app
uv sync
uv run python -m app.main
```

---

## 12. Команды разработки и эксплуатации

### 12.1 Docker lifecycle

```sh
make build
make start
make down
```

### 12.2 Миграции

Из `src/app`:

```sh
uv run alembic -c alembic.ini upgrade head
uv run alembic -c alembic.ini revision --autogenerate -m "message"
```

---

## 13. Наблюдаемость и обработка ошибок

- Логирование настроено через `logging.basicConfig(level=logging.INFO)` в `main.py`.
- В `question_handler` ошибки генерации ответа не падают наружу, а:
  - пишутся в лог (`logger.exception`);
  - пользователю возвращается fallback `Не удалось обработать запрос. Попробуйте еще раз.`
- В `get_postgres_async_session` DBAPI-ошибки приводят к rollback.

---

## 14. Текущие ограничения и точки улучшения

- Нет явной проверки confidence retrieval (например, порог cosine distance).
- Нет short-circuit стратегии: при точном совпадении можно отдавать базовый ответ без LLM.
- Нет rate-limit/retry/backoff для вызовов Ollama.
- Нет unit/integration тестов.
- Нет централизованной telemetry/metrics.
- Нет graceful shutdown с явным закрытием ресурсов (например, Ollama client).

---

## 15. Рекомендованный roadmap

1. Добавить `distance threshold` и fallback-ветку для low-relevance.
2. Добавить fast-path для exact-match вопроса.
3. Покрыть сервисы тестами:
   - embeddings response parsing;
   - rag prompt assembly;
   - repository query behavior.
4. Добавить ANN индекс для `embedding` при росте данных.
5. Вынести prompt и параметры RAG в конфиг.
6. Добавить health endpoints / self-check.

---

## 16. Чек-лист корректной настройки

- Запущен Ollama на хосте и доступны нужные модели:
  - embedding модель (`OLLAMA_EMBEDDING_MODEL_NAME`)
  - LLM (`OLLAMA_LARGE_LANGUAGE_MODEL_NAME`)
- `OLLAMA_BASE_URL` доступен из контейнера `app`.
- Размерность embedding-модели совпадает с `Vector(1024)` (или вы синхронно изменили схему).
- В БД таблица `public.questions` содержит данные и embeddings.
- Валидный `TELEGRAM_BOT_API_TOKEN`.

---

## 17. Мини-FAQ по проекту

### Почему используется OpenAI SDK, если backend — Ollama?

Потому что Ollama предоставляет OpenAI-compatible API (`/v1/...`), и `AsyncOpenAI` можно использовать как универсальный клиент.

### Зачем нормализовать embeddings?

Чтобы привести векторы к сопоставимому масштабу (особенно для cosine similarity), повысив стабильность retrieval.

### Где меняется число документов в контексте?

В `src/app/services/rag.py`, константа `RAG_TOP_K`.

### Где основной prompt для LLM?

В `src/app/services/rag.py`, константа `SYSTEM_PROMPT`.

---

## 18. Лицензирование и безопасность

- Не храните реальные секреты (токены, пароли) в репозитории.
- Используйте отдельные `.env` для dev/stage/prod.
- Для production добавьте ограничения сети, secrets manager и ротацию токенов.

---

## 19. Быстрый старт (короткая версия)

1. Заполнить `.env`.
2. Убедиться, что Ollama запущен и модели скачаны.
3. `make start`.
4. Написать боту в Telegram.

---

## 20. Резюме

Это минималистичный, но уже рабочий RAG-бот поддержки с:

- Dockerized runtime;
- Postgres + pgvector retrieval;
- Ollama embeddings + Ollama LLM generation;
- аккуратной инфраструктурной раскладкой по слоям (`infrastructure / repositories / services / models`).

README выше покрывает назначение каждого runtime-файла и каждой функции в кодовой базе.
