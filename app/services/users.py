from decimal import Decimal

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import Transaction, TransactionStatus, TransactionType, User


async def upsert_user(
    session: AsyncSession,
    telegram_id: int,
    fullname: str,
    username: str | None,
) -> User:
    result = await session.execute(select(User).where(User.telegram_id == telegram_id))
    user = result.scalar_one_or_none()
    if user is None:
        user = User(
            telegram_id=telegram_id,
            fullname=fullname,
            username=username,
        )
        session.add(user)
        await session.commit()
        await session.refresh(user)
        return user

    changed = False
    if user.fullname != fullname:
        user.fullname = fullname
        changed = True
    if user.username != username:
        user.username = username
        changed = True
    if changed:
        await session.commit()
        await session.refresh(user)
    return user


async def get_user_by_telegram_id(
    session: AsyncSession,
    telegram_id: int,
) -> User | None:
    result = await session.execute(select(User).where(User.telegram_id == telegram_id))
    return result.scalar_one_or_none()


async def deduct_balance_atomic(
    session: AsyncSession,
    user_id: int,
    amount: Decimal,
) -> bool:
    if amount <= 0:
        return True
    stmt = (
        update(User)
        .where(User.id == user_id, User.balance >= amount)
        .values(balance=User.balance - amount)
    )
    result = await session.execute(stmt)
    if result.rowcount == 0:
        return False
    await session.commit()
    return True


async def refund_balance_atomic(
    session: AsyncSession,
    user_id: int,
    amount: Decimal,
) -> None:
    if amount <= 0:
        return
    stmt = (
        update(User)
        .where(User.id == user_id)
        .values(balance=User.balance + amount)
    )
    await session.execute(stmt)
    await session.commit()


async def record_slide_payment(
    session: AsyncSession,
    user_id: int,
    amount: Decimal,
) -> Transaction:
    tx = Transaction(
        user_id=user_id,
        amount=-abs(amount),
        type=TransactionType.SLIDE_PAYMENT,
        status=TransactionStatus.APPROVED,
    )
    session.add(tx)
    await session.commit()
    await session.refresh(tx)
    return tx
