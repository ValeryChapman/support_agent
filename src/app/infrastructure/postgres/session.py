import logging
from asyncio import current_task
from contextlib import asynccontextmanager
from typing import Any, AsyncGenerator, Optional

from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_scoped_session,
    async_sessionmaker,
    create_async_engine,
)

logger = logging.getLogger(__name__)

_postgres_async_engine: Optional[AsyncEngine] = None
_postgres_async_session_factory: Optional[async_scoped_session] = None


def init_postgres_engine(url: str) -> AsyncEngine:
    """
    Инициализирует глобальный асинхронный движок SQLAlchemy.

    :param url: Ссылка для подключения к Postgres.
    """
    global _postgres_async_engine

    if _postgres_async_engine is None:
        _postgres_async_engine = create_async_engine(url, echo=False)

    return _postgres_async_engine


def init_postgres_session_factory(url: str) -> async_scoped_session:
    """
    Инициализирует глобальную фабрику асинхронных сессий SQLAlchemy.

    :param url: Ссылка для подключения к Postgres.
    """
    global _postgres_async_session_factory

    if _postgres_async_session_factory is None:
        logger.info("Инициализация фабрики асинхронных сессий SQLAlchemy...")
        _postgres_async_session_factory = async_scoped_session(
            async_sessionmaker(
                init_postgres_engine(url),
                expire_on_commit=False,
                autoflush=False,
                future=True,
            ),
            scopefunc=current_task,
        )

    return _postgres_async_session_factory


@asynccontextmanager
async def get_postgres_async_session() -> AsyncGenerator[AsyncSession, Any]:
    """
    Контекстный менеджер для безопасной работы с асинхронной сессией SQLAlchemy.

    Пример использования:
    ---------------------
    async with get_postgres_async_session() as session:
        result = await session.execute(select(User))
        ...
    """
    async_session: AsyncSession = _postgres_async_session_factory()
    try:
        logger.debug("Асинхронная сессия Postgres открыта")
        yield async_session
    except DBAPIError as exception:
        logger.error("Транзакция Postgres была откачена: %s", exception)
        await async_session.rollback()
        raise
    finally:
        logger.debug("Асинхронная сессия Postgres успешно закрыта")
        await async_session.close()
