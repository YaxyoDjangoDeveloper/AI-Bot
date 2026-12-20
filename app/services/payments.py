from decimal import Decimal

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import joinedload

from app.db.models import Transaction, TransactionStatus, TransactionType, User


async def create_topup_transaction(
    session: AsyncSession,
    user_id: int,
    amount: Decimal,
    check_file_id: str,
) -> Transaction:
    tx = Transaction(
        user_id=user_id,
        amount=amount,
        type=TransactionType.TOPUP,
        status=TransactionStatus.PENDING,
        check_file_id=check_file_id,
    )
    session.add(tx)
    await session.commit()
    await session.refresh(tx)
    return tx


async def get_user_transactions(
    session: AsyncSession,
    user_id: int,
    limit: int = 10,
) -> list[Transaction]:
    stmt = (
        select(Transaction)
        .where(Transaction.user_id == user_id)
        .order_by(Transaction.created_at.desc(), Transaction.id.desc())
        .limit(limit)
    )
    result = await session.execute(stmt)
    return list(result.scalars().all())


async def process_topup_decision(
    session: AsyncSession,
    tx_id: int,
    approve: bool,
) -> tuple[bool, Transaction | None]:
    new_status = TransactionStatus.APPROVED if approve else TransactionStatus.REJECTED

    stmt = (
        update(Transaction)
        .where(
            Transaction.id == tx_id,
            Transaction.type == TransactionType.TOPUP,
            Transaction.status == TransactionStatus.PENDING,
        )
        .values(status=new_status)
    )
    res = await session.execute(stmt)
    if res.rowcount == 0:
        return False, None

    tx_res = await session.execute(
        select(Transaction)
        .options(joinedload(Transaction.user))
        .where(Transaction.id == tx_id)
    )
    tx = tx_res.scalar_one_or_none()
    if tx is None:
        await session.rollback()
        return False, None

    if approve:
        await session.execute(
            update(User)
            .where(User.id == tx.user_id)
            .values(balance=User.balance + tx.amount)
        )

    await session.commit()
    await session.refresh(tx)
    return True, tx
