from aiogram import F, Router
from aiogram.enums import ChatMemberStatus, ChatType
from aiogram.exceptions import TelegramAPIError
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import Channel
from app.keyboards.inline import admin_channels_kb
from app.keyboards.reply import BTN_ADMIN_CHANNELS, admin_menu_kb, back_kb
from app.middlewares.subscription import invalidate_channels_cache
from app.states.states import AdminChannelStates
from app.utils.helpers import AdminFilter

router = Router(name="admin_channels")
router.message.filter(AdminFilter())
router.callback_query.filter(AdminFilter())


async def _render_channels_text(session: AsyncSession) -> tuple[str, list[Channel]]:
    result = await session.execute(select(Channel).order_by(Channel.id))
    channels = list(result.scalars().all())
    if not channels:
        return "📢 <b>Majburiy obuna kanallari</b>\n\nHozircha kanallar qo'shilmagan.", channels
    lines = ["📢 <b>Majburiy obuna kanallari:</b>\n"]
    for idx, ch in enumerate(channels, start=1):
        uname = f"@{ch.username}" if ch.username else f"ID: <code>{ch.channel_id}</code>"
        lines.append(f"{idx}. <b>{ch.title}</b> ({uname})")
    lines.append("\nO'chirish uchun kanal tugmasini bosing:")
    return "\n".join(lines), channels


@router.message(F.text == BTN_ADMIN_CHANNELS)
async def btn_admin_channels(message: Message, state: FSMContext, session: AsyncSession) -> None:
    await state.clear()
    text, channels = await _render_channels_text(session)
    await message.answer(text, reply_markup=admin_channels_kb(channels), parse_mode="HTML")


@router.callback_query(F.data == "admin:add_channel")
async def cb_add_channel(callback: CallbackQuery, state: FSMContext) -> None:
    await state.set_state(AdminChannelStates.add_channel)
    await callback.answer()
    if callback.message:
        await callback.message.answer(
            "➕ Kanal qo'shish uchun kanal <b>@username</b>, <b>ID</b> sini yuboring "
            "yoki kanaldan biror xabarni <b>forward</b> qiling.\n\n"
            "⚠️ Bot o'sha kanalda <b>admin</b> bo'lishi shart!",
            reply_markup=back_kb(),
            parse_mode="HTML",
        )


@router.message(AdminChannelStates.add_channel)
async def process_add_channel(
    message: Message,
    state: FSMContext,
    session: AsyncSession,
) -> None:
    if message.bot is None:
        return

    chat_identifier: int | str | None = None
    if message.forward_from_chat is not None:
        chat_identifier = message.forward_from_chat.id
    elif message.text:
        raw = message.text.strip()
        if raw.startswith("https://t.me/"):
            raw = "@" + raw.removeprefix("https://t.me/").split("/")[0]
        if raw.lstrip("-").isdigit():
            chat_identifier = int(raw)
        elif raw.startswith("@"):
            chat_identifier = raw
        else:
            chat_identifier = f"@{raw}"

    if chat_identifier is None:
        await message.answer("❗️ Kanal username, ID yuboring yoki xabar forward qiling:")
        return

    try:
        chat = await message.bot.get_chat(chat_identifier)
    except TelegramAPIError:
        await message.answer("❌ Kanal topilmadi. Bot kanalga qo'shilgani va username to'g'riligini tekshiring.")
        return

    if chat.type not in (ChatType.CHANNEL, ChatType.SUPERGROUP):
        await message.answer("❗️ Faqat kanal yoki superguruh qo'shish mumkin.")
        return

    try:
        me = await message.bot.me()
        bot_member = await message.bot.get_chat_member(chat.id, me.id)
        if bot_member.status not in (ChatMemberStatus.ADMINISTRATOR, ChatMemberStatus.CREATOR):
            await message.answer("❌ Bot bu kanalda admin emas. Avval botni admin qiling.")
            return
    except TelegramAPIError:
        await message.answer("❌ Botning kanal huquqlarini tekshirib bo'lmadi. Bot admin ekanligiga ishonch hosil qiling.")
        return

    existing = await session.execute(select(Channel).where(Channel.channel_id == chat.id))
    if existing.scalar_one_or_none() is not None:
        await state.clear()
        await message.answer("⚠️ Bu kanal allaqachon qo'shilgan.", reply_markup=admin_menu_kb())
        return

    invite_link = chat.invite_link
    if not invite_link and not chat.username:
        try:
            invite_link = await message.bot.export_chat_invite_link(chat.id)
        except TelegramAPIError:
            invite_link = None

    channel = Channel(
        channel_id=chat.id,
        title=chat.title or str(chat.id),
        username=chat.username,
        invite_link=invite_link,
    )
    session.add(channel)
    await session.commit()
    invalidate_channels_cache()
    await state.clear()

    await message.answer(
        f"✅ Kanal qo'shildi: <b>{channel.title}</b>",
        reply_markup=admin_menu_kb(),
        parse_mode="HTML",
    )


@router.callback_query(F.data.startswith("admin:del_channel:"))
async def cb_del_channel(callback: CallbackQuery, session: AsyncSession) -> None:
    db_id = int(callback.data.split(":")[2])
    result = await session.execute(select(Channel).where(Channel.id == db_id))
    channel = result.scalar_one_or_none()
    if channel is None:
        await callback.answer("Kanal topilmadi.", show_alert=True)
        return

    title = channel.title
    await session.delete(channel)
    await session.commit()
    invalidate_channels_cache()

    await callback.answer(f"🗑 {title} o'chirildi")
    if callback.message:
        text, channels = await _render_channels_text(session)
        await callback.message.edit_text(text, reply_markup=admin_channels_kb(channels), parse_mode="HTML")
