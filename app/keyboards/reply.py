from aiogram.types import KeyboardButton, ReplyKeyboardMarkup

BTN_SLIDES = "🖼 Slayd yaratish"
BTN_AI_CHAT = "🤖 AI suhbat"
BTN_DOWNLOAD = "📥 Video yuklash"
BTN_BALANCE = "💰 Balans"

BTN_BACK = "🔙 Orqaga"
BTN_EXIT = "🔙 Chiqish"

BTN_ADMIN_CHANNELS = "📢 Majburiy obuna"
BTN_ADMIN_PRICE = "💵 Slayd narxi"
BTN_ADMIN_STATS = "📊 Statistika"
BTN_ADMIN_BROADCAST = "📨 Reklama yuborish"


def main_menu_kb() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text=BTN_SLIDES), KeyboardButton(text=BTN_AI_CHAT)],
            [KeyboardButton(text=BTN_DOWNLOAD), KeyboardButton(text=BTN_BALANCE)],
        ],
        resize_keyboard=True,
    )


def back_kb() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[[KeyboardButton(text=BTN_BACK)]],
        resize_keyboard=True,
    )


def exit_chat_kb() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[[KeyboardButton(text=BTN_EXIT)]],
        resize_keyboard=True,
    )


def admin_menu_kb() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text=BTN_ADMIN_CHANNELS), KeyboardButton(text=BTN_ADMIN_PRICE)],
            [KeyboardButton(text=BTN_ADMIN_STATS), KeyboardButton(text=BTN_ADMIN_BROADCAST)],
            [KeyboardButton(text=BTN_EXIT)],
        ],
        resize_keyboard=True,
    )
