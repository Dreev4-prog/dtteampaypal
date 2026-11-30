import re
import time
import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

import test_miniapp as ui
from app import db, onboarding, i18n
from aiogram.types import CallbackQuery, Chat, Message, Update, User
from aiogram.exceptions import TelegramNetworkError
from aiogram.methods import GetChatMember


class TranslationTests(unittest.TestCase):
    def test_payload_data_and_payment_details_are_preserved(self):
        raw = '<b>Сумма:</b> 147 € · <code>@Сумма</code> <a href="https://example.test/Сумма">Открыть</a>'
        value = i18n.translate(raw, 'en')
        self.assertIn('<b>Amount:</b> 147 €', value)
        self.assertIn('<code>@Сумма</code>', value)
        self.assertIn('href="https://example.test/Сумма"', value)
        payload = {'name': 'Сумма', 'action': 'кошелёк', 'initial': 'Сумма', 'label': 'Кошелёк', 'amount': 147}
        translated = i18n.localize_payload(payload, 'en')
        self.assertEqual(translated, {**payload, 'label': 'Wallet'})
        self.assertEqual(i18n.translate('PayPal в работе и вся история', 'en'), 'Active PayPal accounts and full history')
        self.assertEqual(i18n.translate('Поиск пользователя по ID или @username', 'en'), 'Find user by ID or @username')
        self.assertEqual(i18n.translate(raw, 'ru'), raw)
        self.assertEqual(i18n.translate('НесуществующийПеревод', 'en'), 'НесуществующийПеревод')

    def test_nested_protected_identity_and_html_do_not_leak_markers(self):
        raw = '<code>Сумма</code> · Сумма: 100 €'
        value = i18n.translate(raw, 'en', protected=('Сумма',))
        self.assertNotIn('\ufff0', value)
        self.assertIn('<code>Сумма</code>', value)


