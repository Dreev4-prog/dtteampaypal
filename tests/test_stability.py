"""Regressions for production failures found in the December stability audit."""
import asyncio
import os
import unittest
from datetime import datetime
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

import test_paypal_restore as restore
from test_paypal_restore import RestoreScreen
from aiogram.exceptions import TelegramNetworkError
from aiogram.methods import SendMessage
from aiohttp import ClientConnectorError, ServerDisconnectedError

from app import db, handlers, onboarding
from app.telegram_media import PhotoCacheTransport


class WorkingNavigationTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        await restore.RestoreTests.asyncSetUp(self)
        self.stack.enter_context(patch.object(handlers, "get_working_dates", AsyncMock(return_value=[("2026-12-10", 1)])))
        self.day_requests = self.stack.enter_context(patch.object(handlers, "get_working_requests_by_date", AsyncMock(return_value=[])))

    asyncTearDown = restore.RestoreTests.asyncTearDown

    async def fixture(self):
        async with self.sessions() as session, session.begin():
            tag = db.PaypalTag(tag="@WorkingPayPal", status="issued")
            session.add(tag)
            await session.flush()
            req = db.Request(user_id=1, paypal_tag_id=tag.id, amount=60,
                             status="paypal_issued", processed_at=datetime(2026, 12, 10, 10))
            session.add(req)
            await session.flush()
            self.day_requests.return_value = [req]
            return req

    async def test_text_and_photo_cards_navigate_dates_day_card_search_and_notify(self):
        req = await self.fixture()
        for photo in (False, True):
            for name, data, expected in (
                ("working_dates_handler", "working_dates", "Выберите дату"),
                ("working_day_handler", "working_day:2026-12-10", "Количество"),
                ("working_card_handler", f"working_card:{req.id}:search", "@WorkingPayPal"),
                ("quick_notify_menu_handler", f"quick_notify_menu:{req.id}:search", "Индивидуальное"),
                ("collect_take_ask_handler", "collect_take_ask:2026-12-10", "Забрать все"),
                ("working_delete_day_ask_handler", "working_delete_day_ask:2026-12-10", "Удалить все"),
                ("working_recall_ask_handler", f"working_recall_ask:{req.id}:gestoppt:search", "Gestop"),
            ):
                with self.subTest(photo=photo, route=data):
                    screen = RestoreScreen(photo=photo)
                    cb = screen.callback(data)
                    await getattr(handlers, name)(cb)
                    self.assertIn(expected, screen.delivered[-1][0])
                    cb.answer.assert_awaited_once()
            screen = RestoreScreen(photo=photo)
            state = SimpleNamespace(set_state=AsyncMock())
            await handlers.working_search_start_handler(screen.callback("working_search"), state)
            self.assertIn("Telegram ID", screen.delivered[-1][0])
            state.set_state.assert_awaited_once_with(handlers.WorkingSearch.query)

    async def test_reopening_same_day_acknowledges_without_replacing_message(self):
        screen = RestoreScreen(photo=True)
        screen.fail_edit = "message is not modified"
        cb = screen.callback("working_day:2026-12-10")
        await handlers.working_day_handler(cb)
        cb.answer.assert_awaited_once()
        self.assertNotIn("delete", screen.events)
        self.assertNotIn("send_photo", screen.events)

    async def test_subscription_write_survives_slow_commit_and_process_restart(self):
        bot = SimpleNamespace(id=123456, get_chat_member=AsyncMock(
            return_value=SimpleNamespace(status="member")))
        original = db.set_app_setting
        async def slow_write(key, value):
            await asyncio.sleep(1.05)
            await original(key, value)
        onboarding._checks.clear()
        self.addCleanup(onboarding._checks.clear)
        with patch.object(db, "set_app_setting", side_effect=slow_write):
            self.assertTrue(await onboarding.subscribed(bot, 1, -1001))
        onboarding._checks.clear()
        bot.get_chat_member.side_effect = TimeoutError
        self.assertTrue(await onboarding.subscribed(bot, 1, -1001))
        bot.get_chat_member.side_effect = None
        bot.get_chat_member.return_value = SimpleNamespace(status="left")
        self.assertFalse(await onboarding.subscribed(bot, 1, -1001, force=True))
        onboarding._checks.clear()
        bot.get_chat_member.side_effect = TimeoutError
        self.assertIsNone(await onboarding.subscribed(bot, 1, -1001))

    async def test_happy_hours_answers_before_broadcast_and_only_once(self):
        events = []
        draft = dict(start="13:00", end="18:00", min_amount=100, percent=80, photo="", text="promo")
        campaign = SimpleNamespace(start_at=datetime(2026, 12, 10, 10),
                                   min_amount=100, percent=80, photo_file_id=None)
        cb = SimpleNamespace(from_user=SimpleNamespace(id=999), data="happy_hours_launch_confirm:test",
            answer=AsyncMock(side_effect=lambda *a, **k: events.append("answer")),
            bot=SimpleNamespace(send_message=AsyncMock(side_effect=lambda *a, **k: events.append("send"))))
        with patch.object(handlers, "_happy_hours_draft", AsyncMock(return_value=draft)), \
             patch.object(handlers, "_happy_hours_draft_id", return_value="test"), \
             patch.object(handlers, "_happy_hours_window", return_value=(None, None, datetime.now(), datetime.now())), \
             patch.object(handlers, "_happy_hours_post", return_value="promo"), \
             patch.object(handlers, "_happy_hours_range", return_value="13:00–18:00"), \
             patch.object(handlers, "create_happy_hours_campaign", AsyncMock(return_value=(campaign, "created"))), \
             patch.object(handlers, "list_approved_user_ids", AsyncMock(return_value=[1, 2])), \
             patch.object(handlers, "replace_photo_with_text", AsyncMock()):
            await handlers.happy_hours_launch_confirm(cb)
        self.assertEqual(events, ["answer", "send", "send"])


