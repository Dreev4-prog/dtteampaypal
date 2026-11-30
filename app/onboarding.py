"""Manual approval -> explicit language choice -> verified channel membership."""
import asyncio
import time
from weakref import WeakValueDictionary
from collections import OrderedDict

from aiogram import BaseMiddleware
from aiogram.exceptions import TelegramAPIError
from aiogram.types import CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup, Message

from app import db

VERSION = 1
_checks = OrderedDict()
_check_locks = WeakValueDictionary()


async def configuration():
    config = await db.get_app_settings({"dt_subscription_required": "0",
        "dt_subscription_channel": "", "dt_subscription_invite": ""})
    if config["dt_subscription_required"] != "1":
        return None
    channel = config["dt_subscription_channel"]
    invite = config["dt_subscription_invite"]
    return {"channel": int(channel) if channel.lstrip("-").isdigit() else None, "invite": invite}


async def subscribed(bot, user_id, channel_id, *, force=False):
    if not channel_id:
        return None
    key = (bot.id, channel_id, user_id)
    lock = _check_locks.setdefault(key, asyncio.Lock())
    async with lock:
        cached = _checks.get(key)
        if cached and not force and time.monotonic() - cached[0] < (3 if cached[1] is not True else 60):
            return cached[1]
        try:
            member = await bot.get_chat_member(channel_id, user_id, request_timeout=8)
            result = member.status in {"member", "administrator", "creator"} or (
                member.status == "restricted" and bool(getattr(member, "is_member", False)))
        except (TelegramAPIError, TimeoutError):
            # A network failure is not proof of membership. The user can retry.
            result = None
        _checks[key] = (time.monotonic(), result)
        _checks.move_to_end(key)
        while len(_checks) > 4096:
            _checks.popitem(last=False)
        return result


async def gate(bot, user, *, force=False):
    # Approval/status is owned solely by existing admin handlers.
    if not user or user.status != "approved":
        return None
    config = await configuration()
    if config is None:
        return None
    if user.language_selected_version < VERSION:
        from app.keyboards import language_menu
        markup = language_menu(None)
        markup = markup.model_copy(update={"inline_keyboard": markup.inline_keyboard[:1]})
        return {"step": "language", "text": "🌐 <b>Добро пожаловать / Welcome</b>\n\nВыберите язык / Choose your language", "markup": markup}
    status = await subscribed(bot, user.id, config["channel"], force=force)
    if status is True:
        return None
    rows = []
    if config["invite"].startswith("https://t.me/"):
        rows.append([InlineKeyboardButton(text="📣 Подписаться на DT Payments", url=config["invite"])])
    rows.append([InlineKeyboardButton(text="✅ Проверить подписку", callback_data="subscription_check")])
    rows.append([InlineKeyboardButton(text="🌐 Language / Язык", callback_data="language")])
    text = ("🗝 <b>Один шаг до DT TEAM</b>\n\n"
            "Подпишитесь на наш канал <b>«Завозы DT» · DT Payments</b>, затем нажмите «Проверить подписку».\n\n"
            "Вступление по кнопке — сразу, без заявки.")
    if status is None:
        text += "\n\nНе удалось проверить подписку. Попробуйте ещё раз через несколько секунд."
    elif force:
        text += "\n\nПодписка пока не найдена. Вступите в канал и нажмите «Проверить подписку»."
    return {"step": "subscription", "text": text, "markup": InlineKeyboardMarkup(inline_keyboard=rows)}


async def show_gate(target, screen):
    from app.handlers import render_screen
    from app.miniapp_transport import web_context
    ctx = web_context.get()
    if ctx:
        ctx.route, ctx.section, ctx.gate_step = "onboarding", "home", screen["step"]
    await render_screen(target, "home", screen["text"], screen["markup"])


def is_gate_action(event):
    if isinstance(event, CallbackQuery):
        return event.data in {"language", "language_set:ru", "language_set:en", "subscription_check"}
    if isinstance(event, Message):
        return (event.text or "").split(maxsplit=1)[0].split("@")[0] in {"/language", "/lang"} if event.text else False
    return False


class OnboardingMiddleware(BaseMiddleware):
    async def __call__(self, handler, update, data):
        event = update.event
        if not isinstance(event, (Message, CallbackQuery)) or not event.from_user or is_gate_action(event):
            return await handler(update, data)
        chat = event.message.chat if isinstance(event, CallbackQuery) and event.message else getattr(event, "chat", None)
        if not chat or chat.type != "private":
            return await handler(update, data)
        user = await db.get_user(event.from_user.id)
        screen = await gate(data["bot"], user)
        if screen:
            if data.get("state"):
                await data["state"].clear()
            if isinstance(event, CallbackQuery):
                await event.answer()
            await show_gate(event, screen)
            return None
        return await handler(update, data)
