import asyncio
from decimal import Decimal
from pathlib import Path

from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, FSInputFile, Message
from sqlalchemy.ext.asyncio import AsyncSession

from app.keyboards.inline import insufficient_balance_kb, slide_count_kb, slide_style_kb
from app.keyboards.reply import BTN_SLIDES, back_kb, main_menu_kb
from app.services.gemini import GeminiError, generate_slides_json
from app.services.settings import get_slide_price
from app.services.slides import THEMES, build_presentation
from app.services.users import (
    deduct_balance_atomic,
    record_slide_payment,
    refund_balance_atomic,
    upsert_user,
)
from app.states.states import SlideStates
from app.utils.helpers import format_sum

router = Router(name="slides")

_USER_SLIDE_LOCKS: dict[int, asyncio.Lock] = {}


def _get_user_lock(telegram_id: int) -> asyncio.Lock:
    lock = _USER_SLIDE_LOCKS.get(telegram_id)
    if lock is None:
        lock = asyncio.Lock()
        _USER_SLIDE_LOCKS[telegram_id] = lock
    return lock


@router.message(F.text == BTN_SLIDES)
async def btn_slides(message: Message, state: FSMContext, session: AsyncSession) -> None:
    if message.from_user is None:
        return
    user = await upsert_user(
        session=session,
        telegram_id=message.from_user.id,
        fullname=message.from_user.full_name,
        username=message.from_user.username,
    )
    price = await get_slide_price(session)
    if user.balance < price:
        await state.clear()
        await message.answer(
            f"🖼 <b>Slayd yaratish</b>\n\n"
            f"💵 Narx: <b>{format_sum(price)} so'm</b>\n"
            f"💰 Sizning balansingiz: <b>{format_sum(user.balance)} so'm</b>\n\n"
            f"❗️ Balansingizda mablag' yetarli emas.",
            reply_markup=insufficient_balance_kb(),
            parse_mode="HTML",
        )
        return

    await state.set_state(SlideStates.topic)
    await message.answer(
        f"🖼 <b>Slayd yaratish</b>\n\n"
        f"💵 Narx: <b>{format_sum(price)} so'm</b>\n"
        f"💰 Balansingiz: <b>{format_sum(user.balance)} so'm</b>\n\n"
        f"✍️ Taqdimot <b>mavzusini</b> yozing:",
        reply_markup=back_kb(),
        parse_mode="HTML",
    )


@router.message(SlideStates.topic)
async def process_slide_topic(message: Message, state: FSMContext) -> None:
    topic = (message.text or "").strip()
    if len(topic) < 3:
        await message.answer("❗️ Mavzu kamida 3 ta belgidan iborat bo'lsin. Qayta kiriting:")
        return

    await state.update_data(topic=topic)
    await state.set_state(SlideStates.count)
    await message.answer(
        "📊 Nechta kontent slayd kerak? (3 dan 20 gacha)\n"
        "Tugmani tanlang yoki raqam yozing:",
        reply_markup=slide_count_kb(),
    )


@router.callback_query(SlideStates.count, F.data.startswith("slide_count:"))
async def cb_slide_count(callback: CallbackQuery, state: FSMContext) -> None:
    raw = callback.data.split(":", 1)[1]
    if not raw.isdigit():
        await callback.answer("Noto'g'ri son.", show_alert=True)
        return
    count = int(raw)
    await state.update_data(count=count)
    await state.set_state(SlideStates.style)
    await callback.answer()
    if callback.message:
        await callback.message.answer(
            "🎨 Taqdimot <b>dizayn uslubini</b> tanlang:",
            reply_markup=slide_style_kb(),
            parse_mode="HTML",
        )


@router.message(SlideStates.count)
async def msg_slide_count(message: Message, state: FSMContext) -> None:
    raw = (message.text or "").strip()
    if not raw.isdigit():
        await message.answer("❗️ Faqat raqam kiriting (3 dan 20 gacha):")
        return
    count = int(raw)
    if not (3 <= count <= 20):
        await message.answer("❗️ Slaydlar soni 3 dan 20 gacha bo'lishi kerak:")
        return
    await state.update_data(count=count)
    await state.set_state(SlideStates.style)
    await message.answer(
        "🎨 Taqdimot <b>dizayn uslubini</b> tanlang:",
        reply_markup=slide_style_kb(),
        parse_mode="HTML",
    )


@router.callback_query(SlideStates.style, F.data.startswith("slide_style:"))
async def cb_slide_style(
    callback: CallbackQuery,
    state: FSMContext,
    session: AsyncSession,
) -> None:
    style = callback.data.split(":", 1)[1]
    if style != "auto" and style not in THEMES:
        style = "auto"
    await callback.answer()
    if callback.message:
        await _generate_and_send_slide(
            target_message=callback.message,
            telegram_user=callback.from_user,
            style=style,
            state=state,
            session=session,
        )


async def _generate_and_send_slide(
    target_message: Message,
    telegram_user,
    style: str,
    state: FSMContext,
    session: AsyncSession,
) -> None:
    lock = _get_user_lock(telegram_user.id)
    if lock.locked():
        await target_message.answer("⏳ Oldingi slaydingiz tayyorlanmoqda, biroz kuting.")
        return

    async with lock:
        data = await state.get_data()
        topic = str(data.get("topic") or "").strip()
        count = int(data.get("count") or 0)
        if not topic or not (3 <= count <= 20):
            await state.clear()
            await target_message.answer(
                "Ma'lumotlar topilmadi. Qaytadan boshlang.",
                reply_markup=main_menu_kb(),
            )
            return

        user = await upsert_user(
            session=session,
            telegram_id=telegram_user.id,
            fullname=telegram_user.full_name,
            username=telegram_user.username,
        )
        price: Decimal = await get_slide_price(session)
        deducted = await deduct_balance_atomic(session, user.id, price)
        if not deducted:
            await state.clear()
            await target_message.answer(
                "❗️ Balansingizda mablag' yetarli emas.",
                reply_markup=insufficient_balance_kb(),
            )
            return

        await state.clear()
        status_msg = await target_message.answer("⏳ Slayd tayyorlanmoqda, biroz kuting...")
        pptx_path: Path | None = None
        try:
            slide_json = await generate_slides_json(topic=topic, count=count)
            pptx_path = await asyncio.get_running_loop().run_in_executor(
                None,
                build_presentation,
                slide_json,
                topic,
                style,
            )
            await target_message.answer_document(
                document=FSInputFile(pptx_path, filename=f"{topic[:40]}.pptx"),
                caption=f"✅ Slayd tayyor!\n📌 Mavzu: {topic}\n📊 Slaydlar: {count} ta",
                reply_markup=main_menu_kb(),
            )
            await record_slide_payment(session, user.id, price)
        except GeminiError as exc:
            await refund_balance_atomic(session, user.id, price)
            await target_message.answer(
                f"❌ {exc}\n💰 Yechilgan {format_sum(price)} so'm balansingizga qaytarildi.",
                reply_markup=main_menu_kb(),
            )
        except Exception:
            await refund_balance_atomic(session, user.id, price)
            await target_message.answer(
                f"❌ Slayd yaratishda xatolik yuz berdi.\n💰 Yechilgan {format_sum(price)} so'm balansingizga qaytarildi.",
                reply_markup=main_menu_kb(),
            )
        finally:
            try:
                await status_msg.delete()
            except Exception:
                pass
            if pptx_path is not None:
                pptx_path.unlink(missing_ok=True)
