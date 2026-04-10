from typing import Any, List, Sequence, Type, TypeVar, Union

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