class LanguageAndEntranceTests(unittest.IsolatedAsyncioTestCase):
    asyncSetUp = ui.MiniAppTests.asyncSetUp
    asyncTearDown = ui.MiniAppTests.asyncTearDown
    login = ui.MiniAppTests.login
    act = ui.MiniAppTests.act
    headers = ui.MiniAppTests.headers
    button = ui.MiniAppTests.button
    text = ui.MiniAppTests.text

    async def enable_entrance(self):
        for key, value in {'dt_subscription_required': '1', 'dt_subscription_channel': '-1001778033187',
                           'dt_subscription_invite': 'https://t.me/+TEST_ONLY'}.items():
            await db.set_app_setting(key, value)
        onboarding._checks.clear()

    def member(self, status='member'):
        return SimpleNamespace(status=status, is_member=status == 'restricted')

    async def test_language_is_saved_and_shared_between_bot_and_miniapp(self):
        await self.login()
        await self.act(nav='language')
        await self.act(action=self.button('English'))
        self.assertEqual((await db.get_user(1)).language_code, 'en')
        self.assertEqual(self.view['language'], 'en')
        self.assertIn('Your workday', self.text())
        updates = await self.client.get('/api/updates', headers=self.headers)
        for event in (await updates.json())['events']:
            self.assertNotRegex(event['title'] + event['body'] + event['label'], '[А-Яа-яЁё]')
        await self.act(nav='wallet')
        self.assertIn('WALLET', self.text())
        self.assertNotRegex(self.text(), '[А-Яа-яЁё]')
        await self.act(nav='paypal_request')
        self.assertIn('expected amount', self.text().lower())
        self.assertEqual(self.view['form']['submit'], 'Next — PayPal type')
        await self.act(input={'text': '30'})
        self.assertIn('40', self.text())
        self.assertNotRegex(self.text(), '[А-Яа-яЁё]')
        await self.login()
        self.assertEqual(self.view['language'], 'en')
        await self.act(nav='language')
        await self.act(action=self.button('Русский'))
        self.assertEqual((await db.get_user(1)).language_code, 'ru')
        self.assertIn('Твой рабочий день', self.text())

    async def test_notifications_use_recipient_not_admin_language_and_receipts_are_literal(self):
        await db.set_user_language(1, 'en')
        await db.set_user_language(999, 'ru')
        self.fake.calls.clear()
        await self.bot.send_message(1, 'Оплата подтверждена · заявка #42\nСумма: 100 €')
        await self.bot.send_message(999, 'Оплата подтверждена · заявка #42\nСумма: 100 €')
        self.assertIn('Payment confirmed', self.fake.calls[0].text)
        self.assertIn('Оплата подтверждена', self.fake.calls[1].text)
        with i18n.original_message():
            await self.bot.send_message(1, 'Сумма: 100 € — оригинал чека')
        self.assertEqual(self.fake.calls[-1].text, 'Сумма: 100 € — оригинал чека')

    async def test_existing_approved_user_must_choose_then_subscribe_without_changing_balance(self):
        balance = await db.get_user_balance(1)
        await self.enable_entrance()
        with patch.object(self.bot, 'get_chat_member', new=AsyncMock(return_value=self.member('left'))) as membership:
            await self.login()
            self.assertEqual(self.view['onboarding'], 'language')
            membership.assert_not_awaited()
            await self.act(nav='wallet')
            self.assertEqual(self.view['onboarding'], 'language')
            await self.act(action=self.button('English'))
            self.assertEqual(self.view['onboarding'], 'subscription')
            self.assertIn('Check subscription', self.text())
            await self.act(nav='language')
            self.assertEqual(self.view['route'], 'language')
            await self.act(action=self.button('Русский'))
            self.assertEqual(self.view['onboarding'], 'subscription')
            await self.act(nav='language')
            await self.act(action=self.button('English'))
            link = next(b['url'] for m in self.view['messages'] for row in m['rows'] for b in row if 'url' in b)
            self.assertEqual(link, 'https://t.me/+TEST_ONLY')
            await self.act(action=self.button('Check subscription'))
            self.assertEqual(self.view['onboarding'], 'subscription')
            self.assertIn('Subscription not found', self.text())
            # Explicit verification must notice a new subscription immediately.
            membership.return_value = self.member()
            await self.act(action=self.button('Check subscription'))
            self.assertIsNone(self.view['onboarding'])
            self.assertEqual(self.view['route'], 'home')
            self.assertIn('Your workday', self.text())
        self.assertEqual(await db.get_user_balance(1), balance)
        self.assertEqual((await db.get_user(1)).status, 'approved')

    async def test_manual_approval_still_required_and_blocked_accounts_do_not_gain_access(self):
        await self.enable_entrance()
        with patch.object(self.bot, 'get_chat_member', new=AsyncMock(return_value=self.member())) as membership:
            await self.login(4)
            self.assertIsNone(self.view['onboarding'])
            self.assertIn('закрытый сервис', self.text())
            await self.act(nav='language')
            await self.act(action=self.button('English'))
            self.assertEqual((await db.get_user(4)).status, 'pending')
            self.assertEqual((await db.get_user(4)).language_selected_version, 0)
            membership.assert_not_awaited()
            await db.set_user_access_status(4, 'approved', 999)
            await self.login(4)
            self.assertEqual(self.view['onboarding'], 'language')
            await self.act(action=self.button('English'))
            self.assertIsNone(self.view['onboarding'])
            await db.set_user_access_status(4, 'blocked', 999)
            response = await self.client.get('/api/wheel', headers=self.headers)
            self.assertEqual(response.status, 403)
            self.assertEqual((await db.get_user(4)).status, 'blocked')

    async def test_existing_web_session_and_game_endpoints_cannot_bypass_entrance(self):
        await self.login()
        await self.enable_entrance()
        response = await self.client.get('/api/state', headers=self.headers)
        self.view = await response.json()
        self.assertEqual(self.view['onboarding'], 'language')
        for path in ('/api/wheel', '/api/rope', '/api/updates', '/api/games/statistics', '/api/wheel/test', '/api/rope/test'):
            self.assertEqual((await self.client.get(path, headers=self.headers)).status, 403, path)
        for path, body in (('/api/wheel/spin', {'request_id': 'no-bypass-spin-123'}), ('/api/rope', {'action': 'start', 'nonce': 'no-bypass-run-123'})):
            self.assertEqual((await self.client.post(path, json=body, headers=self.headers)).status, 403, path)
        await self.act(nav='paypal_request')
        self.assertEqual(self.view['onboarding'], 'language')

    async def test_native_old_buttons_and_commands_are_gated(self):
        await self.enable_entrance()
        actor = User(id=1, is_bot=False, first_name='Member')
        msg = Message(message_id=1, date=int(time.time()), chat=Chat(id=1, type='private'), from_user=actor, text='/paypal')
        await self.dp.feed_update(self.bot, Update(update_id=1, message=msg))
        self.assertIn('Choose your language', self.fake.calls[-1].caption)
        cb = CallbackQuery(id='old-wallet', from_user=actor, chat_instance='test', message=msg, data='wallet')
        await self.dp.feed_update(self.bot, Update(update_id=2, callback_query=cb))
        self.assertTrue(any('Choose your language' in (getattr(m, 'caption', '') or '') for m in self.fake.calls))

    async def test_subscription_revocation_and_telegram_outage_fail_closed(self):
        await self.enable_entrance()
        await db.set_user_language(1, 'en')
        with patch.object(self.bot, 'get_chat_member', new=AsyncMock(return_value=self.member())) as membership:
            await self.login()
            self.assertIsNone(self.view['onboarding'])
            onboarding._checks.clear()
            membership.return_value = self.member('left')
            response = await self.client.get('/api/state', headers=self.headers)
            self.view = await response.json()
            self.assertEqual(self.view['onboarding'], 'subscription')
            onboarding._checks.clear()
            membership.side_effect = TelegramNetworkError(method=GetChatMember(chat_id=-1001778033187, user_id=1), message='offline')
            await self.act(action=self.button('Check subscription'))
            self.assertEqual(self.view['onboarding'], 'subscription')
            self.assertIn('Could not check', self.text())
        self.assertEqual((await db.get_user(1)).status, 'approved')
