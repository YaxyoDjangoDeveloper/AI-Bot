from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

from app.db.models import Channel
from app.utils.helpers import format_channel_url


def subscription_kb(channels: list[Channel]) -> InlineKeyboardMarkup:
    rows: list[list[InlineKeyboardButton]] = []
    for ch in channels:
        url = format_channel_url(ch.username, ch.invite_link)
        if url:
            rows.append([InlineKeyboardButton(text=f"📢 {ch.title}", url=url)])
    rows.append([InlineKeyboardButton(text="✅ Tekshirish", callback_data="sub:check")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def slide_count_kb() -> InlineKeyboardMarkup:
    counts = [5, 8, 10, 12, 15, 20]
    row1 = [
        InlineKeyboardButton(text=f"{c} ta", callback_data=f"slide_count:{c}")
        for c in counts[:3]
    ]
    row2 = [
        InlineKeyboardButton(text=f"{c} ta", callback_data=f"slide_count:{c}")
        for c in counts[3:]
    ]
    return InlineKeyboardMarkup(inline_keyboard=[row1, row2])


def slide_style_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="🌌 Executive Navy", callback_data="slide_style:navy"),
                InlineKeyboardButton(text="🌿 Emerald Tech", callback_data="slide_style:emerald"),
            ],
            [
                InlineKeyboardButton(text="👑 Royal Purple", callback_data="slide_style:royal"),
                InlineKeyboardButton(text="🔥 Warm Sunset", callback_data="slide_style:sunset"),
            ],
            [
                InlineKeyboardButton(text="🤍 Minimalist", callback_data="slide_style:minimal"),
                InlineKeyboardButton(text="🎲 Avtomatik", callback_data="slide_style:auto"),
            ],
        ]
    )


def balance_menu_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="➕ Balansni to'ldirish", callback_data="balance:topup"),
                InlineKeyboardButton(text="📜 Tarix", callback_data="balance:history"),
            ]
        ]
    )


def insufficient_balance_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="➕ Balansni to'ldirish", callback_data="balance:topup")]
        ]
    )


def topup_review_kb(tx_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="✅ Tasdiqlash", callback_data=f"topup:approve:{tx_id}"),
                InlineKeyboardButton(text="❌ Rad etish", callback_data=f"topup:reject:{tx_id}"),
            ]
        ]
    )


def admin_channels_kb(channels: list[Channel]) -> InlineKeyboardMarkup:
    rows: list[list[InlineKeyboardButton]] = []
    for ch in channels:
        rows.append(
            [
                InlineKeyboardButton(
                    text=f"🗑 {ch.title}",
                    callback_data=f"admin:del_channel:{ch.id}",
                )
            ]
        )
    rows.append(
        [InlineKeyboardButton(text="➕ Kanal qo'shish", callback_data="admin:add_channel")]
    )
    return InlineKeyboardMarkup(inline_keyboard=rows)


def broadcast_confirm_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="✅ Yuborish", callback_data="broadcast:send"),
                InlineKeyboardButton(text="❌ Bekor qilish", callback_data="broadcast:cancel"),
            ]
        ]
    )
