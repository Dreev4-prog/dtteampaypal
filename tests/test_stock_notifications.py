"""Private stock alerts. Real DB, no Telegram network requests."""
import asyncio
import os
import unittest
from datetime import timedelta
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch
from uuid import uuid4

import test_paypal_warmup as warmup
from aiogram.exceptions import TelegramForbiddenError, TelegramRetryAfter
from aiogram.methods import SendMessage
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app import db, stock_warmup as alerts


class StockAlerts(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        await warmup.PayPalWarmupTests.asyncSetUp(self)
        self.bot = SimpleNamespace(send_message=AsyncMock())
        await db.set_work_enabled(True)

    asyncTearDown = warmup.PayPalWarmupTests.asyncTearDown

    async def scan(self):
        await alerts.announce_matured_stock(self.bot, alerts.notify_stock_after_replenishment)

    async def test_immediate_bulk_and_maturity_wait_for_start(self):
        await db.set_work_enabled(False)
        await db.subscribe_paypal_stock_waitlist(1, "any")
        await db.subscribe_paypal_stock_waitlist(2, "female")
        await db.add_paypal_tags(["@First", "@Second"])
        await db.add_paypal_tag("@Third", gender="female", delay_hours=24)
        self.assertEqual(await alerts.notify_stock_after_replenishment(self.bot, "male"), 0)
        self.now += timedelta(hours=25)
        await self.scan()
        self.bot.send_message.assert_not_awaited()
        await db.set_work_enabled(True)
        await self.scan()
        await self.scan()
        self.assertEqual([call.args[0] for call in self.bot.send_message.await_args_list], [1, 2])
        self.assertIn("<b>2</b>", self.bot.send_message.await_args_list[0].args[1])
        self.assertIn("ЖЕНСКИЕ", self.bot.send_message.await_args_list[1].args[1])

    async def test_return_is_personal_and_reservations_release(self):
        await db.add_paypal_tag("@Returned")
        req = await db.create_request(1, 50)
        await db.issue_paypal(req.id)
        item = await db.create_paypal_return(req.id, 1, "changed_mind", "")
        for uid in (1, 2):
            await db.subscribe_paypal_stock_waitlist(uid, "any")
        await db.resolve_paypal_return(item.id, "returned", 999, "")
        await self.scan()
        self.bot.send_message.assert_awaited_once()
        self.assertEqual(self.bot.send_message.await_args.args[0], 2)
        self.assertEqual(await db.list_paypal_stock_waiters("male"), [1])
        pending = await db.create_request(2, 60)
        await db.add_paypal_tag("@Another")
        await self.scan()
        self.bot.send_message.assert_awaited_once()
        await db.set_request_status(pending.id, "cancelled")
        await self.scan()
        self.assertEqual(self.bot.send_message.await_args.args[0], 1)
        self.assertIn("<b>1</b>", self.bot.send_message.await_args.args[1])

    async def test_restore_gestop_early_release_and_gender_change(self):
        row, _ = await db.add_paypal_tag("@Restored", delay_hours=24)
        await db.delete_free_paypal_tag(row.id)
        await db.subscribe_paypal_stock_waitlist(1, "male")
        await db.restore_deleted_paypal_tag(row.id)
        await self.scan()
        self.bot.send_message.assert_not_awaited()
        await db.release_warming_paypals(tag_id=row.id)
        await self.scan()
        self.bot.send_message.assert_awaited_once()
        for remove, restore in [
            (db.delete_free_paypal_tag, db.restore_deleted_paypal_tag),
            (lambda tid: db.set_paypal_tag_status(tid, "gestoppt"),
             lambda tid: db.set_paypal_tag_status(tid, "available")),
        ]:
            self.bot.send_message.reset_mock()
            await remove(row.id)
            await db.subscribe_paypal_stock_waitlist(1, "male")
            await self.scan()
            self.bot.send_message.assert_not_awaited()
            await restore(row.id)
            await self.scan()
            self.bot.send_message.assert_awaited_once()
        await db.subscribe_paypal_stock_waitlist(2, "female")
        await db.set_paypal_tag_gender(row.id, "female")
        await self.scan()
        self.assertEqual(self.bot.send_message.await_args.args[0], 2)

    async def test_retry_after_restart_needs_no_new_tag_and_no_duplicate(self):
        await db.subscribe_paypal_stock_waitlist(1, "male")
        await db.subscribe_paypal_stock_waitlist(1, "any")
        await db.subscribe_paypal_stock_waitlist(2, "any")
        await db.add_paypal_tag("@Ready", delay_hours=24)
        self.now += timedelta(days=1)
        self.bot.send_message.side_effect = [TimeoutError(), True]
        with self.assertLogs(alerts.logger, level="WARNING") as logs:
            await self.scan()
        self.assertIn("TimeoutError", logs.output[0])
        self.assertEqual(await db.list_paypal_stock_waiters("male"), [1])
        self.assertEqual(await db.claim_matured_paypal_stock(), set())
        await self.engine.dispose()
        self.bot = SimpleNamespace(send_message=AsyncMock())
        self.now += timedelta(seconds=9)
        await self.scan()
        self.bot.send_message.assert_not_awaited()
        self.now += timedelta(seconds=1)
        await self.scan()
        await self.scan()
        self.bot.send_message.assert_awaited_once()
        self.assertEqual(self.bot.send_message.await_args.args[0], 1)
        self.assertEqual(await db.list_paypal_stock_waiters("male"), [])

    async def test_retry_after_stop_disappearing_stock_and_blocked_users(self):
        row, _ = await db.add_paypal_tag("@Temporary")
        for uid in (1, 2):
            await db.subscribe_paypal_stock_waitlist(uid, "any")
        async with self.sessions() as session, session.begin():
            (await session.get(db.User, 2)).status = "blocked"
        self.bot.send_message.side_effect = TelegramRetryAfter(
            method=SendMessage(chat_id=1, text="test"), message="limit", retry_after=73)
        with self.assertLogs(alerts.logger, level="WARNING"):
            await self.scan()
        self.bot.send_message.side_effect = None
        self.now += timedelta(seconds=72)
        await self.scan()
        await db.set_work_enabled(False)
        self.now += timedelta(seconds=1)
        await self.scan()
        await db.delete_free_paypal_tag(row.id)
        await db.set_work_enabled(True)
        await self.scan()
        self.bot.send_message.assert_awaited_once()
        await db.add_paypal_tag("@Replacement", gender="female")
        await self.scan()
        self.assertEqual(self.bot.send_message.await_count, 2)
        self.assertIn("ЖЕНСКИЕ", self.bot.send_message.await_args.args[1])
        self.assertEqual(await db.list_paypal_stock_waiters("female"), [2])

    async def test_forbidden_chat_does_not_spin_or_block_others(self):
        await db.add_paypal_tag("@Ready")
        for uid in (1, 2):
            await db.subscribe_paypal_stock_waitlist(uid, "any")
        self.bot.send_message.side_effect = [
            TelegramForbiddenError(method=SendMessage(chat_id=1, text="test"), message="blocked"), True]
        with self.assertLogs(alerts.logger, level="WARNING"):
            await self.scan()
        self.now += timedelta(hours=23)
        await self.scan()
        self.assertEqual(self.bot.send_message.await_count, 2)
        self.assertEqual(await db.list_paypal_stock_waiters("male"), [1])

    async def test_stop_during_send_and_recover_abandoned_claim(self):
        await db.add_paypal_tag("@Ready")
        for uid in (1, 2):
            await db.subscribe_paypal_stock_waitlist(uid, "any")

        async def stop(*args, **kwargs):
            await db.set_work_enabled(False)

        self.bot.send_message.side_effect = stop
        await self.scan()
        self.bot.send_message.assert_awaited_once()
        self.assertEqual(await db.list_paypal_stock_waiters("male"), [2])
        await db.set_work_enabled(True)
        stale = await db.claim_stock_notice(2, "male")
        await self.scan()
        self.bot.send_message.assert_awaited_once()
        self.now += timedelta(minutes=3)
        new = await db.claim_stock_notice(2, "male")
        await db.finish_stock_notice(stale)
        self.assertEqual(await db.list_paypal_stock_waiters("male"), [2])
        await db.finish_stock_notice(new)
        self.assertEqual(await db.list_paypal_stock_waiters("male"), [])

    async def test_worker_wakes_on_release_without_waiting_for_poll(self):
        row, _ = await db.add_paypal_tag("@Released", delay_hours=24)
        await db.subscribe_paypal_stock_waitlist(1, "male")
        scanned = asyncio.Event()
        delivered = asyncio.Event()

        async def notify(bot, gender):
            if await alerts.notify_stock_after_replenishment(bot, gender):
                delivered.set()
            if gender == "female":
                scanned.set()

        with patch.object(alerts, "SCAN_SECONDS", 600):
            worker = asyncio.create_task(alerts.stock_warmup_loop(self.bot, notify))
            try:
                await asyncio.wait_for(scanned.wait(), timeout=3)
                self.bot.send_message.assert_not_awaited()
                screen = warmup.RestoreScreen()
                await warmup.handlers.paypal_warmup_release_handler(
                    screen.callback(f"paypal_warmup_release:{row.id}:warming"))
                await asyncio.wait_for(delivered.wait(), timeout=3)
                self.bot.send_message.assert_awaited_once()
            finally:
                worker.cancel()
                await asyncio.gather(worker, return_exceptions=True)

    async def test_legacy_migration_preserves_subscriptions(self):
        async with self.engine.begin() as conn:
            await conn.execute(text("DROP TABLE paypal_stock_waitlist"))
            await conn.execute(text("CREATE TABLE paypal_stock_waitlist "
                                    "(id INTEGER PRIMARY KEY, user_id BIGINT, gender TEXT, created_at TIMESTAMP)"))
            await conn.execute(text("INSERT INTO paypal_stock_waitlist VALUES (11, 1, 'any', CURRENT_TIMESTAMP)"))
            await db._migrate_stock_notifications(conn)
            await db._migrate_stock_notifications(conn)
        async with self.sessions() as session:
            row = await session.scalar(select(db.PaypalStockWaitlist))
            self.assertEqual((row.id, row.user_id, row.gender, row.attempts, row.next_attempt_at), (11, 1, "any", 0, None))


@unittest.skipUnless(os.environ.get("WHEEL_TEST_POSTGRES") == "1", "requires dedicated local PostgreSQL")
class PostgresStockAlerts(unittest.IsolatedAsyncioTestCase):
    async def test_concurrent_subscriptions_and_delivery(self):
        schema = "stock_" + uuid4().hex
        engine = create_async_engine("postgresql+asyncpg://wheel_test@127.0.0.1:55439/postgres",
                                     connect_args={"server_settings": {"search_path": schema}})
        sessions = async_sessionmaker(engine, expire_on_commit=False)
        try:
            async with engine.begin() as conn:
                await conn.execute(text(f"CREATE SCHEMA {schema}"))
                await conn.run_sync(db.Base.metadata.create_all)
                await conn.execute(text("ALTER TABLE paypal_stock_waitlist DROP COLUMN attempts, DROP COLUMN next_attempt_at"))
                await db._migrate_stock_notifications(conn)
                await db._migrate_stock_notifications(conn)
            with patch.object(db, "SessionLocal", sessions):
                async with sessions() as session, session.begin():
                    session.add(db.User(id=1, status="approved"))
                await db.set_work_enabled(True)
                subscribed = await asyncio.gather(*(db.subscribe_paypal_stock_waitlist(1, "any") for _ in range(8)))
                self.assertEqual(sum(subscribed), 1)
                await db.add_paypal_tag("@Male")
                await db.add_paypal_tag("@Female", gender="female")
                bot = SimpleNamespace(send_message=AsyncMock(return_value=True))
                results = await asyncio.gather(*(alerts.notify_stock_after_replenishment(bot, gender)
                                                 for gender in ("male", "female") * 6))
                self.assertEqual(sum(results), 1)
                bot.send_message.assert_awaited_once()
                self.assertEqual(await db.list_paypal_stock_waiters("male"), [])
        finally:
            async with engine.begin() as conn:
                await conn.execute(text(f"DROP SCHEMA IF EXISTS {schema} CASCADE"))
            await engine.dispose()
