import asyncio
import os
import logging
import sys

from aiogram import Bot, Dispatcher
from aiogram.fsm.storage.memory import SimpleEventIsolation
from aiogram.types import BotCommand
from dotenv import load_dotenv
from telegram_file_bot.bot.onboarding import router as onboarding_router
from telegram_file_bot.bot.files import router as file_router
from telegram_file_bot.bot.middlewares import DatabaseMiddleware
from telegram_file_bot.db.database import session_factory

async def configure_bot(bot: Bot) -> None:
    await bot.set_my_commands([
        BotCommand(command="start", description="Начать"),
        BotCommand(command="cancel", description="Выйти из сценария"),
        BotCommand(command="create_me", description="Создать личный аккаунт"),
        BotCommand(command="profile", description="Посмотреть данные профиля"),
        BotCommand(command="upload", description="Загрузить файл до 20 МБ"),
        BotCommand(command="files", description="Получить список моих файлов"),
        BotCommand(command="search", description="Найти файлы по их содержимому"),
    ])

async def main() -> None:
    load_dotenv()
    dp = Dispatcher(events_isolation=SimpleEventIsolation())
    dp.update.middleware(
        DatabaseMiddleware(session_factory)
    )
    dp.include_router(onboarding_router)
    dp.include_router(file_router)
    async with Bot(token=os.environ["BOT_TOKEN"]) as bot:
        await configure_bot(bot)
        await dp.start_polling(bot, close_bot_session=False)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    asyncio.run(main())
