import json
from html import escape

from aiogram import F, Router, Bot
from aiogram.enums import ParseMode
from aiogram.filters import Command, CommandStart
from aiogram.fsm.context import FSMContext

from aiogram.fsm.state import State, StatesGroup
from aiogram.types import (
    BufferedInputFile,
    CallbackQuery,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    Message,
    Document,
)
from telegram_file_bot.bot.templates import MEETING_MSG, SECOND_MEET, profile_template
from sqlalchemy.ext.asyncio import AsyncSession
from telegram_file_bot.db.models import User, File
from sqlalchemy import select
from io import BytesIO 
from telegram_file_bot.services.worker import worker
from typing import BinaryIO



router = Router(name = "files_operations")


class UploadSteps(StatesGroup):
    upload = State()

class SearchSteps(StatesGroup):
    search = State()


@router.message(Command("cancel"))
async def cancel(message: Message, state: FSMContext):
    await state.clear()
    await message.answer("Вы сбросили текущее состояние")


@router.message(Command("upload"))
async def start_upload(message: Message, state: FSMContext):
    await state.set_state(UploadSteps.upload)
    await message.answer("Скидывай файл сюда, если он весит меньше 20 МБ, если файл большой, то используй мини апку")

@router.message(UploadSteps.upload,F.document | F.photo | F.video | F.audio)
async def upload(message: Message, state: FSMContext, bot: Bot, session: AsyncSession) -> None:
    await message.answer("Начинаю загрузку!")
    query = select(User.id).where(User.id == message.from_user.id)
    response = await session.execute(query)
    user_id = response.scalar_one_or_none()
    if not user_id:
        await state.clear()
        await message.answer("Сначала создайте профиль!")
        return 

    doc: Document = message.document
    if doc.file_size > 20 * 2**20:
        await message.answer(f"Файл {doc.file_name} большой, Вы можете загрузить его через мини приложение")
    else:
        user_id = message.from_user.id
        file_obj: BinaryIO = await bot.download(file = doc) 
        await worker.upload_file_to_db(user_id, doc, file_obj)
        await state.clear()
        await message.answer(f"Файл {doc.file_name} загружен!")

@router.message(Command("files"))
async def get_file_list(message: Message, session: AsyncSession):
    user_id = message.from_user.id
    user_id_db = await session.get(User, user_id)
    if not user_id_db:
        await message.answer("У Вас нет профиля. Попробуйте создать его: /profile")
    else:
        query = select(File).where(File.user_id == user_id)
        response = await session.execute(query)
        files: list[File] = response.scalars().all()
        answer = dict()
        for index, file in enumerate(files):
            answer[index] = {
                "name": file.name,
                 "size": file.size
            }
        response = json.dumps(answer, ensure_ascii=False, indent=2)
        title = "Ваши файлы:"
        if len(f"{title}\n{response}".encode("utf-16-le")) // 2 > 4096:
            await message.answer_document(
                BufferedInputFile(response.encode("utf-8"), filename="files.json"),
                caption=title,
            )
            return

        await message.answer(
            f'{title}\n<pre><code class="language-json">{escape(response, quote=False)}</code></pre>',
            parse_mode=ParseMode.HTML,
        )

@router.message(Command("search"))
async def start_search(message: Message, state: FSMContext):
    await message.answer("Напиши запроса по которому я найду твой файл")
    await state.set_state(SearchSteps.search)

@router.message(SearchSteps.search, F.text)
async def search_file(message: Message, state: FSMContext, session: AsyncSession):
    results = await worker.rag.search(
        session=session, query=message.text, user_id=message.from_user.id
    )
    await state.clear()
    if not results:
        await message.answer("Ничего не нашёл 🤷")
        return
    names = list(dict.fromkeys(r["file_name"] for r in results))  # без дублей
    response = json.dumps(names, ensure_ascii=False, indent=2)
    await message.answer(
        f'Найденные файлы:\n<pre><code class="language-json">{escape(response, quote=False)}</code></pre>',
        parse_mode=ParseMode.HTML,
    )


    





        
        


    


