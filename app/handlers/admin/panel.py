from aiogram import F, Router
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.types import Message

from app.keyboards.reply import BTN_EXIT, admin_menu_kb, main_menu_kb
from app.utils.helpers import AdminFilter

router = Router(name="admin_panel")
router.message.filter(AdminFilter())
router.callback_query.filter(AdminFilter())


@router.message(Command("admin"))
async def cmd_admin(message: Message, state: FSMContext) -> None:
    await state.clear()
    await message.answer(
        "🛠 <b>Admin panel</b>\nQuyidagi bo'limlardan birini tanlang:",
        reply_markup=admin_menu_kb(),
        parse_mode="HTML",
    )


@router.message(F.text == BTN_EXIT)
async def admin_exit(message: Message, state: FSMContext) -> None:
    await state.clear()
    await message.answer(
        "🏠 Asosiy menyu:",
        reply_markup=main_menu_kb(),
    )
