from aiogram import F, Router
from aiogram.enums import ParseMode
from aiogram.filters import Command, CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import (
    CallbackQuery,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    Message,
)
from telegram_file_bot.bot.templates import MEETING_MSG, SECOND_MEET, profile_template
from sqlalchemy.ext.asyncio import AsyncSession
from telegram_file_bot.db.models import User
from sqlalchemy import select

router = Router(name = "onboarding")

class OnboardingState(StatesGroup):
    meet_up = State()
    finally_step = State()


def one_button(text: str, action: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[[InlineKeyboardButton(text=text, callback_data=action)]]
    )

@router.message(CommandStart())
async def start(message: Message, state: FSMContext):
    sent = await message.answer(MEETING_MSG, 
                                parse_mode=ParseMode.HTML, 
                                reply_markup = one_button(text="Далее ➡️", action="onb:next")
                                )
    await state.set_data({"message_id": sent.message_id})
    await state.set_state(OnboardingState.meet_up)

@router.message(Command("cancel"))
async def cancel(message: Message, state: FSMContext):
    await state.clear()
    await message.answer("Вы сбросили текущее состояние")


async def active_screen(callback: CallbackQuery, state: FSMContext) -> Message | None:
    screen = callback.message
    data = await state.get_data()
    if not isinstance(screen, Message) or screen.message_id != data.get("message_id"):
        await callback.answer("Эта кнопка устарела. Введи /start.")
        return None
    await callback.answer()
    return screen

@router.callback_query(OnboardingState.meet_up, F.data == "onb:next")
async def next_step(callback: CallbackQuery, state: FSMContext):
    screen = await active_screen(callback=callback, state=state)
    if screen:
        await screen.edit_text(SECOND_MEET,
                               parse_mode=ParseMode.HTML,
                               reply_markup=one_button("Завершить ✅", "onb:finish"),
                               )
        await state.set_state(OnboardingState.finally_step)
    else:
        return 

@router.callback_query(OnboardingState.finally_step, F.data == "onb:finish")
async def finish_meeting(callback: CallbackQuery, state: FSMContext):
    screen = await active_screen(callback=callback, state=state)
    if not screen:
        return 
    await screen.edit_text("Онбординг прошел! Осталось только сделать акк\n `/create_me`")
    await state.clear()



@router.message(Command("create_me"))
async def create_me(
    message: Message,
    session: AsyncSession
) -> None:
    
    query = select(User.id).where(User.id == message.from_user.id)
    response = await session.execute(query)
    user_id = response.scalar_one_or_none()
    if user_id:
        await message.answer("У Вас уже есть аккаунт! 🥴")
        return

    user = User(
        id=message.from_user.id,
        storage_used=0,
        tariff="free",
    )

    session.add(user)
    await session.commit()

    await message.answer("Аккаунт создан!")

@router.message(Command("profile"))
async def see_profile(
    message: Message,
    session: AsyncSession
) -> None:
     query = select(User).where(User.id == message.from_user.id)
     response = await session.execute(query)
     user = response.scalar_one_or_none()
     if user:
        await message.answer(profile_template(user.tariff,user.storage_used), parse_mode=ParseMode.HTML)
        return
     await message.answer("У Вас еще нет аккаунтф! Чтобы создать введите /create_me")
