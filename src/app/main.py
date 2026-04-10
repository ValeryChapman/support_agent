import asyncio
import logging
import sys
from contextlib import suppress

from aiogram import Bot, Dispatcher, html
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.filters import CommandStart
from aiogram.types import Message

from app.infrastructure.ollama.client import init_ollama_async_client
from app.infrastructure.postgres.session import init_postgres_session_factory
from app.models.questions import Question
from app.repositories.vector_search_repository import (
    get_most_similar_object_with_score,
)
from app.services.embeddings import get_text_embedding
from app.settings import settings

dp = Dispatcher()
logger = logging.getLogger(__name__)
WAITING_FRAMES = (
    "⌛ Ваш запрос обрабатывается",
    "⏳ Ваш запрос обрабатывается",
)
WAITING_ANIMATION_INTERVAL_SEC = 0.9


async def _animate_waiting(status_message: Message) -> None:
    frame_index = 0
    while True:
        frame = WAITING_FRAMES[frame_index % len(WAITING_FRAMES)]
        try:
            await status_message.edit_text(frame)
        except Exception:
            # Сообщение могло быть удалено или не успеть обновиться.
            pass
        frame_index += 1
        await asyncio.sleep(WAITING_ANIMATION_INTERVAL_SEC)


@dp.message(CommandStart())
async def command_start_handler(message: Message) -> None:
    await message.answer(
        text=(
            f"👋 Привет, {html.bold(message.from_user.full_name)}!\n\n"
            "Я бот техподдержки и постараюсь быстро помочь.\n"
            "Просто напишите ваш вопрос одним сообщением:"
            "\n- возврат и обмен"
            "\n- доставка и сроки"
            "\n- оплата и чеки"
            "\n- аккаунт и доступ"
        )
    )


@dp.message()
async def question_handler(message: Message) -> None:
    if not message.text:
        await message.answer("Отправьте, пожалуйста, вопрос текстом.")
        return

    status_message = await message.answer(WAITING_FRAMES[0])
    waiting_task = asyncio.create_task(_animate_waiting(status_message))

    try:
        question_embedding = await get_text_embedding(message.text)
        best_match, similarity_percent = await get_most_similar_object_with_score(
            model=Question,
            reference_embedding=question_embedding,
        )

        if best_match is None:
            response_text = (
                "Не смог найти ответ в базе знаний. "
                "Попробуйте переформулировать вопрос."
            )
        elif similarity_percent < settings.retrieval.match_threshold_percent:
            response_text = (
                "Не смогли уверенно ответить на вопрос по базе знаний. "
                "Попробуйте уточнить формулировку."
            )
        else:
            response_text = best_match.answer

        with suppress(Exception):
            await status_message.delete()
        await message.answer(html.quote(response_text))
    except Exception:
        logger.exception("Не удалось обработать пользовательский вопрос")
        with suppress(Exception):
            await status_message.delete()
        await message.answer("Не удалось обработать запрос. Попробуйте еще раз.")
    finally:
        waiting_task.cancel()
        with suppress(asyncio.CancelledError):
            await waiting_task


async def main() -> None:
    # Инициализация Ollama-клиента для эмбеддингов.
    init_ollama_async_client(
        base_url=settings.ollama.base_url,
        api_key=settings.ollama.api_key,
        timeout=settings.ollama.timeout,
    )

    # Инициализация Postgres.
    init_postgres_session_factory(url=settings.postgres.async_url)

    # Инициализация Telegram бота.
    bot = Bot(
        token=settings.telegram_bot_api.token,
        default=DefaultBotProperties(parse_mode=ParseMode.HTML),
    )

    # Запуск поллинга.
    await dp.start_polling(bot)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, stream=sys.stdout)
    asyncio.run(main())
