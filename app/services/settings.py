from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import Setting

SLIDE_PRICE_KEY = "slide_price"
DEFAULT_SLIDE_PRICE = Decimal("5000")


async def get_slide_price(session: AsyncSession) -> Decimal:
    result = await session.execute(select(Setting).where(Setting.key == SLIDE_PRICE_KEY))
    setting = result.scalar_one_or_none()
    if setting is None:
        return DEFAULT_SLIDE_PRICE
    try:
        return Decimal(setting.value)
    except Exception:
        return DEFAULT_SLIDE_PRICE


async def set_slide_price(session: AsyncSession, price: Decimal | int) -> Decimal:
    normalized = Decimal(price)
    if normalized < 0:
        raise ValueError("Narx manfiy bo'lishi mumkin emas")
    result = await session.execute(select(Setting).where(Setting.key == SLIDE_PRICE_KEY))
    setting = result.scalar_one_or_none()
    if setting is None:
        setting = Setting(key=SLIDE_PRICE_KEY, value=str(normalized))
        session.add(setting)
    else:
        setting.value = str(normalized)
    await session.commit()
    return normalized


async def ensure_default_settings(session: AsyncSession) -> None:
    result = await session.execute(select(Setting).where(Setting.key == SLIDE_PRICE_KEY))
    if result.scalar_one_or_none() is None:
        session.add(Setting(key=SLIDE_PRICE_KEY, value=str(DEFAULT_SLIDE_PRICE)))
        await session.commit()
