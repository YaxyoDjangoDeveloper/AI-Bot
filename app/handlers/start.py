from aiogram import F, Router
from aiogram.filters import Command, CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message
from sqlalchemy.ext.asyncio import AsyncSession

from app.keyboards.reply import BTN_BACK, main_menu_kb
from app.services.users import upsert_user

router = Router(name="start")


@router.message(CommandStart())
async def cmd_start(message: Message, state: FSMContext, session: AsyncSession) -> None:
    await state.clear()
    user = message.from_user
    if user is not None:
        await upsert_user(
            session=session,
            telegram_id=user.id,
            fullname=user.full_name,
            username=user.username,
        )
    await message.answer(
        "👋 Assalomu alaykum! <b>Super Bot</b>ga xush kelibsiz.\n\n"
        "Quyidagi bo'limlardan birini tanlang:",
        reply_markup=main_menu_kb(),
        parse_mode="HTML",
    )


@router.message(Command("cancel"))
@router.message(F.text == BTN_BACK)
async def cmd_cancel(message: Message, state: FSMContext) -> None:
    await state.clear()
    await message.answer(
        "🏠 Asosiy menyu:",
        reply_markup=main_menu_kb(),
    )


@router.callback_query(F.data == "sub:check")
async def cb_sub_check(callback: CallbackQuery, session: AsyncSession) -> None:
    user = callback.from_user
    await upsert_user(
        session=session,
        telegram_id=user.id,
        fullname=user.full_name,
        username=user.username,
    )
    await callback.answer("✅ Obuna tasdiqlandi!", show_alert=False)
    if callback.message:
        try:
            await callback.message.delete()
        except Exception:
            pass
        await callback.message.answer(
            "✅ Rahmat! Endi botdan foydalanishingiz mumkin.",
            reply_markup=main_menu_kb(),
        )
