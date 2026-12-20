import logging
import time
from collections.abc import Awaitable, Callable
from typing import Any

from aiogram import BaseMiddleware, Bot
from aiogram.enums import ChatMemberStatus, ChatType
from aiogram.exceptions import TelegramAPIError
from aiogram.types import CallbackQuery, Message, TelegramObject
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import Channel
from app.keyboards.inline import subscription_kb
from app.utils.helpers import is_admin

logger = logging.getLogger(__name__)

_SUBSCRIBED_STATUSES = {
    ChatMemberStatus.MEMBER,
    ChatMemberStatus.ADMINISTRATOR,
    ChatMemberStatus.CREATOR,
}

_channels_cache: list[Channel] = []
_channels_cache_expires_at: float = 0.0
_CACHE_TTL_SECONDS = 60.0


def invalidate_channels_cache() -> None:
    global _channels_cache_expires_at
    _channels_cache_expires_at = 0.0


async def get_cached_channels(session: AsyncSession) -> list[Channel]:
    global _channels_cache, _channels_cache_expires_at
    now = time.monotonic()
    if now < _channels_cache_expires_at:
        return _channels_cache

    result = await session.execute(select(Channel).order_by(Channel.id))
    _channels_cache = list(result.scalars().all())
    _channels_cache_expires_at = now + _CACHE_TTL_SECONDS
    return _channels_cache


async def get_unsubscribed_channels(
    bot: Bot,
    user_id: int,
    channels: list[Channel],
) -> list[Channel]:
    missing: list[Channel] = []
    for channel in channels:
        try:
            member = await bot.get_chat_member(chat_id=channel.channel_id, user_id=user_id)
            if member.status not in _SUBSCRIBED_STATUSES:
                missing.append(channel)
        except TelegramAPIError as exc:
            logger.warning(
                "Kanal a'zoligini tekshirib bo'lmadi (channel_id=%s, title=%s): %s",
                channel.channel_id,
                channel.title,
                exc,
            )
    return missing


class SubscriptionMiddleware(BaseMiddleware):
    async def __call__(
        self,
        handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: dict[str, Any],
    ) -> Any:
        user = getattr(event, "from_user", None)
        if user is None or is_admin(user.id):
            return await handler(event, data)

        chat = None
        if isinstance(event, Message):
            chat = event.chat
        elif isinstance(event, CallbackQuery) and event.message is not None:
            chat = event.message.chat

        if chat is not None and chat.type != ChatType.PRIVATE:
            return await handler(event, data)

        session: AsyncSession | None = data.get("session")
        bot: Bot | None = data.get("bot")
        if session is None or bot is None:
            return await handler(event, data)

        channels = await get_cached_channels(session)
        if not channels:
            return await handler(event, data)

        missing = await get_unsubscribed_channels(bot, user.id, channels)
        if not missing:
            return await handler(event, data)

        text = (
            "❗️ Botdan foydalanish uchun quyidagi kanallarga obuna bo'ling "
            "va <b>✅ Tekshirish</b> tugmasini bosing:"
        )
        kb = subscription_kb(missing)

        if isinstance(event, CallbackQuery):
            if event.data == "sub:check":
                await event.answer("❌ Hali barcha kanallarga obuna bo'lmadingiz.", show_alert=True)
                if event.message:
                    try:
                        await event.message.edit_reply_markup(reply_markup=kb)
                    except TelegramAPIError:
                        pass
            else:
                await event.answer("Avval kanallarga obuna bo'ling.", show_alert=True)
                if event.message:
                    await event.message.answer(text, reply_markup=kb, parse_mode="HTML")
            return None

        if isinstance(event, Message):
            await event.answer(text, reply_markup=kb, parse_mode="HTML")
            return None

        return await handler(event, data)
