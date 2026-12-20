import asyncio
import logging
from logging.handlers import RotatingFileHandler
from pathlib import Path

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.types import ErrorEvent

from app.config import settings
from app.db.base import Base
import app.db.models
from app.db.session import async_session_factory, engine
from app.handlers import ai_chat, balance, downloader, slides, start
from app.handlers.admin import admin_router
from app.middlewares.db import DbSessionMiddleware
from app.middlewares.subscription import SubscriptionMiddleware
from app.middlewares.throttling import ThrottlingMiddleware
from app.services.settings import ensure_default_settings


class SecretRedactingFilter(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        msg = record.getMessage()
        for secret in (settings.BOT_TOKEN, settings.GEMINI_API_KEY):
            if secret and secret in msg:
                record.msg = msg.replace(secret, "***REDACTED***")
                record.args = ()
        return True


def setup_logging() -> None:
    log_dir = Path("logs")
    log_dir.mkdir(exist_ok=True)

    formatter = logging.Formatter(
        fmt="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    redact_filter = SecretRedactingFilter()

    console_handler = logging.StreamHandler()
    console_handler.setFormatter(formatter)
    console_handler.addFilter(redact_filter)

    file_handler = RotatingFileHandler(
        log_dir / "bot.log",
        maxBytes=5 * 1024 * 1024,
        backupCount=5,
        encoding="utf-8",
    )
    file_handler.setFormatter(formatter)
    file_handler.addFilter(redact_filter)

    root_logger = logging.getLogger()
    root_logger.setLevel(logging.INFO)
    root_logger.handlers.clear()
    root_logger.addHandler(console_handler)
    root_logger.addHandler(file_handler)

    logging.getLogger("httpx").setLevel(logging.WARNING)
    logging.getLogger("httpcore").setLevel(logging.WARNING)
    logging.getLogger("aiohttp.access").setLevel(logging.WARNING)


async def on_error(event: ErrorEvent) -> None:
    logging.getLogger("bot.errors").exception(
        "Kutilmagan xatolik yuz berdi: %s",
        event.exception,
    )
    update = event.update
    try:
        if update.message is not None:
            await update.message.answer("❌ Xatolik yuz berdi. Keyinroq qayta urinib ko'ring.")
        elif update.callback_query is not None:
            await update.callback_query.answer("❌ Xatolik yuz berdi.", show_alert=True)
    except Exception:
        pass


async def main() -> None:
    setup_logging()
    logger = logging.getLogger(__name__)

    if not settings.BOT_TOKEN:
        raise RuntimeError("BOT_TOKEN .env faylida ko'rsatilmagan!")

    settings.DOWNLOAD_DIR.mkdir(parents=True, exist_ok=True)

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    async with async_session_factory() as session:
        await ensure_default_settings(session)

    bot = Bot(
        token=settings.BOT_TOKEN,
        default=DefaultBotProperties(parse_mode=ParseMode.HTML),
    )
    dp = Dispatcher(storage=MemoryStorage())

    dp.errors.register(on_error)

    dp.message.middleware(ThrottlingMiddleware(rate_limit=0.5))
    dp.callback_query.middleware(ThrottlingMiddleware(rate_limit=0.5))

    dp.message.middleware(DbSessionMiddleware(async_session_factory))
    dp.callback_query.middleware(DbSessionMiddleware(async_session_factory))

    dp.message.middleware(SubscriptionMiddleware())
    dp.callback_query.middleware(SubscriptionMiddleware())

    dp.include_routers(
        start.router,
        admin_router,
        slides.router,
        ai_chat.router,
        balance.router,
        downloader.router,
    )

    logger.info("Bot ishga tushmoqda...")
    try:
        await bot.delete_webhook(drop_pending_updates=True)
        await dp.start_polling(bot)
    finally:
        await bot.session.close()
        await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())
