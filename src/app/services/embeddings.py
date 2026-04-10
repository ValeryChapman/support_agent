from typing import List, Union

import numpy as np
from openai import AsyncOpenAI

from app.infrastructure.ollama.client import get_ollama_async_client
from app.settings import settings


async def get_text_embedding(
    text: Union[str, List[str]], normalize: bool = True
) -> np.ndarray:
    """
    Возвращает эмбеддинги для одной или нескольких строк текста через Ollama.

    :param text: Строка или список строк для кодирования.
    :param normalize: Нормализовать ли вектор эмбеддинга.
    :return: Тензор эмбеддингов.
    """
    ollama_client: AsyncOpenAI = get_ollama_async_client()
    response = await ollama_client.embeddings.create(
        model=settings.ollama.embedding_model,
        input=text,
    )

    embeddings = [
        item.embedding for item in sorted(response.data, key=lambda item: item.index)
    ]

    if isinstance(text, str):
        embedding: np.ndarray = np.asarray(embeddings[0], dtype=np.float32)
    else:
        embedding = np.asarray(embeddings, dtype=np.float32)

    if normalize:
        if embedding.ndim == 1:
            norm = np.linalg.norm(embedding)
            if norm > 0:
                embedding = embedding / norm
        else:
            norms = np.linalg.norm(embedding, axis=1, keepdims=True)
            norms[norms == 0] = 1.0
            embedding = embedding / norms

    return embedding
