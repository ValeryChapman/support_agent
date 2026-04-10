from typing import Sequence

from openai import AsyncOpenAI

from app.infrastructure.ollama.client import get_ollama_async_client
from app.models.questions import Question
from app.repositories.vector_search_repository import get_similar_objects
from app.services.embeddings import get_text_embedding
from app.settings import settings

RAG_TOP_K = 5

SYSTEM_PROMPT = """
Ты — ассистент технической поддержки.
Тебе передают вопрос пользователя и фрагменты базы знаний.

Правила ответа:
1) Используй фрагменты базы как основной и приоритетный источник.
2) Сначала выбери самый релевантный фрагмент. Если есть прямое совпадение вопроса пользователя с вопросом из фрагментов, опирайся в первую очередь на него.
3) Если ответ найден в базе, дай точный ответ по базе без выдумок:
   - сохраняй все важные условия, ограничения, сроки и исключения;
   - не сокращай критичные детали;
   - можно перефразировать, но смысл и полнота должны остаться как в источнике.
4) Если в базе нет надежного ответа, начни ответ строкой: "Не нашел точного ответа в базе знаний."
5) После этой строки дай полезный общий ответ по своему знанию и явно укажи, что это общий совет, который нужно уточнить у поддержки.
6) Не выдумывай факты о политиках, сроках, тарифах, статусах заказа и внутренних правилах компании, если их нет в контексте.
7) Отвечай на русском языке. Стиль: понятный, нейтральный, без воды.
""".strip()


def _build_context(items: Sequence[Question]) -> str:
    if not items:
        return "Фрагменты не найдены."

    lines: list[str] = []
    for idx, item in enumerate(items, start=1):
        lines.append(f"[{idx}] Вопрос: {item.question}\n[{idx}] Ответ: {item.answer}")
    return "\n\n".join(lines)


def _extract_chat_content(response: object) -> str:
    choices = getattr(response, "choices", None)
    if not choices:
        return "Не удалось сформировать ответ. Попробуйте повторить вопрос."

    message = getattr(choices[0], "message", None)
    content = getattr(message, "content", None) if message else None

    if isinstance(content, str):
        return content.strip()
    if isinstance(content, list):
        text_parts = [
            part.get("text", "")
            for part in content
            if isinstance(part, dict) and part.get("type") == "text"
        ]
        merged = "".join(text_parts).strip()
        if merged:
            return merged

    return "Не удалось сформировать ответ. Попробуйте повторить вопрос."


async def generate_support_answer(user_question: str) -> str:
    question_embedding = await get_text_embedding(text=user_question)
    similar_items: Sequence[Question] = await get_similar_objects(
        model=Question,
        reference_embedding=question_embedding,
        top_k=RAG_TOP_K,
    )

    context = _build_context(similar_items)
    user_prompt = (
        f"Вопрос пользователя:\n{user_question}\n\n"
        f"Фрагменты базы знаний (top-{RAG_TOP_K}):\n{context}"
    )

    ollama_client: AsyncOpenAI = get_ollama_async_client()
    response = await ollama_client.chat.completions.create(
        model=settings.ollama.llm_name,
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": user_prompt},
        ],
        temperature=0.2,
    )

    return _extract_chat_content(response)
