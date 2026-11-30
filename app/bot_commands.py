from aiogram.types import BotCommand, BotCommandScopeChat
from app.config import settings


def commands_for(language="ru", *, admin=False):
    en = language == "en"
    entries = [("start", "Main menu" if en else "Главное меню"),
               ("menu", "Open menu" if en else "Открыть меню"),
               ("paypal", "Request PayPal" if en else "Запросить PayPal"),
               ("support", "Support" if en else "Поддержка"),
               ("language", "Language / Язык")]
    if admin:
        entries += [("admin", "Admin panel" if en else "Админ-панель"),
                    ("user", "Find user by ID or @username" if en else "Найти пользователя по ID или @username")]
    return [BotCommand(command=command, description=description) for command, description in entries]


async def set_user_commands(bot, user_id, language):
    await bot.set_my_commands(commands_for(language, admin=user_id in settings.admin_ids),
                              scope=BotCommandScopeChat(chat_id=user_id), request_timeout=5)
