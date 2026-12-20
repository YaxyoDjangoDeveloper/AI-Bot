from datetime import datetime, timedelta, timezone
from decimal import Decimal
from zoneinfo import ZoneInfo

from aiogram import F, Router
from aiogram.types import Message
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import Transaction, TransactionStatus, TransactionType, User
from app.keyboards.reply import BTN_ADMIN_STATS
from app.utils.helpers import AdminFilter, format_sum

router = Router(name="admin_stats")
router.message.filter(AdminFilter())

TASHKENT_TZ = ZoneInfo("Asia/Tashkent")


@router.message(F.text == BTN_ADMIN_STATS)
async def btn_admin_stats(message: Message, session: AsyncSession) -> None:
    now_local = datetime.now(TASHKENT_TZ)
    today_start_utc = now_local.replace(hour=0, minute=0, second=0, microsecond=0).astimezone(timezone.utc)
    month_start_utc = now_local.replace(day=1, hour=0, minute=0, second=0, microsecond=0).astimezone(timezone.utc)

    total_users = await session.scalar(select(func.count(User.id))) or 0
    today_users = await session.scalar(
        select(func.count(User.id)).where(User.created_at >= today_start_utc)
    ) or 0
    month_users = await session.scalar(
        select(func.count(User.id)).where(User.created_at >= month_start_utc)
    ) or 0

    total_revenue = await session.scalar(
        select(func.coalesce(func.sum(Transaction.amount), 0)).where(
            Transaction.type == TransactionType.TOPUP,
            Transaction.status == TransactionStatus.APPROVED,
        )
    ) or Decimal("0")

    month_revenue = await session.scalar(
        select(func.coalesce(func.sum(Transaction.amount), 0)).where(
            Transaction.type == TransactionType.TOPUP,
            Transaction.status == TransactionStatus.APPROVED,
            Transaction.created_at >= month_start_utc,
        )
    ) or Decimal("0")

    today_revenue = await session.scalar(
        select(func.coalesce(func.sum(Transaction.amount), 0)).where(
            Transaction.type == TransactionType.TOPUP,
            Transaction.status == TransactionStatus.APPROVED,
            Transaction.created_at >= today_start_utc,
        )
    ) or Decimal("0")

    total_slides = await session.scalar(
        select(func.count(Transaction.id)).where(
            Transaction.type == TransactionType.SLIDE_PAYMENT,
            Transaction.status == TransactionStatus.APPROVED,
        )
    ) or 0

    today_slides = await session.scalar(
        select(func.count(Transaction.id)).where(
            Transaction.type == TransactionType.SLIDE_PAYMENT,
            Transaction.status == TransactionStatus.APPROVED,
            Transaction.created_at >= today_start_utc,
        )
    ) or 0

    text = (
        f"📊 <b>Bot statistikasi</b> (Asia/Tashkent)\n"
        f"🕒 Sana: {now_local.strftime('%d.%m.%Y %H:%M')}\n\n"
        f"👥 <b>Foydalanuvchilar:</b>\n"
        f"   • Jami: <b>{total_users}</b>\n"
        f"   • Bugun: <b>{today_users}</b>\n"
        f"   • Shu oy: <b>{month_users}</b>\n\n"
        f"💰 <b>Foyda (tasdiqlangan to'lovlar):</b>\n"
        f"   • Umumiy: <b>{format_sum(total_revenue)} so'm</b>\n"
        f"   • Shu oy: <b>{format_sum(month_revenue)} so'm</b>\n"
        f"   • Bugun: <b>{format_sum(today_revenue)} so'm</b>\n\n"
        f"🖼 <b>Yaratilgan slaydlar:</b>\n"
        f"   • Jami: <b>{total_slides}</b>\n"
        f"   • Bugun: <b>{today_slides}</b>"
    )
    await message.answer(text, parse_mode="HTML")
