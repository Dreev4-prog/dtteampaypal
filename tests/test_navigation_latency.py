"""Regressions for repeated uploads, access checks and slow operations."""
import asyncio
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

import test_miniapp as ui
from aiogram.exceptions import TelegramBadRequest, TelegramNetworkError
from aiogram.methods import AnswerCallbackQuery, EditMessageMedia, SendPhoto
from aiogram.types import Chat, FSInputFile, InputMediaPhoto, Message, PhotoSize
from sqlalchemy import event

from app import db, handlers, i18n, onboarding
from app.telegram_media import PhotoCacheTransport


class PhotoCacheTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.path = Path(self.directory.name) / "banner.jpg"
        self.path.write_bytes(b"local banner")
        self.cache = PhotoCacheTransport(persistent=False)
        self.bot = SimpleNamespace(id=123456)
        self.result = Message(message_id=7, date=datetime.now(timezone.utc),
            chat=Chat(id=42, type="private"), photo=[PhotoSize(
                file_id="telegram-photo", file_unique_id="unique", width=100, height=100)])
        self.send = AsyncMock(return_value=self.result)

    def method(self):
        return SendPhoto(chat_id=42, photo=FSInputFile(self.path), caption="Caption")

    async def test_send_then_edit_reuses_photo_and_keeps_captions_and_source(self):
        original = self.method()
        await self.cache(self.send, self.bot, original)
        edit = EditMessageMedia(chat_id=42, message_id=7,
            media=InputMediaPhoto(media=FSInputFile(self.path), caption="Next screen"))
        await self.cache(self.send, self.bot, edit)
        self.assertIsInstance(self.send.await_args_list[0].args[1].photo, FSInputFile)
        self.assertEqual(self.send.await_args_list[1].args[1].media.media, "telegram-photo")
        self.assertEqual(self.send.await_args_list[1].args[1].media.caption, "Next screen")
        self.assertIsInstance(edit.media.media, FSInputFile)

    async def test_concurrent_first_visits_upload_once_and_bot_and_file_changes_invalidate(self):
        await asyncio.gather(*(self.cache(self.send, self.bot, self.method()) for _ in range(8)))
        self.assertEqual(sum(isinstance(c.args[1].photo, FSInputFile)
                             for c in self.send.await_args_list), 1)
        await self.cache(self.send, SimpleNamespace(id=654321), self.method())
        self.assertIsInstance(self.send.await_args.args[1].photo, FSInputFile)
        self.path.write_bytes(b"updated local banner with different content")
        await self.cache(self.send, self.bot, self.method())
        self.assertIsInstance(self.send.await_args.args[1].photo, FSInputFile)

    async def test_rejected_cached_file_reuploads_but_ambiguous_network_failure_does_not(self):
        await self.cache(self.send, self.bot, self.method())
        self.send.reset_mock()
        self.send.side_effect = [TelegramBadRequest(method=self.method(),
            message="wrong file identifier/HTTP URL specified"), self.result]
        await self.cache(self.send, self.bot, self.method())
        self.assertEqual(self.send.await_count, 2)
        self.assertIsInstance(self.send.await_args.args[1].photo, FSInputFile)
        self.send.reset_mock()
        self.send.side_effect = TelegramNetworkError(method=self.method(), message="timeout")
        with self.assertRaises(TelegramNetworkError):
            await self.cache(self.send, self.bot, self.method())
        self.assertEqual(self.send.await_count, 1)

    async def test_empty_button_acknowledgement_never_reads_locale_database(self):
        with patch.object(db, "get_user", new=AsyncMock(side_effect=AssertionError("unnecessary query"))):
            method = AnswerCallbackQuery(callback_query_id="test")
            await i18n.LanguageTransport()(self.send, self.bot, method)
        self.send.assert_awaited_once_with(self.bot, method)

    async def test_new_process_reuses_persistent_id_even_when_file_moves(self):
        saved = {}
        async def read(key, default=""):
            return saved.get(key, default)
        async def write(key, value):
            saved[key] = value
        with patch.object(db, "get_app_setting", side_effect=read), \
             patch.object(db, "set_app_setting", side_effect=write):
            await PhotoCacheTransport()(self.send, self.bot, self.method())
            self.path = self.path.rename(self.path.parent / "new-deploy-banner.jpg")
            await PhotoCacheTransport()(self.send, self.bot, self.method())
        self.assertIsInstance(self.send.await_args_list[0].args[1].photo, FSInputFile)
        self.assertEqual(self.send.await_args_list[1].args[1].photo, "telegram-photo")
        self.assertEqual(len(saved), 1)
        self.assertLessEqual(len(next(iter(saved))), 64)
        self.assertNotEqual(PhotoCacheTransport.storage_key(1, self.path),
                            PhotoCacheTransport.storage_key(2, self.path))
        old_key = PhotoCacheTransport.storage_key(1, self.path)
        self.path.write_bytes(b"new image")
        self.assertNotEqual(old_key, PhotoCacheTransport.storage_key(1, self.path))

    async def test_rejected_persistent_id_is_replaced_for_the_next_process(self):
        saved = {}
        key = PhotoCacheTransport.storage_key(self.bot.id, self.path)
        saved[key] = "expired-photo"
        self.send.side_effect = [TelegramBadRequest(method=self.method(),
            message="wrong remote file identifier specified"), self.result, self.result]
        with patch.object(db, "get_app_setting", new=AsyncMock(side_effect=lambda k, default="": saved.get(k, default))), \
             patch.object(db, "set_app_setting", new=AsyncMock(side_effect=lambda k, v: saved.update({k: v}))):
            await PhotoCacheTransport()(self.send, self.bot, self.method())
            await PhotoCacheTransport()(self.send, self.bot, self.method())
        self.assertEqual(saved[key], "telegram-photo")
        self.assertEqual(self.send.await_args_list[0].args[1].photo, "expired-photo")
        self.assertIsInstance(self.send.await_args_list[1].args[1].photo, FSInputFile)
        self.assertEqual(self.send.await_args_list[2].args[1].photo, "telegram-photo")

    async def test_cache_database_failure_does_not_duplicate_a_delivered_screen(self):
        with patch.object(db, "get_app_setting", new=AsyncMock(side_effect=RuntimeError("offline"))), \
             patch.object(db, "set_app_setting", new=AsyncMock(side_effect=RuntimeError("offline"))):
            result = await PhotoCacheTransport()(self.send, self.bot, self.method())
        self.assertIs(result, self.result)
        self.send.assert_awaited_once()

    async def test_broadcast_acknowledges_before_delivery_not_after_long_job(self):
        order = []
        callback = SimpleNamespace(from_user=SimpleNamespace(id=999),
            answer=AsyncMock(side_effect=lambda: order.append("ack")),
            bot=SimpleNamespace(send_message=AsyncMock(side_effect=lambda *a, **k: order.append("send"))),
            message=SimpleNamespace(answer=AsyncMock()))
        state = SimpleNamespace(get_data=AsyncMock(return_value={"broadcast_text": "test"}), clear=AsyncMock())
        with patch.object(handlers, "is_admin", return_value=True), \
             patch.object(handlers, "list_approved_user_ids", new=AsyncMock(return_value=[1, 2])), \
             patch.object(handlers, "get_app_setting", new=AsyncMock(return_value="")):
            await handlers.broadcast_send(callback, state)
        self.assertEqual(order, ["ack", "send", "send"])
        callback.answer.assert_awaited_once()
        self.assertIn("2", callback.message.answer.await_args.args[0])


