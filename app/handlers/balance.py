from decimal import Decimal

from aiogram import F, Router
from aiogram.exceptions import TelegramAPIError
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.db.models import TransactionStatus, TransactionType
from app.keyboards.inline import balance_menu_kb, topup_review_kb
from app.keyboards.reply import BTN_BALANCE, back_kb, main_menu_kb
from app.services.payments import (
    create_topup_transaction,
    get_user_transactions,
    process_topup_decision,
)
from app.services.users import upsert_user
from app.states.states import TopUpStates
from app.utils.helpers import format_sum, is_admin

router = Router(name="balance")

MIN_TOPUP_AMOUNT = Decimal("1000")

_TYPE_LABELS = {
    TransactionType.TOPUP: "➕ To'ldirish",
    TransactionType.SLIDE_PAYMENT: "🖼 Slayd to'lovi",
    TransactionType.ADMIN_ADJUST: "🛠 Admin tuzatish",
}

_STATUS_LABELS = {
    TransactionStatus.PENDING: "⏳ Kutilmoqda",
    TransactionStatus.APPROVED: "✅ Tasdiqlangan",
    TransactionStatus.REJECTED: "❌ Rad etilgan",
}


@router.message(F.text == BTN_BALANCE)
async def btn_balance(message: Message, state: FSMContext, session: AsyncSession) -> None:
    await state.clear()
    if message.from_user is None:
        return
    user = await upsert_user(
        session=session,
        telegram_id=message.from_user.id,
        fullname=message.from_user.full_name,
        username=message.from_user.username,
    )
    await message.answer(
        f"💰 <b>Sizning balansingiz:</b> {format_sum(user.balance)} so'm",
        reply_markup=balance_menu_kb(),
        parse_mode="HTML",
    )


@router.callback_query(F.data == "balance:topup")
async def cb_balance_topup(callback: CallbackQuery, state: FSMContext) -> None:
    await state.set_state(TopUpStates.amount)
    await callback.answer()
    if callback.message:
        await callback.message.answer(
            f"💳 <b>Balansni to'ldirish</b>\n\n"
            f"Karta raqami: <code>{settings.CARD_NUMBER}</code>\n"
            f"Karta egasi: <b>{settings.CARD_OWNER}</b>\n\n"
            f"To'lov summasini so'mda kiriting (minimal {format_sum(MIN_TOPUP_AMOUNT)} so'm):",
            reply_markup=back_kb(),
            parse_mode="HTML",
        )


@router.message(TopUpStates.amount)
async def process_topup_amount(message: Message, state: FSMContext) -> None:
    raw = (message.text or "").replace(" ", "").replace(",", "").strip()
    if not raw.isdigit():
        await message.answer("❗️ Faqat musbat butun son kiriting (masalan: 10000):")
        return

    amount = Decimal(raw)
    if amount < MIN_TOPUP_AMOUNT:
        await message.answer(
            f"❗️ Minimal to'ldirish summasi {format_sum(MIN_TOPUP_AMOUNT)} so'm. Qayta kiriting:"
        )
        return

    await state.update_data(amount=str(amount))
    await state.set_state(TopUpStates.check_photo)
    await message.answer(
        f"📸 Endi <b>{format_sum(amount)} so'm</b> to'lov qilingan <b>chek rasmini</b> yuboring:",
        reply_markup=back_kb(),
        parse_mode="HTML",
    )


@router.message(TopUpStates.check_photo, ~F.photo)
async def reject_non_photo_check(message: Message) -> None:
    await message.answer("❗️ Iltimos, faqat to'lov chekining <b>rasmini</b> yuboring:", parse_mode="HTML")


