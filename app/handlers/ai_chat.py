import random
import time

from aiogram import F, Router
from aiogram.enums import ChatAction
from aiogram.exceptions import TelegramAPIError, TelegramBadRequest
from aiogram.fsm.context import FSMContext
from aiogram.types import Message

from app.keyboards.reply import BTN_AI_CHAT, BTN_EXIT, exit_chat_kb, main_menu_kb
from app.services.gemini import GeminiError, stream_chat_with_gemini
from app.states.states import AiChatStates
from app.utils.helpers import split_text

router = Router(name="ai_chat")

MAX_HISTORY_MESSAGES = 10
DRAFT_UPDATE_INTERVAL = 0.12


@router.message(F.text == BTN_AI_CHAT)
async def btn_ai_chat(message: Message, state: FSMContext) -> None:
    await state.set_state(AiChatStates.chatting)
    await state.update_data(history=[])
    await message.answer(
        "🤖 <b>AI suhbat</b> boshlandi!\n"
        "Istalgan savolingizni yozing. Chiqish uchun <b>🔙 Chiqish</b> tugmasini bosing.",
        reply_markup=exit_chat_kb(),
        parse_mode="HTML",
    )


@router.message(AiChatStates.chatting, F.text == BTN_EXIT)
async def exit_ai_chat(message: Message, state: FSMContext) -> None:
    await state.clear()
    await message.answer(
        "🏠 AI suhbat yakunlandi. Asosiy menyu:",
        reply_markup=main_menu_kb(),
    )


@router.message(AiChatStates.chatting, F.text)
async def handle_ai_chat_message(message: Message, state: FSMContext) -> None:
    user_text = (message.text or "").strip()
    if not user_text:
        return

    if message.bot:
        await message.bot.send_chat_action(chat_id=message.chat.id, action=ChatAction.TYPING)

    data = await state.get_data()
    history: list[dict[str, str]] = list(data.get("history") or [])

    draft_id = random.randint(1, 2_000_000_000)
    full_reply = ""
    last_draft_sent = 0.0
    draft_supported = True

    try:
        async for chunk in stream_chat_with_gemini(history=history, user_message=user_text):
            full_reply += chunk
            now = time.monotonic()
            if (
                draft_supported
                and message.bot
                and full_reply.strip()
                and (now - last_draft_sent) >= DRAFT_UPDATE_INTERVAL
            ):
                try:
                    await message.bot.send_message_draft(
                        chat_id=message.chat.id,
                        draft_id=draft_id,
                        text=full_reply[:4096],
                        parse_mode=None,
                    )
                    last_draft_sent = now
                except TelegramAPIError:
                    draft_supported = False
    except GeminiError as exc:
        await message.answer(str(exc))
        return

    reply = full_reply.strip()
    if not reply:
        await message.answer("⚠️ AI javob bera olmadi.")
        return

    if draft_supported and message.bot:
        try:
            await message.bot.send_message_draft(
                chat_id=message.chat.id,
                draft_id=draft_id,
                text=reply[:4096],
                parse_mode=None,
            )
        except TelegramAPIError:
            pass

    updated_history = history + [
        {"role": "user", "text": user_text},
        {"role": "model", "text": reply},
    ]
    if len(updated_history) > MAX_HISTORY_MESSAGES:
        updated_history = updated_history[-MAX_HISTORY_MESSAGES:]
    await state.update_data(history=updated_history)

    for chunk in split_text(reply, max_length=4096):
        try:
            await message.answer(chunk, parse_mode="Markdown")
        except TelegramBadRequest:
            await message.answer(chunk, parse_mode=None)