class NavigationTests(unittest.IsolatedAsyncioTestCase):
    asyncSetUp = ui.MiniAppTests.asyncSetUp
    asyncTearDown = ui.MiniAppTests.asyncTearDown
    login = ui.MiniAppTests.login
    headers = ui.MiniAppTests.headers

    async def test_uploaded_banner_survives_transport_restart_in_database(self):
        path = handlers.BANNERS["home"]
        method = SendPhoto(chat_id=1, photo=FSInputFile(path), caption="test")
        first = await PhotoCacheTransport()(self.fake.make_request, self.bot, method)
        cache_key = PhotoCacheTransport.storage_key(self.bot.id, path)
        self.assertEqual(await db.get_app_setting(cache_key), first.photo[-1].file_id)
        self.fake.calls.clear()
        await PhotoCacheTransport()(self.fake.make_request, self.bot, method)
        self.assertEqual(self.fake.calls[0].photo, first.photo[-1].file_id)

    async def test_entrance_configuration_is_one_query_and_changes_take_effect_immediately(self):
        await db.set_app_setting("dt_subscription_required", "1")
        await db.set_app_setting("dt_subscription_channel", "-1001")
        statements = []
        def capture(conn, cursor, statement, params, ctx, many):
            statements.append(statement)
        event.listen(self.engine.sync_engine, "before_cursor_execute", capture)
        try:
            self.assertEqual((await onboarding.configuration())["channel"], -1001)
            self.assertEqual(len(statements), 1)
        finally:
            event.remove(self.engine.sync_engine, "before_cursor_execute", capture)
        await db.set_app_setting("dt_subscription_required", "0")
        self.assertIsNone(await onboarding.configuration())

    async def test_fast_navigation_returns_finished_screen_without_poll_delay(self):
        await self.login()
        response = await self.client.post('/api/action', headers=self.headers,
            json={'nav': 'support', 'request_id': 'fast-navigation-0001', 'version': self.view['version']})
        data = await response.json()
        self.assertEqual(response.status, 202)
        self.assertFalse(data['busy'])
        self.assertEqual(data['route'], 'support')

    async def test_slow_action_survives_response_and_is_not_replayed(self):
        await self.login()
        service = self.app['miniapp']
        release = asyncio.Event()
        calls = []
        original = service.execute
        async def slow(session, body):
            calls.append(body)
            await release.wait()
            await original(session, body)
        body = {'nav': 'support', 'request_id': 'slow-navigation-0001', 'version': self.view['version']}
        with patch.object(service, 'execute', side_effect=slow):
            response = await self.client.post('/api/action', headers=self.headers, json=body)
            self.assertTrue((await response.json())['busy'])
            duplicate = await self.client.post('/api/action', headers=self.headers, json=body)
            self.assertTrue((await duplicate.json())['busy'])
            release.set()
            await asyncio.wait_for(asyncio.gather(*list(service.tasks)), 3)
        self.assertEqual(len(calls), 1)
        state = await self.client.get('/api/state', headers=self.headers)
        self.assertEqual((await state.json())['route'], 'support')