@router.message(TopUpStates.check_photo, F.photo)
async def process_topup_photo(
    message: Message,
    state: FSMContext,
    session: AsyncSession,
) -> None:
    if message.from_user is None or not message.photo:
        return

    data = await state.get_data()
    amount = Decimal(str(data.get("amount", "0")))
    if amount < MIN_TOPUP_AMOUNT:
        await state.clear()
        await message.answer("Xatolik: summa topilmadi. Qaytadan urinib ko'ring.", reply_markup=main_menu_kb())
        return

    user = await upsert_user(
        session=session,
        telegram_id=message.from_user.id,
        fullname=message.from_user.full_name,
        username=message.from_user.username,
    )
    photo_file_id = message.photo[-1].file_id
    tx = await create_topup_transaction(
        session=session,
        user_id=user.id,
        amount=amount,
        check_file_id=photo_file_id,
    )
    await state.clear()

    if settings.PAYMENT_GROUP_ID and message.bot:
        username_str = f"@{user.username}" if user.username else "yo'q"
        caption = (
            f"💳 <b>Yangi to'lov cheki</b>\n\n"
            f"👤 Foydalanuvchi: <b>{user.fullname}</b>\n"
            f"🔗 Username: {username_str}\n"
            f"🆔 Telegram ID: <code>{user.telegram_id}</code>\n"
            f"💵 Summa: <b>{format_sum(amount)} so'm</b>\n"
            f"🧾 Tranzaksiya ID: <code>#{tx.id}</code>"
        )
        try:
            await message.bot.send_photo(
                chat_id=settings.PAYMENT_GROUP_ID,
                photo=photo_file_id,
                caption=caption,
                reply_markup=topup_review_kb(tx.id),
                parse_mode="HTML",
            )
        except TelegramAPIError:
            await message.answer(
                "⚠️ Chekingiz saqlandi, lekin admin guruhiga yuborishda muammo bo'ldi. "
                "Administrator bilan bog'laning.",
                reply_markup=main_menu_kb(),
            )
            return

    await message.answer(
        f"✅ Chekingiz qabul qilindi (<b>#{tx.id}</b>).\n"
        f"Admin tasdiqlagach balansingizga <b>{format_sum(amount)} so'm</b> qo'shiladi.",
        reply_markup=main_menu_kb(),
        parse_mode="HTML",
    )


@router.callback_query(F.data == "balance:history")
async def cb_balance_history(callback: CallbackQuery, session: AsyncSession) -> None:
    user = await upsert_user(
        session=session,
        telegram_id=callback.from_user.id,
        fullname=callback.from_user.full_name,
        username=callback.from_user.username,
    )
    txs = await get_user_transactions(session, user.id, limit=10)
    await callback.answer()
    if not callback.message:
        return

    if not txs:
        await callback.message.answer("📜 Hozircha tranzaksiyalar tarixi bo'sh.")
        return

    lines = ["📜 <b>Oxirgi 10 ta tranzaksiya:</b>\n"]
    for tx in txs:
        t_label = _TYPE_LABELS.get(tx.type, tx.type.value)
        s_label = _STATUS_LABELS.get(tx.status, tx.status.value)
        sign = "+" if tx.amount > 0 else ""
        date_str = tx.created_at.strftime("%d.%m.%Y %H:%M")
        lines.append(
            f"• <b>#{tx.id}</b> | {t_label} | {sign}{format_sum(tx.amount)} so'm | {s_label} ({date_str})"
        )
    await callback.message.answer("\n".join(lines), parse_mode="HTML")


@router.callback_query(F.data.startswith("topup:approve:") | F.data.startswith("topup:reject:"))
async def cb_topup_review(callback: CallbackQuery, session: AsyncSession) -> None:
    if not is_admin(callback.from_user.id):
        await callback.answer("⛔️ Faqat adminlar tasdiqlashi mumkin!", show_alert=True)
        return

    parts = callback.data.split(":")
    action = parts[1]
    tx_id = int(parts[2])
    approve = action == "approve"

    ok, tx = await process_topup_decision(session, tx_id=tx_id, approve=approve)
    if not ok or tx is None:
        await callback.answer("⚠️ Bu tranzaksiya allaqachon ko'rib chiqilgan!", show_alert=True)
        return

    admin_tag = f"@{callback.from_user.username}" if callback.from_user.username else callback.from_user.full_name
    status_line = f"✅ Tasdiqlandi — {admin_tag}" if approve else f"❌ Rad etildi — {admin_tag}"

    if callback.message:
        old_caption = callback.message.caption or ""
        new_caption = f"{old_caption}\n\n<b>{status_line}</b>"
        try:
            await callback.message.edit_caption(caption=new_caption, reply_markup=None, parse_mode="HTML")
        except TelegramAPIError:
            try:
                await callback.message.edit_reply_markup(reply_markup=None)
            except TelegramAPIError:
                pass

    if callback.bot and tx.user:
        try:
            if approve:
                await callback.bot.send_message(
                    chat_id=tx.user.telegram_id,
                    text=(
                        f"✅ To'lovingiz tasdiqlandi! (<b>#{tx.id}</b>)\n"
                        f"💰 Balansingizga <b>{format_sum(tx.amount)} so'm</b> qo'shildi."
                    ),
                    parse_mode="HTML",
                )
            else:
                await callback.bot.send_message(
                    chat_id=tx.user.telegram_id,
                    text=(
                        f"❌ To'lov chekingiz rad etildi (<b>#{tx.id}</b>).\n"
                        f"Muammo bo'lsa administratorga murojaat qiling."
                    ),
                    parse_mode="HTML",
                )
        except TelegramAPIError:
            pass

    await callback.answer(status_line, show_alert=False)
