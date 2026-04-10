from typing import Any, List, Optional, Sequence, Type, TypeVar, Union

import numpy as np
from sqlalchemy import Result, asc, select

from app.infrastructure.postgres.session import get_postgres_async_session

T = TypeVar("T")


async def get_similar_objects(
    model: Type[T],
    reference_embedding: Union[List[float], np.ndarray],
    top_k: int = 10,
) -> Sequence[T]:
    """
    Возвращает список объектов с наиболее похожими эмбеддингами.

    :param model: Модель SQLAlchemy, содержащая поле 'embedding'.
    :param reference_embedding: Эталонный эмбеддинг для сравнения.
    :param top_k: Максимальное количество возвращаемых объектов.
    :return: Список объектов модели, отсортированных по возрастанию расстояния.
    """
    async with get_postgres_async_session() as session:
        distance_expr = model.embedding.cosine_distance(reference_embedding)
        statement = select(model).order_by(asc(distance_expr)).limit(top_k)
        result: Result[Any] = await session.execute(statement)
        return result.scalars().all()


async def get_most_similar_object_with_score(
    model: Type[T],
    reference_embedding: Union[List[float], np.ndarray],
) -> tuple[Optional[T], float]:
    """
    Возвращает наиболее релевантный объект и similarity score в процентах.

    :param model: Модель SQLAlchemy, содержащая поле 'embedding'.
    :param reference_embedding: Эталонный эмбеддинг для сравнения.
    :return: Кортеж (объект | None, similarity_percent [0..100]).
    """
    async with get_postgres_async_session() as session:
        distance_expr = model.embedding.cosine_distance(reference_embedding).label(
            "distance"
        )
        statement = select(model, distance_expr).order_by(asc(distance_expr)).limit(1)
        result: Result[Any] = await session.execute(statement)
        row = result.first()
        if row is None:
            return None, 0.0

        best_object: T = row[0]
        distance = float(row[1])
        similarity = max(0.0, min(1.0, 1.0 - distance))
        return best_object, similarity * 100.0
