"""Manual approval -> explicit language choice -> verified channel membership."""
import asyncio
import logging
import time
from dataclasses import dataclass
from weakref import WeakValueDictionary
from collections import OrderedDict

from aiogram import BaseMiddleware
from aiogram.exceptions import TelegramAPIError
from aiogram.types import CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup, Message

from app import db

VERSION = 1
VERIFIED_GRACE = 24 * 60 * 60
SUCCESS_TTL = 60
ERROR_TTL = 30
CACHE_WRITE_TIMEOUT = 3
log = logging.getLogger(__name__)
_checks = OrderedDict()
_check_locks = WeakValueDictionary()


@dataclass
class MembershipCheck:
    result: bool | None
    expires_at: float
    verified_at: float


def membership_key(bot_id, channel_id, user_id):
    return f"tgsub:{bot_id}:{channel_id}:{user_id}"


async def last_verified(key):
    try:
        value = await asyncio.wait_for(db.get_app_setting(key, "0"), timeout=1)
        verified_at = float(value)
        return verified_at if 0 <= time.time() - verified_at < VERIFIED_GRACE else 0
    except Exception as exc:
        log.warning("Subscription cache read failed (%s)", type(exc).__name__)
        return 0


async def save_verified(key, verified_at):
    try:
        await asyncio.wait_for(db.set_app_setting(key, str(verified_at)), timeout=CACHE_WRITE_TIMEOUT)
    except Exception as exc:
        log.warning("Subscription cache write failed (%s)", type(exc).__name__)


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
        if cached and not force and time.monotonic() < cached.expires_at:
            return cached.result
        storage_key = membership_key(*key)
        verified_at = cached.verified_at if cached else await last_verified(storage_key)
        start = time.monotonic()
        try:
            member = await bot.get_chat_member(channel_id, user_id, request_timeout=3)
            result = member.status in {"member", "administrator", "creator"} or (
                member.status == "restricted" and bool(getattr(member, "is_member", False)))
        except (TelegramAPIError, TimeoutError) as exc:
            # A failed request neither revokes a verified subscription nor proves
            # a new one. Never extend the grace period when Telegram is offline.
            remaining = VERIFIED_GRACE - (time.time() - verified_at)
            result = True if verified_at and 0 < remaining <= VERIFIED_GRACE else None
            ttl = min(ERROR_TTL, remaining) if result is True else ERROR_TTL
            log.warning("Subscription check unavailable user_id=%s channel_id=%s error=%s previous_verified=%s duration_ms=%s",
                        user_id, channel_id, type(exc).__name__, result is True,
                        round((time.monotonic() - start) * 1000))
        else:
            verified_at = time.time() if result else 0
            ttl = SUCCESS_TTL if result else 3
            # Persist explicit departures too: an old positive result must never
            # resurrect access after a restart followed by a network failure.
            await save_verified(storage_key, verified_at)
            log.info("Subscription checked user_id=%s channel_id=%s status=%s duration_ms=%s",
                     user_id, channel_id, member.status, round((time.monotonic() - start) * 1000))
        _checks[key] = MembershipCheck(result, time.monotonic() + ttl, verified_at)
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
    if status is None:
        return {"step": "subscription_retry", "preserve_state": True,
                "text": "⏳ <b>Проверка подписки временно недоступна</b>\n\n"
                        "Не удалось получить ответ от Telegram. Это не означает, что вы не подписаны.\n\n"
                        "Подождите немного и нажмите «Проверить подписку».",
                "markup": InlineKeyboardMarkup(inline_keyboard=[
                    [InlineKeyboardButton(text="✅ Проверить подписку", callback_data="subscription_check")],
                    [InlineKeyboardButton(text="🌐 Language / Язык", callback_data="language")]])}
    rows = []
    if config["invite"].startswith("https://t.me/"):
        rows.append([InlineKeyboardButton(text="📣 Подписаться на DT Payments", url=config["invite"])])
    rows.append([InlineKeyboardButton(text="✅ Проверить подписку", callback_data="subscription_check")])
    rows.append([InlineKeyboardButton(text="🌐 Language / Язык", callback_data="language")])
    text = ("🗝 <b>Один шаг до DT TEAM</b>\n\n"
            "Подпишитесь на наш канал <b>«Завозы DT» · DT Payments</b>, затем нажмите «Проверить подписку».\n\n"
            "Вступление по кнопке — сразу, без заявки.")
    if force:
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
            if data.get("state") and not screen.get("preserve_state"):
                await data["state"].clear()
            if isinstance(event, CallbackQuery):
                await event.answer()
            await show_gate(event, screen)
            return None
        return await handler(update, data)
