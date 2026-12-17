"""Reconcile pending stock alerts with what can actually be requested now."""
import asyncio
import logging

from aiogram.exceptions import TelegramForbiddenError, TelegramRetryAfter

from app import db
from app.keyboards import paypal_stock_available_menu
from app.miniapp_transport import web_context

logger = logging.getLogger(__name__)
_wakeup: asyncio.Event | None = None
SCAN_SECONDS = 10


def request_stock_scan() -> None:
    """Wake the worker after a committed change. Periodic scans also cover restarts."""
    if _wakeup is not None:
        _wakeup.set()


def _retry_delay(exc: Exception, attempts: int) -> int:
    delay = min(10 * 2 ** min(attempts, 5), 300)
    if isinstance(exc, TelegramRetryAfter):
        return max(delay, exc.retry_after)
    if isinstance(exc, TelegramForbiddenError):
        # The user may later unblock the bot. Avoid hitting a blocked chat repeatedly.
        return 86400
    return delay


async def _deliver(bot, user_id: int, gender: str, notice: db.StockNotice) -> bool:
    is_male = gender == "male"
    title = (
        "🟢 <b>МУЖСКИЕ PAYPAL СНОВА ДОСТУПНЫ</b>"
        if is_male
        else "🟢 <b>ЖЕНСКИЕ PAYPAL СНОВА ДОСТУПНЫ</b>"
    )
    type_line = "👨 Мужские" if is_male else "👩 Женские"
    # Even if the admin used the Mini App, this is a private bot notification.
    token = web_context.set(None)
    try:
        # Bound the entire call, including middleware, well within the DB lease.
        async with asyncio.timeout(60):
            await bot.send_message(
                user_id,
                f"{title}\n\n"
                f"{type_line} PayPal появились в наличии.\n"
                f"Сейчас доступно для новых заявок: "
                f"<b>{notice.count}</b>\n\n"
                "Можете создать новую заявку.",
                reply_markup=paypal_stock_available_menu(),
            )
    except Exception as exc:
        delay = _retry_delay(exc, notice.attempts)
        await db.finish_stock_notice(notice, retry_seconds=delay)
        logger.warning(
            "Stock alert queued for retry gender=%s attempt=%s error=%s delay=%ss",
            gender, notice.attempts + 1, type(exc).__name__, delay,
        )
        return False
    finally:
        web_context.reset(token)

    await db.finish_stock_notice(notice)
    logger.info("Stock alert sent gender=%s attempt=%s", gender, notice.attempts + 1)
    return True


async def notify_stock_after_replenishment(bot, gender: str) -> int:
    user_ids = await db.list_paypal_stock_waiters(gender, due_only=True)
    if not user_ids or not await db.is_work_enabled():
        return 0
    if not (await db.get_requestable_paypal_gender_counts())[gender]:
        return 0
    sent = 0
    for user_id in user_ids:
        # The claim rechecks START WORK and personal availability for each user.
        notice = await db.claim_stock_notice(user_id, gender)
        if notice and await _deliver(bot, user_id, gender, notice):
            sent += 1
    return sent


async def announce_matured_stock(bot, notify) -> None:
    if not await db.is_work_enabled():
        return
    await db.claim_matured_paypal_stock()
    # Do not rely on the one-time maturity marker. Returns, restored stock,
    # released reservations and previously failed sends must all be picked up.
    for gender in ("male", "female"):
        await notify(bot, gender)


async def stock_warmup_loop(bot, notify) -> None:
    global _wakeup
    wakeup = _wakeup = asyncio.Event()
    try:
        while True:
            wakeup.clear()
            try:
                await announce_matured_stock(bot, notify)
            except Exception:
                logger.exception("Stock alert scan failed")
            try:
                await asyncio.wait_for(wakeup.wait(), timeout=SCAN_SECONDS)
            except asyncio.TimeoutError:
                pass
    finally:
        _wakeup = None
