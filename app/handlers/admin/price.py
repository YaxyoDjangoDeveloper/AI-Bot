from decimal import Decimal

from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import Message
from sqlalchemy.ext.asyncio import AsyncSession

from app.keyboards.reply import BTN_ADMIN_PRICE, admin_menu_kb, back_kb
from app.services.settings import get_slide_price, set_slide_price
from app.states.states import AdminPriceStates
from app.utils.helpers import AdminFilter, format_sum

router = Router(name="admin_price")
router.message.filter(AdminFilter())


@router.message(F.text == BTN_ADMIN_PRICE)
async def btn_admin_price(message: Message, state: FSMContext, session: AsyncSession) -> None:
    current = await get_slide_price(session)
    await state.set_state(AdminPriceStates.new_price)
    await message.answer(
        f"💵 <b>Joriy slayd narxi:</b> {format_sum(current)} so'm\n\n"
        f"Yangi narxni so'mda kiriting (masalan: 5000):",
        reply_markup=back_kb(),
        parse_mode="HTML",
    )


@router.message(AdminPriceStates.new_price)
async def process_new_price(message: Message, state: FSMContext, session: AsyncSession) -> None:
    raw = (message.text or "").replace(" ", "").replace(",", "").strip()
    if not raw.isdigit() or int(raw) <= 0:
        await message.answer("❗️ Musbat butun son kiriting (masalan: 5000):")
        return

    new_price = await set_slide_price(session, Decimal(raw))
    await state.clear()
    await message.answer(
        f"✅ Slayd narxi yangilandi: <b>{format_sum(new_price)} so'm</b>",
        reply_markup=admin_menu_kb(),
        parse_mode="HTML",
    )
