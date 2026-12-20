from decimal import Decimal
from typing import Iterable

from aiogram.filters import BaseFilter
from aiogram.types import CallbackQuery, Message, TelegramObject

from app.config import settings


def format_sum(amount: Decimal | int | float) -> str:
    value = int(Decimal(amount))
    return f"{value:,}".replace(",", " ")


def split_text(text: str, max_length: int = 4096) -> list[str]:
    if len(text) <= max_length:
        return [text]
    chunks: list[str] = []
    remaining = text
    while len(remaining) > max_length:
        split_at = remaining.rfind("\n", 0, max_length)
        if split_at <= 0:
            split_at = remaining.rfind(" ", 0, max_length)
        if split_at <= 0:
            split_at = max_length
        chunks.append(remaining[:split_at].rstrip())
        remaining = remaining[split_at:].lstrip()
    if remaining:
        chunks.append(remaining)
    return chunks


def is_admin(user_id: int | None) -> bool:
    return user_id is not None and user_id in settings.ADMIN_IDS


class AdminFilter(BaseFilter):
    async def __call__(self, event: TelegramObject) -> bool:
        user = getattr(event, "from_user", None)
        if user is None and isinstance(event, (Message, CallbackQuery)):
            user = event.from_user
        return is_admin(user.id if user else None)


def format_channel_url(username: str | None, invite_link: str | None) -> str | None:
    if invite_link:
        return invite_link
    if username:
        clean = username.lstrip("@")
        return f"https://t.me/{clean}"
    return None


def chunked(items: Iterable, size: int) -> list[list]:
    batch: list = []
    result: list[list] = []
    for item in items:
        batch.append(item)
        if len(batch) == size:
            result.append(batch)
            batch = []
    if batch:
        result.append(batch)
    return result
