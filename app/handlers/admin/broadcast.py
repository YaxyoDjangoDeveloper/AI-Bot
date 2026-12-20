import asyncio
import logging

from aiogram import Bot, F, Router
from aiogram.exceptions import TelegramAPIError, TelegramForbiddenError, TelegramRetryAfter
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import User
from app.db.session import async_session_factory
from app.keyboards.inline import broadcast_confirm_kb
from app.keyboards.reply import BTN_ADMIN_BROADCAST, admin_menu_kb, back_kb
from app.states.states import AdminBroadcastStates
from app.utils.helpers import AdminFilter

logger = logging.getLogger(__name__)

router = Router(name="admin_broadcast")
router.message.filter(AdminFilter())
router.callback_query.filter(AdminFilter())


@router.message(F.text == BTN_ADMIN_BROADCAST)
async def btn_admin_broadcast(message: Message, state: FSMContext) -> None:
    await state.set_state(AdminBroadcastStates.message)
    await message.answer(
        "📨 Barcha foydalanuvchilarga yuboriladigan xabarni yuboring "
        "(matn, rasm yoki video):",
        reply_markup=back_kb(),
    )


@router.message(AdminBroadcastStates.message)
async def preview_broadcast(message: Message, state: FSMContext) -> None:
    await state.update_data(
        from_chat_id=message.chat.id,
        message_id=message.message_id,
    )
    await state.set_state(AdminBroadcastStates.confirm)
    await message.copy_to(chat_id=message.chat.id)
    await message.answer(
        "👆 Yuqoridagi xabar barcha foydalanuvchilarga yuborilsinmi?",
        reply_markup=broadcast_confirm_kb(),
    )


@router.callback_query(AdminBroadcastStates.confirm, F.data == "broadcast:cancel")
async def cb_broadcast_cancel(callback: CallbackQuery, state: FSMContext) -> None:
    await state.clear()
    await callback.answer("Bekor qilindi")
    if callback.message:
        await callback.message.edit_text("❌ Reklama yuborish bekor qilindi.")
        await callback.message.answer("🛠 Admin panel:", reply_markup=admin_menu_kb())


@router.callback_query(AdminBroadcastStates.confirm, F.data == "broadcast:send")
async def cb_broadcast_send(callback: CallbackQuery, state: FSMContext) -> None:
    data = await state.get_data()
    from_chat_id = data.get("from_chat_id")
    message_id = data.get("message_id")
    await state.clear()
    await callback.answer("Yuborish boshlandi!")

    if callback.message:
        await callback.message.edit_text("🚀 Reklama fonda yuborilmoqda...")
        await callback.message.answer("🛠 Admin panel:", reply_markup=admin_menu_kb())

    if callback.bot and from_chat_id and message_id:
        asyncio.create_task(
            _run_broadcast(
                bot=callback.bot,
                admin_chat_id=callback.from_user.id,
                from_chat_id=int(from_chat_id),
                message_id=int(message_id),
            )
        )


async def _run_broadcast(
    bot: Bot,
    admin_chat_id: int,
    from_chat_id: int,
    message_id: int,
) -> None:
    async with async_session_factory() as session:
        result = await session.execute(select(User.telegram_id))
        user_ids = list(result.scalars().all())

    sent = 0
    failed = 0
    for uid in user_ids:
        try:
            await bot.copy_message(
                chat_id=uid,
                from_chat_id=from_chat_id,
                message_id=message_id,
            )
            sent += 1
        except TelegramRetryAfter as exc:
            await asyncio.sleep(exc.retry_after + 0.5)
            try:
                await bot.copy_message(
                    chat_id=uid,
                    from_chat_id=from_chat_id,
                    message_id=message_id,
                )
                sent += 1
            except TelegramAPIError:
                failed += 1
        except TelegramForbiddenError:
            failed += 1
        except TelegramAPIError as exc:
            logger.warning("Broadcast xatosi (user=%s): %s", uid, exc)
            failed += 1

        await asyncio.sleep(0.05)

    try:
        await bot.send_message(
            chat_id=admin_chat_id,
            text=(
                f"✅ <b>Reklama yakunlandi!</b>\n\n"
                f"📤 Yuborildi: <b>{sent}</b>\n"
                f"🚫 Yuborilmadi (bloklagan/xato): <b>{failed}</b>"
            ),
            parse_mode="HTML",
        )
    except TelegramAPIError:
        pass
