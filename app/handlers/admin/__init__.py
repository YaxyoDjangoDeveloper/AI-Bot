from aiogram import Router

from app.handlers.admin import broadcast, channels, panel, price, stats

admin_router = Router(name="admin")
admin_router.include_routers(
    panel.router,
    channels.router,
    price.router,
    stats.router,
    broadcast.router,
)