class TelegramConnectionTests(unittest.IsolatedAsyncioTestCase):
    async def test_retries_only_failed_connection_once(self):
        method = SendMessage(chat_id=1, text="test")
        failure = TelegramNetworkError(method=method, message="connect failed")
        failure.__context__ = ClientConnectorError(None, ConnectionResetError(104, "reset"))
        send = AsyncMock(side_effect=[failure, "delivered"])
        self.assertEqual(await PhotoCacheTransport.request(send, None, method), "delivered")
        self.assertEqual(send.await_count, 2)
        send = AsyncMock(side_effect=failure)
        with self.assertRaises(TelegramNetworkError):
            await PhotoCacheTransport.request(send, None, method)
        self.assertEqual(send.await_count, 2)

    async def test_never_retries_ambiguous_delivery(self):
        for cause in (None, TimeoutError(), ServerDisconnectedError()):
            failure = TelegramNetworkError(method=SendMessage(chat_id=1, text="test"), message="offline")
            failure.__context__ = cause
            send = AsyncMock(side_effect=failure)
            with self.assertRaises(TelegramNetworkError):
                await PhotoCacheTransport.request(send, None, failure.method)
            self.assertEqual(send.await_count, 1)


@unittest.skipUnless(os.environ.get("WHEEL_TEST_POSTGRES") == "1", "requires dedicated local PostgreSQL")
class SettingConcurrencyTests(unittest.IsolatedAsyncioTestCase):
    async def test_simultaneous_first_writes_and_update(self):
        from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker
        from sqlalchemy import delete, select, func
        engine = create_async_engine("postgresql+asyncpg://wheel_test@127.0.0.1:55439/postgres")
        sessions = async_sessionmaker(engine, expire_on_commit=False)
        key = "audit:test-concurrent-setting"
        try:
            async with engine.begin() as conn:
                await conn.run_sync(db.AppSetting.__table__.create, checkfirst=True)
                await conn.execute(delete(db.AppSetting).where(db.AppSetting.key == key))
            with patch.object(db, "SessionLocal", sessions):
                await asyncio.gather(*(db.set_app_setting(key, str(i)) for i in range(20)))
                await db.set_app_setting(key, "final")
                self.assertEqual(await db.get_app_setting(key), "final")
            async with sessions() as session:
                self.assertEqual(await session.scalar(select(func.count()).select_from(db.AppSetting)
                    .where(db.AppSetting.key == key)), 1)
        finally:
            async with engine.begin() as conn:
                await conn.execute(delete(db.AppSetting).where(db.AppSetting.key == key))
            await engine.dispose()
