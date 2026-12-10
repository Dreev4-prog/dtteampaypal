"""Reuse Telegram's uploaded photos and measure API latency without user data."""
import asyncio
import base64
import hashlib
import logging
import time
from collections import OrderedDict
from pathlib import Path
from weakref import WeakValueDictionary

from aiogram.client.session.middlewares.base import BaseRequestMiddleware
from aiogram.exceptions import TelegramBadRequest, TelegramNetworkError
from aiogram.types import FSInputFile, InputMediaPhoto, Message
from aiohttp import ClientConnectorError, ClientSSLError

log = logging.getLogger(__name__)


class PhotoCacheTransport(BaseRequestMiddleware):
    def __init__(self, *, persistent=True):
        self.files = OrderedDict()
        self.locks = WeakValueDictionary()
        self.persistent = persistent

    @staticmethod
    def storage_key(bot_id, path):
        # A deploy changes paths/timestamps, but must not invalidate an identical
        # banner. Include the bot: Telegram file IDs cannot cross bot accounts.
        digest = hashlib.sha256(str(bot_id).encode() + b"\0" + path.read_bytes()).digest()
        return "tgphoto:" + base64.urlsafe_b64encode(digest).decode().rstrip("=")

    async def stored(self, key, value=None):
        from app import db
        try:
            async with asyncio.timeout(1):
                if value is None:
                    return await db.get_app_setting(key, "")
                await db.set_app_setting(key, value)
        except Exception as exc:
            # Caching is optional. A failed cache write must never turn a
            # successfully delivered screen into a failed/duplicated action.
            log.warning("Telegram photo cache unavailable (%s)", type(exc).__name__)
        return ""

    async def __call__(self, make_request, bot, method):
        from app.miniapp_transport import web_context
        ctx = web_context.get()
        if ctx and (getattr(method, "chat_id", None) == ctx.user.id
                    or method.__api_method__ == "answerCallbackQuery"):
            return await make_request(bot, method)
        media = getattr(method, "media", None)
        source = (media.media if isinstance(media, InputMediaPhoto) else
                  getattr(method, "photo", None))
        if not isinstance(source, FSInputFile):
            return await self.request(make_request, bot, method)
        path = Path(source.path).resolve()
        stat = path.stat()
        key = (bot.id, str(path), stat.st_mtime_ns, stat.st_size)
        storage_key = None

        async def deliver():
            cached = self.files.get(key)
            outgoing = method
            if cached:
                outgoing = method.model_copy(update={
                    "media": media.model_copy(update={"media": cached})
                } if media else {"photo": cached})
            try:
                result = await self.request(make_request, bot, outgoing,
                                            photo="cached" if cached else "upload")
            except TelegramBadRequest as exc:
                # Only a definitive invalid file rejection is safe to retry.
                # Never retry network timeouts or ambiguous delivery failures.
                if not cached or not any(reason in exc.message.lower() for reason in (
                    "wrong file identifier", "wrong remote file identifier",
                    "file_reference_expired", "file reference expired",
                )):
                    raise
                if self.files.get(key) == cached:
                    self.files.pop(key, None)
                result = await self.request(make_request, bot, method, photo="upload")
            if isinstance(result, Message) and result.photo:
                file_id = result.photo[-1].file_id
                self.files[key] = file_id
                self.files.move_to_end(key)
                while len(self.files) > 256:
                    self.files.popitem(last=False)
                if self.persistent and file_id != cached:
                    persistent_key = storage_key or self.storage_key(bot.id, path)
                    await self.stored(persistent_key, file_id)
            return result

        if key in self.files:
            return await deliver()
        # Concurrent first visits share one upload, then reuse the returned ID.
        lock = self.locks.setdefault(key, asyncio.Lock())
        async with lock:
            if self.persistent and key not in self.files:
                storage_key = self.storage_key(bot.id, path)
                saved = await self.stored(storage_key)
                if saved:
                    self.files[key] = saved
                    log.info("Telegram photo cache restored")
            return await deliver()

    @staticmethod
    async def request(make_request, bot, method, photo=None):
        start = time.perf_counter()
        try:
            try:
                return await make_request(bot, method)
            except TelegramNetworkError as exc:
                # aiogram wraps aiohttp errors via implicit exception chaining.
                # A failed connection has sent no request. Read timeouts and
                # disconnects after connecting have ambiguous delivery: no retry.
                cause = exc.__cause__ or exc.__context__
                if not isinstance(cause, ClientConnectorError) or isinstance(cause, ClientSSLError):
                    raise
                log.warning("Telegram connection failed before send; retrying method=%s",
                            method.__api_method__)
                await asyncio.sleep(0.2)
                return await make_request(bot, method)
        finally:
            elapsed = round((time.perf_counter() - start) * 1000)
            if photo or (elapsed >= 2000 and method.__api_method__ != "getUpdates"):
                log.info("Telegram API method=%s duration_ms=%s photo=%s",
                         method.__api_method__, elapsed, photo or "none")
