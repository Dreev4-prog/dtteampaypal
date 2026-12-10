from pathlib import Path
import asyncio
import hashlib
import json
import re
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
from io import BytesIO
from html import escape

from openpyxl import Workbook

from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.exceptions import TelegramAPIError, TelegramBadRequest
from aiogram.filters import Command, CommandStart
from aiogram.types import (
    BufferedInputFile,
    CallbackQuery,
    ChatMemberAdministrator,
    FSInputFile,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    InputMediaPhoto,
    Message,
)

from app import dt_payments_channel
from app.config import settings
from app.keyboards import language_menu, with_language
from app.db import set_user_language
from app.rules import MIN_PAYPAL_AMOUNT, MAX_PAYPAL_AMOUNT, valid_paypal_request_amount
from app.identity import user_id_query
from app.ui import HOME_SUMMARY_TEMPLATE, remove_old_placeholder
from app.ui import admin_dashboard_caption, request_amount_caption, support_caption, user_home_caption, withdrawal_wait_text, withdrawal_retry_date
from app.db import (
    add_paypal_tag,
    add_paypal_tags,
    paypal_is_warming,
    get_warming_paypal_page,
    release_warming_paypals,
    count_available_tags,
    get_requestable_paypal_gender_counts,
    subscribe_paypal_stock_waitlist,
    list_paypal_stock_waiters,
    clear_paypal_stock_waiter_after_notification,
    get_paypal_stock_waitlist_counts,
    count_active_requests,
    count_waiting_requests,
    count_user_paypals,
    create_request,
    create_request_with_work_limit,
    get_user_paypal_work_limit_status,
    set_user_paypal_work_limit,
    get_or_create_user,
    get_user,
    sync_user_profile,
    get_request,
    get_user_requests,
    get_user_requests_by_statuses,
    count_user_requests_by_statuses,
    get_user_profit_summary,
    get_user_counts,
    list_users,
    list_waiting_requests,
    search_users,
    search_users_by_tag,
    issue_paypal,
    mark_paid_by_user,
    set_request_status,
    set_user_access_status,
    submit_membership_application,
    get_paypal_tag,
    get_payment_counts,
    list_payment_requests,
    get_paypal_withdrawal_counts,
    mark_paypal_withdrawn, wait_paypal_withdrawal,
    confirm_payment,
    confirm_working_payment,
    refund_confirmed_payment, get_payment_balance_entry, payout_entries_snapshot,
    mark_payment_not_found,
    mark_payment_problem,
    return_to_payment_check,
    mark_payout_done,
    update_request_amount,
    get_rate_for_amount,
    get_effective_rate_for_request,
    get_happy_hours_campaign,
    get_open_happy_hours_campaign,
    create_happy_hours_campaign,
    save_happy_hours_post,
    stop_happy_hours_campaign,
    list_happy_hours_campaigns,
    get_happy_hours_stats,
    list_rate_rules,
    upsert_rate_rule,
    delete_rate_rule,
    get_finance_summary,
    create_paypal_return, list_paypal_returns, get_paypal_return, resolve_paypal_return,
    get_paypal_database_counts, get_paypal_gender_counts,
    list_paypal_tags, set_paypal_tag_status, set_paypal_tag_gender,
    get_gestop_date_groups, list_gestop_tags,
    delete_free_paypal_tag, delete_gestop_paypal_tag, restore_deleted_paypal_tag,
    get_deleted_working_request, list_deleted_working_requests,
    restore_deleted_paypal_to_work, get_active_requests_for_tag,
    cancel_duplicate_working_request,
    get_working_dates, get_working_requests_by_date, mark_collection_notified,
    confirm_paypal_keep, user_return_paypal_after_warning, list_unconfirmed_collection,
    admin_recall_working_request, bulk_delete_working_day, search_working_requests,
    get_app_setting, set_app_setting, is_work_enabled, set_work_enabled,
    is_auto_issue_enabled, set_auto_issue_enabled,
    list_approved_user_ids, mark_payment_gs,
    get_dashboard_summary, get_user_crm_stats, global_admin_search, get_period_statistics,
    ensure_dt_payments_tag, get_dt_payments_tag_profile, change_dt_payments_tag,
    DT_PAYMENTS_CHANNEL, get_dt_payments_feed, get_dt_payments_ranking,
    get_user_payout_method, set_user_payout_method, get_user_balance,
    get_user_home_summary,
    list_users_with_available_balance, get_payout_user_details, complete_manual_payout,
    list_manual_payouts, get_manual_payout, get_payout_dashboard_counts,
)
from app.keyboards import (
    admin_check_menu,
    payment_problem_photo_menu,
    paypal_payments_hub_menu,
    admin_main_menu,
    admin_request_menu,
    request_cancel_menu,
    paypal_queue_menu,
    queue_request_menu,
    back_home,
    main_menu,
    membership_admin_menu,
    membership_apply_menu,
    member_card_menu,
    members_list_menu,
    members_menu,
    cancel_search_menu,
    paid_button,
    payments_menu,
    payments_list_menu,
    payment_card_menu,
    payment_refund_confirmation_menu,
    payout_confirmation_menu,
    user_amount_confirmation_menu,
    admin_amount_confirmation_menu,
    rates_menu,
    happy_hours_menu,
    happy_hours_cancel_menu,
    happy_hours_photo_menu,
    happy_hours_launch_confirm_menu,
    happy_hours_preview_menu,
    finance_menu,
    rate_cancel_menu,
    my_paypals_menu,
    my_paypals_back_menu,
    my_paypals_history_menu,
    my_paypals_waiting_list_menu,
    my_paypal_waiting_card_menu,
    paid_or_return_menu, return_reasons_menu, return_confirm_menu, returns_menu,
    return_card_menu, return_checked_menu, paypal_database_menu, paypal_list_menu,
    gestop_dates_menu, gestop_tags_menu, gestop_card_menu, gestop_delete_confirm_menu,
    paypal_card_admin_menu, paypal_gender_edit_menu,
    paypal_delete_confirm_menu, paypal_restore_confirm_menu,
    paypal_restore_working_confirm_menu, paypal_restore_working_users_menu,
    working_dates_menu, working_day_menu, collection_choice_menu, collect_take_confirm_menu,
    working_card_menu, duplicate_cancel_confirm_menu, working_notify_confirm_menu,
    collection_return_confirm_menu, working_recall_confirm_menu,
    working_delete_day_confirm_menu, working_search_results_menu,
    working_search_cancel_menu, work_control_menu, work_edit_cancel_menu, work_image_edit_menu,
    paypal_add_photo_menu, paypal_add_confirm_menu, paypal_add_cancel_menu, gender_choice_menu,
    paypal_add_timing_menu,
    request_gender_choice_menu, paypal_stock_empty_menu, paypal_stock_missing_menu,
    paypal_stock_available_menu,
    broadcast_photo_menu, broadcast_confirm_menu, gs_photo_menu,
    global_search_cancel_menu, global_search_results_menu, crm_user_menu, user_paypal_limit_menu, statistics_period_menu, quick_notify_menu,
    content_menu, content_cancel_menu, content_image_menu,
    dt_payments_menu, dt_payments_ranking_menu, dt_payments_tag_menu,
    dt_payments_tag_cancel_menu, dt_payments_admin_menu, dt_payments_channel_menu,
    payout_method_menu, wallet_menu, payout_method_wallet_menu, payout_history_menu, payout_history_card_menu, payouts_users_menu, payout_user_menu, manual_payout_cancel_menu,
)

router = Router()


class MemberSearch(StatesGroup):
    query = State()


class MemberTagSearch(StatesGroup):
    query = State()


class UserPaypalLimitForm(StatesGroup):
    value = State()


class PaypalRequestForm(StatesGroup):
    amount = State()
    gender = State()
    screenshot = State()


class DTPaymentsChannelForm(StatesGroup):
    channel = State()


class DTPaymentsTagForm(StatesGroup):
    new_tag = State()


class PaymentAmountForm(StatesGroup):
    user_amount = State()
    admin_amount = State()
    admin_edit_amount = State()


class ManualPayoutForm(StatesGroup):
    check = State()


class RateForm(StatesGroup):
    add_rule = State()
    edit_rule = State()


class HappyHoursForm(StatesGroup):
    start_time = State()
    end_time = State()
    min_amount = State()
    percent = State()
    text = State()
    photo = State()


class ReturnForm(StatesGroup):
    custom_reason = State()
    reject_reason = State()


class WorkingSearch(StatesGroup):
    query = State()


class WorkMessageForm(StatesGroup):
    text = State()
    image = State()


class BroadcastForm(StatesGroup):
    text = State()
    photo = State()


class PaymentProblemForm(StatesGroup):
    screenshot = State()


class GSForm(StatesGroup):
    screenshot = State()


class GlobalSearchForm(StatesGroup):
    query = State()


class QuickNotifyForm(StatesGroup):
    text = State()


class ContentForm(StatesGroup):
    text = State()
    image = State()


class PaypalAddForm(StatesGroup):
    timing = State()
    gender = State()
    tag = State()
    photo = State()
    bulk = State()
BASE_DIR = Path(__file__).resolve().parent.parent
ASSETS_DIR = BASE_DIR / "assets"

BANNERS = {
    "home": ASSETS_DIR / "home_summary_v2521.png",
    "paypal": ASSETS_DIR / "request_v2.jpg",
    "requests": ASSETS_DIR / "requests.jpg",
    "profile": ASSETS_DIR / "profile_v2.jpg",
    "links": ASSETS_DIR / "links.jpg",
    "support": ASSETS_DIR / "support_v2.jpg",
    "issued": ASSETS_DIR / "issued_v2.jpg",
    "admin": ASSETS_DIR / "admin_v2.jpg",
    "payments": ASSETS_DIR / "payments_v2.jpg",
    "database": ASSETS_DIR / "database_v2.jpg",
    "broadcast": ASSETS_DIR / "broadcast_v2.jpg",
}
CLUB_ART = BASE_DIR / "app" / "miniapp_static" / "art"
for _section, _scene in {
    "home": "home", "paypal": "paypal", "requests": "check", "profile": "support",
    "support": "support", "issued": "paypal", "admin": "home", "payments": "check",
    "database": "paypal", "broadcast": "support", "links": "support",
}.items():
    if (CLUB_ART / f"{_scene}.jpg").is_file():
        BANNERS[_section] = CLUB_ART / f"{_scene}.jpg"


def is_admin(user_id: int) -> bool:
    return user_id in settings.admin_ids


async def render_screen(
    target: Message | CallbackQuery,
    banner: str,
    caption: str,
    reply_markup=None,
    photo_file_id: str = "",
) -> Message:
    """Показывает экран; длинные подписи отправляет обычным текстом."""
    from app.miniapp_transport import web_context
    mini_session = web_context.get()
    if mini_session is not None:
        mini_session.banner = banner
    # Count the HTML source conservatively, including UTF-16 emoji pairs.
    # Telegram allows only 1024 characters in a photo caption.
    text_screen = len(caption.encode("utf-16-le")) // 2 > 1024
    photo = photo_file_id or FSInputFile(BANNERS[banner])

    if isinstance(target, Message):
        if text_screen:
            return await target.answer(caption, reply_markup=reply_markup)
        return await target.answer_photo(photo=photo, caption=caption, reply_markup=reply_markup)

    message = target.message
    if text_screen and not message.photo:
        try:
            return await message.edit_text(caption, reply_markup=reply_markup)
        except TelegramBadRequest as exc:
            if "message is not modified" in exc.message.lower():
                return message
    elif not text_screen and message.photo:
        media = InputMediaPhoto(media=photo, caption=caption)
        try:
            return await message.edit_media(media=media, reply_markup=reply_markup)
        except TelegramBadRequest as exc:
            if "message is not modified" in exc.message.lower():
                return message

    # Keep the current menu usable if Telegram rejects the replacement.
    if text_screen:
        replacement = await target.bot.send_message(
            chat_id=message.chat.id,
            text=caption,
            reply_markup=reply_markup,
        )
    else:
        replacement = await target.bot.send_photo(
            chat_id=message.chat.id,
            photo=photo,
            caption=caption,
            reply_markup=reply_markup,
        )

    try:
        await message.delete()
    except TelegramBadRequest:
        pass

    return replacement


async def render_custom_photo_screen(
    target: Message | CallbackQuery,
    default_banner: str,
    photo_file_id: str,
    caption: str,
    reply_markup=None,
) -> Message:
    """Render local banner or Telegram file_id stored in settings."""
    return await render_screen(target, default_banner, caption, reply_markup, photo_file_id)


async def show_home(target: Message | CallbackQuery) -> None:
    user_id = target.from_user.id
    user = await sync_user_profile(
        user_id,
        target.from_user.username,
        target.from_user.full_name,
    )

    if user is None:
        username = target.from_user.username
        user = await get_or_create_user(
            user_id,
            username,
            target.from_user.full_name,
        )

    from app.onboarding import gate, show_gate
    screen = await gate(target.bot, user)
    if screen:
        await show_gate(target, screen)
        return

    if user.status == "blocked":
        await render_screen(
            target,
            "home",
            "🚫 <b>Доступ заблокирован</b>\n\n"
            "Вы не можете пользоваться сервисом.",
            with_language(),
        )
        return

    if user.status == "rejected":
        await render_screen(
            target,
            "home",
            "❌ <b>Заявка отклонена</b>\n\n"
            "Доступ к сервису не предоставлен. По вопросам обратитесь в поддержку.",
            with_language(),
        )
        return

    if user.status != "approved":
        if user.applied_at is None:
            caption = (
                "<b>DT TEAM</b>\n\n"
                "🔐 Это закрытый сервис.\n"
                "Для доступа к PayPal необходимо подать заявку на вступление."
            )
            markup = membership_apply_menu()
        else:
            caption = (
                "⏳ <b>Заявка отправлена</b>\n\n"
                "Ожидайте решения администратора. После одобрения вам откроется главное меню."
            )
            markup = None
        await render_screen(target, "home", caption, with_language(markup))
        return

    work_enabled = await is_work_enabled()
    summary = await get_user_home_summary(user_id)
    template = await get_app_setting("content_home_text", HOME_SUMMARY_TEMPLATE)
    home_text = user_home_caption(work_enabled, summary=summary, template=template)
    home_image = await get_app_setting("content_home_image", "")
    await render_custom_photo_screen(target, "home", home_image, home_text, main_menu())


async def has_access(callback: CallbackQuery) -> bool:
    # Telegram ID is the permanent identity. Username/full name are mutable
    # and are refreshed on every ordinary user callback.
    user = await sync_user_profile(
        callback.from_user.id,
        callback.from_user.username,
        callback.from_user.full_name,
    )
    if user is None:
        user = await get_user(callback.from_user.id)

    if user is not None and user.status == "approved":
        return True

    await show_home(callback)
    await callback.answer(
        "Сначала дождитесь одобрения",
        show_alert=True,
    )
    return False


@router.callback_query(F.data == "subscription_check")
async def subscription_check_handler(callback: CallbackQuery, state: FSMContext) -> None:
    from app.onboarding import gate, show_gate
    user = await get_user(callback.from_user.id)
    await callback.answer()
    screen = await gate(callback.bot, user, force=True)
    if not screen or not screen.get("preserve_state"):
        await state.clear()
    if screen:
        await show_gate(callback, screen)
    else:
        await show_home(callback)


@router.message(Command("language", "lang"))
async def language_command(message: Message, state: FSMContext) -> None:
    await state.clear()
    user = await get_or_create_user(message.from_user.id, message.from_user.username, message.from_user.full_name)
    await message.answer("🌐 <b>Язык / Language</b>\n\nВыберите язык / Choose your language", reply_markup=language_menu(user.language_code))


@router.callback_query(F.data == "language")
async def language_handler(callback: CallbackQuery, state: FSMContext) -> None:
    await state.clear()
    user = await get_or_create_user(callback.from_user.id, callback.from_user.username, callback.from_user.full_name)
    await render_screen(callback, "profile", "🌐 <b>Язык / Language</b>\n\nВыберите язык / Choose your language", language_menu(user.language_code))
    await callback.answer()


@router.callback_query(F.data.startswith("language_set:"))
async def language_set_handler(callback: CallbackQuery, state: FSMContext) -> None:
    language = callback.data.split(":", 1)[1]
    if language not in {"ru", "en"}:
        await callback.answer("Недоступный язык", show_alert=True)
        return
    await get_or_create_user(callback.from_user.id, callback.from_user.username, callback.from_user.full_name)
    await set_user_language(callback.from_user.id, language)
    await state.clear()
    await callback.answer("✅ Язык сохранён" if language == "ru" else "✅ Language saved")
    await show_home(callback)
    # Telegram command menus follow the explicit preference as well.
    from app.bot_commands import set_user_commands
    try:
        await set_user_commands(callback.bot, callback.from_user.id, language)
    except TelegramAPIError:
        pass  # A menu API failure must not undo the saved language.


@router.message(CommandStart())
async def start(message: Message, state: FSMContext) -> None:
    await state.clear()
    await get_or_create_user(message.from_user.id, message.from_user.username, message.from_user.full_name)
    await show_home(message)


@router.message(Command("menu"))
async def menu_command(message: Message, state: FSMContext) -> None:
    await state.clear()
    await get_or_create_user(message.from_user.id, message.from_user.username, message.from_user.full_name)
    await show_home(message)


@router.message(Command("user"))
async def user_lookup_command(message: Message, state: FSMContext) -> None:
    if not is_admin(message.from_user.id):
        return
    await state.clear()
    parts = (message.text or "").split(maxsplit=1)
    await state.set_state(MemberTagSearch.query)
    if len(parts) == 1:
        await message.answer(
            "👤 Введите Telegram ID или @username пользователя.\n"
            "Например: <code>123456789</code> или <code>@username</code>.",
            reply_markup=cancel_search_menu(),
        )
        return
    await _send_user_lookup_result(message, state, parts[1])


@router.message(Command("paypal"))
async def paypal_command(message: Message, state: FSMContext) -> None:
    await get_or_create_user(message.from_user.id, message.from_user.username, message.from_user.full_name)
    user = await get_user(message.from_user.id)
    if user is None or user.status != "approved":
        await state.clear()
        await show_home(message)
        return
    if not await is_work_enabled():
        await state.clear()
        await message.answer(
            "🔴 <b>Сейчас STOP WORK</b>\n\n"
            "Новые заявки на PayPal временно отключены. Вы можете продолжить работу "
            "с PayPal, которые уже получили.",
            reply_markup=back_home(),
        )
        return
    active = await count_active_requests(message.from_user.id)
    if active >= 2:
        await state.clear()
        await message.answer(
            "❌ У вас уже есть 2 заявки, ожидающие выдачи. Дождитесь обработки одной из них.",
            reply_markup=back_home(),
        )
        return
    await state.clear()
    await state.set_state(PaypalRequestForm.amount)
    await message.answer_photo(
        photo=FSInputFile(BANNERS["paypal"]),
        caption=await _paypal_amount_prompt(),
        reply_markup=request_cancel_menu(),
    )


@router.message(Command("support"))
async def support_command(message: Message, state: FSMContext) -> None:
    await state.clear()
    await get_or_create_user(message.from_user.id, message.from_user.username, message.from_user.full_name)
    user = await get_user(message.from_user.id)
    if user is None or user.status != "approved":
        await show_home(message)
        return
    await message.answer_photo(
        photo=FSInputFile(BANNERS["support"]),
        caption=await get_app_setting("content_support_text", support_caption()),
        reply_markup=back_home(),
    )


@router.callback_query(F.data == "home")
async def home(callback: CallbackQuery) -> None:
    await show_home(callback)
    await callback.answer()


@router.callback_query(F.data == "membership_apply")
async def membership_apply(callback: CallbackQuery) -> None:
    user = await submit_membership_application(callback.from_user.id)
    if user is None:
        await callback.answer("Пользователь не найден", show_alert=True)
        return
    if user.status == "approved":
        await show_home(callback)
        await callback.answer("Доступ уже одобрен")
        return
    if user.status == "blocked":
        await show_home(callback)
        await callback.answer("Доступ заблокирован", show_alert=True)
        return

    username = f"@{callback.from_user.username}" if callback.from_user.username else "не указан"
    full_name = callback.from_user.full_name or "не указано"
    for admin_id in settings.admin_ids:
        await callback.bot.send_message(
            admin_id,
            "📥 <b>Новая заявка на вступление</b>\n\n"
            f"👤 Имя: {full_name}\n"
            f"📛 Username: {username}\n"
            f"🆔 ID: <code>{callback.from_user.id}</code>",
            reply_markup=membership_admin_menu(callback.from_user.id),
        )

    await show_home(callback)
    await callback.answer("Заявка отправлена")


@router.callback_query(F.data.startswith("membership_approve:"))
async def membership_approve(callback: CallbackQuery) -> None:
    if not is_admin(callback.from_user.id):
        await callback.answer("Нет доступа", show_alert=True)
        return
    user_id = int(callback.data.split(":", 1)[1])
    user = await set_user_access_status(user_id, "approved", callback.from_user.id)
    if user is None:
        await callback.answer("Пользователь не найден", show_alert=True)
        return
    from app.onboarding import gate
    entrance = await gate(callback.bot, user)
    caption = "🎉 <b>Ваша заявка одобрена!</b>\n\n" + (
        entrance["text"] if entrance else "Добро пожаловать в DT Team. Теперь вам доступны все функции сервиса.")
    await callback.bot.send_photo(
        user_id, photo=FSInputFile(BANNERS["home"]), caption=caption,
        reply_markup=entrance["markup"] if entrance else main_menu(),
    )
    await callback.message.edit_text(callback.message.html_text + "\n\n✅ <b>Одобрено</b>")
    await callback.answer("Пользователь одобрен")


@router.callback_query(F.data.startswith("membership_reject:"))
async def membership_reject(callback: CallbackQuery) -> None:
    if not is_admin(callback.from_user.id):
        await callback.answer("Нет доступа", show_alert=True)
        return
    user_id = int(callback.data.split(":", 1)[1])
    user = await set_user_access_status(user_id, "rejected", callback.from_user.id)
    if user is None:
        await callback.answer("Пользователь не найден", show_alert=True)
        return
    await callback.bot.send_photo(
        user_id,
        photo=FSInputFile(BANNERS["home"]),
        caption=(
            "❌ <b>Ваша заявка отклонена</b>\n\n"
            "По вопросам обратитесь в поддержку."
        ),
    )
    await callback.message.edit_text(callback.message.html_text + "\n\n❌ <b>Отклонено</b>")
    await callback.answer("Заявка отклонена")


@router.callback_query(F.data.startswith("membership_block:"))
async def membership_block(callback: CallbackQuery) -> None:
    if not is_admin(callback.from_user.id):
        await callback.answer("Нет доступа", show_alert=True)
        return
    user_id = int(callback.data.split(":", 1)[1])
    user = await set_user_access_status(user_id, "blocked", callback.from_user.id)
    if user is None:
        await callback.answer("Пользователь не найден", show_alert=True)
        return
    await callback.bot.send_message(user_id, "🚫 Ваш доступ к сервису заблокирован.")
    await callback.message.edit_text(callback.message.html_text + "\n\n🚫 <b>Заблокирован</b>")
    await callback.answer("Пользователь заблокирован")


async def _notify_paypal_stock_waiters(
    bot,
    gender: str,
    available_count: int,
) -> int:
    """Notify subscribers once when the requested PayPal type is available."""
    if gender not in {"male", "female"} or available_count <= 0:
        return 0

    user_ids = await list_paypal_stock_waiters(gender)
    if not user_ids:
        return 0

    is_male = gender == "male"
    title = (
        "🟢 <b>МУЖСКИЕ PAYPAL СНОВА ДОСТУПНЫ</b>"
        if is_male
        else "🟢 <b>ЖЕНСКИЕ PAYPAL СНОВА ДОСТУПНЫ</b>"
    )
    type_line = "👨 Мужские" if is_male else "👩 Женские"
    sent = 0

    for user_id in user_ids:
        try:
            await bot.send_message(
                user_id,
                f"{title}\n\n"
                f"{type_line} PayPal появились в наличии.\n"
                f"Сейчас доступно для новых заявок: "
                f"<b>{available_count}</b>\n\n"
                "Можете создать новую заявку.",
                reply_markup=paypal_stock_available_menu(),
            )
            await clear_paypal_stock_waiter_after_notification(
                user_id,
                gender,
            )
            sent += 1
        except Exception:
            # Keep the subscription if Telegram delivery failed.
            pass

    return sent


async def _notify_stock_after_replenishment(
    bot,
    gender: str,
) -> int:
    counts = await get_requestable_paypal_gender_counts()
    return await _notify_paypal_stock_waiters(
        bot,
        gender,
        counts.get(gender, 0),
    )


def _paypal_work_limit_user_text(info: dict) -> str:
    limit = int(info["limit"])
    used = int(info["used"])
    return (
        f"⛔ <b>Вы уже взяли максимум PayPal ({used}/{limit})</b>\n\n"
        "Завершите оплату одного из них — после проверки сможете взять новый."
    )


async def _get_reached_paypal_work_limit(user_id: int) -> dict | None:
    info = await get_user_paypal_work_limit_status(user_id)
    if info.get("limit") is not None and info.get("reached"):
        return info
    return None


async def _minimum_paypal_notice() -> str:
    return f"Минимальная сумма — <b>{MIN_PAYPAL_AMOUNT} €</b>."


async def _paypal_amount_prompt() -> str:
    template = await get_app_setting("content_paypal_text", request_amount_caption())
    return remove_old_placeholder(template, "minimum")


async def _reject_stale_request_amount(target, state: FSMContext) -> bool:
    """Old FSM steps must also obey the minimum after an update."""
    data = await state.get_data()
    if valid_paypal_request_amount(data.get("amount")):
        return False
    await state.update_data(amount=None, paypal_gender=None)
    await state.set_state(PaypalRequestForm.amount)
    await target.answer(
        await _minimum_paypal_notice() + "\nВведите сумму от 40 до 100000 €.",
        reply_markup=request_cancel_menu(),
    )
    return True


@router.callback_query(F.data == "paypal_request")
async def paypal_request(callback: CallbackQuery, state: FSMContext) -> None:
    if not await has_access(callback):
        return
    if not await is_work_enabled():
        await callback.answer("Сейчас STOP WORK. Новые заявки временно отключены.", show_alert=True)
        return

    work_limit = await _get_reached_paypal_work_limit(callback.from_user.id)
    if work_limit is not None:
        await callback.answer(
            "Вы уже взяли максимум PayPal. "
            "Завершите оплату одного из них — после проверки сможете взять новый.",
            show_alert=True,
        )
        return

    active = await count_active_requests(callback.from_user.id)
    if active >= 2:
        await callback.answer(
            "У вас уже есть 2 активные заявки. Дождитесь обработки одной из них.",
            show_alert=True,
        )
        return

    stock = await get_requestable_paypal_gender_counts(
        callback.from_user.id
    )
    if stock["total"] <= 0:
        await state.clear()
        await render_screen(
            callback,
            "paypal",
            "💳 <b>PAYPAL ВРЕМЕННО ЗАКОНЧИЛИСЬ</b>\n\n"
            "Сейчас все PayPal разобрали. Ожидайте пополнения.\n\n"
            "Нажмите кнопку ниже, и бот сообщит вам, "
            "как только PayPal снова появятся.",
            paypal_stock_empty_menu(),
        )
        await callback.answer()
        return

    await state.clear()
    await state.set_state(PaypalRequestForm.amount)
    paypal_text = await _paypal_amount_prompt()
    await render_screen(
        callback,
        "paypal",
        paypal_text,
        request_cancel_menu(),
    )
    await callback.answer()


@router.message(PaypalRequestForm.amount)
async def paypal_amount_input(message: Message, state: FSMContext) -> None:
    user = await get_user(message.from_user.id)
    if user is None or user.status != "approved":
        await state.clear()
        return
    if not await is_work_enabled():
        await state.clear()
        await message.answer("🛑 Сейчас STOP WORK. Создание новых заявок остановлено.", reply_markup=back_home())
        return
    raw = (message.text or "").strip().replace("€", "").replace(" ", "")
    digits = raw[1:] if raw.startswith("-") else raw
    if not digits.isascii() or not digits.isdigit():
        await message.answer(
            "Введите сумму целым числом, например: <code>75</code>.",
            reply_markup=request_cancel_menu(),
        )
        return
    if raw.startswith("-"):
        await message.answer(await _minimum_paypal_notice(), reply_markup=request_cancel_menu())
        return
    raw = raw.lstrip("0") or "0"
    if len(raw) > 6:
        await message.answer("Введите сумму от 40 до 100000 €.", reply_markup=request_cancel_menu())
        return
    amount = int(raw)
    if amount < MIN_PAYPAL_AMOUNT:
        await message.answer(
            "❌ PayPal не выдан. " + await _minimum_paypal_notice() + "\nВведите сумму от 40 €.",
            reply_markup=request_cancel_menu(),
        )
        return
    if amount > MAX_PAYPAL_AMOUNT:
        await message.answer("Введите сумму от 40 до 100000 €.", reply_markup=request_cancel_menu())
        return

    work_limit = await _get_reached_paypal_work_limit(message.from_user.id)
    if work_limit is not None:
        await state.clear()
        await message.answer(
            _paypal_work_limit_user_text(work_limit),
            reply_markup=back_home(),
        )
        return

    active = await count_active_requests(message.from_user.id)
    if active >= 2:
        await state.clear()
        await message.answer("❌ У вас уже есть 2 активные заявки. Дождитесь обработки одной из них.", reply_markup=back_home())
        return
    stock = await get_requestable_paypal_gender_counts(
        message.from_user.id
    )
    if stock["total"] <= 0:
        await state.clear()
        await render_screen(
            message,
            "paypal",
            "💳 <b>PAYPAL ВРЕМЕННО ЗАКОНЧИЛИСЬ</b>\n\n"
            "Пока вы оформляли заявку, все свободные PayPal разобрали.\n\n"
            "Нажмите «Уведомить о пополнении», и бот сообщит, "
            "когда PayPal снова появятся.",
            paypal_stock_empty_menu(),
        )
        return

    await state.update_data(amount=amount)
    await state.set_state(PaypalRequestForm.gender)

    lines = [
        "🚻 <b>Какой PayPal вам нужен?</b>",
        "",
        f"👨 Мужские: <b>{stock['male']}</b>",
        f"👩 Женские: <b>{stock['female']}</b>",
    ]
    if stock["male"] <= 0:
        lines.append("\nМужские сейчас закончились — кнопка выбора скрыта.")
    if stock["female"] <= 0:
        lines.append("\nЖенские сейчас закончились — кнопка выбора скрыта.")

    await message.answer(
        "\n".join(lines),
        reply_markup=request_gender_choice_menu(stock),
    )


@router.callback_query(PaypalRequestForm.gender, F.data.startswith("request_gender:"))
async def paypal_gender_choice(callback: CallbackQuery, state: FSMContext) -> None:
    gender = callback.data.split(":", 1)[1]
    if gender not in {"male", "female"}:
        await callback.answer("Неизвестный тип PayPal", show_alert=True)
        return

    if await _reject_stale_request_amount(callback.message, state):
        await callback.answer()
        return

    work_limit = await _get_reached_paypal_work_limit(callback.from_user.id)
    if work_limit is not None:
        await state.clear()
        await callback.message.answer(
            _paypal_work_limit_user_text(work_limit),
            reply_markup=back_home(),
        )
        await callback.answer(
            "Вы уже взяли максимум PayPal. "
            "После проверки одной из оплат сможете взять новый.",
            show_alert=True,
        )
        return

    stock = await get_requestable_paypal_gender_counts(
        callback.from_user.id
    )
    if stock.get(gender, 0) <= 0:
        if stock["total"] <= 0:
            await state.clear()
            await render_screen(
                callback,
                "paypal",
                "💳 <b>PAYPAL ВРЕМЕННО ЗАКОНЧИЛИСЬ</b>\n\n"
                "Этот PayPal только что забрал другой пользователь, "
                "и свободных вариантов больше нет.\n\n"
                "Подпишитесь на уведомление о пополнении.",
                paypal_stock_empty_menu(),
            )
        else:
            label = "Мужские" if gender == "male" else "Женские"
            await callback.message.edit_text(
                f"⚠️ <b>{label} PayPal только что закончились</b>\n\n"
                f"👨 Мужские: <b>{stock['male']}</b>\n"
                f"👩 Женские: <b>{stock['female']}</b>\n\n"
                "Выберите доступный тип или подпишитесь на уведомление.",
                reply_markup=request_gender_choice_menu(stock),
            )
        await callback.answer(
            "Этот тип PayPal уже закончился",
            show_alert=True,
        )
        return

    await state.update_data(paypal_gender=gender)
    await state.set_state(PaypalRequestForm.screenshot)
    await callback.message.answer(
        "📷 <b>Подтверждение</b>\n\n"
        "Пришлите скриншот, подтверждающий, что вы готовы оплатить через "
        "PayPal Friends & Family.\n\n"
        "Нужно отправить именно фотографию или изображение.",
        reply_markup=request_cancel_menu(),
    )
    await callback.answer()


async def _send_auto_issued_paypal(
    message: Message,
    req,
    tag,
) -> None:
    campaign = await get_happy_hours_campaign(req.happy_hours_campaign_id)
    promo_text = ""
    if (
        campaign is not None
        and campaign.is_enabled == 1
        and datetime.utcnow() < campaign.end_at
    ):
        if req.amount >= campaign.min_amount:
            promo_text = (
                "\n🔥 <b>HAPPY HOURS</b>\n"
                f"📈 Повышенный процент: <b>{campaign.percent}%</b>\n"
                f"💶 Условие: от <b>{campaign.min_amount} €</b>\n"
                f"⏳ Нажмите «Я оплатил» до "
                f"<b>{format_happy_clock(campaign.end_at)} МСК</b>, "
                "чтобы процент зафиксировался.\n"
            )
        else:
            promo_text = (
                "\n🔥 <b>HAPPY HOURS</b>\n"
                f"Акция действует от <b>{campaign.min_amount} €</b>. "
                "Для этой суммы применяется стандартный процент.\n"
            )

    caption = (
        "✅ <b>PayPal выдан</b>\n\n"
        f"Заявка: <b>#{req.id}</b>\n"
        f"Сумма: <b>{req.amount} €</b>\n"
        f"PayPal: <code>{tag.tag}</code>\n"
        f"🕒 Выдан: <b>{format_dt(req.processed_at)}</b>\n"
        f"{promo_text}\n"
        "После оплаты нажмите кнопку ниже."
    )

    await message.bot.send_photo(
        req.user_id,
        photo=tag.photo_file_id or FSInputFile(BANNERS["issued"]),
        caption=caption,
        reply_markup=paid_button(req.id),
    )


@router.message(PaypalRequestForm.screenshot, F.photo)
async def paypal_screenshot_input(message: Message, state: FSMContext) -> None:
    user = await get_user(message.from_user.id)
    if user is None or user.status != "approved":
        await state.clear()
        return
    if not await is_work_enabled():
        await state.clear()
        await message.answer("🛑 Сейчас STOP WORK. Создание новых заявок остановлено.", reply_markup=back_home())
        return

    if await _reject_stale_request_amount(message, state):
        return

    work_limit = await _get_reached_paypal_work_limit(message.from_user.id)
    if work_limit is not None:
        await state.clear()
        await message.answer(
            _paypal_work_limit_user_text(work_limit),
            reply_markup=back_home(),
        )
        return

    active = await count_active_requests(message.from_user.id)
    if active >= 2:
        await state.clear()
        await message.answer("❌ У вас уже есть 2 активные заявки.", reply_markup=back_home())
        return
    data = await state.get_data()
    amount = data["amount"]
    screenshot_file_id = message.photo[-1].file_id
    gender = data.get("paypal_gender", "male")

    stock = await get_requestable_paypal_gender_counts(
        message.from_user.id
    )
    if stock.get(gender, 0) <= 0:
        await state.clear()
        label = "мужские" if gender == "male" else "женские"
        await message.answer(
            "⚠️ <b>PayPal закончились во время оформления заявки</b>\n\n"
            f"Сейчас {label} PayPal недоступны. "
            "Заявка не создана и место не занято.\n\n"
            "Можно подписаться на уведомление о пополнении.",
            reply_markup=paypal_stock_missing_menu(gender),
        )
        return

    req, create_info = await create_request_with_work_limit(
        message.from_user.id,
        amount,
        screenshot_file_id,
        gender,
    )
    await state.clear()

    if req is None:
        if create_info.get("reason") == "invalid_amount":
            await message.answer(await _minimum_paypal_notice(), reply_markup=back_home())
        elif create_info.get("reason") == "work_limit":
            await message.answer(
                _paypal_work_limit_user_text(create_info),
                reply_markup=back_home(),
            )
        else:
            await message.answer(
                "Не удалось создать заявку. Попробуйте ещё раз.",
                reply_markup=back_home(),
            )
        return

    auto_enabled = await is_auto_issue_enabled()

    # Recipient always sees the same neutral flow. AUTO is an internal
    # administrator mode and is never exposed in user-facing messages.
    await message.answer(
        f"✅ <b>Заявка #{req.id} принята</b>\n\n"
        f"Сумма: <b>{amount} €</b>\n"
        f"Тип: {'👨 Мужской' if gender == 'male' else '👩 Женский'}\n"
        "Скриншот получен. Ожидайте выдачи PayPal.",
        reply_markup=back_home(),
    )

    auto_req = None
    auto_tag = None
    if auto_enabled and await is_work_enabled():
        # Intentional delay makes AUTO indistinguishable from ordinary
        # administrator processing for the recipient.
        await asyncio.sleep(10)

        # Re-check mode after the delay. If the administrator disabled AUTO
        # or STOP WORK was enabled during these 10 seconds, leave the request
        # in the normal queue.
        if (
            await is_auto_issue_enabled()
            and await is_work_enabled()
        ):
            # issue_paypal is the authoritative stock check and uses row locks
            # + skip_locked, preventing double issuance under concurrency.
            auto_req, auto_tag = await issue_paypal(req.id)

    username = (
        f"@{message.from_user.username}"
        if message.from_user.username
        else "без username"
    )

    if auto_req is not None and auto_tag is not None:
        try:
            await _send_auto_issued_paypal(
                message,
                auto_req,
                auto_tag,
            )
        except Exception:
            # Issuance is already safely stored in DB. Admins still receive
            # the internal AUTO event below.
            pass

        admin_caption = (
            f"🤖 <b>АВТОВЫДАЧА · заявка #{auto_req.id}</b>\n\n"
            f"👤 {message.from_user.full_name}\n"
            f"Username: {username}\n"
            f"🆔 <code>{message.from_user.id}</code>\n"
            f"💶 Сумма: <b>{amount} €</b>\n"
            f"🚻 Тип: {'👨 Мужской' if gender == 'male' else '👩 Женский'}\n"
            f"💳 Выдан: <code>{auto_tag.tag}</code>\n"
            f"🕒 {format_dt(auto_req.processed_at)}\n"
            "⏱ Автовыдача: задержка 10 секунд\n\n"
            "✅ Действий от администратора не требуется."
        )
        for admin_id in settings.admin_ids:
            try:
                await message.bot.send_photo(
                    admin_id,
                    photo=screenshot_file_id,
                    caption=admin_caption,
                )
            except Exception:
                pass
        return

    # Manual fallback: AUTO is off, was disabled during the delay, STOP WORK
    # was enabled, or stock disappeared before the row-locked issuance.
    caption = (
        f"📥 <b>Новая заявка PayPal #{req.id}</b>\n\n"
        f"👤 {message.from_user.full_name}\n"
        f"Username: {username}\n"
        f"🆔 <code>{message.from_user.id}</code>\n"
        f"💶 Сумма: <b>{amount} €</b>\n"
        f"🚻 Тип: {'👨 Мужской' if gender == 'male' else '👩 Женский'}\n"
        "📷 Подтверждение Friends & Family приложено."
    )
    for admin_id in settings.admin_ids:
        try:
            await message.bot.send_photo(
                admin_id,
                photo=screenshot_file_id,
                caption=caption,
                reply_markup=queue_request_menu(req.id, req.user_id),
            )
        except Exception:
            pass


@router.message(PaypalRequestForm.screenshot)
async def paypal_screenshot_invalid(message: Message) -> None:
    await message.answer(
        "Пришлите скриншот как фотографию/изображение. Документ или текст не подойдут.",
        reply_markup=request_cancel_menu(),
    )


@router.callback_query(F.data.startswith("paypal_stock_wait:"))
async def paypal_stock_wait_handler(
    callback: CallbackQuery,
    state: FSMContext,
) -> None:
    if not await has_access(callback):
        return

    gender = callback.data.split(":", 1)[1]
    if gender not in {"male", "female", "any"}:
        await callback.answer("Неизвестный тип уведомления", show_alert=True)
        return

    # If stock became available between opening the screen and pressing
    # Subscribe, do not create an unnecessary waiting record.
    stock = await get_requestable_paypal_gender_counts(
        callback.from_user.id
    )
    if (
        (gender == "any" and stock["total"] > 0)
        or (gender in {"male", "female"} and stock[gender] > 0)
    ):
        await state.clear()
        await render_screen(
            callback,
            "paypal",
            "🟢 <b>PayPal уже появились в наличии</b>\n\n"
            f"👨 Мужские: <b>{stock['male']}</b>\n"
            f"👩 Женские: <b>{stock['female']}</b>\n\n"
            "Можно сразу создать заявку.",
            paypal_stock_available_menu(),
        )
        await callback.answer("PayPal уже доступны")
        return

    created = await subscribe_paypal_stock_waitlist(
        callback.from_user.id,
        gender,
    )
    await state.clear()

    labels = {
        "male": "мужские PayPal",
        "female": "женские PayPal",
        "any": "любые PayPal",
    }
    text = (
        "🔔 <b>Уведомление о пополнении включено</b>\n\n"
        f"Вы ждёте: <b>{labels[gender]}</b>.\n\n"
        "Как только подходящие PayPal снова появятся, "
        "бот отправит вам одно уведомление."
    )
    if not created:
        text += "\n\nВы уже были подписаны — повторно добавлять не стал."

    await render_screen(
        callback,
        "paypal",
        text,
        back_home(),
    )
    await callback.answer(
        "Уведомление включено" if created else "Вы уже подписаны",
    )


@router.callback_query(F.data == "request_cancel")
async def request_cancel(callback: CallbackQuery, state: FSMContext) -> None:
    await state.clear()
    await show_home(callback)
    await callback.answer("Заявка отменена")


MY_PAYPAL_GROUPS = {
    "requests": (("waiting_issue",), "📨 Запросы на PayPal"),
    "waiting": (("paypal_issued",), "💳 Ожидают оплаты"),
    "check": (("waiting_check",), "🟠 На проверке"),
    "withdrawal": (("withdrawal_pending",), "⏳ Ожидают вывода с PayPal"),
    "payout": (("payout_pending", "paid"), "🟢 Ожидают выплату"),
    "paid": (("paid_out",), "✅ Выплаченные"),
    "closed": (
        ("not_found", "rejected", "paypal_limited", "payment_refunded"),
        "⚠️ Закрытые / проблемные",
    ),
}

MY_PAYPAL_HISTORY_PAGE_SIZE = 4


def _user_request_line(req, paypal_tag: str | None = None) -> str:
    tag_line = f"\n💳 PayPal: <code>{escape(paypal_tag)}</code>" if paypal_tag else ""
    payout_line = ""
    if req.payout_amount is not None:
        if req.status == "payment_refunded":
            payout_line = "\n↩️ Начисление отменено: оплата возвращена. Выплата не требуется."
        elif req.status == "withdrawal_pending":
            payout_line = f"\n💰 Начисление в ожидании: <b>{float(req.payout_amount):.2f} USDT</b>"
            payout_line += "\n" + withdrawal_wait_text(req)
            if getattr(req, "withdrawal_retry_at", None):
                payout_line += "\n🕒 Повторная попытка: " + withdrawal_retry_date(req)
        else:
            payout_line = f"\n💸 К выплате: <b>{float(req.payout_amount):.2f} USDT</b>"
    return (
        f"<b>Заявка #{req.id}</b>\n"
        f"💶 Сумма: <b>{req.amount} €</b>"
        f"{tag_line}{payout_line}\n"
        f"🕒 Обновлено: {format_dt(req.updated_at)}"
    )


@router.callback_query(F.data.in_({"my_paypals", "my_requests"}))
async def my_paypals(callback: CallbackQuery) -> None:
    if not await has_access(callback):
        return

    counts: dict[str, int] = {}
    for key, (statuses, _) in MY_PAYPAL_GROUPS.items():
        counts[key] = await count_user_requests_by_statuses(callback.from_user.id, statuses)

    summary = await get_user_profit_summary(callback.from_user.id)
    text = (
        "<b>💳 Мои PayPal</b>\n\n"
        "Здесь отображаются все ваши заявки по этапам.\n\n"
        f"📨 Запросов, ожидающих выдачи: <b>{counts['requests']}</b> из 2\n"
        f"💰 Доступно к выплате: <b>{summary['pending']:.2f} USDT</b>\n"
        f"⏳ Ожидает вывода с PayPal: <b>{summary.get('held', 0):.2f} USDT</b>\n\n"
        "Лимит в 2 заявки учитывает только запросы, по которым PayPal ещё не выдан."
    )
    await render_screen(callback, "requests", text, my_paypals_menu(counts))
    await callback.answer()


@router.callback_query(F.data.startswith("my_paypals_list:"))
async def my_paypals_list(callback: CallbackQuery) -> None:
    if not await has_access(callback):
        return
    parts = callback.data.split(":")
    group = parts[1]
    config = MY_PAYPAL_GROUPS.get(group)
    if config is None:
        await callback.answer("Раздел не найден", show_alert=True)
        return

    try:
        offset = max(0, int(parts[2])) if len(parts) == 3 else 0
        if len(parts) > 3:
            raise ValueError
    except ValueError:
        await callback.answer("Страница не найдена", show_alert=True)
        return

    await callback.answer()
    statuses, title = config
    limit = 50 if group == "waiting" else MY_PAYPAL_HISTORY_PAGE_SIZE
    total = await count_user_requests_by_statuses(callback.from_user.id, statuses)
    last_offset = max(0, (total - 1) // limit) * limit
    offset = 0 if group == "waiting" else min((offset // limit) * limit, last_offset)
    requests = await get_user_requests_by_statuses(
        callback.from_user.id,
        statuses,
        limit=limit,
        offset=offset,
    )

    if group == "waiting":
        if not requests:
            text = (
                f"<b>{title}</b>\n\n"
                "В этом разделе пока нет PayPal, ожидающих оплаты."
            )
            reply_markup = my_paypals_back_menu()
        else:
            now_utc = datetime.utcnow()
            for req in requests:
                tag = await get_paypal_tag(req.paypal_tag_id)
                req._display_tag = tag.tag if tag else "PayPal не найден"
                campaign = await get_happy_hours_campaign(
                    req.happy_hours_campaign_id
                )
                req._happy_hours_badge = bool(
                    req.happy_hours_percent is not None
                    or (
                        campaign is not None
                        and campaign.is_enabled == 1
                        and campaign.start_at <= now_utc < campaign.end_at
                    )
                )

            text = (
                f"<b>{title}</b>\n\n"
                f"Активных PayPal: <b>{len(requests)}</b>\n\n"
                "Нажмите на нужный PayPal, чтобы отметить оплату "
                "или вернуть его администратору."
            )
            reply_markup = my_paypals_waiting_list_menu(requests)

        await render_screen(
            callback,
            "requests",
            text,
            reply_markup,
        )
        return

    if not requests:
        text = f"<b>{title}</b>\n\nВ этом разделе пока нет заявок."
    else:
        status_names = {
            "waiting_issue": "ожидает выдачи PayPal",
            "paypal_issued": "ожидает оплаты",
            "waiting_check": "платёж проверяется",
            "withdrawal_pending": "оплата подтверждена, ожидает вывода с PayPal",
            "payout_pending": "ожидает выплаты",
            "paid": "ожидает выплаты",
            "paid_out": "выплачено",
            "not_found": "оплата не найдена",
            "rejected": "отклонено",
            "paypal_limited": "☠️ PayPal умер / лимит",
            "payment_refunded": "↩️ Оплата возвращена, начисление отменено",
            "return_pending": "ожидает проверки возврата",
            "returned": "возвращён",
            "returned_gestoppt": "возвращён как Gestop",
        }
        blocks = [f"<b>{title}</b>", ""]
        for req in requests:
            tag = await get_paypal_tag(req.paypal_tag_id)
            blocks.append(_user_request_line(req, tag.tag if tag else None))
            blocks.append(
                f"📌 Статус: <b>{escape(status_names.get(req.status, req.status))}</b>"
            )
            if getattr(req, "admin_result_screenshot_file_id", None):
                blocks.append("📎 Скриншот результата был отправлен вам администратором.")
            if req.happy_hours_applied:
                blocks.append(
                    f"🔥 Happy Hours применён: <b>{req.payout_percent}%</b>"
                )
            elif req.happy_hours_percent is not None:
                blocks.append(
                    f"🔥 Happy Hours зафиксирован: "
                    f"<b>{req.happy_hours_percent}%</b>"
                )
            blocks.append("━━━━━━━━━━━━")
        text = "\n".join(blocks)

    if requests:
        text += (
            f"\n\nПоказаны {offset + 1}–{offset + len(requests)} из {total}"
            f"\nСтраница {offset // limit + 1} из {last_offset // limit + 1}"
        )
    await render_screen(
        callback,
        "requests",
        text,
        my_paypals_history_menu(group, offset, limit, total),
    )


@router.callback_query(F.data.startswith("my_paypal_card:"))
async def my_paypal_card_handler(callback: CallbackQuery) -> None:
    if not await has_access(callback):
        return

    request_id = int(callback.data.split(":", 1)[1])
    req = await get_request(request_id)

    if (
        req is None
        or req.user_id != callback.from_user.id
        or req.status != "paypal_issued"
        or req.paypal_tag_id is None
    ):
        await callback.answer(
            "Этот PayPal уже обработан или больше недоступен",
            show_alert=True,
        )
        return

    tag = await get_paypal_tag(req.paypal_tag_id)
    if tag is None:
        await callback.answer("PayPal не найден", show_alert=True)
        return

    campaign = await get_happy_hours_campaign(req.happy_hours_campaign_id)
    now_utc = datetime.utcnow()
    happy_text = ""
    if req.happy_hours_percent is not None:
        happy_text = (
            "\n🔥 <b>HAPPY HOURS ЗАФИКСИРОВАН</b>\n"
            f"📈 Ваш процент: <b>{req.happy_hours_percent}%</b>\n"
            f"✅ Зафиксировано: <b>{format_dt(req.happy_hours_locked_at)}</b>\n"
        )
    elif (
        campaign is not None
        and campaign.is_enabled == 1
        and campaign.start_at <= now_utc < campaign.end_at
    ):
        if req.amount >= campaign.min_amount:
            happy_text = (
                "\n🔥 <b>HAPPY HOURS</b>\n"
                f"📈 Повышенный процент: <b>{campaign.percent}%</b>\n"
                f"💶 Условие: от <b>{campaign.min_amount} €</b>\n"
                f"⏳ Отправьте оплату на проверку до "
                f"<b>{format_happy_clock(campaign.end_at)} МСК</b>.\n"
            )
        else:
            happy_text = (
                "\n🔥 <b>HAPPY HOURS</b>\n"
                f"💶 Акция действует от <b>{campaign.min_amount} €</b>.\n"
                f"Текущая сумма <b>{req.amount} €</b> — "
                "по ней применяется стандартный процент.\n"
            )

    text = (
        "<b>💳 PayPal ожидает оплаты</b>\n\n"
        f"💳 PayPal: <code>{tag.tag}</code>\n"
        f"💶 Сумма: <b>{req.amount} €</b>\n"
        f"🚻 Тип: <b>"
        f"{'👨 Мужской' if req.paypal_gender == 'male' else '👩 Женский'}"
        f"</b>\n"
        f"🕒 Выдан: <b>{format_dt(req.processed_at or req.updated_at)}</b>\n"
        f"{happy_text}\n"
        "После перевода нажмите <b>«✅ Я оплатил»</b>.\n"
        "Если PayPal больше не нужен — нажмите "
        "<b>«↩️ Вернуть PayPal»</b>."
    )

    await render_screen(
        callback,
        "issued",
        text,
        my_paypal_waiting_card_menu(req.id),
    )
    await callback.answer()


@router.callback_query(F.data == "my_profits")
async def my_profits(callback: CallbackQuery) -> None:
    if not await has_access(callback):
        return
    summary = await get_user_profit_summary(callback.from_user.id)
    paid_requests = await get_user_requests_by_statuses(callback.from_user.id, ("paid_out",), limit=10)
    last_payment = format_dt(summary["last_at"]) if summary["last_at"] else "пока не было"
    lines = [
        "<b>📈 Мои профиты</b>",
        "",
        f"💰 Выплачено всего: <b>{summary['total']:.2f} USDT</b>",
        f"📄 Всего выплат: <b>{summary['count']}</b>",
        f"💶 Средняя выплата: <b>{summary['average']:.2f} USDT</b>",
        f"🟢 Ожидает выплаты: <b>{summary['pending']:.2f} USDT</b>",
        f"⏳ Ожидает вывода с PayPal: <b>{summary['held']:.2f} USDT</b>",
        f"📅 Последняя выплата: <b>{last_payment}</b>",
    ]
    if paid_requests:
        lines.extend(["", "<b>Последние выплаты:</b>"])
        for req in paid_requests:
            lines.append(f"• #{req.id} · <b>{float(req.payout_amount or 0):.2f} USDT</b> · {format_dt(req.payout_at)}")
    await render_screen(callback, "profile", "\n".join(lines), back_home())
    await callback.answer()


@router.callback_query(F.data == "my_requests_legacy")
async def my_requests(callback: CallbackQuery) -> None:
    if not await has_access(callback):
        return
    requests = await get_user_requests(callback.from_user.id)
    if not requests:
        text = "<b>Мои заявки</b>\n\nУ вас пока нет заявок."
    else:
        status_names = {
            "waiting_issue": "⏳ ожидает выдачи",
            "paypal_issued": "💳 PayPal выдан",
            "waiting_check": "🔎 ожидает проверки",
            "withdrawal_pending": "⏳ ожидает вывода с PayPal",
            "payout_pending": "💸 ожидает выплаты",
            "paid_out": "✅ выплачено",
            "paid": "💸 ожидает выплаты",
            "rejected": "❌ отклонено",
            "not_found": "⚠️ оплата не найдена",
        }
        lines = ["<b>Мои заявки</b>", ""]
        for req in requests:
            lines.append(f"#{req.id} · {req.amount} € · {status_names.get(req.status, req.status)}")
        text = "\n".join(lines)

    await render_screen(callback, "requests", text, back_home())
    await callback.answer()



def _dt_payments_feed_time(value: datetime | None) -> str:
    local = as_moscow(value)
    return local.strftime("%d.%m · %H:%M") if local else "—"


def _dt_payments_period_title(period: str) -> str:
    return {
        "day": "🏆 ТОП ЗА СЕГОДНЯ",
        "week": "📅 ТОП ЗА НЕДЕЛЮ",
        "all": "👑 ТОП ЗА ВСЁ ВРЕМЯ",
    }.get(period, "🏆 ТОП")


def _dt_payments_medal(rank: int) -> str:
    return {1: "🥇", 2: "🥈", 3: "🥉"}.get(rank, f"{rank}.")


async def _show_dt_payments_home(callback: CallbackQuery) -> None:
    user_id = callback.from_user.id
    public_tag = await ensure_dt_payments_tag(user_id)
    ranking = await get_dt_payments_ranking(
        "day",
        user_id=user_id,
        limit=10,
    )
    feed = await get_dt_payments_feed(12)
    me = ranking.get("me")

    if me:
        my_line = (
            f"📍 Сегодня: <b>#{me['rank']}</b> · "
            f"<b>{me['turnover']:.0f} €</b>"
        )
    else:
        my_line = "📍 Сегодня: <b>пока без подтверждённых оплат</b>"

    lines = [
        "💸 <b>DT Payments</b>",
        "",
        "Живая лента подтверждённых оплат DT Team.",
        "Telegram пользователей скрыт — в ленте видны только DT-теги.",
        "",
        f"🏷 Ваш тег: <b>{escape(public_tag or 'DT-?????')}</b>",
        my_line,
        "",
        "📡 <b>ПОСЛЕДНИЕ ПОДТВЕРЖДЁННЫЕ ОПЛАТЫ</b>",
    ]

    if not feed:
        lines.append("")
        lines.append("Пока подтверждённых оплат нет.")
    else:
        for item in feed:
            time_label = f" · {_dt_payments_feed_time(item['feed_at'])}" if item["feed_at"] else ""
            lines.append(f"🟢 <b>{escape(item['tag'])}</b> · <b>{item['amount']} €</b>{time_label}")

    lines.extend([
        "",
        f"🕒 Обновлено: {datetime.now(MOSCOW_TZ).strftime('%H:%M:%S')} МСК",
    ])

    await replace_photo_with_text(
        callback,
        "\n".join(lines),
        dt_payments_menu(),
    )


@router.callback_query(F.data == "dt_payments")
async def dt_payments_handler(
    callback: CallbackQuery,
    state: FSMContext,
) -> None:
    if not await has_access(callback):
        return
    await state.clear()
    await _show_dt_payments_home(callback)
    await callback.answer("DT Payments обновлён")


@router.callback_query(F.data.startswith("dt_payments_top:"))
async def dt_payments_top_handler(callback: CallbackQuery) -> None:
    if not await has_access(callback):
        return

    period = callback.data.split(":", 1)[1]
    if period not in {"day", "week", "all"}:
        period = "day"

    ranking = await get_dt_payments_ranking(
        period,
        user_id=callback.from_user.id,
        limit=10,
    )
    public_tag = await ensure_dt_payments_tag(callback.from_user.id)

    lines = [
        f"💸 <b>DT Payments</b>",
        "",
        f"<b>{_dt_payments_period_title(period)}</b>",
        "",
    ]

    if not ranking["top"]:
        lines.append("Пока подтверждённых оплат за этот период нет.")
    else:
        for item in ranking["top"]:
            lines.append(
                f"{_dt_payments_medal(item['rank'])} "
                f"<b>{escape(item['tag'])}</b> — "
                f"<b>{item['turnover']:.0f} €</b>"
            )

    lines.extend(["", "━━━━━━━━━━━━━━━━━━"])
    me = ranking.get("me")
    if me:
        lines.append(
            f"👤 Вы: <b>#{me['rank']}</b> · "
            f"<b>{escape(public_tag or me['tag'])}</b> · "
            f"<b>{me['turnover']:.0f} €</b>"
        )
        if me["rank"] == 1:
            lines.append("🔥 Вы сейчас занимаете первое место.")
        elif ranking.get("next_gap") is not None:
            gap = ranking["next_gap"]
            lines.append(
                f"⬆️ До следующего места: <b>{gap:.0f} €</b>"
            )
    else:
        lines.append(
            f"👤 Вы: <b>{escape(public_tag or 'DT-?????')}</b> · "
            "<b>0 €</b>"
        )
        lines.append("Первая подтверждённая оплата добавит вас в рейтинг.")

    lines.append(
        f"👥 Участников рейтинга: <b>{ranking['participants']}</b>"
    )

    await replace_photo_with_text(
        callback,
        "\n".join(lines),
        dt_payments_ranking_menu(),
    )
    await callback.answer()


async def _show_dt_payments_tag(callback: CallbackQuery) -> None:
    profile = await get_dt_payments_tag_profile(callback.from_user.id)
    if profile is None:
        await callback.answer("Профиль не найден", show_alert=True)
        return

    lines = [
        "🏷 <b>МОЙ DT-ТЕГ</b>",
        "",
        f"Ваш публичный тег: <b>{escape(profile['tag'])}</b>",
        "",
        "Тег виден в ленте DT Payments, рейтингах и в карточках оплат канала, если он подключён.",
        "Ваше имя и данные Telegram скрыты.",
        "",
    ]

    if profile["can_change"]:
        lines.extend([
            "✏️ Сейчас тег можно изменить.",
            "После изменения следующая смена будет доступна через 7 дней.",
        ])
    else:
        lines.extend([
            "⏳ Тег уже менялся недавно.",
            f"Следующая смена: <b>{format_dt(profile['next_change_at'])}</b>",
        ])

    await replace_photo_with_text(
        callback,
        "\n".join(lines),
        dt_payments_tag_menu(profile["can_change"]),
    )


@router.callback_query(F.data == "dt_payments_tag")
async def dt_payments_tag_handler(callback: CallbackQuery) -> None:
    if not await has_access(callback):
        return
    await _show_dt_payments_tag(callback)
    await callback.answer()


@router.callback_query(F.data == "dt_payments_tag_edit")
async def dt_payments_tag_edit_handler(
    callback: CallbackQuery,
    state: FSMContext,
) -> None:
    if not await has_access(callback):
        return

    profile = await get_dt_payments_tag_profile(callback.from_user.id)
    if profile is None:
        await callback.answer("Профиль не найден", show_alert=True)
        return
    if not profile["can_change"]:
        await callback.answer(
            "Сменить тег пока нельзя",
            show_alert=True,
        )
        return

    await state.set_state(DTPaymentsTagForm.new_tag)
    await replace_photo_with_text(
        callback,
        "✏️ <b>НОВЫЙ DT-ТЕГ</b>\n\n"
        "Введите желаемый тег.\n\n"
        "Можно написать, например:\n"
        "<code>WOLF</code> → получится <b>DT-WOLF</b>\n\n"
        "Разрешено: 3–12 символов, латинские буквы, цифры, "
        "«_» и «-».\n\n"
        "⚠️ После смены тег нельзя будет менять 7 дней.",
        dt_payments_tag_cancel_menu(),
    )
    await callback.answer()


@router.message(DTPaymentsTagForm.new_tag)
async def dt_payments_tag_input_handler(
    message: Message,
    state: FSMContext,
) -> None:
    user = await get_user(message.from_user.id)
    if user is None or user.status != "approved":
        await state.clear()
        await show_home(message)
        return

    result = await change_dt_payments_tag(
        message.from_user.id,
        message.text or "",
    )

    if not result.get("ok"):
        reason = result.get("reason")
        if reason == "invalid":
            text = (
                "❌ Некорректный тег.\n\n"
                "Используйте 3–12 символов: латинские буквы, "
                "цифры, «_» или «-».\n"
                "Например: <code>WOLF</code>"
            )
        elif reason == "reserved":
            text = "❌ Этот тег зарезервирован DT Team. Выберите другой."
        elif reason == "taken":
            text = "❌ Такой DT-тег уже занят. Попробуйте другой."
        elif reason == "cooldown":
            text = (
                "⏳ Тег уже менялся недавно.\n\n"
                f"Следующая смена: "
                f"<b>{format_dt(result.get('next_change_at'))}</b>"
            )
        else:
            text = "❌ Не удалось изменить тег. Попробуйте ещё раз."

        await message.answer(
            text,
            reply_markup=dt_payments_tag_cancel_menu(),
        )
        return

    await state.clear()
    await message.answer(
        "✅ <b>DT-тег изменён</b>\n\n"
        f"Теперь ваш публичный тег: "
        f"<b>{escape(result['tag'])}</b>\n\n"
        "Он уже используется в DT Payments и рейтингах.",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="💸 Открыть DT Payments",
                    callback_data="dt_payments",
                )
            ],
            [
                InlineKeyboardButton(
                    text="⬅️ Главное меню",
                    callback_data="home",
                )
            ],
        ]),
    )


@router.callback_query(F.data == "dt_payments_tag_cancel")
async def dt_payments_tag_cancel_handler(
    callback: CallbackQuery,
    state: FSMContext,
) -> None:
    await state.clear()
    if not await has_access(callback):
        return
    await _show_dt_payments_tag(callback)
    await callback.answer("Отменено")


@router.callback_query(F.data == "profile")
async def profile(callback: CallbackQuery) -> None:
    if not await has_access(callback):
        return
    requests = await get_user_requests(callback.from_user.id)
    paid = sum(1 for request in requests if request.status == "paid")
    username = f"@{callback.from_user.username}" if callback.from_user.username else "не указан"

    await render_screen(
        callback,
        "profile",
        "<b>Профиль</b>\n\n"
        f"🆔 ID: <code>{callback.from_user.id}</code>\n"
        f"👤 Username: {username}\n"
        f"📋 Всего заявок: <b>{len(requests)}</b>\n"
        f"✅ Успешных оплат: <b>{paid}</b>",
        with_language(back_home()),
    )
    await callback.answer()


@router.callback_query(F.data == "support")
async def support(callback: CallbackQuery) -> None:
    if not await has_access(callback):
        return
    await render_screen(
        callback,
        "support",
        await get_app_setting("content_support_text", support_caption()),
        back_home(),
    )
    await callback.answer()


async def replace_photo_with_text(callback: CallbackQuery, text: str, reply_markup=None) -> None:
    """Show a text admin screen even when the current screen is a photo message."""
    if not callback.message.photo:
        try:
            await callback.message.edit_text(text, reply_markup=reply_markup)
            return
        except TelegramBadRequest as exc:
            if "message is not modified" in exc.message.lower():
                return
    # Keep the previous screen available until Telegram accepts the replacement.
    await callback.bot.send_message(
        callback.message.chat.id,
        text,
        reply_markup=reply_markup,
    )
    try:
        await callback.message.delete()
    except TelegramBadRequest:
        pass


async def show_admin_home(target: Message | CallbackQuery) -> None:
    data = await get_dashboard_summary()
    work_enabled = await is_work_enabled()
    auto_issue_enabled = await is_auto_issue_enabled()
    updated_at = datetime.now(ZoneInfo("Europe/Moscow")).strftime("%H:%M:%S")
    text = admin_dashboard_caption(
        data,
        work_enabled,
        updated_at,
        auto_issue_enabled,
    )
    await render_screen(
        target,
        "admin",
        text,
        admin_main_menu(
            0,
            data["queue"],
            auto_issue_enabled,
        ),
    )


@router.message(Command("admin"))
async def admin_panel(message: Message) -> None:
    if not is_admin(message.from_user.id):
        return
    await show_admin_home(message)


@router.callback_query(F.data == "admin_home")
async def admin_home(callback: CallbackQuery, state: FSMContext) -> None:
    if not is_admin(callback.from_user.id):
        await callback.answer("Нет доступа", show_alert=True)
        return
    await state.clear()
    await show_admin_home(callback)
    await callback.answer("✅ Данные обновлены")


@router.callback_query(F.data == "paypal_payments_hub")
async def paypal_payments_hub_handler(callback: CallbackQuery, state: FSMContext) -> None:
    if not is_admin(callback.from_user.id):
        await callback.answer("Нет доступа", show_alert=True)
        return
    await state.clear()
    payment_counts = await get_payment_counts()
    database_counts = await get_paypal_database_counts()
    text = (
        "💳 <b>РАБОТА С PAYPAL</b>\n\n"
        "Проверка оплат, PayPal в работе, свободная база, возвраты, GS и Gestop.\n\n"
        "Для поиска пользователя или PayPal используйте общий поиск на главной админ-панели."
    )
    await render_screen(
        callback,
        "paypal",
        text,
        paypal_payments_hub_menu(payment_counts, database_counts),
    )
    await callback.answer()


@router.callback_query(F.data == "content_menu")
async def content_menu_handler(callback: CallbackQuery, state: FSMContext) -> None:
    if not is_admin(callback.from_user.id):
        await callback.answer("Нет доступа", show_alert=True)
        return
    await state.clear()
    home_image = await get_app_setting("content_home_image", "")
    text = (
        "📣 <b>КОНТЕНТ И РАССЫЛКИ</b>\n\n"
        "Здесь можно создавать рассылки, менять основные тексты и картинку главного экрана без обновления кода.\n\n"
        "В приветствии доступны <code>{status}</code>, <code>{working}</code>, "
        "<code>{held}</code>, <code>{available}</code> — "
        "статус, число PayPal в работе, ожидание и доступный баланс."
    )
    await replace_photo_with_text(callback, text, content_menu(bool(home_image)))
    await callback.answer()


@router.callback_query(F.data.startswith("content_edit:"))
async def content_edit_start(callback: CallbackQuery, state: FSMContext) -> None:
    if not is_admin(callback.from_user.id):
        await callback.answer("Нет доступа", show_alert=True)
        return
    kind = callback.data.split(":", 1)[1]
    labels = {
        "home": "приветствия",
        "paypal": "экрана Получить PayPal",
        "support": "поддержки",
    }
    keys = {
        "home": "content_home_text",
        "paypal": "content_paypal_text",
        "support": "content_support_text",
    }
    defaults = {
        "home": HOME_SUMMARY_TEMPLATE,
        "paypal": request_amount_caption(),
        "support": support_caption(),
    }
    if kind not in keys:
        await callback.answer("Неизвестный раздел", show_alert=True)
        return
    await state.set_state(ContentForm.text)
    await state.update_data(content_key=keys[kind])
    current = await get_app_setting(keys[kind], defaults[kind])
    text = (
        f"✏️ <b>Изменение {labels[kind]}</b>\n\n"
        "Пришлите новый текст одним сообщением. HTML-разметка Telegram поддерживается.\n\n"
        f"<b>Сейчас:</b>\n{current}"
    )
    await replace_photo_with_text(callback, text, content_cancel_menu())
    await callback.answer()


@router.message(ContentForm.text)
async def content_text_save(message: Message, state: FSMContext) -> None:
    if not is_admin(message.from_user.id):
        await state.clear()
        return
    if not message.text or len(message.text) > 4000:
        await message.answer(
            "Текст должен быть обычным сообщением длиной до 4000 символов.",
            reply_markup=content_cancel_menu(),
        )
        return
    data = await state.get_data()
    await set_app_setting(data["content_key"], message.html_text)
    await state.clear()
    has_image = bool(await get_app_setting("content_home_image", ""))
    await message.answer(
        "✅ Контент сохранён и уже применяется.",
        reply_markup=content_menu(has_image),
    )


@router.callback_query(F.data == "content_home_image")
async def content_home_image_start(callback: CallbackQuery, state: FSMContext) -> None:
    if not is_admin(callback.from_user.id):
        await callback.answer("Нет доступа", show_alert=True)
        return
    await state.set_state(ContentForm.image)
    current = await get_app_setting("content_home_image", "")
    text = (
        "🖼 <b>Картинка главного экрана</b>\n\n"
        "Отправьте новую фотографию. Она сохранится через Telegram file_id и применится сразу."
    )
    await replace_photo_with_text(callback, text, content_image_menu(bool(current)))
    await callback.answer()


@router.message(ContentForm.image, F.photo)
async def content_home_image_save(message: Message, state: FSMContext) -> None:
    if not is_admin(message.from_user.id):
        await state.clear()
        return
    await set_app_setting("content_home_image", message.photo[-1].file_id)
    await state.clear()
    await message.answer(
        "✅ Новая картинка главного экрана сохранена.",
        reply_markup=content_menu(True),
    )


@router.message(ContentForm.image)
async def content_home_image_invalid(message: Message) -> None:
    current = bool(await get_app_setting("content_home_image", ""))
    await message.answer(
        "Пришлите изображение как фотографию.",
        reply_markup=content_image_menu(current),
    )


@router.callback_query(F.data == "content_home_image_delete")
async def content_home_image_delete(callback: CallbackQuery, state: FSMContext) -> None:
    if not is_admin(callback.from_user.id):
        await callback.answer("Нет доступа", show_alert=True)
        return
    await set_app_setting("content_home_image", "")
    await state.clear()
    await replace_photo_with_text(
        callback,
        "✅ Пользовательская картинка удалена. Используется стандартный баннер.",
        content_menu(False),
    )
    await callback.answer()


@router.callback_query(F.data.startswith("content_reset:"))
async def content_reset_handler(callback: CallbackQuery, state: FSMContext) -> None:
    if not is_admin(callback.from_user.id):
        await callback.answer("Нет доступа", show_alert=True)
        return
    kind = callback.data.split(":", 1)[1]
    defaults = {
        "home": HOME_SUMMARY_TEMPLATE,
        "paypal": request_amount_caption(),
        "support": support_caption(),
    }
    keys = {
        "home": "content_home_text",
        "paypal": "content_paypal_text",
        "support": "content_support_text",
    }
    if kind not in keys:
        await callback.answer("Неизвестный раздел", show_alert=True)
        return
    await set_app_setting(keys[kind], defaults[kind])
    await state.clear()
    has_image = bool(await get_app_setting("content_home_image", ""))
    await replace_photo_with_text(
        callback,
        "✅ Текст восстановлен по умолчанию.",
        content_menu(has_image),
    )
    await callback.answer()


@router.callback_query(F.data == "work_control")
async def work_control_handler(callback: CallbackQuery, state: FSMContext) -> None:
    if not is_admin(callback.from_user.id):
        await callback.answer("Нет доступа", show_alert=True)
        return
    await state.clear()
    enabled = await is_work_enabled()
    auto_enabled = await is_auto_issue_enabled()
    start_text = await get_app_setting("start_work_message")
    stop_text = await get_app_setting("stop_work_message")
    start_image = await get_app_setting("start_work_image")
    stop_image = await get_app_setting("stop_work_image")
    text = (
        "⚙️ <b>Управление работой</b>\n\n"
        f"Текущий режим: <b>{'🟢 START WORK' if enabled else '🔴 STOP WORK'}</b>\n"
        f"🤖 Автовыдача: <b>{'🟢 ВКЛЮЧЕНА' if auto_enabled else '🔴 ВЫКЛЮЧЕНА'}</b>\n"
        + (
            "ℹ️ При STOP WORK автовыдача не принимает новые заявки.\n"
            if auto_enabled and not enabled
            else ""
        )
        + "\n"
        f"<b>Картинка Start Work:</b> {'✅ установлена' if start_image else '❌ нет'}\n"
        "<b>Сообщение Start Work:</b>\n" + start_text +
        f"\n\n<b>Картинка Stop Work:</b> {'✅ установлена' if stop_image else '❌ нет'}\n"
        "<b>Сообщение Stop Work:</b>\n" + stop_text
    )
    await replace_photo_with_text(callback, text, work_control_menu(enabled, auto_enabled))
    await callback.answer()


_work_broadcast_lock = asyncio.Lock()


async def _broadcast_work_message(
    callback: CallbackQuery,
    text: str,
    image_file_id: str = "",
) -> tuple[int, int]:
    """Send START/STOP broadcast concurrently instead of blocking one-by-one."""
    user_ids = await list_approved_user_ids()
    if not user_ids:
        return 0, 0

    semaphore = asyncio.Semaphore(10)

    async def _send_one(user_id: int) -> bool:
        async with semaphore:
            try:
                if image_file_id:
                    await asyncio.wait_for(
                        callback.bot.send_photo(
                            user_id,
                            image_file_id,
                            caption=text,
                            reply_markup=main_menu(),
                        ),
                        timeout=10,
                    )
                else:
                    await asyncio.wait_for(
                        callback.bot.send_message(
                            user_id,
                            text,
                            reply_markup=main_menu(),
                        ),
                        timeout=10,
                    )
                return True
            except Exception:
                return False

    results = await asyncio.gather(
        *(_send_one(user_id) for user_id in user_ids),
        return_exceptions=False,
    )
    sent = sum(1 for ok in results if ok)
    return sent, len(results) - sent


@router.callback_query(F.data == "work_start")
async def work_start_handler(callback: CallbackQuery) -> None:
    if not is_admin(callback.from_user.id):
        await callback.answer("Нет доступа", show_alert=True)
        return

    if _work_broadcast_lock.locked():
        await callback.answer(
            "START/STOP уже обрабатывается",
            show_alert=True,
        )
        return

    async with _work_broadcast_lock:
        already_enabled = await is_work_enabled()
        await set_work_enabled(True)

        # Answer callback immediately so Telegram does not keep the button
        # spinner alive while the notification broadcast is running.
        try:
            await callback.answer("START WORK включён")
        except Exception:
            pass

        auto_enabled = await is_auto_issue_enabled()

        if already_enabled:
            try:
                await callback.message.edit_text(
                    "🚀 <b>START WORK уже включён</b>\n\n"
                    "Повторная рассылка не запускается.",
                    reply_markup=work_control_menu(
                        True,
                        auto_enabled,
                    ),
                )
            except TelegramBadRequest:
                pass
            return

        try:
            await callback.message.edit_text(
                "🚀 <b>START WORK включён</b>\n\n"
                "📣 Рассылка уведомлений участникам…",
                reply_markup=work_control_menu(
                    True,
                    auto_enabled,
                ),
            )
        except TelegramBadRequest:
            pass

        text = await get_app_setting("start_work_message")
        image_file_id = await get_app_setting("start_work_image")
        sent, failed = await _broadcast_work_message(
            callback,
            text,
            image_file_id,
        )

        try:
            await callback.message.edit_text(
                f"🚀 <b>START WORK включён</b>\n\n"
                f"Уведомлено: <b>{sent}</b>\n"
                f"Не доставлено: <b>{failed}</b>",
                reply_markup=work_control_menu(
                    True,
                    auto_enabled,
                ),
            )
        except TelegramBadRequest:
            pass


@router.callback_query(F.data == "work_stop")
async def work_stop_handler(callback: CallbackQuery) -> None:
    if not is_admin(callback.from_user.id):
        await callback.answer("Нет доступа", show_alert=True)
        return

    if _work_broadcast_lock.locked():
        await callback.answer(
            "START/STOP уже обрабатывается",
            show_alert=True,
        )
        return

    async with _work_broadcast_lock:
        already_disabled = not await is_work_enabled()
        await set_work_enabled(False)

        try:
            await callback.answer("STOP WORK включён")
        except Exception:
            pass

        auto_enabled = await is_auto_issue_enabled()

        if already_disabled:
            try:
                await callback.message.edit_text(
                    "🛑 <b>STOP WORK уже включён</b>\n\n"
                    "Повторная рассылка не запускается.",
                    reply_markup=work_control_menu(
                        False,
                        auto_enabled,
                    ),
                )
            except TelegramBadRequest:
                pass
            return

        try:
            await callback.message.edit_text(
                "🛑 <b>STOP WORK включён</b>\n\n"
                "Новые заявки уже отключены.\n"
                "📣 Рассылка уведомлений участникам…",
                reply_markup=work_control_menu(
                    False,
                    auto_enabled,
                ),
            )
        except TelegramBadRequest:
            pass

        text = await get_app_setting("stop_work_message")
        image_file_id = await get_app_setting("stop_work_image")
        sent, failed = await _broadcast_work_message(
            callback,
            text,
            image_file_id,
        )

        try:
            await callback.message.edit_text(
                "🛑 <b>STOP WORK включён</b>\n\n"
                "Новые заявки отключены. Уже выданные PayPal и "
                "текущие оплаты продолжают работать.\n\n"
                f"Уведомлено: <b>{sent}</b>\n"
                f"Не доставлено: <b>{failed}</b>",
                reply_markup=work_control_menu(
                    False,
                    auto_enabled,
                ),
            )
        except TelegramBadRequest:
            pass


@router.callback_query(F.data == "auto_issue_on")
async def auto_issue_on_handler(callback: CallbackQuery) -> None:
    if not is_admin(callback.from_user.id):
        await callback.answer("Нет доступа", show_alert=True)
        return

    await set_auto_issue_enabled(True)
    work_enabled = await is_work_enabled()
    stock = await get_requestable_paypal_gender_counts()

    await callback.message.edit_text(
        "🤖 <b>АВТОВЫДАЧА ВКЛЮЧЕНА</b>\n\n"
        f"Режим работы: <b>{'🟢 START WORK' if work_enabled else '🔴 STOP WORK'}</b>\n"
        f"👨 Доступно мужских: <b>{stock['male']}</b>\n"
        f"👩 Доступно женских: <b>{stock['female']}</b>\n\n"
        + (
            "Новые заявки будут автоматически получать следующий "
            "свободный PayPal нужного типа."
            if work_enabled
            else
            "Автовыдача сохранена включённой, но начнёт выдавать "
            "только после START WORK."
        ),
        reply_markup=work_control_menu(work_enabled, True),
    )
    await callback.answer("Автовыдача включена")


@router.callback_query(F.data == "auto_issue_off")
async def auto_issue_off_handler(callback: CallbackQuery) -> None:
    if not is_admin(callback.from_user.id):
        await callback.answer("Нет доступа", show_alert=True)
        return

    await set_auto_issue_enabled(False)
    work_enabled = await is_work_enabled()

    await callback.message.edit_text(
        "⛔ <b>АВТОВЫДАЧА ВЫКЛЮЧЕНА</b>\n\n"
        "Новые заявки снова будут ждать ручной проверки и выдачи "
        "администратором.",
        reply_markup=work_control_menu(work_enabled, False),
    )
    await callback.answer("Автовыдача выключена")


@router.callback_query(F.data.startswith("work_edit:"))
async def work_edit_start(callback: CallbackQuery, state: FSMContext) -> None:
    if not is_admin(callback.from_user.id):
        await callback.answer("Нет доступа", show_alert=True)
        return
    kind = callback.data.split(":", 1)[1]
    if kind not in {"start", "stop"}:
        await callback.answer("Неизвестный шаблон", show_alert=True)
        return
    await state.set_state(WorkMessageForm.text)
    await state.update_data(work_message_kind=kind)
    current = await get_app_setting(f"{kind}_work_message")
    await callback.message.edit_text(
        f"✏️ <b>Изменение текста {'Start Work' if kind == 'start' else 'Stop Work'}</b>\n\n"
        f"Текущий текст:\n{current}\n\nОтправьте новый текст одним сообщением. HTML-разметка поддерживается.",
        reply_markup=work_edit_cancel_menu(),
    )
    await callback.answer()


@router.message(WorkMessageForm.text)
async def work_edit_save(message: Message, state: FSMContext) -> None:
    if not is_admin(message.from_user.id):
        await state.clear()
        return
    text = (message.text or "").strip()
    if not text:
        await message.answer("Текст не может быть пустым.", reply_markup=work_edit_cancel_menu())
        return
    data = await state.get_data()
    kind = data.get("work_message_kind")
    image_file_id = await get_app_setting(f"{kind}_work_image") if kind in {"start", "stop"} else ""
    max_length = 1024 if image_file_id else 4000
    if len(text) > max_length:
        await message.answer(
            f"Текст слишком длинный. Максимум {max_length} символов" + (" при установленной картинке." if image_file_id else "."),
            reply_markup=work_edit_cancel_menu(),
        )
        return
    if kind not in {"start", "stop"}:
        await state.clear()
        return
    await set_app_setting(f"{kind}_work_message", text)
    await state.clear()
    await message.answer(
        f"✅ Текст {'Start Work' if kind == 'start' else 'Stop Work'} сохранён.",
        reply_markup=work_control_menu(await is_work_enabled(), await is_auto_issue_enabled()),
    )


@router.callback_query(F.data.startswith("work_image:"))
async def work_image_start(callback: CallbackQuery, state: FSMContext) -> None:
    if not is_admin(callback.from_user.id):
        await callback.answer("Нет доступа", show_alert=True)
        return
    kind = callback.data.split(":", 1)[1]
    if kind not in {"start", "stop"}:
        await callback.answer("Неизвестный шаблон", show_alert=True)
        return
    current_image = await get_app_setting(f"{kind}_work_image")
    await state.set_state(WorkMessageForm.image)
    await state.update_data(work_message_kind=kind)
    await callback.message.edit_text(
        f"🖼 <b>Картинка {'Start Work' if kind == 'start' else 'Stop Work'}</b>\n\n"
        f"Сейчас: {'✅ установлена' if current_image else '❌ не установлена'}\n\n"
        "Отправьте новую картинку одним сообщением как фотографию.",
        reply_markup=work_image_edit_menu(kind, bool(current_image)),
    )
    await callback.answer()


@router.message(WorkMessageForm.image, F.photo)
async def work_image_save(message: Message, state: FSMContext) -> None:
    if not is_admin(message.from_user.id):
        await state.clear()
        return
    data = await state.get_data()
    kind = data.get("work_message_kind")
    if kind not in {"start", "stop"}:
        await state.clear()
        return
    current_text = await get_app_setting(f"{kind}_work_message")
    if len(current_text) > 1024:
        await message.answer(
            "Сначала сократите текст шаблона до 1024 символов — это лимит подписи к фотографии.",
            reply_markup=work_image_edit_menu(kind, bool(await get_app_setting(f"{kind}_work_image"))),
        )
        return
    file_id = message.photo[-1].file_id
    await set_app_setting(f"{kind}_work_image", file_id)
    await state.clear()
    await message.answer_photo(
        file_id,
        caption=f"✅ Картинка {'Start Work' if kind == 'start' else 'Stop Work'} сохранена.\n\n{current_text}",
        reply_markup=work_control_menu(await is_work_enabled(), await is_auto_issue_enabled()),
    )


@router.message(WorkMessageForm.image)
async def work_image_wrong_type(message: Message) -> None:
    await message.answer("Отправьте изображение именно как фотографию.")


@router.callback_query(F.data.startswith("work_image_delete:"))
async def work_image_delete(callback: CallbackQuery, state: FSMContext) -> None:
    if not is_admin(callback.from_user.id):
        await callback.answer("Нет доступа", show_alert=True)
        return
    kind = callback.data.split(":", 1)[1]
    if kind not in {"start", "stop"}:
        await callback.answer("Неизвестный шаблон", show_alert=True)
        return
    await set_app_setting(f"{kind}_work_image", "")
    await state.clear()
    await callback.message.edit_text(
        f"✅ Картинка {'Start Work' if kind == 'start' else 'Stop Work'} удалена.",
        reply_markup=work_control_menu(await is_work_enabled(), await is_auto_issue_enabled()),
    )
    await callback.answer()


@router.callback_query(F.data.startswith("paypal_queue:"))
async def paypal_queue_handler(callback: CallbackQuery, state: FSMContext) -> None:
    if not is_admin(callback.from_user.id):
        await callback.answer("Нет доступа", show_alert=True)
        return
    await state.clear()
    offset = max(0, int(callback.data.split(":", 1)[1]))
    page_size = 10
    requests, has_next = await list_waiting_requests(offset=offset, limit=page_size)
    page = offset // page_size + 1
    text = f"📥 <b>Очередь PayPal</b>\nСтраница: <b>{page}</b>\n\n"
    text += "Нажмите на заявку для просмотра скриншота и обработки." if requests else "Очередь пуста."
    markup = paypal_queue_menu(requests, offset, page_size, has_next)
    if callback.message.photo:
        try:
            await callback.message.delete()
        except TelegramBadRequest:
            pass
        await callback.bot.send_message(callback.message.chat.id, text, reply_markup=markup)
    else:
        await callback.message.edit_text(text, reply_markup=markup)
    await callback.answer()


@router.callback_query(F.data.startswith("queue_card:"))
async def queue_card_handler(callback: CallbackQuery) -> None:
    if not is_admin(callback.from_user.id):
        await callback.answer("Нет доступа", show_alert=True)
        return
    request_id = int(callback.data.split(":", 1)[1])
    req = await get_request(request_id)
    if req is None:
        await callback.answer("Заявка не найдена", show_alert=True)
        return
    user = await get_user(req.user_id)
    username = f"@{user.username}" if user and user.username else "не указан"
    name = user.full_name if user and user.full_name else "не указано"
    caption = (
        f"📄 <b>Заявка PayPal #{req.id}</b>\n\n"
        f"👤 {name}\n"
        f"Username: {username}\n"
        f"🆔 <code>{req.user_id}</code>\n"
        f"💶 Сумма: <b>{req.amount} €</b>\n"
        f"Статус: <b>{req.status}</b>\n"
        f"Создана: {format_dt(req.created_at)}"
    )
    if req.screenshot_file_id:
        try:
            await callback.message.delete()
        except TelegramBadRequest:
            pass
        await callback.bot.send_photo(
            callback.message.chat.id,
            photo=req.screenshot_file_id,
            caption=caption,
            reply_markup=queue_request_menu(req.id, req.user_id),
        )
    else:
        await callback.message.edit_text(caption, reply_markup=queue_request_menu(req.id, req.user_id))
    await callback.answer()


@router.callback_query(F.data.startswith("queue_block:"))
async def queue_block_handler(callback: CallbackQuery) -> None:
    if not is_admin(callback.from_user.id):
        await callback.answer("Нет доступа", show_alert=True)
        return
    _, request_id_raw, user_id_raw = callback.data.split(":", 2)
    request_id = int(request_id_raw)
    user_id = int(user_id_raw)
    await set_user_access_status(user_id, "blocked", callback.from_user.id)
    req = await set_request_status(request_id, "rejected", callback.from_user.id)
    try:
        await callback.bot.send_message(user_id, "🚫 Ваш доступ заблокирован. Заявка PayPal отклонена.")
    except Exception:
        pass
    try:
        if callback.message.photo:
            await callback.message.edit_caption(caption=(callback.message.html_text or callback.message.caption or "") + "\n\n🚫 Пользователь заблокирован")
        else:
            await callback.message.edit_text((callback.message.html_text or "") + "\n\n🚫 Пользователь заблокирован")
    except TelegramBadRequest:
        pass
    await callback.answer("Пользователь заблокирован")


@router.callback_query(F.data == "members_menu")
async def members_panel(callback: CallbackQuery, state: FSMContext) -> None:
    if not is_admin(callback.from_user.id):
        await callback.answer("Нет доступа", show_alert=True)
        return
    await state.clear()
    counts = await get_user_counts()
    stats = await get_period_statistics("all")
    await replace_photo_with_text(
        callback,
        "👥 <b>ПОЛЬЗОВАТЕЛИ И СТАТИСТИКА</b>\n\n"
        f"👥 Всего: <b>{counts.get('all', 0)}</b>\n"
        f"🟢 Одобрено: <b>{counts.get('approved', 0)}</b>\n"
        f"🟡 Ожидают: <b>{counts.get('pending', 0)}</b>\n"
        f"🚫 Заблокировано: <b>{counts.get('blocked', 0)}</b>\n\n"
        f"💳 Выдано PayPal: <b>{stats['issued']}</b>\n"
        f"✅ Успешных оплат: <b>{stats['successful']}</b>\n"
        f"↩️ Возвратов: <b>{stats['returns']}</b>\n"
        f"🚫 GS: <b>{stats['gs']}</b>\n"
        f"💸 Выплачено: <b>{stats['payout']:.2f}</b>\n\n"
        "Выберите список, найдите пользователя по Telegram ID или @username "
        "или используйте расширенный поиск.",
        members_menu(counts),
    )
    await callback.answer()


STATUS_TITLES = {
    "all": "Все участники",
    "approved": "Активные участники",
    "pending": "Ожидают решения",
    "rejected": "Отклонённые",
    "blocked": "Заблокированные",
}


@router.callback_query(F.data.startswith("members_list:"))
async def members_list_handler(callback: CallbackQuery) -> None:
    if not is_admin(callback.from_user.id):
        await callback.answer("Нет доступа", show_alert=True)
        return
    _, status, offset_raw = callback.data.split(":", 2)
    if status not in STATUS_TITLES:
        await callback.answer("Неизвестный фильтр", show_alert=True)
        return
    offset = max(0, int(offset_raw))
    page_size = 10
    users, has_next = await list_users(status=status, offset=offset, limit=page_size)
    page = offset // page_size + 1
    text = f"👥 <b>{STATUS_TITLES[status]}</b>\nСтраница: <b>{page}</b>\n\n"
    if not users:
        text += "Пользователи не найдены."
    else:
        text += "Нажмите на пользователя, чтобы открыть карточку."
    await callback.message.edit_text(
        text,
        reply_markup=members_list_menu(users, status, offset, page_size, has_next),
    )
    await callback.answer()


MOSCOW_TZ = ZoneInfo("Europe/Moscow")
UTC_TZ = ZoneInfo("UTC")


def as_moscow(value: datetime | None) -> datetime | None:
    """Database timestamps are UTC-naive; all UI times are shown in Moscow."""
    if value is None:
        return None
    if value.tzinfo is None:
        value = value.replace(tzinfo=UTC_TZ)
    return value.astimezone(MOSCOW_TZ)


def format_dt(value) -> str:
    local = as_moscow(value)
    return local.strftime("%d.%m.%Y %H:%M МСК") if local else "—"


def format_happy_clock(value: datetime | None) -> str:
    local = as_moscow(value)
    return local.strftime("%H:%M") if local else "—"


def _admin_ges_line(req) -> str:
    """Use only in admin views, never in shared or member payment text."""
    if getattr(req, "paypal_was_gestop", 0):
        return "♻️ <b>GeS</b> · PayPal ранее был в Gestop\n"
    return ""


async def _attach_request_display(requests, bot=None) -> None:
    """Attach display data from local DB only.

    Admin payment lists must not call Telegram API for every row.
    """
    for req in requests:
        user = await get_user(req.user_id)
        tag = (
            await get_paypal_tag(req.paypal_tag_id)
            if getattr(req, "paypal_tag_id", None)
            else None
        )
        if user and user.username:
            username = f"@{user.username}"
        elif user and user.full_name:
            username = user.full_name
        else:
            username = f"ID {req.user_id}"
        setattr(req, "_display_username", username)
        setattr(req, "_display_tag", tag.tag if tag else "—")


async def _attach_return_display(items) -> None:
    """Attach user, tag and amount to PayPal return rows."""
    for item in items:
        user = await get_user(item.user_id)
        tag = await get_paypal_tag(item.paypal_tag_id) if getattr(item, "paypal_tag_id", None) else None
        req = await get_request(item.request_id) if getattr(item, "request_id", None) else None
        if user and user.username:
            username = f"@{user.username}"
        elif user and user.full_name:
            username = user.full_name
        else:
            username = f"ID {item.user_id}"
        setattr(item, "_display_username", username)
        setattr(item, "_display_tag", tag.tag if tag else "—")
        setattr(item, "_display_amount", getattr(req, "amount", 0) or 0)


async def show_member_card(callback: CallbackQuery, user_id: int) -> None:
    user = await get_user(user_id)
    if user is None:
        await callback.answer("Пользователь не найден", show_alert=True)
        return
    issued_count = await count_user_paypals(user_id)
    limit_info = await get_user_paypal_work_limit_status(user_id)
    status_names = {
        "pending": "🟡 Ожидает",
        "approved": "🟢 Активен",
        "rejected": "❌ Отклонён",
        "blocked": "🚫 Заблокирован",
    }
    username = f"@{escape(user.username)}" if user.username else "не указан"
    name = escape(user.full_name or "не указано")
    approver = f"<code>{user.decided_by}</code>" if user.decided_by else "—"
    text = (
        "👤 <b>Карточка участника</b>\n\n"
        f"Имя: <b>{name}</b>\n"
        f"Username: {username}\n"
        f"Telegram ID: <code>{user.id}</code>\n"
        f"Статус: <b>{status_names.get(user.status, user.status)}</b>\n\n"
        f"Регистрация: {format_dt(user.created_at)}\n"
        f"Заявка подана: {format_dt(user.applied_at)}\n"
        f"Решение принято: {format_dt(user.decided_at)}\n"
        f"Администратор: {approver}\n\n"
        f"Выдано PayPal: <b>{issued_count}</b>\n"
        + (
            f"🎚 Индивидуальный лимит: <b>{limit_info['limit']}</b>\n"
            f"📦 Сейчас занято слотов: <b>{limit_info['used']}/{limit_info['limit']}</b>"
            if limit_info["limit"] is not None
            else
            f"🎚 Индивидуальный лимит: <b>не установлен</b>\n"
            f"📦 Сейчас занято слотов: <b>{limit_info['used']}</b>"
        )
    )
    await replace_photo_with_text(callback, text, member_card_menu(user.id, user.status))


@router.callback_query(F.data.startswith("member_card:"))
async def member_card_handler(callback: CallbackQuery, state: FSMContext = None) -> None:
    if not is_admin(callback.from_user.id):
        await callback.answer("Нет доступа", show_alert=True)
        return
    user_id = int(callback.data.split(":", 1)[1])
    if state is not None:
        await state.clear()
    await show_member_card(callback, user_id)
    await callback.answer()


async def _user_paypal_limit_screen_data(user_id: int) -> tuple[object | None, dict]:
    user = await get_user(user_id)
    info = await get_user_paypal_work_limit_status(user_id)
    return user, info


def _user_paypal_limit_screen_text(user, info: dict) -> str:
    username = (
        f"@{escape(user.username)} · ID {user.id}"
        if user and user.username
        else f"ID {user.id}" if user else "—"
    )
    if info.get("limit") is None:
        limit_line = "🎚 Индивидуальный лимит: <b>не установлен</b>"
        load_line = f"📦 Сейчас занято: <b>{info.get('used', 0)}</b>"
    else:
        limit_line = f"🎚 Индивидуальный лимит: <b>{info['limit']}</b>"
        load_line = (
            f"📦 Сейчас занято: <b>{info['used']}/{info['limit']}</b>"
        )

    warning = ""
    if (
        info.get("limit") is not None
        and info.get("used", 0) > info.get("limit", 0)
    ):
        warning = (
            "\n\n⚠️ Сейчас занято больше установленного лимита. "
            "Уже выданные PayPal не забираются, но новые будут недоступны, "
            "пока количество не станет ниже лимита."
        )

    return (
        "🎚 <b>Индивидуальный лимит PayPal в работе</b>\n\n"
        f"Пользователь: <b>{username}</b>\n"
        f"{limit_line}\n"
        f"{load_line}\n\n"
        "В лимит входят:\n"
        "• заявки, ожидающие выдачи;\n"
        "• выданные PayPal, ожидающие оплаты;\n"
        "• заявки на проверке оплаты.\n\n"
        "После подтверждения оплаты слот освобождается.\n"
        "У остальных пользователей этот лимит не применяется."
        f"{warning}"
    )


@router.callback_query(F.data.startswith("user_paypal_limit:"))
async def user_paypal_limit_handler(
    callback: CallbackQuery,
    state: FSMContext,
) -> None:
    if not is_admin(callback.from_user.id):
        await callback.answer("Нет доступа", show_alert=True)
        return
    _, user_id_raw, origin = callback.data.split(":", 2)
    user_id = int(user_id_raw)
    await state.clear()
    user, info = await _user_paypal_limit_screen_data(user_id)
    if user is None:
        await callback.answer("Пользователь не найден", show_alert=True)
        return
    await callback.message.edit_text(
        _user_paypal_limit_screen_text(user, info),
        reply_markup=user_paypal_limit_menu(
            user_id,
            info.get("limit"),
            origin,
        ),
    )
    await callback.answer()


@router.callback_query(F.data.startswith("user_paypal_limit_set:"))
async def user_paypal_limit_set_handler(
    callback: CallbackQuery,
) -> None:
    if not is_admin(callback.from_user.id):
        await callback.answer("Нет доступа", show_alert=True)
        return
    _, user_id_raw, limit_raw, origin = callback.data.split(":", 3)
    user_id = int(user_id_raw)
    limit = int(limit_raw)
    user = await set_user_paypal_work_limit(user_id, limit)
    if user is None:
        await callback.answer("Пользователь не найден", show_alert=True)
        return
    info = await get_user_paypal_work_limit_status(user_id)
    await callback.message.edit_text(
        _user_paypal_limit_screen_text(user, info),
        reply_markup=user_paypal_limit_menu(
            user_id,
            info.get("limit"),
            origin,
        ),
    )
    await callback.answer(f"Лимит установлен: {limit}")


@router.callback_query(F.data.startswith("user_paypal_limit_clear:"))
async def user_paypal_limit_clear_handler(
    callback: CallbackQuery,
) -> None:
    if not is_admin(callback.from_user.id):
        await callback.answer("Нет доступа", show_alert=True)
        return
    _, user_id_raw, origin = callback.data.split(":", 2)
    user_id = int(user_id_raw)
    user = await set_user_paypal_work_limit(user_id, None)
    if user is None:
        await callback.answer("Пользователь не найден", show_alert=True)
        return
    info = await get_user_paypal_work_limit_status(user_id)
    await callback.message.edit_text(
        _user_paypal_limit_screen_text(user, info),
        reply_markup=user_paypal_limit_menu(
            user_id,
            info.get("limit"),
            origin,
        ),
    )
    await callback.answer("Индивидуальный лимит убран")


@router.callback_query(F.data.startswith("user_paypal_limit_custom:"))
async def user_paypal_limit_custom_handler(
    callback: CallbackQuery,
    state: FSMContext,
) -> None:
    if not is_admin(callback.from_user.id):
        await callback.answer("Нет доступа", show_alert=True)
        return
    _, user_id_raw, origin = callback.data.split(":", 2)
    user_id = int(user_id_raw)
    user = await get_user(user_id)
    if user is None:
        await callback.answer("Пользователь не найден", show_alert=True)
        return
    await state.set_state(UserPaypalLimitForm.value)
    await state.update_data(
        paypal_limit_user_id=user_id,
        paypal_limit_origin=origin,
    )
    await callback.message.answer(
        "✏️ Введите максимальное количество PayPal в работе "
        "для этого пользователя числом от <b>1</b> до <b>999</b>."
    )
    await callback.answer()


@router.message(UserPaypalLimitForm.value)
async def user_paypal_limit_custom_value(
    message: Message,
    state: FSMContext,
) -> None:
    if not is_admin(message.from_user.id):
        await state.clear()
        return

    raw = (message.text or "").strip()
    if not raw.isdigit():
        await message.answer("Введите целое число от 1 до 999.")
        return
    limit = int(raw)
    if limit < 1 or limit > 999:
        await message.answer("Лимит должен быть от 1 до 999.")
        return

    data = await state.get_data()
    user_id = int(data["paypal_limit_user_id"])
    origin = str(data.get("paypal_limit_origin", "member"))
    user = await set_user_paypal_work_limit(user_id, limit)
    await state.clear()

    if user is None:
        await message.answer("Пользователь не найден.")
        return

    info = await get_user_paypal_work_limit_status(user_id)
    await message.answer(
        _user_paypal_limit_screen_text(user, info),
        reply_markup=user_paypal_limit_menu(
            user_id,
            info.get("limit"),
            origin,
        ),
    )


@router.callback_query(F.data.startswith("member_set:"))
async def member_set_status_handler(callback: CallbackQuery) -> None:
    if not is_admin(callback.from_user.id):
        await callback.answer("Нет доступа", show_alert=True)
        return
    _, status, user_id_raw = callback.data.split(":", 2)
    user_id = int(user_id_raw)
    user = await set_user_access_status(user_id, status, callback.from_user.id)
    if user is None:
        await callback.answer("Пользователь не найден", show_alert=True)
        return

    notifications = {
        "approved": ("🎉 <b>Доступ одобрен</b>\n\nДобро пожаловать в DT Team!", main_menu()),
        "pending": ("↩️ Ваш доступ временно отозван. Ожидайте решения администратора.", None),
        "rejected": ("❌ Ваша заявка отклонена. По вопросам обратитесь в поддержку.", None),
        "blocked": ("🚫 Ваш доступ к сервису заблокирован.", None),
    }
    text, markup = notifications[status]
    if status == "approved":
        from app.onboarding import gate
        entrance = await gate(callback.bot, user)
        if entrance:
            text += "\n\n" + entrance["text"]
            markup = entrance["markup"]
    try:
        await callback.bot.send_message(user_id, text, reply_markup=markup)
    except Exception:
        pass
    await show_member_card(callback, user_id)
    await callback.answer("Статус обновлён")


@router.callback_query(F.data == "member_tag_search")
async def member_tag_search_start(
    callback: CallbackQuery,
    state: FSMContext,
) -> None:
    if not is_admin(callback.from_user.id):
        await callback.answer("Нет доступа", show_alert=True)
        return

    await state.clear()
    await state.set_state(MemberTagSearch.query)
    await replace_photo_with_text(callback,
        "🔎 <b>Поиск пользователя по ID или @username</b>\n\n"
        "Отправьте Telegram ID, например <code>123456789</code>, "
        "либо <code>@username</code>.\n"
        "По ID можно найти пользователя без username.",
        cancel_search_menu(),
    )
    await callback.answer()


@router.message(MemberTagSearch.query)
async def member_tag_search_result(
    message: Message,
    state: FSMContext,
) -> None:
    if not is_admin(message.from_user.id):
        await state.clear()
        return

    await _send_user_lookup_result(message, state, message.text or "")


async def _send_user_lookup_result(message: Message, state: FSMContext, query: str) -> None:
    query = query.strip()
    normalized = query.lstrip("@").strip()
    is_id, user_id = user_id_query(query)
    if is_id and user_id is None:
        await message.answer("Некорректный Telegram ID. Введите положительное целое число, например <code>123456789</code>.",
                             reply_markup=cancel_search_menu())
        return
    if not normalized:
        await message.answer(
            "Введите Telegram ID или @username пользователя.",
            reply_markup=cancel_search_menu(),
        )
        return

    users = await search_users_by_tag(query)
    await state.clear()

    if not users:
        await message.answer(
            f"Пользователь <code>{escape(query)}</code> не найден в базе бота.\n"
            "Проверьте ID или username. Пользователь должен ранее открыть бота и нажать /start.",
            reply_markup=members_menu(await get_user_counts()),
        )
        return

    exact = next(
        (
            user
            for user in users
            if (is_id and user.id == user_id) or (
                not is_id and user.username and user.username.lower() == normalized.lower()
            )
        ),
        None,
    )

    if exact is not None:
        title = (
            "👤 <b>Пользователь найден</b>\n\n"
            f"Telegram ID: <code>{exact.id}</code>\n"
            f"Username: <b>{'@' + escape(exact.username) if exact.username else 'не указан'}</b>"
        )
    else:
        title = (
            "🔎 <b>Результаты поиска пользователей</b>\n\n"
            f"Запрос: <code>{escape(query)}</code>\n"
            f"Найдено: <b>{len(users)}</b>"
        )

    await message.answer(
        title + "\n\nНажмите на пользователя, чтобы открыть карточку.",
        reply_markup=members_list_menu(
            users,
            "all",
            0,
            len(users),
            False,
        ),
    )


@router.callback_query(F.data == "member_search")
async def member_search_start(callback: CallbackQuery, state: FSMContext) -> None:
    if not is_admin(callback.from_user.id):
        await callback.answer("Нет доступа", show_alert=True)
        return
    await state.set_state(MemberSearch.query)
    await callback.message.edit_text(
        "🔍 <b>Поиск пользователя</b>\n\n"
        "Отправьте Telegram ID, @username или имя пользователя.",
        reply_markup=cancel_search_menu(),
    )
    await callback.answer()


@router.message(MemberSearch.query)
async def member_search_result(message: Message, state: FSMContext) -> None:
    if not is_admin(message.from_user.id):
        await state.clear()
        return
    query = (message.text or "").strip()
    if not query:
        await message.answer("Введите ID, username или имя.", reply_markup=cancel_search_menu())
        return
    users = await search_users(query)
    await state.clear()
    if not users:
        await message.answer(
            "🔍 Пользователь не найден.",
            reply_markup=members_menu(await get_user_counts()),
        )
        return
    await message.answer(
        f"🔍 <b>Результаты поиска</b>\n\nНайдено: <b>{len(users)}</b>",
        reply_markup=members_list_menu(users, "all", 0, 10, False),
    )


def normalize_paypal_tag(raw: str) -> str | None:
    tag = raw.strip().split()[0] if raw.strip() else ""
    if not tag:
        return None
    if not tag.startswith("@"):
        tag = "@" + tag
    if len(tag) < 3 or len(tag) > 255 or any(ch.isspace() for ch in tag):
        return None
    return tag


async def show_paypal_add_preview(message: Message, state: FSMContext) -> None:
    data = await state.get_data()
    tag = data.get("paypal_add_tag")
    photo_file_id = data.get("paypal_add_photo")
    caption = (
        "<b>Проверьте данные</b>\n\n"
        f"💳 <code>{escape(tag)}</code>\n"
        f"🚻 Тип: <b>{'Мужской' if data.get('paypal_add_gender') == 'male' else 'Женский'}</b>\n"
        f"🖼 Фото: <b>{'Есть' if photo_file_id else 'Нет'}</b>\n"
        f"⏱ Выдача: <b>{'через 24 часа после сохранения' if data.get('paypal_add_delay_hours') == 24 else 'сразу после сохранения'}</b>"
    )
    if photo_file_id:
        await message.answer_photo(photo_file_id, caption=caption, reply_markup=paypal_add_confirm_menu())
    else:
        await message.answer(caption, reply_markup=paypal_add_confirm_menu())


@router.callback_query(F.data == "paypal_add_single")
async def paypal_add_single_start(callback: CallbackQuery, state: FSMContext) -> None:
    if not is_admin(callback.from_user.id):
        await callback.answer("Нет доступа", show_alert=True)
        return
    await state.clear()
    await state.set_state(PaypalAddForm.timing)
    await callback.message.answer("⏱ <b>Когда PayPal можно выдавать работникам?</b>", reply_markup=paypal_add_timing_menu())
    await callback.answer()


@router.callback_query(PaypalAddForm.timing, F.data.startswith("paypal_add_timing:"))
async def paypal_add_timing_choice(callback: CallbackQuery, state: FSMContext) -> None:
    if not is_admin(callback.from_user.id):
        await callback.answer("Нет доступа", show_alert=True)
        return
    value = callback.data.split(":", 1)[1]
    if value not in {"0", "24"}:
        await callback.answer("Выберите один из двух вариантов", show_alert=True)
        return
    data = await state.get_data()
    await state.update_data(paypal_add_delay_hours=int(value))
    await state.set_state(PaypalAddForm.gender)
    prefix = "paypal_bulk_gender" if data.get("paypal_add_bulk_mode") else "paypal_add_gender"
    timing = "Через 24 часа после сохранения" if value == "24" else "Сразу после сохранения"
    await callback.answer()
    await callback.message.answer(
        f"⏱ <b>{timing}</b>\n\n🚻 Выберите тип PayPal:",
        reply_markup=gender_choice_menu(prefix),
    )


@router.callback_query(PaypalAddForm.gender, F.data.startswith("paypal_add_gender:"))
async def paypal_add_gender_choice(callback: CallbackQuery, state: FSMContext) -> None:
    if not is_admin(callback.from_user.id):
        await callback.answer("Нет доступа", show_alert=True)
        return
    await state.update_data(paypal_add_gender=callback.data.split(":", 1)[1])
    await state.set_state(PaypalAddForm.tag)
    await callback.message.answer(
        "➕ <b>Добавить PayPal</b>\n\nВведите один PayPal-тег.\nНапример: <code>@MaxMuller123</code>",
        reply_markup=paypal_add_cancel_menu(),
    )
    await callback.answer()


@router.message(PaypalAddForm.tag)
async def paypal_add_tag_input(message: Message, state: FSMContext) -> None:
    if not is_admin(message.from_user.id):
        await state.clear()
        return
    tag = normalize_paypal_tag(message.text or "")
    if not tag:
        await message.answer("Введите корректный PayPal-тег, например <code>@MaxMuller123</code>.", reply_markup=paypal_add_cancel_menu())
        return
    await state.update_data(paypal_add_tag=tag, paypal_add_photo=None)
    await state.set_state(PaypalAddForm.photo)
    await message.answer(
        f"💳 <code>{tag}</code>\n\n🖼 Прикрепите фотографию PayPal или нажмите «Пропустить».",
        reply_markup=paypal_add_photo_menu(),
    )


@router.message(PaypalAddForm.photo, F.photo)
async def paypal_add_photo_input(message: Message, state: FSMContext) -> None:
    if not is_admin(message.from_user.id):
        await state.clear()
        return
    await state.update_data(paypal_add_photo=message.photo[-1].file_id)
    await show_paypal_add_preview(message, state)


@router.message(PaypalAddForm.photo)
async def paypal_add_photo_wrong(message: Message) -> None:
    await message.answer("Отправьте изображение именно как фотографию или нажмите «Пропустить».", reply_markup=paypal_add_photo_menu())


@router.callback_query(F.data == "paypal_add_skip_photo")
async def paypal_add_skip_photo(callback: CallbackQuery, state: FSMContext) -> None:
    if not is_admin(callback.from_user.id):
        await callback.answer("Нет доступа", show_alert=True)
        return
    data = await state.get_data()
    if not data.get("paypal_add_tag"):
        await callback.answer("Начните добавление заново", show_alert=True)
        return
    await state.update_data(paypal_add_photo=None)
    await show_paypal_add_preview(callback.message, state)
    await callback.answer()


@router.callback_query(F.data == "paypal_add_save")
async def paypal_add_save(callback: CallbackQuery, state: FSMContext) -> None:
    if not is_admin(callback.from_user.id):
        await callback.answer("Нет доступа", show_alert=True)
        return
    data = await state.get_data()
    tag = data.get("paypal_add_tag")
    if not tag:
        await callback.answer("Данные устарели. Начните заново.", show_alert=True)
        return
    add_gender = data.get("paypal_add_gender", "male")
    delay_hours = data.get("paypal_add_delay_hours", 0)
    item, duplicate = await add_paypal_tag(
        tag,
        data.get("paypal_add_photo"),
        add_gender,
        delay_hours=delay_hours,
    )
    await callback.answer("Дубликат" if duplicate else "Сохранено")
    notified = 0
    if not duplicate and delay_hours == 0:
        notified = await _notify_stock_after_replenishment(
            callback.bot,
            add_gender,
        )
    await state.clear()
    payment_counts = await get_payment_counts()
    database_counts = await get_paypal_database_counts()
    hub_keyboard = paypal_payments_hub_menu(payment_counts, database_counts)
    if duplicate:
        await callback.message.answer(
            f"⚠️ PayPal <code>{escape(tag)}</code> уже есть в базе.",
            reply_markup=hub_keyboard,
        )
        return
    stock_now = await get_requestable_paypal_gender_counts()
    result = (
        f"⏳ PayPal <code>{escape(tag)}</code> сохранён на выдержку.\n"
        f"Доступен работникам с <b>{format_dt(item.available_from)}</b>.\n\n"
        if delay_hours == 24 else
        f"✅ PayPal <code>{escape(tag)}</code> сохранён и добавлен в свободную базу.\n\n"
        f"🔔 Уведомлено ожидающих: <b>{notified}</b>\n"
    )
    await callback.message.answer(
        result +
        f"📲 Доступно для новых заявок:\n"
        f"👨 Мужские: <b>{stock_now['male']}</b>\n"
        f"👩 Женские: <b>{stock_now['female']}</b>",
        reply_markup=hub_keyboard,
    )


@router.callback_query(F.data == "paypal_add_restart")
async def paypal_add_restart(callback: CallbackQuery, state: FSMContext) -> None:
    if not is_admin(callback.from_user.id):
        await callback.answer("Нет доступа", show_alert=True)
        return
    data = await state.get_data()
    await state.clear()
    await state.update_data(paypal_add_delay_hours=data.get("paypal_add_delay_hours", 0),
                            paypal_add_gender=data.get("paypal_add_gender", "male"))
    await state.set_state(PaypalAddForm.tag)
    await callback.message.answer("Введите PayPal заново:", reply_markup=paypal_add_cancel_menu())
    await callback.answer()


@router.callback_query(F.data == "paypal_add_cancel")
async def paypal_add_cancel(callback: CallbackQuery, state: FSMContext) -> None:
    await state.clear()
    if not is_admin(callback.from_user.id):
        await callback.answer("Нет доступа", show_alert=True)
        return
    payment_counts = await get_payment_counts()
    database_counts = await get_paypal_database_counts()
    await callback.message.answer(
        "Добавление отменено.",
        reply_markup=paypal_payments_hub_menu(payment_counts, database_counts),
    )
    await callback.answer()


@router.callback_query(F.data == "paypal_add_bulk")
async def paypal_add_bulk_start(callback: CallbackQuery, state: FSMContext) -> None:
    if not is_admin(callback.from_user.id):
        await callback.answer("Нет доступа", show_alert=True)
        return
    await state.clear()
    await state.set_state(PaypalAddForm.timing)
    await state.update_data(paypal_add_bulk_mode=True)
    await callback.message.answer("⏱ <b>Когда можно выдавать PayPal из этого списка?</b>", reply_markup=paypal_add_timing_menu())
    await callback.answer()


@router.callback_query(PaypalAddForm.gender, F.data.startswith("paypal_bulk_gender:"))
async def paypal_bulk_gender_choice(callback: CallbackQuery, state: FSMContext) -> None:
    if not is_admin(callback.from_user.id):
        await callback.answer("Нет доступа", show_alert=True)
        return
    await state.update_data(paypal_add_gender=callback.data.split(":", 1)[1])
    await state.set_state(PaypalAddForm.bulk)
    await callback.message.answer(
        "📥 <b>Массовое добавление</b>\n\n"
        + ("⏳ Выдача через 24 часа после добавления.\n\n" if (await state.get_data()).get("paypal_add_delay_hours") == 24 else "🟢 Выдача сразу после добавления.\n\n")
        + "Отправьте PayPal-теги списком — каждый с новой строки или через пробел.\nФотографии при массовом добавлении не прикрепляются.",
        reply_markup=paypal_add_cancel_menu(),
    )
    await callback.answer()


@router.message(PaypalAddForm.bulk)
async def paypal_add_bulk_input(message: Message, state: FSMContext) -> None:
    if not is_admin(message.from_user.id):
        await state.clear()
        return
    raw_items = (message.text or "").replace(",", " ").replace(";", " ").split()
    tags = []
    seen = set()
    invalid = 0
    for raw in raw_items:
        tag = normalize_paypal_tag(raw)
        if not tag:
            invalid += 1
            continue
        key = tag.lower()
        if key not in seen:
            seen.add(key)
            tags.append(tag)
    if not tags:
        await message.answer("Не найдено ни одного корректного PayPal-тега.", reply_markup=paypal_add_cancel_menu())
        return
    data = await state.get_data()
    add_gender = data.get("paypal_add_gender", "male")
    delay_hours = data.get("paypal_add_delay_hours", 0)
    added, duplicates = await add_paypal_tags(
        tags,
        add_gender,
        delay_hours=delay_hours,
    )
    notified = 0
    if added > 0 and delay_hours == 0:
        notified = await _notify_stock_after_replenishment(
            message.bot,
            add_gender,
        )
    stock_now = await get_requestable_paypal_gender_counts()
    await state.clear()
    await message.answer(
        "✅ <b>Массовое добавление завершено</b>\n\n"
        f"Добавлено: <b>{added}</b>\n"
        f"Уже были в базе: <b>{duplicates}</b>\n"
        f"Некорректных: <b>{invalid}</b>\n\n"
        + ("⏳ Новые PayPal доступны работникам через 24 часа после добавления.\n"
           "Время готовности — в разделе «На выдержке».\n\n" if delay_hours == 24
           else f"🔔 Уведомлено ожидающих: <b>{notified}</b>\n") +
        f"📲 Доступно для новых заявок:\n"
        f"👨 Мужские: <b>{stock_now['male']}</b>\n"
        f"👩 Женские: <b>{stock_now['female']}</b>",
        reply_markup=paypal_payments_hub_menu(
            await get_payment_counts(),
            await get_paypal_database_counts(),
        ),
    )


@router.message(Command("addtags"))
async def add_tags_handler(message: Message) -> None:
    if not is_admin(message.from_user.id):
        return
    parts = message.text.split()[1:]
    tags = []
    for raw in parts:
        tag = raw.strip()
        if not tag:
            continue
        if not tag.startswith("@"):
            tag = "@" + tag
        tags.append(tag)
    if not tags:
        await message.answer("После команды укажите PayPal-теги.")
        return
    added, duplicates = await add_paypal_tags(tags)
    notified = 0
    if added > 0:
        notified = await _notify_stock_after_replenishment(
            message.bot,
            "male",
        )
    await message.answer(
        f"✅ Добавлено: {added}\n"
        f"⚠️ Дубликатов: {duplicates}\n"
        f"🔔 Уведомлено ожидающих: {notified}"
    )


@router.callback_query(F.data == "payments_menu")
async def payments_panel(callback: CallbackQuery) -> None:
    if not is_admin(callback.from_user.id):
        await callback.answer("Нет доступа", show_alert=True)
        return
    counts = await get_payment_counts()
    text = (
        "💰 <b>Платежи</b>\n\n"
        "Здесь сохраняются все заявки после выдачи PayPal. "
        "Откройте нужную категорию и обработайте карточку."
    )
    if callback.message.photo:
        try:
            await callback.message.delete()
        except TelegramBadRequest:
            pass
        await callback.bot.send_message(callback.message.chat.id, text, reply_markup=payments_menu(counts))
    else:
        await callback.message.edit_text(text, reply_markup=payments_menu(counts))
    await callback.answer()


@router.callback_query(F.data.startswith("payments_list:"))
async def payments_list_handler(callback: CallbackQuery) -> None:
    if not is_admin(callback.from_user.id):
        await callback.answer("Нет доступа", show_alert=True)
        return
    _, filter_name, offset_text = callback.data.split(":", 2)
    offset = max(0, int(offset_text))
    page_size = 10
    requests, has_next = await list_payment_requests(
        filter_name,
        offset,
        page_size,
    )
    await _attach_request_display(requests)
    titles = {
        "check": "🟠 Ожидают проверки оплаты",
        "payout": "💸 Вывести с PayPal",
        "withdraw_wait": "⏳ Ждём 24 часа",
        "ready": "💰 Готовы к выплате пользователям",
        "paidout": "✅ Выплаченные за последние 24 часа",
        "waiting": "🕓 Ожидают оплаты",
        "notfound": "🔴 Оплата не найдена",
        "refunded": "↩️ Возвращённые оплаты — начисления отменены",
        "all": "📋 Все платежные заявки",
    }
    text = f"{titles.get(filter_name, titles['all'])}\nСтраница: <b>{offset // page_size + 1}</b>\n\n"
    if filter_name == "payout":
        text += "После успешного вывода нажмите «Деньги выведены». Если вывести не удалось — «Ждём 24 часа»."
    elif filter_name == "withdraw_wait":
        counts = await get_paypal_withdrawal_counts()
        text += (
            f"Всего: <b>{counts['waiting_24']}</b>\n"
            f"🔄 Можно повторить вывод: <b>{counts['retry_ready']}</b>\n\n"
            "Сначала показаны самые ранние попытки. Нажмите «Обновить», чтобы увидеть актуальное ожидание."
        )
    elif filter_name == "ready":
        text += "Средства выведены с PayPal и доступны в центре выплат."
    else:
        text += "Выберите заявку." if requests else "В этой категории заявок нет."
    markup = payments_list_menu(requests, filter_name, offset, page_size, has_next)
    if callback.message.photo:
        try:
            await callback.message.delete()
        except TelegramBadRequest:
            pass
        await callback.bot.send_message(callback.message.chat.id, text, reply_markup=markup)
    else:
        await callback.message.edit_text(text, reply_markup=markup)
    await callback.answer()


@router.callback_query(F.data.startswith("payment_card:"))
async def payment_card_handler(callback: CallbackQuery) -> None:
    if not is_admin(callback.from_user.id):
        await callback.answer("Нет доступа", show_alert=True)
        return
    parts = callback.data.split(":")
    request_id = int(parts[1])
    filter_name = parts[2] if len(parts) > 2 else "all"
    offset = int(parts[3]) if len(parts) > 3 else 0
    req = await get_request(request_id)
    if req is None:
        await callback.answer("Заявка не найдена", show_alert=True)
        return
    # Fast path: use local DB first.
    user = await get_user(req.user_id)
    tag = await get_paypal_tag(req.paypal_tag_id)
    status_names = {
        "paypal_issued": "🕓 PayPal выдан — ожидается оплата",
        "waiting_check": "🟠 Ожидает проверки оплаты",
        "withdrawal_pending": "⏳ Ожидает вывода с PayPal",
        "payout_pending": "💰 Доступно к выплате пользователю",
        "paid_out": "✅ Выплачено клиенту",
        "not_found": "🔴 Оплата не найдена",
        "payment_refunded": "↩️ Оплата возвращена — начисление отменено",
    }
    # User profile fields are user-controlled. Escape them before inserting
    # into an HTML-formatted Telegram message so one unusual name cannot make
    # the whole payment card fail to open.
    safe_full_name = escape(
        user.full_name if user and user.full_name else "не указано"
    )
    safe_username = (
        "@" + escape(user.username)
        if user and user.username
        else "не указан"
    )
    safe_paypal_tag = escape(
        tag.tag if tag and tag.tag else "не найден"
    )

    if req.happy_hours_applied:
        rate_source_line = f"🔥 Happy Hours: <b>{req.payout_percent}%</b>\n"
    elif req.happy_hours_percent is not None:
        rate_source_line = (
            f"🔥 Happy Hours зафиксирован: "
            f"<b>{req.happy_hours_percent}%</b>\n"
        )
    else:
        rate_source_line = ""

    accrual_line = (
        f"📊 Процент: <b>{req.payout_percent}%</b>\n💰 Начислено пользователю: <b>{float(req.payout_amount):.2f} USDT</b>\n"
        if req.payout_percent is not None and req.payout_amount is not None else ""
    )
    if req.status == "payment_refunded":
        entry = await get_payment_balance_entry(req.id)
        accrual_line = f"↩️ Отменено начисление: <b>{float(entry.amount if entry else req.payout_amount or 0):.2f} USDT</b>\n"

    if req.status == "withdrawal_pending":
        accrual_line = f"💰 Начисление в ожидании: <b>{float(req.payout_amount or 0):.2f} USDT</b>\n"

    text = (
        f"💰 <b>Платёжная заявка #{req.id}</b>\n\n"
        f"👤 {safe_full_name}\n"
        f"Username: {safe_username}\n"
        f"🆔 <code>{req.user_id}</code>\n\n"
        f"💳 PayPal: <code>{safe_paypal_tag}</code>\n"
        f"{_admin_ges_line(req)}"
        f"💶 Сумма: <b>{req.amount} €</b>\n"
        + accrual_line
        + rate_source_line
        + f"\nСтатус: <b>{status_names.get(req.status, req.status)}</b>\n\n"
        f"📅 Создана: {format_dt(req.created_at)}\n"
        f"📤 PayPal выдан: {format_dt(req.processed_at)}\n"
        f"✅ Нажал «Я оплатил»: {format_dt(req.paid_clicked_at)}\n"
        f"🔎 Оплата подтверждена: {format_dt(req.payment_confirmed_at)}\n"
        + (
            (
                f"🟢 Вывод с PayPal: <b>ВЫВЕДЕНО</b>\n"
                f"🕒 Выведено: {format_dt(req.paypal_withdrawn_at)}\n"
            )
            if req.status == "payout_pending" and req.paypal_withdrawn_at is not None
            else (
                "🔴 Вывод с PayPal: <b>НЕ ВЫВЕДЕНО</b>\n"
                if req.status == "withdrawal_pending"
                else ""
            )
        )
        + f"💸 Выплата клиенту: {format_dt(req.payout_at)}"
    )
    if req.status == "withdrawal_pending":
        text += "\n\n" + withdrawal_wait_text(req)
        if req.withdrawal_retry_at:
            text += "\n🕒 Повторить: " + withdrawal_retry_date(req)
        text += f"\nПериодов ожидания: {req.withdrawal_wait_count or 0}"
    if req.status == "payment_refunded":
        text += (
            f"\n↩️ Возврат отмечен: {format_dt(req.payment_refunded_at)}"
            f"\nАдминистратор: <code>{req.payment_refunded_by}</code>"
        )
    markup = payment_card_menu(
        req.id,
        req.user_id,
        req.status,
        filter_name,
        offset,
        paypal_withdrawn=req.paypal_withdrawn_at is not None,
        withdrawal_retry_at=req.withdrawal_retry_at,
        withdrawal_wait_count=req.withdrawal_wait_count or 0,
    )
    async def _refresh_profile_after_card_failure() -> None:
        """Refresh only this one Telegram profile after a card render failure."""
        try:
            chat = await callback.bot.get_chat(req.user_id)
            first_name = getattr(chat, "first_name", None)
            last_name = getattr(chat, "last_name", None)
            current_full_name = " ".join(
                part for part in (first_name, last_name) if part
            ) or getattr(chat, "title", None)
            await sync_user_profile(
                req.user_id,
                getattr(chat, "username", None),
                current_full_name,
            )
        except Exception:
            pass

    if callback.message.photo:
        try:
            await callback.message.delete()
        except TelegramBadRequest:
            pass
        try:
            await callback.bot.send_message(
                callback.message.chat.id,
                text,
                reply_markup=markup,
            )
        except TelegramBadRequest:
            await _refresh_profile_after_card_failure()
            await callback.bot.send_message(
                callback.message.chat.id,
                text,
                reply_markup=markup,
            )
    else:
        try:
            await callback.message.edit_text(
                text,
                reply_markup=markup,
            )
        except TelegramBadRequest:
            # Slow Telegram profile lookup happens only after this card failed.
            await _refresh_profile_after_card_failure()
            try:
                await callback.message.edit_text(
                    text,
                    reply_markup=markup,
                )
            except TelegramBadRequest:
                await callback.bot.send_message(
                    callback.message.chat.id,
                    text,
                    reply_markup=markup,
                )
    await callback.answer()


@router.callback_query(F.data.startswith("payment_refund_ask:"))
@router.callback_query(F.data.startswith("payment_refund_yes:"))
async def payment_refund_handler(callback: CallbackQuery) -> None:
    if not is_admin(callback.from_user.id):
        await callback.answer("Нет доступа", show_alert=True)
        return
    try:
        action, raw_id, filter_name, raw_offset = callback.data.split(":")
        request_id, offset = int(raw_id), max(0, int(raw_offset))
        if filter_name not in {"check", "payout", "paidout", "waiting", "notfound", "refunded", "gs", "all", "withdraw_wait", "ready"}:
            raise ValueError
    except ValueError:
        await callback.answer("Заявка не найдена", show_alert=True)
        return
    if action == "payment_refund_yes":
        req, result = await refund_confirmed_payment(request_id, callback.from_user.id)
        if result != "refunded":
            errors = {
                "already_paid": "Начисление уже выплачено. Отменить его этой кнопкой нельзя.",
                "already_refunded": "Возврат уже отмечен, начисление уже отменено.",
                "not_pending": "Заявка больше не ожидает выплаты.",
                "no_available_entry": "Доступное начисление не найдено. Баланс не изменён.",
            }
            await callback.answer(errors.get(result, "Заявка не найдена"), show_alert=True)
            return
        entry = await get_payment_balance_entry(req.id)
        balance = await get_user_balance(req.user_id)
        await callback.answer("Начисление отменено")
        await render_screen(
            callback, "payments",
            f"↩️ <b>Оплата по заявке #{req.id} возвращена</b>\n\n"
            f"{_admin_ges_line(req)}"
            f"Отменено начисление: <b>{float(entry.amount):.2f} USDT</b>\n"
            f"Осталось к выплате пользователю: <b>{balance['available']:.2f} USDT</b>\n\n"
            "Заявка убрана из ожидающих выплат. Запись сохранена в «Возвращённых оплатах».",
            InlineKeyboardMarkup(inline_keyboard=[
                [InlineKeyboardButton(text="💼 Выплаты пользователя", callback_data=f"payout_user:{req.user_id}")],
                [InlineKeyboardButton(text="📋 Карточка возврата", callback_data=f"payment_card:{req.id}:refunded:0")],
                [InlineKeyboardButton(text="⬅️ К списку", callback_data=f"payments_list:{filter_name}:{offset}")],
            ]),
        )
        return
    req = await get_request(request_id)
    entry = await get_payment_balance_entry(request_id)
    if (
        req is None or req.status not in {"withdrawal_pending", "payout_pending"} or req.payout_at is not None
        or entry is None or entry.status not in {"held", "available"} or entry.payout_id is not None
        or entry.paid_at is not None or entry.user_id != req.user_id
    ):
        await callback.answer("Заявка недоступна для отмены начисления", show_alert=True)
        return
    tag = await get_paypal_tag(req.paypal_tag_id) if req.paypal_tag_id else None
    await callback.answer()
    await render_screen(
        callback, "payments",
        "↩️ <b>Отметить возврат оплаты?</b>\n\n"
        f"Заявка: <b>#{req.id}</b>\n"
        f"PayPal: <code>{escape(tag.tag) if tag else '—'}</code>\n"
        f"Пользователь: <code>{req.user_id}</code>\n"
        f"Полученная оплата: <b>{req.amount} €</b>\n"
        f"Отменить начисление: <b>{float(entry.amount):.2f} USDT</b>\n\n"
        "Подтвердите, если оплата уже полностью возвращена отправителю. "
        "Бот уберёт это начисление из баланса и ожидающих выплат.\n\n"
        "Эта кнопка записывает факт возврата; деньги через PayPal она не переводит.",
        payment_refund_confirmation_menu(req.id, filter_name, offset),
    )


@router.callback_query(F.data.startswith("wd_wait:"))
async def withdrawal_wait_handler(callback: CallbackQuery) -> None:
    if not is_admin(callback.from_user.id):
        await callback.answer("Нет доступа", show_alert=True)
        return
    try:
        _, raw_id, raw_count, filter_name, raw_offset = callback.data.split(":")
        request_id, count, offset = int(raw_id), int(raw_count), max(0, int(raw_offset))
        if count < 0 or filter_name not in {"payout", "withdraw_wait", "ready", "all", "check", "paidout", "notfound", "refunded", "gs", "waiting"}:
            raise ValueError
    except ValueError:
        await callback.answer("Неверная кнопка", show_alert=True)
        return
    req, result = await wait_paypal_withdrawal(request_id, count)
    if result != "waiting":
        await callback.answer("Состояние уже изменилось. Обновите карточку.", show_alert=True)
        return
    tag = await get_paypal_tag(req.paypal_tag_id) if req.paypal_tag_id else None
    await callback.answer("Ожидание 24 часа началось")
    delivered = True
    try:
        await callback.bot.send_message(
            req.user_id,
            f"⏳ <b>Вывод с PayPal отложен · заявка #{req.id}</b>\n\n"
            f"💳 PayPal: <code>{escape(tag.tag) if tag else '—'}</code>\n"
            "Сейчас вывести средства не удалось. Ждём 24 часа, затем повторим попытку.\n\n"
            f"🕒 Следующая попытка — после <b>{withdrawal_retry_date(req)}</b>\n"
            f"💰 Начисление <b>{float(req.payout_amount or 0):.2f} USDT</b> остаётся в ожидании.\n\n"
            "После успешного вывода сообщим вам и пополним баланс к выплате.",
            reply_markup=back_home(),
        )
    except Exception:
        delivered = False
    await replace_photo_with_text(
        callback,
        f"⏳ <b>Ждём 24 часа · заявка #{req.id}</b>\n\n"
        f"💳 PayPal: <code>{escape(tag.tag) if tag else '—'}</code>\n"
        f"{_admin_ges_line(req)}"
        f"Пользователь: <code>{req.user_id}</code>\n"
        f"Оплата: <b>{req.amount} €</b>\n"
        f"Начисление в ожидании: <b>{float(req.payout_amount or 0):.2f} USDT</b>\n\n"
        f"🕒 Повторить: <b>{withdrawal_retry_date(req)}</b>\n"
        f"{withdrawal_wait_text(req)}\n\n"
        "Начисление останется в ожидании до отметки об успешном выводе."
        + ("" if delivered else "\n⚠️ Не удалось подтвердить доставку уведомления пользователю."),
        payment_card_menu(req.id, req.user_id, req.status, "withdraw_wait", 0,
                          withdrawal_retry_at=req.withdrawal_retry_at,
                          withdrawal_wait_count=req.withdrawal_wait_count),
    )


@router.callback_query(F.data.startswith("paypal_withdraw_done:"))
async def paypal_withdraw_done_handler(callback: CallbackQuery) -> None:
    if not is_admin(callback.from_user.id):
        await callback.answer("Нет доступа", show_alert=True)
        return
    try:
        _, raw_id, filter_name, raw_offset = callback.data.split(":")
        request_id, offset = int(raw_id), max(0, int(raw_offset))
    except ValueError:
        await callback.answer("Заявка не найдена", show_alert=True)
        return
    req, result = await mark_paypal_withdrawn(request_id, callback.from_user.id)
    if result != "done":
        errors = {"already_done": "Уже отмечено как выведено", "no_held_entry": "Начисление не найдено. Баланс не изменён."}
        await callback.answer(errors.get(result, "Заявка недоступна для вывода"), show_alert=True)
        return
    tag = await get_paypal_tag(req.paypal_tag_id) if req.paypal_tag_id else None
    balance = await get_user_balance(req.user_id)
    provider = "🤖 CryptoBot" if balance["method"] == "cryptobot" else "🚀 xRocket"
    delivered = True
    try:
        await callback.bot.send_message(
            req.user_id,
            f"💸 <b>Средства успешно выведены с PayPal · заявка #{req.id}</b>\n\n"
            f"💳 PayPal: <code>{escape(tag.tag) if tag else '—'}</code>\n"
            f"➕ Баланс к выплате пополнен на <b>{float(req.payout_amount or 0):.2f} USDT</b>\n\n"
            f"💰 Всего доступно к выплате: <b>{balance['available']:.2f} USDT</b>\n"
            f"💸 Способ выплаты: <b>{provider}</b>\n\n"
            "Ожидайте выплату от администрации."
            + (f"\n\n🪙 Игры DT: +{req._dt_credit} баллов. Доступно: {req._wheel_progress['balance']}." if getattr(req, "_dt_credit", 0) > 0 else ""),
            reply_markup=back_home(),
        )
    except Exception:
        delivered = False
    await callback.answer("Баланс к выплате пополнен")
    await replace_photo_with_text(
        callback,
        f"✅ <b>Деньги выведены · заявка #{req.id}</b>\n\n"
        f"💳 PayPal: <code>{escape(tag.tag) if tag else '—'}</code>\n"
        f"{_admin_ges_line(req)}"
        f"💰 Доступное начисление: <b>{float(req.payout_amount or 0):.2f} USDT</b>\n"
        f"🕒 Выведено: {format_dt(req.paypal_withdrawn_at)}\n\n"
        "Заявка перенесена в «Готовы к выплате» и учтена в центре выплат."
        + ("" if delivered else "\n⚠️ Не удалось подтвердить доставку уведомления пользователю."),
        payment_card_menu(req.id, req.user_id, req.status, "ready", 0, paypal_withdrawn=True),
    )


@router.callback_query(F.data.startswith("paypal_withdraw_info:"))
async def paypal_withdraw_info_handler(callback: CallbackQuery) -> None:
    if not is_admin(callback.from_user.id):
        await callback.answer("Нет доступа", show_alert=True)
        return

    request_id = int(callback.data.split(":", 1)[1])
    req = await get_request(request_id)
    if req is None or req.paypal_withdrawn_at is None:
        await callback.answer("Статус вывода не найден", show_alert=True)
        return

    await callback.answer(
        f"Деньги выведены: {format_dt(req.paypal_withdrawn_at)}",
        show_alert=True,
    )


@router.callback_query(F.data.startswith("payment_amount_edit:"))
async def payment_amount_edit(callback: CallbackQuery, state: FSMContext) -> None:
    if not is_admin(callback.from_user.id):
        await callback.answer("Нет доступа", show_alert=True)
        return
    request_id = int(callback.data.split(":")[1])
    req = await get_request(request_id)
    if req is None or req.status != "waiting_check":
        await callback.answer("Сумму этой заявки уже нельзя изменить", show_alert=True)
        return
    await state.set_state(PaymentAmountForm.admin_edit_amount)
    await state.update_data(payment_request_id=request_id)
    await callback.message.answer(
        f"✏️ Текущая сумма: <b>{req.amount} €</b>\n\nВведите новую актуальную сумму, например: <code>75</code>"
    )
    await callback.answer()


@router.message(PaymentAmountForm.admin_edit_amount)
async def payment_amount_edit_input(message: Message, state: FSMContext) -> None:
    if not is_admin(message.from_user.id):
        await state.clear()
        return
    raw = (message.text or "").strip().replace("€", "").replace(" ", "")
    if not raw.isdigit():
        await message.answer("Введите сумму целым числом, например: <code>75</code>")
        return
    amount = int(raw)
    if amount < 1 or amount > 100000:
        await message.answer("Сумма должна быть от 1 до 100000 €.")
        return
    data = await state.get_data()
    request_id = int(data["payment_request_id"])
    req = await update_request_amount(request_id, amount)
    await state.clear()
    if req is None:
        await message.answer("Заявка не найдена.")
        return
    await message.answer(
        f"✅ Сумма заявки #{req.id} изменена на <b>{amount} €</b>.",
        reply_markup=payment_card_menu(req.id, req.user_id, req.status),
    )


@router.callback_query(F.data.startswith("payout_confirm:"))
async def payout_confirm_handler(callback: CallbackQuery) -> None:
    if not is_admin(callback.from_user.id):
        await callback.answer("Нет доступа", show_alert=True)
        return
    request_id = int(callback.data.split(":", 1)[1])
    req = await get_request(request_id)
    if req is None or req.status != "payout_pending":
        await callback.answer("Заявка уже обработана", show_alert=True)
        return
    user = await get_user(req.user_id)
    username = f"@{user.username}" if user and user.username else str(req.user_id)
    await callback.message.edit_text(
        "💸 <b>Подтверждение выплаты</b>\n\n"
        f"Клиент: {username}\n"
        f"Получено: <b>{req.amount} €</b>\n"
        f"К выплате: <b>{float(req.payout_amount or 0):.2f} €</b>\n\n"
        "Подтвердите, что деньги действительно отправлены клиенту.",
        reply_markup=payout_confirmation_menu(req.id),
    )
    await callback.answer()


@router.callback_query(F.data.startswith("payout_done:"))
async def payout_done_handler(callback: CallbackQuery) -> None:
    if not is_admin(callback.from_user.id):
        await callback.answer("Нет доступа", show_alert=True)
        return
    request_id = int(callback.data.split(":", 1)[1])
    req = await mark_payout_done(request_id, callback.from_user.id)
    if req is None:
        await callback.answer("Заявка уже обработана или недоступна", show_alert=True)
        return
    try:
        await callback.bot.send_message(
            req.user_id,
            f"✅ <b>Выплата по заявке #{req.id} выполнена</b>\n\nСумма выплаты: <b>{float(req.payout_amount or 0):.2f} €</b>",
            reply_markup=back_home(),
        )
    except Exception:
        pass
    await callback.message.edit_text(
        f"✅ Выплата по заявке #{req.id} отмечена.\n\n"
        "Заявка удалена из списка «Нужно выплатить» и сохранена в архиве.",
        reply_markup=payments_menu(await get_payment_counts()),
    )
    await callback.answer("Выплата подтверждена")


@router.callback_query(F.data.startswith("payment_recheck:"))
async def payment_recheck_handler(callback: CallbackQuery) -> None:
    if not is_admin(callback.from_user.id):
        await callback.answer("Нет доступа", show_alert=True)
        return
    request_id = int(callback.data.split(":", 1)[1])
    req = await return_to_payment_check(request_id, callback.from_user.id)
    if req is None:
        await callback.answer("Нельзя вернуть эту заявку", show_alert=True)
        return
    await callback.message.edit_text(
        f"🟠 Заявка #{req.id} возвращена в список проверки оплаты.",
        reply_markup=payments_menu(await get_payment_counts()),
    )
    await callback.answer()


@router.callback_query(F.data.startswith("admin_issue:"))
async def admin_issue(callback: CallbackQuery) -> None:
    if not is_admin(callback.from_user.id):
        await callback.answer("Нет доступа", show_alert=True)
        return

    request_id = int(callback.data.split(":")[1])
    req, tag = await issue_paypal(request_id)
    if req is None:
        await callback.answer("Заявка не найдена", show_alert=True)
        return
    if tag is None:
        if req.status == "waiting_issue" and not valid_paypal_request_amount(req.amount):
            await callback.answer("Выдача запрещена: сумма заявки должна быть от 40 до 100000 €.", show_alert=True)
            return
        limit_info = await get_user_paypal_work_limit_status(req.user_id)
        if (
            req.status == "waiting_issue"
            and limit_info.get("limit") is not None
            and limit_info.get("used", 0) > limit_info.get("limit", 0)
        ):
            await callback.answer(
                "Индивидуальный лимит пользователя превышен: "
                f"{limit_info['used']}/{limit_info['limit']}",
                show_alert=True,
            )
        else:
            await callback.answer(
                "Нет свободных PayPal или заявка уже обработана",
                show_alert=True,
            )
        return
    await set_request_status(request_id, "paypal_issued", callback.from_user.id)

    campaign = await get_happy_hours_campaign(req.happy_hours_campaign_id)
    promo_text = ""
    if (
        campaign is not None
        and campaign.is_enabled == 1
        and datetime.utcnow() < campaign.end_at
    ):
        if req.amount >= campaign.min_amount:
            promo_text = (
                "\n🔥 <b>HAPPY HOURS</b>\n"
                f"📈 Повышенный процент: <b>{campaign.percent}%</b>\n"
                f"💶 Условие: от <b>{campaign.min_amount} €</b>\n"
                f"⏳ Нажмите «Я оплатил» до "
                f"<b>{format_happy_clock(campaign.end_at)} МСК</b>, "
                "чтобы процент зафиксировался.\n"
            )
        else:
            promo_text = (
                "\n🔥 <b>HAPPY HOURS</b>\n"
                f"Акция действует от <b>{campaign.min_amount} €</b>. "
                f"Для текущей суммы <b>{req.amount} €</b> "
                "останется стандартный процент.\n"
            )

    issued_caption = (
        "✅ <b>PayPal выдан</b>\n\n"
        f"Заявка: <b>#{req.id}</b>\n"
        f"Сумма: <b>{req.amount} €</b>\n"
        f"PayPal: <code>{tag.tag}</code>\n"
        f"🕒 Выдан: <b>{format_dt(req.processed_at)}</b>\n"
        f"{promo_text}\n"
        "После оплаты нажмите кнопку ниже."
    )
    await callback.bot.send_photo(
        req.user_id,
        photo=tag.photo_file_id or FSInputFile(BANNERS["issued"]),
        caption=issued_caption,
        reply_markup=paid_button(req.id),
    )
    try:
        if callback.message.photo:
            await callback.message.edit_caption(
                caption=(callback.message.html_text or callback.message.caption or "") + f"\n\n✅ Выдан: <code>{tag.tag}</code>"
            )
        else:
            await callback.message.edit_text((callback.message.html_text or "") + f"\n\n✅ Выдан: <code>{tag.tag}</code>")
    except TelegramBadRequest:
        pass
    await callback.answer("PayPal выдан")


@router.callback_query(F.data.startswith("user_paid:"))
async def user_paid(callback: CallbackQuery) -> None:
    if not await has_access(callback):
        return

    request_id = int(callback.data.split(":")[1])
    req = await get_request(request_id)
    if (
        req is None
        or req.user_id != callback.from_user.id
        or req.status != "paypal_issued"
    ):
        await callback.answer(
            "Заявка уже обработана или недоступна",
            show_alert=True,
        )
        return

    text = (
        "💶 <b>Подтвердите сумму оплаты</b>\n\n"
        f"Текущая сумма: <b>{req.amount} €</b>\n\n"
        "Если оплатили другую сумму — нажмите «Изменить сумму»."
    )
    markup = user_amount_confirmation_menu(req.id, req.amount)

    # Обычная выдача приходит фотографией, а уведомление о сборе
    # через 30 минут — текстовым сообщением. Обрабатываем оба варианта.
    try:
        if callback.message.photo:
            await callback.message.edit_caption(
                caption=text,
                reply_markup=markup,
            )
        else:
            await callback.message.edit_text(
                text=text,
                reply_markup=markup,
            )
    except TelegramBadRequest:
        # Если старое сообщение уже нельзя изменить, открываем подтверждение
        # новым сообщением и убираем устаревшие кнопки, когда это возможно.
        try:
            await callback.message.edit_reply_markup(reply_markup=None)
        except TelegramBadRequest:
            pass
        await callback.message.answer(
            text,
            reply_markup=markup,
        )

    await callback.answer()


async def finish_user_paid(callback_or_message, request_id: int, user_id: int):
    ok = await mark_paid_by_user(request_id, user_id)
    if not ok:
        return None
    req = await get_request(request_id)
    if req is None:
        return None

    user = await get_user(user_id)
    tag = await get_paypal_tag(req.paypal_tag_id) if req.paypal_tag_id else None
    username = f"@{user.username}" if user and user.username else "без username"
    happy_line = (
        f"\n🔥 Happy Hours зафиксирован: <b>{req.happy_hours_percent}%</b>"
        f"\n🕒 Фиксация: <b>{format_dt(req.happy_hours_locked_at)}</b>"
        if req.happy_hours_percent is not None
        else ""
    )

    bot = callback_or_message.bot
    for admin_id in settings.admin_ids:
        await bot.send_message(
            admin_id,
            "💰 <b>Пользователь сообщил об оплате</b>\n\n"
            f"👤 Пользователь: {username}\n"
            f"🆔 ID: <code>{user_id}</code>\n\n"
            f"💳 PayPal: <code>{escape(tag.tag) if tag else 'не найден'}</code>\n"
            f"{_admin_ges_line(req)}"
            f"🚻 Тип: {'👨 Мужской' if getattr(req, 'paypal_gender', 'male') == 'male' else '👩 Женский'}\n"
            f"💶 Сумма: <b>{req.amount} €</b>"
            f"{happy_line}",
            reply_markup=admin_check_menu(request_id),
        )
    return req


@router.callback_query(F.data.startswith("user_paid_confirm:"))
async def user_paid_confirm(callback: CallbackQuery) -> None:
    request_id = int(callback.data.split(":")[1])
    current = await get_request(request_id)
    if (current is not None and current.user_id == callback.from_user.id
            and current.status == "paypal_issued" and not valid_paypal_request_amount(current.amount)):
        await callback.answer(
            f"Минимальная сумма — {MIN_PAYPAL_AMOUNT} €. Максимум — {MAX_PAYPAL_AMOUNT} €. "
            "Если ошиблись — измените сумму. Если переведено меньше — напишите в поддержку.",
            show_alert=True,
        )
        return
    req = await finish_user_paid(
        callback,
        request_id,
        callback.from_user.id,
    )
    if req is None:
        await callback.answer(
            "Заявка уже обработана или недоступна",
            show_alert=True,
        )
        return

    if req.happy_hours_percent is not None:
        rate_text = (
            "\n\n🔥 <b>HAPPY HOURS ЗАФИКСИРОВАН</b>\n"
            f"📈 Ваш процент: <b>{req.happy_hours_percent}%</b>\n"
            f"✅ Отправлено на проверку: "
            f"<b>{format_dt(req.happy_hours_locked_at)}</b>\n\n"
            "Даже если администратор подтвердит деньги после окончания акции, "
            "этот процент сохранится."
        )
    else:
        standard_percent, _ = await get_rate_for_amount(req.amount)
        rate_text = (
            f"\n\n📊 Стандартный тариф: "
            f"<b>{standard_percent}%</b>"
            if standard_percent is not None
            else ""
        )

    await render_screen(
        callback,
        "requests",
        "🔎 <b>Оплата отправлена на проверку</b>\n\n"
        "Администратор проверит поступление и подтвердит заявку."
        f"{rate_text}",
        back_home(),
    )
    await callback.answer()


@router.callback_query(F.data.startswith("user_paid_change:"))
async def user_paid_change(callback: CallbackQuery, state: FSMContext) -> None:
    request_id = int(callback.data.split(":")[1])
    req = await get_request(request_id)
    if req is None or req.user_id != callback.from_user.id or req.status != "paypal_issued":
        await callback.answer("Заявка недоступна", show_alert=True)
        return
    await state.set_state(PaymentAmountForm.user_amount)
    await state.update_data(payment_request_id=request_id)
    await callback.message.answer("✏️ Введите актуальную сумму оплаты в евро, только число. Например: <code>75</code>")
    await callback.answer()


@router.message(PaymentAmountForm.user_amount)
async def user_paid_amount_input(message: Message, state: FSMContext) -> None:
    raw = (message.text or "").strip().replace("€", "").replace(" ", "")
    if not raw.isascii() or not raw.isdigit():
        await message.answer("Введите сумму целым числом, например: <code>75</code>")
        return
    raw = raw.lstrip("0") or "0"
    if len(raw) > 6:
        await message.answer(f"Сумма должна быть от {MIN_PAYPAL_AMOUNT} до {MAX_PAYPAL_AMOUNT} €.")
        return
    amount = int(raw)
    if amount < MIN_PAYPAL_AMOUNT:
        await message.answer(
            "❌ Сумма не отправлена на проверку. " + await _minimum_paypal_notice()
            + "\n\nЕсли ошиблись — введите сумму заново. "
            "Если фактически переведено меньше — обратитесь в поддержку."
        )
        return
    if amount > MAX_PAYPAL_AMOUNT:
        await message.answer(f"Сумма должна быть от {MIN_PAYPAL_AMOUNT} до {MAX_PAYPAL_AMOUNT} €.")
        return
    data = await state.get_data()
    request_id = int(data["payment_request_id"])
    req = await update_request_amount(request_id, amount, message.from_user.id)
    if req is None:
        await state.clear()
        await message.answer("Заявка уже обработана или недоступна.")
        return
    paid_req = await finish_user_paid(
        message,
        request_id,
        message.from_user.id,
    )
    if paid_req is None:
        await state.clear()
        await message.answer("Заявка уже обработана или недоступна.")
        return
    await state.clear()

    if paid_req.happy_hours_percent is not None:
        rate_text = (
            "\n\n🔥 <b>HAPPY HOURS ЗАФИКСИРОВАН</b>\n"
            f"📈 Ваш процент: <b>{paid_req.happy_hours_percent}%</b>\n"
            f"✅ Зафиксировано: "
            f"<b>{format_dt(paid_req.happy_hours_locked_at)}</b>"
        )
    else:
        standard_percent, _ = await get_rate_for_amount(amount)
        rate_text = (
            f"\n\n📊 Стандартный тариф: <b>{standard_percent}%</b>"
            if standard_percent is not None
            else ""
        )

    await message.answer(
        f"🔎 <b>Оплата отправлена на проверку</b>\n\n"
        f"Сумма заявки обновлена: <b>{amount} €</b>."
        f"{rate_text}",
        reply_markup=back_home(),
    )


@router.callback_query(F.data.startswith("payment_problem:"))
async def payment_problem_start(
    callback: CallbackQuery,
    state: FSMContext,
) -> None:
    if not is_admin(callback.from_user.id):
        await callback.answer("Нет доступа", show_alert=True)
        return

    _, outcome, request_id_raw = callback.data.split(":", 2)
    if outcome != "dead":
        await callback.answer("Неизвестный вариант", show_alert=True)
        return

    request_id = int(request_id_raw)
    req = await get_request(request_id)
    if req is None or req.status != "waiting_check":
        await callback.answer(
            "Заявка уже обработана или недоступна",
            show_alert=True,
        )
        return

    await state.set_state(PaymentProblemForm.screenshot)
    await state.update_data(
        payment_problem_request_id=request_id,
        payment_problem_outcome=outcome,
    )

    title = "☠️ <b>PAYPAL УМЕР / ЛИМИТ</b>"
    await callback.message.answer(
        f"{title}\n\n"
        f"Заявка: <b>#{request_id}</b>\n\n"
        "📎 <b>Прикрепите скриншот.</b>\n"
        "Скриншот обязателен: после подтверждения бот отправит его "
        "пользователю вместе с результатом проверки.",
        reply_markup=payment_problem_photo_menu(request_id),
    )
    await callback.answer("Жду скриншот")


async def _finish_payment_problem(
    message: Message,
    state: FSMContext,
    screenshot_file_id: str,
):
    data = await state.get_data()
    request_id = int(data["payment_problem_request_id"])
    outcome = str(data["payment_problem_outcome"])

    req = await mark_payment_problem(
        request_id=request_id,
        admin_id=message.from_user.id,
        outcome=outcome,
        screenshot_file_id=screenshot_file_id,
    )
    await state.clear()
    if req is None:
        return None

    user_caption = (
        f"☠️ <b>PayPal по заявке #{req.id} стал недоступен</b>\n\n"
        f"Сумма заявки: <b>{req.amount} €</b>\n"
        "PayPal попал в ограничения / перестал быть доступен "
        "для обработки платежа.\n\n"
        "Выплата по этой заявке не производится.\n"
        "📎 Скриншот результата прикреплён к этому сообщению."
    )
    admin_result = "☠️ PayPal умер / лимит"

    try:
        await message.bot.send_photo(
            chat_id=req.user_id,
            photo=screenshot_file_id,
            caption=user_caption,
            reply_markup=back_home(),
        )
    except Exception as exc:
        print(
            "Failed to deliver payment problem screenshot "
            f"to user {req.user_id}: {exc}"
        )

    return req, admin_result


@router.message(PaymentProblemForm.screenshot, F.photo)
async def payment_problem_photo(
    message: Message,
    state: FSMContext,
) -> None:
    if not is_admin(message.from_user.id):
        await state.clear()
        return

    result = await _finish_payment_problem(
        message,
        state,
        message.photo[-1].file_id,
    )
    if result is None:
        await message.answer(
            "Заявка уже обработана или недоступна.",
            reply_markup=payments_menu(await get_payment_counts()),
        )
        return

    req, admin_result = result
    await message.answer(
        f"✅ <b>{admin_result}</b>\n\n"
        f"Заявка #{req.id} закрыта.\n"
        "Скриншот отправлен пользователю.\n"
        "PayPal перемещён в Gestop и больше не участвует в выдаче.",
        reply_markup=payments_menu(await get_payment_counts()),
    )


@router.message(PaymentProblemForm.screenshot)
async def payment_problem_photo_required(
    message: Message,
    state: FSMContext,
) -> None:
    data = await state.get_data()
    request_id = int(data.get("payment_problem_request_id", 0))
    await message.answer(
        "📎 Нужен именно скриншот как фотография/изображение. "
        "Без него закрыть заявку этим способом нельзя.",
        reply_markup=(
            payment_problem_photo_menu(request_id)
            if request_id
            else None
        ),
    )


@router.callback_query(F.data.startswith("payment_problem_cancel:"))
async def payment_problem_cancel(
    callback: CallbackQuery,
    state: FSMContext,
) -> None:
    await state.clear()
    await callback.message.edit_text(
        "❌ Действие отменено. Заявка осталась на проверке."
    )
    await callback.answer("Отменено")


@router.callback_query(F.data.startswith("admin_confirm:"))
async def admin_confirm(callback: CallbackQuery) -> None:
    if not is_admin(callback.from_user.id):
        await callback.answer("Нет доступа", show_alert=True)
        return
    request_id = int(callback.data.split(":")[1])
    req = await get_request(request_id)
    if req is None or req.status != "waiting_check":
        await callback.answer("Заявка уже обработана или не найдена", show_alert=True)
        return

    percent, payout, is_happy = await get_effective_rate_for_request(req.id)
    if percent is None:
        await callback.answer(
            "Для этой суммы не настроен процент",
            show_alert=True,
        )
        return
    source = "🔥 <b>HAPPY HOURS</b>" if is_happy else "📊 <b>Стандартный тариф</b>"

    await callback.message.edit_text(
        "💶 <b>Подтвердите полученную сумму</b>\n\n"
        f"{_admin_ges_line(req)}"
        f"Сумма в заявке: <b>{req.amount} €</b>\n"
        f"{source}\n"
        f"📈 Процент: <b>{percent}%</b>\n"
        f"💰 К выплате: <b>{float(payout or 0):.2f} €</b>\n\n"
        "Если на PayPal поступила другая сумма — измените её.",
        reply_markup=admin_amount_confirmation_menu(req.id, req.amount),
    )
    await callback.answer()


async def _notify_confirmed_payment(bot, req, *, photo: bool = True) -> bool:
    tag = await get_paypal_tag(req.paypal_tag_id) if req.paypal_tag_id else None
    from app.wheel import payment_note
    wheel_note = await payment_note(req.id)
    bonus_note = f"\n🎡 Игровой бонус DT: +{req.wheel_bonus_percent}% к этой оплате." if req.wheel_bonus_percent else ""
    text = (
        f"✅ <b>Оплата подтверждена · заявка #{req.id}</b>\n\n"
        f"💳 PayPal: <code>{escape(tag.tag) if tag else '—'}</code>\n"
        f"💶 Сумма оплаты: <b>{req.amount} €</b>\n"
        f"{'🔥 Happy Hours' if req.happy_hours_applied else '📊 Ваш процент'}: <b>{req.payout_percent}%</b>\n"
        f"💰 Ваше начисление: <b>{float(req.payout_amount or 0):.2f} USDT</b>\n\n"
        "⏳ Средства ожидают вывода с PayPal. После успешного вывода "
        "начисление поступит на ваш баланс к выплате." + bonus_note + wheel_note
    )
    try:
        if photo and len(text.encode("utf-16-le")) // 2 <= 1024:
            await bot.send_photo(req.user_id, photo=FSInputFile(BANNERS["issued"]), caption=text, reply_markup=back_home())
        else:
            await bot.send_message(req.user_id, text, reply_markup=back_home())
        return True
    except Exception:
        return False


def _confirmation_delivery_warning(req) -> str:
    if getattr(req, "_confirmation_notice_delivered", True):
        return ""
    return "\n⚠️ Не удалось подтвердить доставку уведомления пользователю."


async def finish_admin_confirm(callback_or_message, request_id: int, admin_id: int):
    req = await confirm_payment(request_id, admin_id)
    if req is None:
        return None
    req._confirmation_notice_delivered = await _notify_confirmed_payment(callback_or_message.bot, req)
    return req


@router.callback_query(F.data.startswith("admin_confirm_same:"))
async def admin_confirm_same(callback: CallbackQuery) -> None:
    if not is_admin(callback.from_user.id):
        await callback.answer("Нет доступа", show_alert=True)
        return
    request_id = int(callback.data.split(":")[1])
    req = await finish_admin_confirm(callback, request_id, callback.from_user.id)
    if req is None:
        await callback.answer("Заявка уже обработана", show_alert=True)
        return
    await callback.message.edit_text(
        f"✅ Оплата по заявке #{req.id} подтверждена.\n"
        f"{_admin_ges_line(req)}"
        f"Сумма: <b>{req.amount} €</b>\n"
        + ("🔥 Happy Hours\n" if req.happy_hours_applied else "📊 Стандартный тариф\n")
        + f"Процент: <b>{req.payout_percent}%</b>\n"
        f"Начисление в ожидании: <b>{float(req.payout_amount or 0):.2f} USDT</b>\n\n"
        "Заявка ожидает вывода с PayPal; начисление пока недоступно к выплате."
        f"{_confirmation_delivery_warning(req)}",
        reply_markup=payments_menu(await get_payment_counts()),
    )
    await callback.answer("Оплата подтверждена")


@router.callback_query(F.data.startswith("admin_confirm_change:"))
async def admin_confirm_change(callback: CallbackQuery, state: FSMContext) -> None:
    if not is_admin(callback.from_user.id):
        await callback.answer("Нет доступа", show_alert=True)
        return
    request_id = int(callback.data.split(":")[1])
    req = await get_request(request_id)
    if req is None or req.status != "waiting_check":
        await callback.answer("Заявка недоступна", show_alert=True)
        return
    await state.set_state(PaymentAmountForm.admin_amount)
    await state.update_data(payment_request_id=request_id)
    await callback.message.answer("✏️ Введите сумму, которая поступила на PayPal. Например: <code>75</code>")
    await callback.answer()


@router.message(PaymentAmountForm.admin_amount)
async def admin_paid_amount_input(message: Message, state: FSMContext) -> None:
    if not is_admin(message.from_user.id):
        await state.clear()
        return
    raw = (message.text or "").strip().replace("€", "").replace(" ", "")
    if not raw.isdigit():
        await message.answer("Введите сумму целым числом, например: <code>75</code>")
        return
    amount = int(raw)
    if amount < 1 or amount > 100000:
        await message.answer("Сумма должна быть от 1 до 100000 €.")
        return
    data = await state.get_data()
    request_id = int(data["payment_request_id"])
    req = await update_request_amount(request_id, amount)
    if req is None or req.status != "waiting_check":
        await state.clear()
        await message.answer("Заявка уже обработана или недоступна.")
        return
    req = await finish_admin_confirm(message, request_id, message.from_user.id)
    await state.clear()
    if req is None:
        await message.answer("Заявка уже обработана или недоступна.")
        return
    await message.answer(
        f"✅ Оплата по заявке #{req.id} подтверждена.\n"
        f"{_admin_ges_line(req)}"
        f"Сумма: <b>{amount} €</b>\n"
        + ("🔥 Happy Hours\n" if req.happy_hours_applied else "📊 Стандартный тариф\n")
        + f"Процент: <b>{req.payout_percent}%</b>\n"
        f"Начисление в ожидании: <b>{float(req.payout_amount or 0):.2f} USDT</b>\n\n"
        "Заявка ожидает вывода с PayPal; начисление пока недоступно к выплате."
        f"{_confirmation_delivery_warning(req)}",
        reply_markup=payments_menu(await get_payment_counts()),
    )


@router.callback_query(F.data.startswith("admin_not_found:"))
async def admin_not_found(callback: CallbackQuery) -> None:
    if not is_admin(callback.from_user.id):
        await callback.answer("Нет доступа", show_alert=True)
        return
    request_id = int(callback.data.split(":")[1])
    req = await mark_payment_not_found(request_id, callback.from_user.id)
    if req is None:
        await callback.answer("Заявка уже обработана или не найдена", show_alert=True)
        return

    tag = await get_paypal_tag(req.paypal_tag_id)
    paypal_label = tag.tag if tag else "PayPal не найден"

    try:
        await callback.bot.send_photo(
            req.user_id,
            photo=FSInputFile(BANNERS["issued"]),
            caption=(
                f"⚠️ <b>Оплата по заявке #{req.id} пока не найдена</b>\n\n"
                f"💳 PayPal: <code>{paypal_label}</code>\n\n"
                "PayPal остаётся у вас. Проверьте перевод и после этого снова "
                "нажмите кнопку «✅ Я оплатил», чтобы повторно отправить заявку на проверку."
            ),
            reply_markup=paid_button(req.id),
        )
    except Exception:
        pass
    try:
        if callback.message.photo:
            await callback.message.edit_caption(
                caption=(
                    f"🔴 По заявке #{req.id} оплата не найдена.\n"
                    f"💳 PayPal: <code>{paypal_label}</code>\n\n"
                    "Заявка возвращена пользователю для повторной отправки на проверку."
                ),
                reply_markup=payments_menu(await get_payment_counts()),
            )
        else:
            await callback.message.edit_text(
                f"🔴 По заявке #{req.id} оплата не найдена.\n"
                f"💳 PayPal: <code>{paypal_label}</code>\n\n"
                "Заявка возвращена пользователю для повторной отправки на проверку.",
                reply_markup=payments_menu(await get_payment_counts()),
            )
    except TelegramBadRequest:
        pass
    await callback.answer("Заявка возвращена пользователю")


@router.callback_query(F.data.startswith("admin_reject:"))
async def admin_reject(callback: CallbackQuery) -> None:
    if not is_admin(callback.from_user.id):
        return
    request_id = int(callback.data.split(":")[1])
    req = await set_request_status(request_id, "rejected", callback.from_user.id)
    if req is None:
        await callback.answer("Заявка не найдена", show_alert=True)
        return
    await callback.bot.send_photo(
        req.user_id,
        photo=FSInputFile(BANNERS["requests"]),
        caption=f"❌ Заявка #{req.id} отклонена администратором.",
        reply_markup=back_home(),
    )
    try:
        if callback.message.photo:
            await callback.message.edit_caption(caption=(callback.message.html_text or callback.message.caption or "") + "\n\n❌ Отклонено")
        else:
            await callback.message.edit_text((callback.message.html_text or "") + "\n\n❌ Отклонено")
    except TelegramBadRequest:
        pass
    await callback.answer()


@router.callback_query(F.data == "rates_menu")
async def rates_panel(callback: CallbackQuery, state: FSMContext) -> None:
    if not is_admin(callback.from_user.id):
        await callback.answer("Нет доступа", show_alert=True)
        return
    await state.clear()
    rules = await list_rate_rules()
    text = "⚙️ <b>Проценты выплат</b>\n\nБот выбирает самый высокий порог, который не превышает сумму.\nМинимум для новой заявки — 40 €.\nНачальные тарифы: от 40 € — 50%, от 50 € — 60%, от 100 € — 70%."
    await replace_photo_with_text(callback, text, rates_menu(rules))
    await callback.answer()


@router.callback_query(F.data == "rate_add")
async def rate_add_start(callback: CallbackQuery, state: FSMContext) -> None:
    if not is_admin(callback.from_user.id):
        await callback.answer("Нет доступа", show_alert=True)
        return
    await state.set_state(RateForm.add_rule)
    await callback.message.edit_text(
        "➕ <b>Новый диапазон</b>\n\nВведите минимальную сумму и процент через пробел.\nНапример: <code>150 80</code>",
        reply_markup=rate_cancel_menu(),
    )
    await callback.answer()


@router.callback_query(F.data.startswith("rate_edit:"))
async def rate_edit_start(callback: CallbackQuery, state: FSMContext) -> None:
    if not is_admin(callback.from_user.id):
        await callback.answer("Нет доступа", show_alert=True)
        return
    rule_id = int(callback.data.split(":")[1])
    rules = await list_rate_rules()
    rule = next((r for r in rules if r.id == rule_id), None)
    if rule is None:
        await callback.answer("Правило не найдено", show_alert=True)
        return
    await state.set_state(RateForm.edit_rule)
    await state.update_data(rate_min_amount=rule.min_amount)
    await callback.message.edit_text(
        f"✏️ Порог: <b>от {rule.min_amount} €</b>\nТекущий процент: <b>{rule.percent}%</b>\n\nВведите новый процент одним числом.",
        reply_markup=rate_cancel_menu(),
    )
    await callback.answer()


@router.message(RateForm.add_rule)
async def rate_add_input(message: Message, state: FSMContext) -> None:
    if not is_admin(message.from_user.id):
        await state.clear(); return
    parts = (message.text or "").replace("€", "").replace("%", "").split()
    if len(parts) != 2 or not all(x.isdigit() for x in parts):
        await message.answer("Введите два числа, например: <code>150 80</code>", reply_markup=rate_cancel_menu()); return
    minimum, percent = map(int, parts)
    if minimum < 1 or minimum > 100000 or percent < 1 or percent > 100:
        await message.answer("Сумма: 1–100000 €, процент: 1–100.", reply_markup=rate_cancel_menu()); return
    await upsert_rate_rule(minimum, percent)
    await state.clear()
    await message.answer(f"✅ Добавлено: от <b>{minimum} €</b> — <b>{percent}%</b>.", reply_markup=rates_menu(await list_rate_rules()))


@router.message(RateForm.edit_rule)
async def rate_edit_input(message: Message, state: FSMContext) -> None:
    if not is_admin(message.from_user.id):
        await state.clear(); return
    raw = (message.text or "").replace("%", "").strip()
    if not raw.isdigit() or not 1 <= int(raw) <= 100:
        await message.answer("Введите процент от 1 до 100.", reply_markup=rate_cancel_menu()); return
    data = await state.get_data()
    minimum, percent = int(data["rate_min_amount"]), int(raw)
    await upsert_rate_rule(minimum, percent)
    await state.clear()
    await message.answer(f"✅ Для суммы от <b>{minimum} €</b> установлен процент <b>{percent}%</b>.", reply_markup=rates_menu(await list_rate_rules()))


@router.callback_query(F.data.startswith("rate_delete:"))
async def rate_delete_handler(callback: CallbackQuery) -> None:
    if not is_admin(callback.from_user.id):
        await callback.answer("Нет доступа", show_alert=True); return
    ok = await delete_rate_rule(int(callback.data.split(":")[1]))
    if not ok:
        await callback.answer("Нельзя удалить последнее правило", show_alert=True); return
    await callback.message.edit_text("⚙️ <b>Проценты выплат</b>", reply_markup=rates_menu(await list_rate_rules()))
    await callback.answer("Диапазон удалён")



# ==================== v2.3.0 HAPPY HOURS ====================

async def _happy_hours_draft() -> dict:
    return {
        "start": await get_app_setting("happy_hours_start_time", "13:00"),
        "end": await get_app_setting("happy_hours_end_time", "17:00"),
        "min_amount": int(
            await get_app_setting("happy_hours_min_amount", "100")
        ),
        "percent": int(
            await get_app_setting("happy_hours_percent", "80")
        ),
        "text": await get_app_setting(
            "happy_hours_text",
            (
                "🔥 <b>СЧАСТЛИВЫЕ ЧАСЫ DT TEAM</b>\n\n"
                "Только с {start} до {end} МСК!\n\n"
                "💶 От {min_amount} €\n"
                "🚀 Выплата — {percent}%\n\n"
                "Получите PayPal во время акции и отправьте оплату "
                "на проверку до {end} МСК."
            ),
        ),
        "photo": await get_app_setting("happy_hours_photo", ""),
    }


def _valid_happy_time(raw: str) -> str | None:
    value = raw.strip()
    try:
        parsed = datetime.strptime(value, "%H:%M")
    except ValueError:
        return None
    return parsed.strftime("%H:%M")


def _happy_hours_window(
    start_text: str,
    end_text: str,
) -> tuple[datetime, datetime, datetime, datetime] | None:
    """Build effective Moscow window and its UTC-naive DB equivalent.

    Manual activation is never retroactive. If the configured start time has
    already passed, effective start is the moment the admin presses Launch.
    """
    start_clean = _valid_happy_time(start_text)
    end_clean = _valid_happy_time(end_text)
    if start_clean is None or end_clean is None or start_clean == end_clean:
        return None

    now_msk = datetime.now(MOSCOW_TZ)
    start_clock = datetime.strptime(start_clean, "%H:%M").time()
    end_clock = datetime.strptime(end_clean, "%H:%M").time()

    start_msk = datetime.combine(
        now_msk.date(),
        start_clock,
        tzinfo=MOSCOW_TZ,
    )

    # Supports overnight campaigns, for example 23:00 → 01:00.
    end_day = now_msk.date()
    if end_clock <= start_clock:
        end_day = end_day + timedelta(days=1)
    end_msk = datetime.combine(
        end_day,
        end_clock,
        tzinfo=MOSCOW_TZ,
    )

    # For a normal same-day window, launching after the configured end is not
    # allowed. The admin must choose a new time instead of silently moving it.
    if end_clock > start_clock and now_msk >= end_msk:
        return None

    effective_start_msk = (
        start_msk if now_msk < start_msk else now_msk
    )
    if effective_start_msk >= end_msk:
        return None

    start_utc = (
        effective_start_msk
        .astimezone(UTC_TZ)
        .replace(tzinfo=None)
    )
    end_utc = end_msk.astimezone(UTC_TZ).replace(tzinfo=None)
    return effective_start_msk, end_msk, start_utc, end_utc


def _happy_hours_post_body(template: str) -> str:
    """Drop whole-post monospace inherited when copying the old editor's template."""
    source = template.strip()
    if source.startswith("<pre>") and source.endswith("</pre>") and source.count("</pre>") == 1:
        source = source[len("<pre>"):-len("</pre>")]
    code = re.fullmatch(r'<code(?: class="[^"]*")?>([^<]*)</code>', source)
    return code[1] if code else source


def _render_happy_hours_text(
    template: str,
    start_text: str,
    end_text: str,
    min_amount: int,
    percent: int,
) -> str:
    return (
        _happy_hours_post_body(template)
        .replace("{start}", start_text)
        .replace("{end}", end_text)
        .replace("{min_amount}", str(min_amount))
        .replace("{percent}", str(percent))
    )


def _happy_hours_draft_id(draft: dict) -> str:
    content = json.dumps(draft, sort_keys=True, ensure_ascii=False).encode()
    return hashlib.sha256(content).hexdigest()[:20]


def _happy_hours_post(draft: dict, window=None) -> str:
    start, end = draft["start"], draft["end"]
    if window:
        start, end = (dt.strftime("%H:%M") for dt in window[:2])
    return _render_happy_hours_text(draft["text"], start, end, draft["min_amount"], draft["percent"])


def _happy_hours_campaign_text(campaign) -> str:
    return _render_happy_hours_text(
        campaign.broadcast_text,
        format_happy_clock(campaign.start_at),
        format_happy_clock(campaign.end_at),
        campaign.min_amount,
        campaign.percent,
    )


def _happy_hours_range(campaign) -> str:
    start = as_moscow(campaign.start_at)
    end = as_moscow(campaign.end_at)
    if start is None or end is None:
        return "—"
    if start.date() == end.date():
        return (
            f"{start.strftime('%d.%m')} · "
            f"{start.strftime('%H:%M')}–{end.strftime('%H:%M')} МСК"
        )
    return (
        f"{start.strftime('%d.%m %H:%M')} → "
        f"{end.strftime('%d.%m %H:%M')} МСК"
    )


@router.callback_query(F.data == "happy_hours_menu")
async def happy_hours_panel(
    callback: CallbackQuery,
    state: FSMContext,
) -> None:
    if not is_admin(callback.from_user.id):
        await callback.answer("Нет доступа", show_alert=True)
        return

    await state.clear()
    campaign = await get_open_happy_hours_campaign()
    draft = await _happy_hours_draft()
    has_photo = bool(draft["photo"])

    if campaign is not None:
        stats = await get_happy_hours_stats(campaign.id)
        now_utc = datetime.utcnow()
        status = (
            "🟡 <b>Запланированы</b>"
            if now_utc < campaign.start_at
            else "🟢 <b>АКТИВНЫ</b>"
        )
        text = (
            "🔥 <b>HAPPY HOURS</b>\n\n"
            f"Статус: {status}\n\n"
            f"🕒 Время: <b>{_happy_hours_range(campaign)}</b>\n"
            f"💶 От: <b>{campaign.min_amount} €</b>\n"
            f"📈 Процент: <b>{campaign.percent}%</b>\n\n"
            f"👥 PayPal выдано во время акции: <b>{stats['issued']}</b>\n"
            f"🔥 Процент зафиксировали: <b>{stats['locked']}</b>\n"
            f"✅ Уже подтверждено по акции: <b>{stats['applied']}</b>\n"
            f"💶 Подтверждённый оборот: <b>{stats['turnover']:.2f} €</b>\n\n"
            "Повышенный процент фиксируется только если PayPal был выдан "
            "во время акции и пользователь отправил оплату на проверку "
            "до её окончания."
        )
        markup = happy_hours_menu(True, bool(campaign.photo_file_id))
    else:
        text = (
            "🔥 <b>HAPPY HOURS</b>\n\n"
            "Статус: 🔴 <b>Не запущены</b>\n\n"
            f"🕐 Начало: <b>{draft['start']} МСК</b>\n"
            f"🕔 Окончание: <b>{draft['end']} МСК</b>\n"
            f"💶 Минимальная сумма: <b>{draft['min_amount']} €</b>\n"
            f"📈 Повышенный процент: <b>{draft['percent']}%</b>\n"
            f"📝 Текст рассылки: <b>✅</b>\n"
            f"🖼 Картинка: <b>{'✅' if has_photo else '—'}</b>\n\n"
            "Обычная таблица процентов не меняется. Happy Hours "
            "применяются только к подходящим новым PayPal.\n\n"
            "Все времена в этом разделе — <b>МСК</b>."
        )
        markup = happy_hours_menu(False, has_photo)

    await replace_photo_with_text(callback, text, markup)
    await callback.answer()


@router.callback_query(F.data == "happy_hours_edit_start")
async def happy_hours_edit_start(
    callback: CallbackQuery,
    state: FSMContext,
) -> None:
    if not is_admin(callback.from_user.id):
        await callback.answer("Нет доступа", show_alert=True)
        return
    await state.set_state(HappyHoursForm.start_time)
    current = await get_app_setting("happy_hours_start_time", "13:00")
    await replace_photo_with_text(
        callback,
        "🕐 <b>Начало Happy Hours</b>\n\n"
        f"Сейчас: <b>{current} МСК</b>\n\n"
        "Введите время в формате <code>HH:MM</code>, например "
        "<code>16:00</code>.",
        happy_hours_cancel_menu(),
    )
    await callback.answer()


@router.message(HappyHoursForm.start_time)
async def happy_hours_start_time_save(
    message: Message,
    state: FSMContext,
) -> None:
    if not is_admin(message.from_user.id):
        await state.clear()
        return
    value = _valid_happy_time(message.text or "")
    if value is None:
        await message.answer(
            "Неверный формат. Введите время, например <code>16:00</code>.",
            reply_markup=happy_hours_cancel_menu(),
        )
        return
    await set_app_setting("happy_hours_start_time", value)
    await state.clear()
    draft = await _happy_hours_draft()
    await message.answer(
        f"✅ Начало установлено: <b>{value} МСК</b>.",
        reply_markup=happy_hours_menu(False, bool(draft["photo"])),
    )


@router.callback_query(F.data == "happy_hours_edit_end")
async def happy_hours_edit_end(
    callback: CallbackQuery,
    state: FSMContext,
) -> None:
    if not is_admin(callback.from_user.id):
        await callback.answer("Нет доступа", show_alert=True)
        return
    await state.set_state(HappyHoursForm.end_time)
    current = await get_app_setting("happy_hours_end_time", "17:00")
    await replace_photo_with_text(
        callback,
        "🕔 <b>Окончание Happy Hours</b>\n\n"
        f"Сейчас: <b>{current} МСК</b>\n\n"
        "Введите время в формате <code>HH:MM</code>, например "
        "<code>17:00</code>.",
        happy_hours_cancel_menu(),
    )
    await callback.answer()


@router.message(HappyHoursForm.end_time)
async def happy_hours_end_time_save(
    message: Message,
    state: FSMContext,
) -> None:
    if not is_admin(message.from_user.id):
        await state.clear()
        return
    value = _valid_happy_time(message.text or "")
    if value is None:
        await message.answer(
            "Неверный формат. Введите время, например <code>17:00</code>.",
            reply_markup=happy_hours_cancel_menu(),
        )
        return
    await set_app_setting("happy_hours_end_time", value)
    await state.clear()
    draft = await _happy_hours_draft()
    await message.answer(
        f"✅ Окончание установлено: <b>{value} МСК</b>.",
        reply_markup=happy_hours_menu(False, bool(draft["photo"])),
    )


@router.callback_query(F.data == "happy_hours_edit_min")
async def happy_hours_edit_min(
    callback: CallbackQuery,
    state: FSMContext,
) -> None:
    if not is_admin(callback.from_user.id):
        await callback.answer("Нет доступа", show_alert=True)
        return
    await state.set_state(HappyHoursForm.min_amount)
    current = await get_app_setting("happy_hours_min_amount", "100")
    await replace_photo_with_text(
        callback,
        "💶 <b>Минимальная сумма Happy Hours</b>\n\n"
        f"Сейчас: от <b>{current} €</b>\n\n"
        "Введите минимальную сумму одним числом.",
        happy_hours_cancel_menu(),
    )
    await callback.answer()


@router.message(HappyHoursForm.min_amount)
async def happy_hours_min_save(
    message: Message,
    state: FSMContext,
) -> None:
    if not is_admin(message.from_user.id):
        await state.clear()
        return
    raw = (message.text or "").replace("€", "").strip()
    if not raw.isdigit() or not 1 <= int(raw) <= 100000:
        await message.answer(
            "Введите сумму от 1 до 100000 €.",
            reply_markup=happy_hours_cancel_menu(),
        )
        return
    await set_app_setting("happy_hours_min_amount", str(int(raw)))
    await state.clear()
    draft = await _happy_hours_draft()
    await message.answer(
        f"✅ Минимальная сумма: <b>{int(raw)} €</b>.",
        reply_markup=happy_hours_menu(False, bool(draft["photo"])),
    )


@router.callback_query(F.data == "happy_hours_edit_percent")
async def happy_hours_edit_percent(
    callback: CallbackQuery,
    state: FSMContext,
) -> None:
    if not is_admin(callback.from_user.id):
        await callback.answer("Нет доступа", show_alert=True)
        return
    await state.set_state(HappyHoursForm.percent)
    current = await get_app_setting("happy_hours_percent", "80")
    await replace_photo_with_text(
        callback,
        "📈 <b>Процент Happy Hours</b>\n\n"
        f"Сейчас: <b>{current}%</b>\n\n"
        "Введите процент от 1 до 100.",
        happy_hours_cancel_menu(),
    )
    await callback.answer()


@router.message(HappyHoursForm.percent)
async def happy_hours_percent_save(
    message: Message,
    state: FSMContext,
) -> None:
    if not is_admin(message.from_user.id):
        await state.clear()
        return
    raw = (message.text or "").replace("%", "").strip()
    if not raw.isdigit() or not 1 <= int(raw) <= 100:
        await message.answer(
            "Введите процент от 1 до 100.",
            reply_markup=happy_hours_cancel_menu(),
        )
        return
    await set_app_setting("happy_hours_percent", str(int(raw)))
    await state.clear()
    draft = await _happy_hours_draft()
    await message.answer(
        f"✅ Процент Happy Hours: <b>{int(raw)}%</b>.",
        reply_markup=happy_hours_menu(False, bool(draft["photo"])),
    )


@router.callback_query(F.data == "happy_hours_edit_text")
async def happy_hours_edit_text(
    callback: CallbackQuery,
    state: FSMContext,
) -> None:
    if not is_admin(callback.from_user.id):
        await callback.answer("Нет доступа", show_alert=True)
        return
    from app.miniapp_transport import web_context
    from app.miniapp_auth import plain_telegram_text
    await state.set_state(HappyHoursForm.text)
    current = (await _happy_hours_draft())["text"]
    current_plain = plain_telegram_text(current)
    await state.update_data(happy_original=current, happy_initial=current_plain)
    in_miniapp = web_context.get() is not None
    if in_miniapp:
        instructions = "Измените текст в поле ниже. Оформление нового текста — обычное."
    else:
        instructions = "Скопируйте шаблон из следующего сообщения, внесите правки и пришлите текст сюда."

    await replace_photo_with_text(
        callback,
        "📝 <b>Текст рассылки Happy Hours</b>\n\n"
        f"{instructions}\n"
        "Поддерживаются переменные:\n"
        "{start} — начало\n"
        "{end} — окончание\n"
        "{min_amount} — минимальная сумма\n"
        "{percent} — процент\n\n"
        "Текст ограничен 900 символами, чтобы он помещался в подпись "
        "к фотографии.",
        happy_hours_cancel_menu(),
    )
    if not in_miniapp:
        await callback.message.answer(current_plain, parse_mode=None)
    await callback.answer()


@router.message(HappyHoursForm.text)
async def happy_hours_text_save(
    message: Message,
    state: FSMContext,
) -> None:
    if not is_admin(message.from_user.id):
        await state.clear()
        return
    from app.miniapp_transport import web_context
    data = await state.get_data()
    value = (message.html_text or "").strip() if message.text else ""
    if web_context.get() is not None and message.text and message.text == data.get("happy_initial") and data.get("happy_original"):
        value = data["happy_original"]
    value = _happy_hours_post_body(value)
    if not value or len(value) > 900:
        await message.answer(
            "Текст должен быть от 1 до 900 символов.",
            reply_markup=happy_hours_cancel_menu(),
        )
        return
    original = data.get("happy_original")
    if original is None:
        original = (await _happy_hours_draft())["text"]
    saved = await save_happy_hours_post(value, original)
    await state.clear()
    if not saved:
        await message.answer("Другой администратор изменил пост. Откройте редактор ещё раз.",
                             reply_markup=happy_hours_preview_menu(False))
        return
    draft = await _happy_hours_draft()
    await _show_happy_hours_preview(message, draft)


@router.callback_query(F.data == "happy_hours_edit_photo")
async def happy_hours_edit_photo(
    callback: CallbackQuery,
    state: FSMContext,
) -> None:
    if not is_admin(callback.from_user.id):
        await callback.answer("Нет доступа", show_alert=True)
        return
    current = await get_app_setting("happy_hours_photo", "")
    await state.set_state(HappyHoursForm.photo)
    await replace_photo_with_text(
        callback,
        "🖼 <b>Картинка Happy Hours</b>\n\n"
        "Отправьте фотографию, которая будет использоваться "
        "в автоматической рассылке при запуске акции.",
        happy_hours_photo_menu(bool(current)),
    )
    await callback.answer()


@router.message(HappyHoursForm.photo, F.photo)
async def happy_hours_photo_save(
    message: Message,
    state: FSMContext,
) -> None:
    if not is_admin(message.from_user.id):
        await state.clear()
        return
    await set_app_setting(
        "happy_hours_photo",
        message.photo[-1].file_id,
    )
    await state.clear()
    await message.answer(
        "✅ Картинка Happy Hours сохранена.",
        reply_markup=happy_hours_menu(False, True),
    )


@router.message(HappyHoursForm.photo)
async def happy_hours_photo_invalid(message: Message) -> None:
    current = bool(await get_app_setting("happy_hours_photo", ""))
    await message.answer(
        "Пришлите изображение как фотографию.",
        reply_markup=happy_hours_photo_menu(current),
    )


@router.callback_query(F.data == "happy_hours_photo_delete")
async def happy_hours_photo_delete(
    callback: CallbackQuery,
    state: FSMContext,
) -> None:
    if not is_admin(callback.from_user.id):
        await callback.answer("Нет доступа", show_alert=True)
        return
    await set_app_setting("happy_hours_photo", "")
    await state.clear()
    await replace_photo_with_text(
        callback,
        "✅ Картинка Happy Hours удалена.",
        happy_hours_menu(False, False),
    )
    await callback.answer()


async def _show_happy_hours_preview(target: Message | CallbackQuery, draft: dict) -> None:
    preview = _happy_hours_post(draft, _happy_hours_window(draft["start"], draft["end"]))
    markup = happy_hours_preview_menu(await get_open_happy_hours_campaign() is None)
    if isinstance(target, Message):
        if draft["photo"]:
            await target.answer_photo(draft["photo"], caption=preview, reply_markup=markup)
        else:
            await target.answer(preview, reply_markup=markup)
    elif draft["photo"]:
        await target.bot.send_photo(target.message.chat.id, draft["photo"], caption=preview, reply_markup=markup)
        try:
            await target.message.delete()
        except TelegramBadRequest:
            pass
    else:
        await replace_photo_with_text(target, preview, markup)


@router.callback_query(F.data == "happy_hours_preview")
async def happy_hours_preview_handler(callback: CallbackQuery) -> None:
    if not is_admin(callback.from_user.id):
        await callback.answer("Нет доступа", show_alert=True)
        return
    await _show_happy_hours_preview(callback, await _happy_hours_draft())
    await callback.answer()


@router.callback_query(F.data == "happy_hours_launch_ask")
async def happy_hours_launch_ask(callback: CallbackQuery) -> None:
    if not is_admin(callback.from_user.id):
        await callback.answer("Нет доступа", show_alert=True)
        return

    existing = await get_open_happy_hours_campaign()
    if existing is not None:
        await callback.answer(
            "Happy Hours уже запущены или запланированы",
            show_alert=True,
        )
        return

    draft = await _happy_hours_draft()
    window = _happy_hours_window(draft["start"], draft["end"])
    if window is None:
        await callback.answer(
            "Проверьте время: окончание уже прошло или диапазон некорректен",
            show_alert=True,
        )
        return

    start_msk, end_msk, _, _ = window
    await replace_photo_with_text(
        callback,
        "🔥 <b>ЗАПУСТИТЬ HAPPY HOURS?</b>\n\n"
        f"🕒 Фактическое начало: "
        f"<b>{start_msk.strftime('%d.%m %H:%M')} МСК</b>\n"
        f"🕔 Окончание: "
        f"<b>{end_msk.strftime('%d.%m %H:%M')} МСК</b>\n"
        f"💶 От: <b>{draft['min_amount']} €</b>\n"
        f"📈 Процент: <b>{draft['percent']}%</b>\n\n"
        f"<b>Пост для участников</b>\n{_happy_hours_post(draft, window)}\n\n"
        "После запуска подготовленная рассылка сразу уйдёт всем "
        "одобренным участникам.\n\n"
        "Важно: акция не действует задним числом. PayPal, выданные "
        "до фактического начала, останутся на стандартных процентах.",
        happy_hours_launch_confirm_menu(_happy_hours_draft_id(draft)),
    )
    await callback.answer()


@router.callback_query(F.data == "happy_hours_launch_confirm")
@router.callback_query(F.data.startswith("happy_hours_launch_confirm:"))
async def happy_hours_launch_confirm(callback: CallbackQuery) -> None:
    if not is_admin(callback.from_user.id):
        await callback.answer("Нет доступа", show_alert=True)
        return

    draft = await _happy_hours_draft()
    if callback.data != f"happy_hours_launch_confirm:{_happy_hours_draft_id(draft)}":
        await callback.answer("Настройки изменились. Откройте подтверждение заново.", show_alert=True)
        return
    window = _happy_hours_window(draft["start"], draft["end"])
    if window is None:
        await callback.answer(
            "Время запуска уже недоступно. Измените диапазон.",
            show_alert=True,
        )
        return

    _, _, start_utc, end_utc = window
    rendered_text = _happy_hours_post(draft, window)

    campaign, result = await create_happy_hours_campaign(
        start_at=start_utc,
        end_at=end_utc,
        min_amount=draft["min_amount"],
        percent=draft["percent"],
        broadcast_text=_happy_hours_post_body(draft["text"]),
        photo_file_id=draft["photo"] or None,
        admin_id=callback.from_user.id,
    )
    if campaign is None:
        await callback.answer(
            "Happy Hours уже запущены или запланированы",
            show_alert=True,
        )
        return

    await callback.answer("🔥 Happy Hours запущены")
    user_ids = await list_approved_user_ids()
    sent = 0
    failed = 0
    for user_id in user_ids:
        try:
            if campaign.photo_file_id:
                await callback.bot.send_photo(
                    user_id,
                    campaign.photo_file_id,
                    caption=rendered_text,
                )
            else:
                await callback.bot.send_message(
                    user_id,
                    rendered_text,
                )
            sent += 1
        except Exception:
            failed += 1

    status = (
        "🟡 Запланированы"
        if datetime.utcnow() < campaign.start_at
        else "🟢 АКТИВНЫ"
    )
    await replace_photo_with_text(
        callback,
        "🔥 <b>HAPPY HOURS ЗАПУЩЕНЫ</b>\n\n"
        f"Статус: <b>{status}</b>\n"
        f"🕒 {_happy_hours_range(campaign)}\n"
        f"💶 От: <b>{campaign.min_amount} €</b>\n"
        f"📈 Процент: <b>{campaign.percent}%</b>\n\n"
        f"📣 Рассылка доставлена: <b>{sent}</b>\n"
        f"❌ Не доставлена: <b>{failed}</b>\n\n"
        "Процент будет фиксироваться в момент, когда пользователь "
        "нажмёт «Я оплатил» и отправит оплату на проверку.",
        happy_hours_menu(True, bool(campaign.photo_file_id)),
    )


@router.callback_query(F.data == "happy_hours_stop")
async def happy_hours_stop_handler(callback: CallbackQuery) -> None:
    if not is_admin(callback.from_user.id):
        await callback.answer("Нет доступа", show_alert=True)
        return
    campaign = await stop_happy_hours_campaign(callback.from_user.id)
    if campaign is None:
        await callback.answer(
            "Активных Happy Hours нет",
            show_alert=True,
        )
        return

    draft = await _happy_hours_draft()
    await replace_photo_with_text(
        callback,
        "🛑 <b>HAPPY HOURS ЗАВЕРШЕНЫ</b>\n\n"
        "Новые заявки больше не получают повышенный процент.\n\n"
        "Проценты, которые пользователи уже успели зафиксировать "
        "кнопкой «Я оплатил», сохраняются.",
        happy_hours_menu(False, bool(draft["photo"])),
    )
    await callback.answer("Happy Hours завершены")


@router.callback_query(F.data == "happy_hours_history")
async def happy_hours_history_handler(callback: CallbackQuery) -> None:
    if not is_admin(callback.from_user.id):
        await callback.answer("Нет доступа", show_alert=True)
        return

    campaigns = await list_happy_hours_campaigns(limit=5)
    if not campaigns:
        text = "📜 <b>История Happy Hours</b>\n\nАкций пока не было."
    else:
        now_utc = datetime.utcnow()
        blocks = ["📜 <b>История Happy Hours</b>", ""]
        for campaign in campaigns:
            if campaign.is_enabled == 1 and campaign.start_at > now_utc:
                status = "🟡 Запланирована"
            elif (
                campaign.is_enabled == 1
                and campaign.start_at <= now_utc < campaign.end_at
            ):
                status = "🔥 Активна"
            elif campaign.ended_at is not None and campaign.ended_at < campaign.end_at:
                status = "🛑 Завершена досрочно"
            else:
                status = "✅ Завершена"

            stats = await get_happy_hours_stats(campaign.id)
            blocks.extend([
                f"<b>Акция #{campaign.id}</b> · {status}",
                f"🕒 {_happy_hours_range(campaign)}",
                f"💶 От {campaign.min_amount} € → <b>{campaign.percent}%</b>",
                f"👥 Выдано: {stats['issued']} · "
                f"🔥 Зафиксировано: {stats['locked']} · "
                f"✅ Подтверждено: {stats['applied']}",
                f"💶 Оборот: {stats['turnover']:.2f} €",
                "━━━━━━━━━━━━",
            ])
        text = "\n".join(blocks)

    draft = await _happy_hours_draft()
    await replace_photo_with_text(
        callback,
        text,
        happy_hours_menu(
            bool(await get_open_happy_hours_campaign()),
            bool(draft["photo"]),
        ),
    )
    await callback.answer()


@router.callback_query(F.data == "finance_menu")
async def finance_panel(callback: CallbackQuery) -> None:
    if not is_admin(callback.from_user.id):
        await callback.answer("Нет доступа", show_alert=True); return
    data = await get_finance_summary()
    text = (
        "📊 <b>Финансы</b>\n\n"
        f"💶 Подтверждено: <b>{data['received']:.2f} €</b>\n"
        f"💸 Начислено клиентам: <b>{data['payout']:.2f} €</b>\n"
        f"🟢 Сейчас к выплате: <b>{data['pending']:.2f} €</b>\n"
        f"✅ Уже выплачено: <b>{data['paid']:.2f} €</b>\n"
        f"📈 Прибыль DT Team: <b>{data['profit']:.2f} €</b>"
    )
    await callback.message.edit_text(text, reply_markup=finance_menu())
    await callback.answer()


RETURN_REASON_LABELS = {
    "changed_mind": "❌ Передумал",
    "gestop": "🚫 Gestop",
    "other": "✍️ Другая причина",
}


@router.callback_query(F.data.startswith("return_start:"))
async def return_start_handler(callback: CallbackQuery, state: FSMContext) -> None:
    request_id = int(callback.data.split(":")[1])
    req = await get_request(request_id)
    if req is None or req.user_id != callback.from_user.id or req.status != "paypal_issued":
        await callback.answer("PayPal уже обработан или недоступен", show_alert=True)
        return
    await state.clear()
    await callback.message.answer("↩️ <b>Выберите причину возврата PayPal</b>", reply_markup=return_reasons_menu(request_id))
    await callback.answer()


@router.callback_query(F.data.startswith("return_reason:"))
async def return_reason_handler(callback: CallbackQuery, state: FSMContext) -> None:
    _, request_id_raw, reason_code = callback.data.split(":", 2)
    request_id = int(request_id_raw)
    req = await get_request(request_id)
    if req is None or req.user_id != callback.from_user.id or req.status != "paypal_issued":
        await callback.answer("PayPal недоступен", show_alert=True); return
    if reason_code == "other":
        await state.set_state(ReturnForm.custom_reason)
        await state.update_data(return_request_id=request_id, return_reason_code=reason_code)
        await callback.message.answer("✍️ Напишите причину возврата одним сообщением.")
        await callback.answer(); return
    reason_text = RETURN_REASON_LABELS.get(reason_code, reason_code)
    await state.update_data(return_request_id=request_id, return_reason_code=reason_code, return_reason_text=reason_text)
    await callback.message.answer(f"↩️ <b>Вернуть PayPal?</b>\n\nПричина: {reason_text}", reply_markup=return_confirm_menu(request_id))
    await callback.answer()


@router.message(ReturnForm.custom_reason)
async def return_custom_reason_handler(message: Message, state: FSMContext) -> None:
    reason = (message.text or "").strip()
    if len(reason) < 3:
        await message.answer("Опишите причину подробнее."); return
    data = await state.get_data(); request_id = int(data["return_request_id"])
    await state.update_data(return_reason_text=reason[:500])
    await message.answer(f"↩️ <b>Вернуть PayPal?</b>\n\nПричина: {reason[:500]}", reply_markup=return_confirm_menu(request_id))


@router.callback_query(F.data.startswith("return_confirm:"))
async def return_confirm_handler(callback: CallbackQuery, state: FSMContext) -> None:
    request_id = int(callback.data.split(":")[1]); data = await state.get_data()
    reason_code = data.get("return_reason_code"); reason_text = data.get("return_reason_text")
    if int(data.get("return_request_id", 0)) != request_id or not reason_code or not reason_text:
        await callback.answer("Выберите причину заново", show_alert=True); return
    item = await create_paypal_return(request_id, callback.from_user.id, reason_code, reason_text)
    if item is None:
        await callback.answer("PayPal уже обработан", show_alert=True); return
    req = await get_request(request_id); tag = await get_paypal_tag(req.paypal_tag_id if req else None)
    for admin_id in settings.admin_ids:
        await callback.bot.send_message(admin_id,
            "↩️ <b>Новый запрос на возврат</b>\n\n"
            f"Заявка: #{request_id}\nПользователь: <code>{callback.from_user.id}</code>\n"
            f"PayPal: <code>{tag.tag if tag else '—'}</code>\nСумма: <b>{req.amount if req else 0} €</b>\nПричина: {reason_text}",
            reply_markup=return_card_menu(item.id, callback.from_user.id))
    await state.clear()
    await callback.message.answer(
        "✅ Запрос на возврат отправлен. PayPal будет проверен администратором.\n\n"
        "Этот PayPal больше не будет выдаваться вам повторно.",
        reply_markup=back_home(),
    )
    await callback.answer("Запрос отправлен")


@router.callback_query(F.data == "returns_menu")
async def returns_panel_handler(callback: CallbackQuery) -> None:
    if not is_admin(callback.from_user.id): await callback.answer("Нет доступа", show_alert=True); return
    items = await list_paypal_returns()
    await _attach_return_display(items)
    await render_screen(callback, "paypal", f"<b>↩️ Возвраты PayPal</b>\n\nОжидают проверки: <b>{len(items)}</b>", returns_menu(items))
    await callback.answer()


@router.callback_query(F.data.startswith("return_card:"))
async def return_card_handler(callback: CallbackQuery) -> None:
    if not is_admin(callback.from_user.id):
        await callback.answer("Нет доступа", show_alert=True)
        return

    item = await get_paypal_return(int(callback.data.split(":")[1]))
    if item is None:
        await callback.answer("Возврат не найден", show_alert=True)
        return

    req = await get_request(item.request_id)
    tag = await get_paypal_tag(item.paypal_tag_id)
    user = await get_user(item.user_id)
    username = (
        f"@{user.username}"
        if user and user.username
        else (user.full_name if user and user.full_name else str(item.user_id))
    )

    text = (
        f"<b>↩️ Возврат #{item.id}</b>\n\n"
        f"👤 Пользователь: <b>{username}</b>\n"
        f"🆔 ID: <code>{item.user_id}</code>\n"
        f"💳 PayPal: <code>{tag.tag if tag else '—'}</code>\n"
        f"💶 Сумма: <b>{req.amount if req else 0} €</b>\n"
        f"🕒 Выдан: {format_dt(tag.issued_at if tag else None)}\n"
        f"📝 Причина: {item.reason_text}\n"
        f"📌 Статус: {item.status}"
    )

    await render_screen(
        callback,
        "paypal",
        text,
        return_card_menu(item.id, item.user_id),
    )
    await callback.answer()


@router.callback_query(F.data.startswith("return_checked:"))
async def return_checked_handler(callback: CallbackQuery) -> None:
    if not is_admin(callback.from_user.id):
        await callback.answer("Нет доступа", show_alert=True)
        return

    rid = int(callback.data.split(":")[1])
    await render_screen(
        callback,
        "paypal",
        "🔍 <b>PayPal проверен. Как поступить?</b>",
        return_checked_menu(rid),
    )
    await callback.answer()


async def _finish_return(
    callback: CallbackQuery,
    action: str,
    reason: str,
) -> None:
    rid = int(callback.data.split(":")[1])
    item = await resolve_paypal_return(
        rid,
        action,
        callback.from_user.id,
        reason,
    )
    if item is None:
        await callback.answer("Возврат уже обработан", show_alert=True)
        return

    messages = {
        "returned": "✅ PayPal проверен и возвращён в работу.",
        "gestoppt": "🚫 PayPal отмечен как Gestop и исключён из выдачи.",
        "deleted": "🗑 PayPal перемещён в корзину.",
    }

    # For an admin recall, the first recall notification is final.
    # What happens to the PayPal afterward is internal and is not sent
    # to the user.
    if item.reason_code != "admin_recall":
        try:
            await callback.bot.send_message(
                item.user_id,
                messages[action],
                reply_markup=back_home(),
            )
        except Exception:
            pass

    remaining_returns = await list_paypal_returns()
    await _attach_return_display(remaining_returns)

    await render_screen(
        callback,
        "paypal",
        (
            f"{messages[action]}\n\n"
            f"Осталось возвратов на проверке: <b>{len(remaining_returns)}</b>"
        ),
        returns_menu(remaining_returns),
    )
    await callback.answer("Готово")


@router.callback_query(F.data.startswith("return_release:"))
async def return_release_handler(callback: CallbackQuery) -> None:
    if not is_admin(callback.from_user.id): return
    await _finish_return(callback, "returned", "PayPal пустой. Возвращён в работу.")


@router.callback_query(F.data.startswith("return_gestoppt:"))
async def return_gestoppt_handler(callback: CallbackQuery) -> None:
    if not is_admin(callback.from_user.id): return
    await _finish_return(callback, "gestoppt", "PayPal отмечен Gestop. В выдачу не возвращён.")


@router.callback_query(F.data.startswith("return_delete:"))
async def return_delete_handler(callback: CallbackQuery) -> None:
    if not is_admin(callback.from_user.id):
        await callback.answer("Нет доступа", show_alert=True)
        return
    await _finish_return(callback, "deleted", "PayPal перемещён в корзину после проверки возврата.")


@router.callback_query(F.data == "paypal_database")
async def paypal_database_handler(callback: CallbackQuery) -> None:
    if not is_admin(callback.from_user.id): await callback.answer("Нет доступа", show_alert=True); return
    counts = await get_paypal_database_counts()
    await render_screen(callback, "paypal", "<b>💳 База PayPal</b>\n\nПросмотр тегов, статусов и PayPal в работе по датам.", paypal_database_menu(counts)); await callback.answer()


@router.callback_query(F.data.startswith("paypal_db_list:"))
async def paypal_db_list_handler(callback: CallbackQuery) -> None:
    if not is_admin(callback.from_user.id): return
    filter_name = callback.data.split(":")[1]
    if filter_name == "warming":
        try:
            offset = max(0, int(callback.data.split(":")[2]))
        except (ValueError, IndexError):
            offset = 0
        await callback.answer()
        await _show_warming_paypals(callback, offset)
        return
    if filter_name == "gestoppt":
        await callback.answer()
        await _show_gestop_dates(callback)
        return
    tags = await list_paypal_tags(filter_name)
    titles = {
        "available": "🟢 Свободные PayPal",
        "gestoppt": "🚫 Gestop",
        "gs": "🚫 GS",
        "deleted": "🗑 Корзина PayPal",
        "all": "📋 Вся база PayPal",
    }
    title = titles.get(filter_name, f"💳 PayPal: {filter_name}")
    caption = f"<b>{title}</b>"

    if filter_name == "available":
        gender_counts = await get_paypal_gender_counts("available")
        requestable_counts = await get_requestable_paypal_gender_counts()
        wait_counts = await get_paypal_stock_waitlist_counts()
        caption += (
            "\n\n"
            f"👨 Мужские физически: <b>{gender_counts['male']}</b>\n"
            f"👩 Женские физически: <b>{gender_counts['female']}</b>\n"
            f"📦 Всего свободных: <b>{gender_counts['total']}</b>\n\n"
            f"📲 <b>Доступно для новых заявок</b>\n"
            f"👨 Мужские: <b>{requestable_counts['male']}</b>\n"
            f"👩 Женские: <b>{requestable_counts['female']}</b>\n\n"
            f"🔔 <b>Ждут пополнения</b>\n"
            f"👨 Мужские: <b>{wait_counts['male']}</b>\n"
            f"👩 Женские: <b>{wait_counts['female']}</b>\n"
            f"📦 Любой тип: <b>{wait_counts['any']}</b>"
        )
        if gender_counts["other"]:
            caption += (
                f"\n❓ Без указанного типа: <b>{gender_counts['other']}</b>"
            )
        caption += f"\n\nПоказано в списке: <b>{len(tags)}</b>"
    else:
        caption += f"\n\nНайдено: <b>{len(tags)}</b>"

    if filter_name == "deleted":
        caption += "\n\nОткройте PayPal, чтобы восстановить его в активную свободную базу."
    await callback.answer()
    await render_screen(callback, "paypal", caption, paypal_list_menu(tags, filter_name))


async def _show_warming_paypals(callback: CallbackQuery, offset: int = 0) -> None:
    data = await get_warming_paypal_page(offset)
    rows = [[InlineKeyboardButton(
        text=f"{tag.tag} · {format_dt(tag.available_from)}",
        callback_data=f"paypal_card:{tag.id}:warming",
    )] for tag in data["rows"]]
    navigation = []
    if data["offset"]:
        navigation.append(InlineKeyboardButton(text="⬅️ Назад", callback_data=f"paypal_db_list:warming:{max(0, data['offset'] - data['page_size'])}"))
    if data["has_next"]:
        navigation.append(InlineKeyboardButton(text="Далее ➡️", callback_data=f"paypal_db_list:warming:{data['offset'] + data['page_size']}"))
    if navigation:
        rows.append(navigation)
    if data["total"]:
        rows.insert(0, [InlineKeyboardButton(text=f"🟢 Перевести все в свободные ({data['total']})",
                                             callback_data="paypal_warmup_release_all")])
    else:
        rows.append([InlineKeyboardButton(text="🟢 К свободным PayPal", callback_data="paypal_db_list:available:0")])
    rows.append([InlineKeyboardButton(text="🔄 Обновить", callback_data=f"paypal_db_list:warming:{data['offset']}")])
    rows.append([InlineKeyboardButton(text="⬅️ Работа с PayPal", callback_data="paypal_payments_hub")])
    first = data["offset"] + 1 if data["total"] else 0
    last = data["offset"] + len(data["rows"])
    await render_screen(callback, "paypal",
        "<b>⏳ PayPal на выдержке</b>\n\n"
        f"Всего: <b>{data['total']}</b> · Показаны {first}–{last}.\n\n"
        "На кнопках — время готовности по Москве. Сначала ближайшие.\n"
        "Через 24 часа после добавления PayPal автоматически станет свободным. "
        "До этого он недоступен для выдачи работникам.",
        InlineKeyboardMarkup(inline_keyboard=rows))


@router.callback_query(F.data == "paypal_warmup_release_all")
async def paypal_warmup_release_all_handler(callback: CallbackQuery) -> None:
    if not is_admin(callback.from_user.id):
        await callback.answer("Нет доступа", show_alert=True)
        return
    released = await release_warming_paypals()
    await callback.answer(f"Переведено в свободные: {released}" if released else "На выдержке больше нет PayPal")
    await _show_warming_paypals(callback)


def _gestop_date_label(tag) -> str:
    if tag.gestop_at is None:
        return "Дата неизвестна"
    prefix = "≈ " if tag.gestop_date_source == "history" else ""
    return f"{prefix}{format_dt(tag.gestop_at)}"


def _validate_gestop_day(day: str) -> None:
    if day not in {"all", "unknown"}:
        parsed = datetime.strptime(day, "%Y-%m-%d")
        if parsed.strftime("%Y-%m-%d") != day:
            raise ValueError("Invalid Gestop date")


async def _show_gestop_dates(callback: CallbackQuery, offset: int = 0) -> None:
    data = await get_gestop_date_groups(offset)
    text = (
        "<b>🚫 Gestop по датам</b>\n\n"
        f"Всего текущих Gestop: <b>{data['total']}</b>\n"
        "Сначала самые старые, затем новые.\n"
        "Дата попадания в Gestop · МСК.\n\n"
        "≈ — дата восстановлена по истории и может быть неточной."
    )
    if data["unknown"]:
        text += f"\nБез сохранённой даты: <b>{data['unknown']}</b> — папка «Дата неизвестна»."
    if data["groups"]:
        text += (
            f"\n\nГруппы {data['offset'] + 1}–{data['offset'] + len(data['rows'])}"
            f" из {data['groups']}. Выберите дату или откройте весь список."
        )
    else:
        text += "\n\nСейчас в Gestop нет PayPal."
    await render_screen(callback, "paypal", text, gestop_dates_menu(data))


async def _show_gestop_list(
    callback: CallbackQuery, day: str, offset: int, dates_offset: int,
) -> None:
    data = await list_gestop_tags(day, offset)
    for tag in data["rows"]:
        tag._gestop_display_date = _gestop_date_label(tag).replace(" МСК", "")
    title = (
        "Все текущие Gestop" if day == "all"
        else "Gestop · дата неизвестна" if day == "unknown"
        else f"Gestop за {datetime.strptime(day, '%Y-%m-%d').strftime('%d.%m.%Y')}"
    )
    text = (
        f"<b>🚫 {title}</b>\n\n"
        f"Всего: <b>{data['total']}</b>\n"
        "От самых старых к самым новым · МСК.\n"
        "≈ — приблизительная дата по истории."
    )
    if day == "all":
        text += "\nЗаписи без даты находятся в конце списка."
    if data["rows"]:
        text += (
            f"\n\nПоказаны {data['offset'] + 1}–{data['offset'] + len(data['rows'])}"
            f" из {data['total']}.\nНажмите на PayPal, чтобы открыть карточку."
        )
    else:
        text += "\n\nВ этом разделе сейчас нет Gestop."
    await render_screen(callback, "paypal", text, gestop_tags_menu(data, day, dates_offset))


@router.callback_query(F.data.startswith("gestop_dates:"))
async def gestop_dates_handler(callback: CallbackQuery) -> None:
    if not is_admin(callback.from_user.id):
        await callback.answer("Нет доступа", show_alert=True)
        return
    try:
        offset = max(0, int(callback.data.split(":", 1)[1]))
    except ValueError:
        await callback.answer("Страница не найдена", show_alert=True)
        return
    await callback.answer()
    await _show_gestop_dates(callback, offset)


@router.callback_query(F.data.startswith("gestop_list:"))
async def gestop_list_handler(callback: CallbackQuery) -> None:
    if not is_admin(callback.from_user.id):
        await callback.answer("Нет доступа", show_alert=True)
        return
    try:
        _, day, raw_offset, raw_dates_offset = callback.data.split(":")
        _validate_gestop_day(day)
        offset, dates_offset = max(0, int(raw_offset)), max(0, int(raw_dates_offset))
    except ValueError:
        await callback.answer("Страница не найдена", show_alert=True)
        return
    await callback.answer()
    await _show_gestop_list(callback, day, offset, dates_offset)


@router.callback_query(F.data.startswith("gestop_card:"))
async def gestop_card_handler(callback: CallbackQuery) -> None:
    if not is_admin(callback.from_user.id):
        await callback.answer("Нет доступа", show_alert=True)
        return
    try:
        _, raw_id, day, raw_offset, raw_dates_offset = callback.data.split(":")
        _validate_gestop_day(day)
        tag_id = int(raw_id)
        offset, dates_offset = max(0, int(raw_offset)), max(0, int(raw_dates_offset))
    except ValueError:
        await callback.answer("PayPal не найден", show_alert=True)
        return
    tag = await get_paypal_tag(tag_id)
    if tag is None or tag.status != "gestoppt":
        await callback.answer("Этот PayPal уже не в Gestop", show_alert=True)
        await _show_gestop_list(callback, day, offset, dates_offset)
        return
    await callback.answer()
    gender = "👨 Мужской" if tag.gender == "male" else "👩 Женский" if tag.gender == "female" else "Не указан"
    text = (
        f"<b>🚫 Gestop · {escape(tag.tag)}</b>\n\n"
        f"Дата Gestop: <b>{_gestop_date_label(tag)}</b>\n"
        f"Пол: {gender}\n"
        f"Добавлен в базу: {format_dt(tag.created_at)}"
    )
    if tag.gestop_at is None:
        text += "\n\nДата попадания в Gestop в старой версии не сохранилась."
    elif tag.gestop_date_source == "history":
        text += "\n\n≈ Дата восстановлена по сохранившейся истории; точное время последнего Gestop могло не сохраниться."
    await render_screen(callback, "paypal", text, gestop_card_menu(tag.id, day, offset, dates_offset))


@router.callback_query(F.data.startswith("ges_del_ask:"))
@router.callback_query(F.data.startswith("ges_del_yes:"))
async def gestop_delete_handler(callback: CallbackQuery) -> None:
    if not is_admin(callback.from_user.id):
        await callback.answer("Нет доступа", show_alert=True)
        return
    try:
        action, raw_id, day, raw_offset, raw_dates_offset = callback.data.split(":")
        _validate_gestop_day(day)
        tag_id = int(raw_id)
        offset, dates_offset = max(0, int(raw_offset)), max(0, int(raw_dates_offset))
    except ValueError:
        await callback.answer("PayPal не найден", show_alert=True)
        return
    if action == "ges_del_yes":
        ok, _ = await delete_gestop_paypal_tag(tag_id)
        await callback.answer(
            "PayPal перемещён в корзину" if ok else "Этот PayPal уже не в Gestop",
            show_alert=not ok,
        )
        await _show_gestop_list(callback, day, offset, dates_offset)
        return
    tag = await get_paypal_tag(tag_id)
    if tag is None or tag.status != "gestoppt":
        await callback.answer("Этот PayPal уже не в Gestop", show_alert=True)
        await _show_gestop_list(callback, day, offset, dates_offset)
        return
    await callback.answer()
    await render_screen(
        callback, "paypal",
        "<b>🗑 Удалить PayPal из Gestop?</b>\n\n"
        f"<code>{escape(tag.tag)}</code>\n\n"
        "PayPal будет перемещён в корзину. Его можно восстановить позже.\n"
        "История Gestop и связанных оплат сохранится.",
        gestop_delete_confirm_menu(tag.id, day, offset, dates_offset),
    )


@router.callback_query(F.data.startswith("paypal_card:"))
async def paypal_card_admin_handler(callback: CallbackQuery) -> None:
    if not is_admin(callback.from_user.id):
        await callback.answer("Нет доступа", show_alert=True)
        return

    _, tid, filter_name = callback.data.split(":", 2)
    await _show_paypal_admin_card(callback, int(tid), filter_name)


@router.callback_query(F.data.regexp(r"^paypal_warmup_release:[0-9]+:[a-z_]+$"))
async def paypal_warmup_release_handler(callback: CallbackQuery) -> None:
    if not is_admin(callback.from_user.id):
        await callback.answer("Нет доступа", show_alert=True)
        return

    _, tid, filter_name = callback.data.split(":", 2)
    tag_id = int(tid)
    released = await release_warming_paypals(tag_id=tag_id)
    notice = "PayPal переведён в свободные" if released else "Этот PayPal уже не на выдержке"
    await _show_paypal_admin_card(callback, tag_id, filter_name, notice=notice)


async def _show_paypal_admin_card(
    callback: CallbackQuery, tag_id: int, filter_name: str, *, notice: str | None = None,
) -> None:
    tag = await get_paypal_tag(tag_id)
    if tag is None:
        await callback.answer("Не найден", show_alert=True)
        return

    deleted_working_requests = []
    if tag.status == "deleted":
        deleted_working_requests = await list_deleted_working_requests(tag.id)

    gender_label = (
        "👨 Мужской"
        if tag.gender == "male"
        else "👩 Женский"
        if tag.gender == "female"
        else "❓ Не указан"
    )
    warming = paypal_is_warming(tag)
    display_status = tag.status
    if tag.status == "available":
        display_status = "⏳ На выдержке" if warming else "🟢 Свободный"
    text = (
        f"<b>💳 {escape(tag.tag)}</b>\n\n"
        f"Статус: <b>{display_status}</b>\n"
        f"🚻 Пол: <b>{gender_label}</b>\n"
        f"Пользователь ID: <code>{tag.issued_to_user_id or '—'}</code>\n"
        f"Выдан: {format_dt(tag.issued_at)}\n"
        f"Добавлен: {format_dt(tag.created_at)}"
    )
    if tag.available_from is not None:
        text += f"\n⏱ Доступен для выдачи с: <b>{format_dt(tag.available_from)}</b>"
    if tag.had_gestop:
        text += "\n♻️ <b>GeS</b> · PayPal ранее был в Gestop"
    if tag.status == "gestoppt":
        text += f"\nДата Gestop: {_gestop_date_label(tag)}"

    if deleted_working_requests:
        text += (
            f"\n\n⚠️ <b>Связанные прежние выдачи: "
            f"{len(deleted_working_requests)}</b>"
        )
        # Keep the card within Telegram's text limit even with a long history.
        for index, old_req in enumerate(deleted_working_requests[:5], start=1):
            source = (
                "после возврата"
                if old_req.status == "returned_deleted"
                else "из работы"
            )
            text += (
                f"\n\n{index}. 👤 <b>{escape(old_req._display_username)}</b>"
                f"\n   🆔 Заявка: <code>#{old_req.id}</code>"
                f"\n   💶 Сумма: <b>{old_req.amount} €</b>"
                f"\n   📌 Удалён: {source}"
            )
        if len(deleted_working_requests) > 5:
            text += "\n\nПоказаны последние 5 выдач. Все прежние выдачи доступны через «Выбрать пользователя»."

    card_markup = paypal_card_admin_menu(
        tag.id,
        filter_name,
        "warming" if tag.status == "available" and warming else tag.status,
        restore_working_count=len(deleted_working_requests),
    )
    await callback.answer(notice)
    await render_screen(callback, "paypal", text, card_markup)


@router.callback_query(F.data.startswith("paypal_gender_edit:"))
async def paypal_gender_edit_handler(callback: CallbackQuery) -> None:
    if not is_admin(callback.from_user.id):
        await callback.answer("Нет доступа", show_alert=True)
        return

    _, tid, filter_name = callback.data.split(":", 2)
    tag = await get_paypal_tag(int(tid))
    if tag is None:
        await callback.answer("PayPal не найден", show_alert=True)
        return

    if tag.status != "available":
        await callback.answer(
            "Пол можно менять только у свободного PayPal. "
            "Сначала завершите активную работу с ним.",
            show_alert=True,
        )
        return

    current = (
        "👨 Мужской"
        if tag.gender == "male"
        else "👩 Женский"
        if tag.gender == "female"
        else "❓ Не указан"
    )
    text = (
        "🚻 <b>Изменить пол PayPal</b>\n\n"
        f"PayPal: <code>{tag.tag}</code>\n"
        f"Сейчас: <b>{current}</b>\n\n"
        "Выберите правильный тип."
    )
    markup = paypal_gender_edit_menu(
        tag.id,
        filter_name,
        tag.gender or "",
    )
    if callback.message.photo:
        await callback.message.edit_caption(
            caption=text,
            reply_markup=markup,
        )
    else:
        await callback.message.edit_text(
            text,
            reply_markup=markup,
        )
    await callback.answer()


@router.callback_query(F.data.startswith("paypal_gender_set:"))
async def paypal_gender_set_handler(callback: CallbackQuery) -> None:
    if not is_admin(callback.from_user.id):
        await callback.answer("Нет доступа", show_alert=True)
        return

    _, tid, gender, filter_name = callback.data.split(":", 3)
    tag, reason = await set_paypal_tag_gender(
        int(tid),
        gender,
    )

    if reason != "updated" or tag is None:
        messages = {
            "not_found": "PayPal не найден",
            "invalid_gender": "Некорректный тип PayPal",
            "not_available": (
                "Пол можно менять только у свободного PayPal. "
                "Сейчас он уже не свободен."
            ),
            "active_request": (
                "У этого PayPal есть активная заявка. "
                "Пол менять нельзя до её завершения."
            ),
        }
        await callback.answer(
            messages.get(reason, "Не удалось изменить пол"),
            show_alert=True,
        )
        return

    gender_label = "👨 Мужской" if tag.gender == "male" else "👩 Женский"
    text = (
        "✅ <b>Пол PayPal изменён</b>\n\n"
        f"PayPal: <code>{escape(tag.tag)}</code>\n"
        f"Новый тип: <b>{gender_label}</b>"
    )
    warming = paypal_is_warming(tag)
    if warming:
        text += f"\n⏳ На выдержке до {format_dt(tag.available_from)}."
    markup = paypal_card_admin_menu(
        tag.id,
        filter_name,
        "warming" if warming else tag.status,
    )
    if callback.message.photo:
        await callback.message.edit_caption(
            caption=text,
            reply_markup=markup,
        )
    else:
        await callback.message.edit_text(
            text,
            reply_markup=markup,
        )
    await callback.answer("Пол изменён")


@router.callback_query(F.data.startswith("paypal_delete_ask:"))
async def paypal_delete_ask_handler(callback: CallbackQuery) -> None:
    if not is_admin(callback.from_user.id): return
    _, tid, filter_name = callback.data.split(":", 2)
    tag = await get_paypal_tag(int(tid))
    if tag is None or tag.status == "deleted":
        await callback.answer("PayPal не найден", show_alert=True); return
    if tag.status != "available":
        await callback.answer("Удалить можно только свободный PayPal", show_alert=True); return
    await callback.answer()
    await render_screen(callback, "paypal",
        caption=f"<b>🗑 Удалить PayPal?</b>\n\n<code>{escape(tag.tag)}</code>\n\nPayPal будет перемещён в корзину и перестанет выдаваться. Его можно восстановить позже.",
        reply_markup=paypal_delete_confirm_menu(tag.id, filter_name),
    )


@router.callback_query(F.data.startswith("paypal_delete_confirm:"))
async def paypal_delete_confirm_handler(callback: CallbackQuery) -> None:
    if not is_admin(callback.from_user.id): return
    _, tid, filter_name = callback.data.split(":", 2)
    ok, reason = await delete_free_paypal_tag(int(tid))
    if not ok:
        message = "Удалить можно только свободный PayPal" if reason == "not_available" else "PayPal уже удалён или не найден"
        await callback.answer(message, show_alert=True); return
    await callback.answer("PayPal перемещён в корзину")
    if filter_name == "warming":
        await _show_warming_paypals(callback)
        return
    tags = await list_paypal_tags(filter_name)
    await render_screen(callback, "paypal",
        caption=f"<b>💳 PayPal: {filter_name}</b>\n\nНайдено: <b>{len(tags)}</b>",
        reply_markup=paypal_list_menu(tags, filter_name),
    )


@router.callback_query(F.data.startswith("paypal_restore_working_users:"))
async def paypal_restore_working_users_handler(callback: CallbackQuery) -> None:
    if not is_admin(callback.from_user.id):
        await callback.answer("Нет доступа", show_alert=True)
        return

    tag_id = int(callback.data.split(":")[1])
    tag = await get_paypal_tag(tag_id)
    requests = await list_deleted_working_requests(tag_id)

    if tag is None or tag.status != "deleted":
        await callback.answer("PayPal уже восстановлен или не найден", show_alert=True)
        return
    if not requests:
        await callback.answer("Прежние выдачи не найдены", show_alert=True)
        return

    await callback.answer()
    await render_screen(
        callback, "paypal",
        caption=(
            "<b>👥 Выберите пользователя</b>\n\n"
            f"PayPal: <code>{escape(tag.tag)}</code>\n\n"
            "Этот PayPal ранее был связан с несколькими людьми. "
            "Выберите, кому именно вернуть его в работу."
        ),
        reply_markup=paypal_restore_working_users_menu(tag_id, requests),
    )


@router.callback_query(F.data.startswith("paypal_restore_working_ask:"))
async def paypal_restore_working_ask_handler(callback: CallbackQuery) -> None:
    if not is_admin(callback.from_user.id):
        await callback.answer("Нет доступа", show_alert=True)
        return

    parts = callback.data.split(":")
    tag_id = int(parts[1])
    selected_request_id = int(parts[2]) if len(parts) > 2 else None
    tag = await get_paypal_tag(tag_id)
    if selected_request_id is not None:
        candidates = await list_deleted_working_requests(tag_id)
        req = next(
            (item for item in candidates if item.id == selected_request_id),
            None,
        )
    else:
        req = await get_deleted_working_request(tag_id)

    if tag is None or tag.status != "deleted":
        await callback.answer("PayPal уже восстановлен или не найден", show_alert=True)
        return
    if req is None:
        await callback.answer(
            "Этот PayPal не был удалён из раздела «PayPal в работе»",
            show_alert=True,
        )
        return

    user = await get_user(req.user_id)
    username = (
        f"@{user.username}"
        if user and user.username
        else str(req.user_id)
    )

    await callback.answer()
    await render_screen(
        callback, "paypal",
        caption=(
            "<b>↩️ Вернуть PayPal тому же пользователю?</b>\n\n"
            f"PayPal: <code>{escape(tag.tag)}</code>\n"
            f"Пользователь: <b>{escape(username)}</b>\n"
            f"Сумма: <b>{req.amount} €</b>\n\n"
            "PayPal снова появится в разделе <b>«PayPal в работе»</b> "
            "и не попадёт в свободную базу."
        ),
        reply_markup=paypal_restore_working_confirm_menu(
            tag_id,
            req.id,
        ),
    )


@router.callback_query(F.data.startswith("paypal_restore_working_confirm:"))
async def paypal_restore_working_confirm_handler(callback: CallbackQuery) -> None:
    if not is_admin(callback.from_user.id):
        await callback.answer("Нет доступа", show_alert=True)
        return

    parts = callback.data.split(":")
    tag_id = int(parts[1])
    selected_request_id = int(parts[2]) if len(parts) > 2 else None
    req, tag, reason = await restore_deleted_paypal_to_work(
        tag_id,
        callback.from_user.id,
        selected_request_id,
    )

    if req is None or tag is None:
        messages = {
            "not_found": "PayPal не найден",
            "not_deleted": "PayPal уже восстановлен",
            "no_working_request": "Не найдена заявка, из которой PayPal был удалён",
            "warming": "Выдержка 24 часа ещё не закончилась. Выдача пока недоступна.",
        }
        await callback.answer(
            messages.get(reason, "Не удалось восстановить PayPal"),
            show_alert=True,
        )
        return

    await callback.answer("PayPal возвращён пользователю")
    user = await get_user(req.user_id)
    username = (
        f"@{user.username}"
        if user and user.username
        else str(req.user_id)
    )

    try:
        await callback.bot.send_message(
            req.user_id,
            "ℹ️ Администратор восстановил выданный вам PayPal.\n\n"
            f"PayPal: <code>{escape(tag.tag)}</code>\n"
            "Вы можете продолжить работу с ним.",
            reply_markup=paid_or_return_menu(req.id),
        )
    except Exception:
        pass

    await render_screen(
        callback, "paypal",
        caption=(
            "<b>✅ PayPal возвращён в работу</b>\n\n"
            f"PayPal: <code>{escape(tag.tag)}</code>\n"
            f"Пользователь: <b>{escape(username)}</b>\n"
            f"Сумма: <b>{req.amount} €</b>\n\n"
            "Он снова отображается в разделе <b>«PayPal в работе»</b>."
        ),
        reply_markup=paypal_card_admin_menu(
            tag.id,
            "all",
            tag.status,
        ),
    )


@router.callback_query(F.data.startswith("paypal_restore_ask:"))
async def paypal_restore_ask_handler(callback: CallbackQuery) -> None:
    if not is_admin(callback.from_user.id):
        await callback.answer("Нет доступа", show_alert=True)
        return

    tag_id = int(callback.data.split(":")[1])
    tag = await get_paypal_tag(tag_id)
    if tag is None or tag.status != "deleted":
        await callback.answer("PayPal уже восстановлен или не найден", show_alert=True)
        return

    await callback.answer()
    await render_screen(
        callback, "paypal",
        caption=(
            "<b>♻️ Восстановить PayPal?</b>\n\n"
            f"PayPal: <code>{escape(tag.tag)}</code>\n\n"
            + (f"После восстановления он останется на выдержке до {format_dt(tag.available_from)}."
               if paypal_is_warming(tag) else "После восстановления он попадёт в свободную активную базу и снова сможет выдаваться пользователям.")
        ),
        reply_markup=paypal_restore_confirm_menu(tag.id),
    )


@router.callback_query(F.data.startswith("paypal_restore_confirm:"))
async def paypal_restore_confirm_handler(callback: CallbackQuery) -> None:
    if not is_admin(callback.from_user.id):
        await callback.answer("Нет доступа", show_alert=True)
        return

    tag_id = int(callback.data.split(":")[1])
    tag, reason = await restore_deleted_paypal_tag(tag_id)
    if tag is None:
        message = (
            "PayPal уже восстановлен"
            if reason == "not_deleted"
            else "PayPal не найден"
        )
        await callback.answer(message, show_alert=True)
        return

    await callback.answer("PayPal восстановлен")
    deleted_tags = await list_paypal_tags("deleted")
    counts = await get_paypal_database_counts()
    await render_screen(
        callback, "paypal",
        caption=(
            "<b>✅ PayPal восстановлен</b>\n\n"
            f"<code>{escape(tag.tag)}</code>\n"
            + (f"⏳ На выдержке до {format_dt(tag.available_from)}.\n\n"
               if paypal_is_warming(tag) else "Добавлен в свободную активную базу.\n\n") +
            f"В корзине осталось: <b>{counts['deleted']}</b>"
        ),
        reply_markup=paypal_list_menu(deleted_tags, "deleted"),
    )


@router.callback_query(F.data.startswith("paypal_mark_"))
async def paypal_mark_status_handler(callback: CallbackQuery) -> None:
    if not is_admin(callback.from_user.id): return
    parts=callback.data.split(":"); action=parts[0]; tid=int(parts[1]); filter_name=parts[2]
    status="gestoppt" if action=="paypal_mark_gestoppt" else "available"
    tag = await set_paypal_tag_status(
        tid, status,
        expected_status="gestoppt" if filter_name == "gestoppt" and status == "available" else None,
    )
    if filter_name == "gestoppt":
        await callback.answer("Статус обновлён" if tag else "Статус PayPal уже изменился")
        await _show_gestop_dates(callback)
        return
    if filter_name == "warming":
        await callback.answer("Статус обновлён. Срок выдержки сохранён.")
        await _show_warming_paypals(callback)
        return
    tags = await list_paypal_tags(filter_name)
    await render_screen(callback, "paypal", caption=f"<b>💳 PayPal: {filter_name}</b>\n\nНайдено: <b>{len(tags)}</b>", reply_markup=paypal_list_menu(tags, filter_name))
    await callback.answer("Статус обновлён")


@router.callback_query(F.data == "working_dates")
async def working_dates_handler(callback: CallbackQuery) -> None:
    if not is_admin(callback.from_user.id): return
    rows=await get_working_dates()
    await render_screen(callback, "paypal", caption="<b>👤 PayPal в работе по датам</b>\n\nВыберите дату выдачи:", reply_markup=working_dates_menu(rows)); await callback.answer()


@router.callback_query(F.data.startswith("working_day:"))
async def working_day_handler(callback: CallbackQuery) -> None:
    if not is_admin(callback.from_user.id): return
    day=callback.data.split(":",1)[1]; reqs=await get_working_requests_by_date(day)
    await _attach_request_display(reqs)
    total=sum(r.amount for r in reqs)
    await render_screen(callback, "paypal", caption=f"<b>📅 PayPal в работе за {day}</b>\n\nКоличество: <b>{len(reqs)}</b>\nОбщая сумма: <b>{total} €</b>", reply_markup=working_day_menu(day,reqs)); await callback.answer()


@router.callback_query(F.data.startswith("collect_notify:"))
async def collect_notify_handler(callback: CallbackQuery) -> None:
    if not is_admin(callback.from_user.id): return
    day=callback.data.split(":",1)[1]; reqs=await get_working_requests_by_date(day); sent=0
    for req in reqs:
        marked=await mark_collection_notified(req.id)
        if not marked: continue
        tag=await get_paypal_tag(req.paypal_tag_id)
        try:
            await callback.bot.send_message(req.user_id,
                f"⚠️ <b>Через 30 минут администрация заберёт PayPal, которые ожидают оплаты</b>\n\n"
                f"Дата выдачи: <b>{day}</b>\nPayPal: <code>{tag.tag if tag else '—'}</code>\nСумма: <b>{req.amount} €</b>\n\n"
                "Выберите действие: оплатили, PayPal ещё нужен или его можно вернуть.", reply_markup=collection_choice_menu(req.id)); sent+=1
        except Exception: pass
    await callback.answer(f"Уведомлено: {sent}", show_alert=True)


@router.callback_query(F.data.startswith("collect_keep:"))
async def collect_keep_handler(callback: CallbackQuery) -> None:
    request_id = int(callback.data.split(":", 1)[1])
    before = await get_request(request_id)
    if (
        before is None
        or before.user_id != callback.from_user.id
        or before.status != "paypal_issued"
    ):
        await callback.answer("PayPal недоступен", show_alert=True)
        return

    previous_work_at = (
        before.working_bucket_at
        or before.processed_at
        or before.updated_at
        or before.created_at
    )
    req = await confirm_paypal_keep(
        request_id,
        callback.from_user.id,
    )
    if req is None:
        await callback.answer("PayPal недоступен", show_alert=True)
        return

    tag = await get_paypal_tag(req.paypal_tag_id)
    user = await get_user(req.user_id)
    previous_local = as_moscow(previous_work_at)
    current_local = as_moscow(req.working_bucket_at)
    previous_day = (
        previous_local.strftime("%d.%m.%Y")
        if previous_local
        else "—"
    )
    current_day = (
        current_local.strftime("%d.%m.%Y")
        if current_local
        else "—"
    )
    username = (
        f"@{user.username}"
        if user and user.username
        else f"ID {req.user_id}"
    )

    # Keep quick payment actions available after the user confirms they still
    # need this PayPal.
    await callback.message.edit_text(
        "✅ <b>PayPal оставлен в работе</b>\n\n"
        f"💳 <code>{tag.tag if tag else '—'}</code>\n"
        f"📅 Перенесён в работу за: <b>{current_day} МСК</b>\n\n"
        "Когда оплатите — нажмите <b>«✅ Я оплатил»</b>.",
        reply_markup=paid_button(req.id),
    )

    admin_text = (
        "🟢 <b>Пользователь оставил PayPal в работе</b>\n\n"
        f"👤 {username}\n"
        f"🆔 <code>{req.user_id}</code>\n"
        f"💳 PayPal: <code>{tag.tag if tag else '—'}</code>\n"
        f"💶 Сумма: <b>{req.amount} €</b>\n\n"
        f"📅 Был в работе за: <b>{previous_day}</b>\n"
        f"➡️ Перенесён в: <b>{current_day} МСК</b>\n\n"
        "Теперь этот PayPal не попадёт в сбор за предыдущую дату."
    )
    for admin_id in settings.admin_ids:
        try:
            await callback.bot.send_message(admin_id, admin_text)
        except Exception:
            pass

    await callback.answer("PayPal перенесён в сегодняшний день")


@router.callback_query(F.data.startswith("collect_take_ask:"))
async def collect_take_ask_handler(callback: CallbackQuery) -> None:
    if not is_admin(callback.from_user.id):
        return
    day = callback.data.split(":", 1)[1]
    reqs = await get_working_requests_by_date(day)
    total = sum(req.amount for req in reqs)
    await render_screen(callback, "paypal",
        caption=(
            f"<b>⚠️ Забрать все PayPal в ожидании оплаты за {day}?</b>\n\n"
            f"Количество: <b>{len(reqs)}</b>\n"
            f"Общая сумма: <b>{total} €</b>\n\n"
            "Будут забраны только PayPal со статусом «ожидает оплаты». "
            "Заявки на проверке, ожидающие выплаты и завершённые заявки не затрагиваются."
        ),
        reply_markup=collect_take_confirm_menu(day),
    )
    await callback.answer()


@router.callback_query(F.data.startswith("collect_take_confirm:"))
async def collect_take_confirm_handler(callback: CallbackQuery) -> None:
    if not is_admin(callback.from_user.id):
        return
    day = callback.data.split(":", 1)[1]
    reqs = await get_working_requests_by_date(day)
    recalled = 0
    for req in reqs:
        item = await create_paypal_return(
            req.id, req.user_id, "admin_recall", "Забрал администратор для проверки",
        )
        if item is None:
            continue
        recalled += 1
        tag = await get_paypal_tag(req.paypal_tag_id)
        try:
            await callback.bot.send_message(
                req.user_id,
                f"ℹ️ Администратор забрал PayPal <code>{tag.tag if tag else '—'}</code>.\n\n"
                "Реквизиты больше не актуальны."
            )
        except Exception:
            pass
    remaining = await get_working_requests_by_date(day)
    await render_screen(callback, "paypal",
        caption=(
            f"<b>✅ PayPal переданы в возвраты для проверки</b>\n\n"
            f"Дата: <b>{day}</b>\n"
            f"Забрано: <b>{recalled}</b>\n"
            f"Осталось в ожидании оплаты: <b>{len(remaining)}</b>"
        ),
        reply_markup=working_day_menu(day, remaining),
    )
    await callback.answer(f"Забрано PayPal: {recalled}", show_alert=True)

@router.callback_query(F.data.startswith("working_card:"))
async def working_card_handler(callback: CallbackQuery) -> None:
    if not is_admin(callback.from_user.id):
        await callback.answer("Нет доступа", show_alert=True)
        return
    _, request_id_raw, day = callback.data.split(":", 2)
    req = await get_request(int(request_id_raw))
    if req is None or req.status != "paypal_issued" or req.paypal_tag_id is None:
        await callback.answer("Заявка уже не находится в работе", show_alert=True)
        return
    tag = await get_paypal_tag(req.paypal_tag_id)
    user = await get_user(req.user_id)
    username = f"@{user.username}" if user and user.username else "—"
    active_for_tag = await get_active_requests_for_tag(req.paypal_tag_id)

    text = (
        f"<b>💳 PayPal в работе · заявка #{req.id}</b>\n\n"
        f"👤 Пользователь: <b>{username}</b>\n"
        f"🆔 Telegram ID: <code>{req.user_id}</code>\n"
        f"💳 PayPal: <code>{tag.tag if tag else '—'}</code>\n"
        f"{_admin_ges_line(req)}"
        f"💶 Сумма: <b>{req.amount} €</b>\n"
        f"🕒 Выдан: <b>{format_dt(req.processed_at or req.updated_at)}</b>\n"
        f"📌 Статус: <b>выдан</b>"
    )

    if len(active_for_tag) > 1:
        text += (
            f"\n\n⚠️ <b>ВНИМАНИЕ: этот PayPal выдан "
            f"{len(active_for_tag)} пользователям</b>"
        )
        for index, linked_req in enumerate(active_for_tag, start=1):
            current_mark = " ← эта карточка" if linked_req.id == req.id else ""
            text += (
                f"\n{index}. {linked_req._display_username}"
                f" · заявка #{linked_req.id}"
                f" · {linked_req.amount} €{current_mark}"
            )

    await render_screen(callback, "paypal",
        caption=text,
        reply_markup=working_card_menu(
            req.id,
            day,
            req.user_id,
            duplicate_count=len(active_for_tag),
        ),
    )
    await callback.answer()


@router.callback_query(F.data.startswith("duplicate_cancel_ask:"))
async def duplicate_cancel_ask_handler(callback: CallbackQuery) -> None:
    if not is_admin(callback.from_user.id):
        await callback.answer("Нет доступа", show_alert=True)
        return

    _, request_id_raw, day = callback.data.split(":", 2)
    req = await get_request(int(request_id_raw))
    if req is None or req.status != "paypal_issued" or req.paypal_tag_id is None:
        await callback.answer("Заявка уже не находится в работе", show_alert=True)
        return

    tag = await get_paypal_tag(req.paypal_tag_id)
    user = await get_user(req.user_id)
    username = f"@{user.username}" if user and user.username else str(req.user_id)
    duplicates = await get_active_requests_for_tag(req.paypal_tag_id)

    if len(duplicates) <= 1:
        await callback.answer("У этого PayPal больше нет дублей", show_alert=True)
        return

    await render_screen(callback, "paypal",
        caption=(
            "<b>⚠️ Отменить ошибочную выдачу?</b>\n\n"
            f"Пользователь: <b>{username}</b>\n"
            f"PayPal: <code>{tag.tag if tag else '—'}</code>\n"
            f"Сумма: <b>{req.amount} €</b>\n\n"
            "Будет отменена только эта заявка. "
            "Остальные пользователи с этим PayPal останутся в работе."
        ),
        reply_markup=duplicate_cancel_confirm_menu(req.id, day),
    )
    await callback.answer()


@router.callback_query(F.data.startswith("duplicate_cancel_confirm:"))
async def duplicate_cancel_confirm_handler(callback: CallbackQuery) -> None:
    if not is_admin(callback.from_user.id):
        await callback.answer("Нет доступа", show_alert=True)
        return

    _, request_id_raw, day = callback.data.split(":", 2)
    req, tag, remaining_count, reason = await cancel_duplicate_working_request(
        int(request_id_raw),
        callback.from_user.id,
    )
    if req is None:
        messages = {
            "not_active": "Заявка уже не находится в работе",
            "not_duplicate": "У этого PayPal больше нет дублей",
            "tag_not_found": "PayPal не найден",
        }
        await callback.answer(
            messages.get(reason, "Не удалось отменить выдачу"),
            show_alert=True,
        )
        return

    try:
        await callback.bot.send_message(
            req.user_id,
            "ℹ️ Администратор отменил ошибочно выданный вам PayPal.\n\n"
            f"PayPal: <code>{tag.tag if tag else '—'}</code>\n"
            "Больше не используйте его и не переводите на него деньги.",
            reply_markup=back_home(),
        )
    except Exception:
        pass

    if day == "search":
        await render_screen(
            callback,
            "paypal",
            (
                "<b>✅ Ошибочная выдача отменена</b>\n\n"
                f"Осталось активных выдач этого PayPal: <b>{remaining_count}</b>"
            ),
            working_dates_menu(await get_working_dates()),
        )
    else:
        remaining = await get_working_requests_by_date(day)
        await render_screen(callback, "paypal",
            caption=(
                "<b>✅ Ошибочная выдача отменена</b>\n\n"
                f"Осталось активных выдач этого PayPal: <b>{remaining_count}</b>\n"
                f"Заявок за {day}: <b>{len(remaining)}</b>"
            ),
            reply_markup=working_day_menu(day, remaining),
        )

    await callback.answer("Ошибочная выдача отменена")


@router.callback_query(F.data.startswith("working_money_received:"))
async def working_money_received_handler(callback: CallbackQuery) -> None:
    if not is_admin(callback.from_user.id):
        await callback.answer("Нет доступа", show_alert=True)
        return
    _, request_id_raw, day = callback.data.split(":", 2)
    req = await confirm_working_payment(int(request_id_raw), callback.from_user.id)
    if req is None:
        await callback.answer(
            "Не удалось подтвердить. Проверьте статус заявки и настройки процентов.",
            show_alert=True,
        )
        return
    tag = await get_paypal_tag(req.paypal_tag_id)
    user = await get_user(req.user_id)
    username = f"@{user.username}" if user and user.username else (user.full_name if user and user.full_name else str(req.user_id))
    balance = await get_user_balance(req.user_id)
    req._confirmation_notice_delivered = await _notify_confirmed_payment(callback.bot, req, photo=False)
    remaining = await get_working_requests_by_date(day) if day != "search" else []
    text = (
        "✅ <b>Оплата подтверждена, ожидает вывода</b>\n\n"
        f"👤 Пользователь: <b>{escape(username)}</b>\n"
        f"💳 PayPal: <code>{escape(tag.tag) if tag else '—'}</code>\n"
        f"{_admin_ges_line(req)}"
        f"💶 Получено: <b>{req.amount} €</b>\n"
        f"📊 Процент: <b>{req.payout_percent}%</b>\n"
        f"⏳ Начисление в ожидании: <b>{float(req.payout_amount or 0):.2f} USDT</b>\n"
        f"💼 Доступно пользователю: <b>{balance['available']:.2f} USDT</b>\n\n"
        "Платёж добавлен в список <b>«💸 Вывести с PayPal»</b>."
        f"{_confirmation_delivery_warning(req)}"
    )
    if day == "search":
        await render_screen(callback, "paypal", caption=text, reply_markup=working_search_results_menu([]))
    else:
        await render_screen(callback, "paypal", caption=text, reply_markup=working_day_menu(day, remaining))
    await callback.answer("Оплата подтверждена")


@router.callback_query(F.data.startswith("working_notify_ask:"))
async def working_notify_ask_handler(callback: CallbackQuery) -> None:
    if not is_admin(callback.from_user.id):
        await callback.answer("Нет доступа", show_alert=True)
        return
    _, request_id_raw, day = callback.data.split(":", 2)
    req = await get_request(int(request_id_raw))
    if req is None or req.status != "paypal_issued" or req.paypal_tag_id is None:
        await callback.answer("PayPal уже не находится в работе", show_alert=True)
        return
    tag = await get_paypal_tag(req.paypal_tag_id)
    await render_screen(callback, "paypal",
        caption=(
            "<b>⏳ Отправить индивидуальное предупреждение?</b>\n\n"
            f"PayPal: <code>{tag.tag if tag else '—'}</code>\n"
            f"Пользователь: <code>{req.user_id}</code>\n\n"
            "Пользователь получит сообщение, что PayPal будет забран через 30 минут."
        ),
        reply_markup=working_notify_confirm_menu(req.id, day),
    )
    await callback.answer()


@router.callback_query(F.data.startswith("working_notify_confirm:"))
async def working_notify_confirm_handler(callback: CallbackQuery) -> None:
    if not is_admin(callback.from_user.id):
        await callback.answer("Нет доступа", show_alert=True)
        return
    _, request_id_raw, day = callback.data.split(":", 2)
    request_id = int(request_id_raw)
    req = await mark_collection_notified(request_id)
    if req is None or req.paypal_tag_id is None:
        await callback.answer("PayPal уже не находится в работе", show_alert=True)
        return
    tag = await get_paypal_tag(req.paypal_tag_id)
    try:
        await callback.bot.send_message(
            req.user_id,
            f"⚠️ <b>Внимание!</b>\n\n"
            f"Через <b>30 минут</b> PayPal <code>{tag.tag if tag else '—'}</code> будет возвращён в базу, "
            "если вы не завершите оплату.\n\n"
            "Если вы уже оплатили — нажмите <b>«✅ Я оплатил»</b>.\n"
            "Если PayPal ещё нужен — нажмите <b>«🟢 Ещё нужен»</b>.\n"
            "Если PayPal больше не нужен — нажмите <b>«↩️ Вернуть PayPal»</b>.",
            reply_markup=collection_choice_menu(req.id),
        )
    except Exception:
        await callback.answer("Не удалось отправить уведомление", show_alert=True)
        return
    await render_screen(callback, "paypal",
        caption=(
            "<b>✅ Индивидуальное предупреждение отправлено</b>\n\n"
            f"PayPal: <code>{tag.tag if tag else '—'}</code>\n"
            f"Пользователь: <code>{req.user_id}</code>\n"
            "Срок: <b>30 минут</b>"
        ),
        reply_markup=working_card_menu(req.id, day, req.user_id),
    )
    await callback.answer("Пользователь уведомлён")


@router.callback_query(F.data.startswith("collect_return_ask:"))
async def collect_return_ask_handler(callback: CallbackQuery) -> None:
    request_id = int(callback.data.split(":")[1])
    req = await get_request(request_id)
    if req is None or req.user_id != callback.from_user.id or req.status != "paypal_issued":
        await callback.answer("PayPal уже обработан или недоступен", show_alert=True)
        return
    await callback.message.answer(
        "↩️ <b>Вернуть PayPal?</b>\n\n"
        "После подтверждения он попадёт в раздел <b>«Возвраты»</b> "
        "и будет проверен администратором.",
        reply_markup=collection_return_confirm_menu(request_id),
    )
    await callback.answer()


@router.callback_query(F.data.startswith("collect_return_cancel:"))
async def collect_return_cancel_handler(callback: CallbackQuery) -> None:
    await callback.message.edit_text("Действие отменено. PayPal остаётся у вас.")
    await callback.answer("Отменено")


@router.callback_query(F.data.startswith("collect_return_confirm:"))
async def collect_return_confirm_handler(callback: CallbackQuery) -> None:
    request_id = int(callback.data.split(":")[1])
    req, tag, return_item = await user_return_paypal_after_warning(
        request_id,
        callback.from_user.id,
    )
    if req is None or return_item is None:
        await callback.answer("PayPal уже обработан или недоступен", show_alert=True)
        return

    user = await get_user(callback.from_user.id)
    username = f"@{user.username}" if user and user.username else "без username"

    await callback.message.edit_text(
        f"✅ PayPal <code>{tag.tag if tag else '—'}</code> передан в раздел "
        "<b>«Возвраты»</b> для проверки администратором. "
        "Больше не переводите на него деньги."
    )

    for admin_id in settings.admin_ids:
        try:
            await callback.bot.send_message(
                admin_id,
                "↩️ <b>PayPal передан в возвраты после предупреждения</b>\n\n"
                f"👤 Пользователь: <b>{username}</b>\n"
                f"🆔 Telegram ID: <code>{req.user_id}</code>\n"
                f"💳 PayPal: <code>{tag.tag if tag else '—'}</code>\n"
                f"💶 Сумма: <b>{req.amount} €</b>\n\n"
                "PayPal не возвращён в свободную базу и ожидает проверки.",
                reply_markup=return_card_menu(return_item.id, req.user_id),
            )
        except Exception:
            pass

    await callback.answer("PayPal передан в возвраты")



@router.callback_query(F.data.startswith("working_recall_ask:"))
async def working_recall_ask_handler(callback: CallbackQuery) -> None:
    if not is_admin(callback.from_user.id):
        await callback.answer("Нет доступа", show_alert=True)
        return
    _, request_id_raw, action, day = callback.data.split(":", 3)
    labels = {
        "available": "забрать PayPal и передать его в возвраты для проверки",
        "gestoppt": "пометить PayPal как Gestop",
        "deleted": "удалить PayPal из активной базы",
    }
    await render_screen(callback, "paypal",
        caption=(
            f"<b>⚠️ Подтверждение</b>\n\n"
            f"Вы действительно хотите {labels[action]}?\n\n"
            "PayPal будет сразу отозван у пользователя."
        ),
        reply_markup=working_recall_confirm_menu(int(request_id_raw), action, day),
    )
    await callback.answer()


@router.callback_query(F.data.startswith("working_recall_confirm:"))
async def working_recall_confirm_handler(callback: CallbackQuery) -> None:
    if not is_admin(callback.from_user.id):
        await callback.answer("Нет доступа", show_alert=True)
        return
    _, request_id_raw, action, day = callback.data.split(":", 3)
    request_id = int(request_id_raw)
    if action == "available":
        source_req = await get_request(request_id)
        if source_req is None or source_req.status != "paypal_issued":
            await callback.answer("PayPal уже обработан или изменил статус", show_alert=True)
            return
        item = await create_paypal_return(
            request_id, source_req.user_id, "admin_recall", "Забрал администратор для проверки",
        )
        if item is None:
            await callback.answer("Не удалось передать PayPal в возвраты", show_alert=True)
            return
        req = source_req
        tag = await get_paypal_tag(source_req.paypal_tag_id)
    else:
        req, tag = await admin_recall_working_request(request_id, action, callback.from_user.id)
        if req is None:
            await callback.answer("PayPal уже обработан или изменил статус", show_alert=True)
            return
    if action == "gestoppt":
        user_notice = (
            f"🚫 <b>Gestop</b>\n\n"
            f"PayPal: <code>{tag.tag if tag else '—'}</code>\n"
            "Реквизиты больше не актуальны."
        )
    else:
        user_notice = (
            f"ℹ️ Администратор забрал PayPal "
            f"<code>{tag.tag if tag else '—'}</code>.\n\n"
            "Реквизиты больше не актуальны."
        )

    try:
        await callback.bot.send_message(
            req.user_id,
            user_notice,
            reply_markup=back_home(),
        )
    except Exception:
        pass
    reqs = await get_working_requests_by_date(day) if day != "search" else []
    await _attach_request_display(reqs)
    if day == "search":
        await render_screen(callback, "paypal",
            caption="✅ PayPal обработан. Выполните новый поиск или вернитесь к датам.",
            reply_markup=working_search_results_menu([]),
        )
    else:
        total = sum(r.amount for r in reqs)
        await render_screen(callback, "paypal",
            caption=f"<b>📅 PayPal в работе за {day}</b>\n\nКоличество: <b>{len(reqs)}</b>\nОбщая сумма: <b>{total} €</b>",
            reply_markup=working_day_menu(day, reqs),
        )
    await callback.answer("Готово")


@router.callback_query(F.data.startswith("working_delete_day_ask:"))
async def working_delete_day_ask_handler(callback: CallbackQuery) -> None:
    if not is_admin(callback.from_user.id):
        await callback.answer("Нет доступа", show_alert=True)
        return
    day = callback.data.split(":", 1)[1]
    reqs = await get_working_requests_by_date(day)
    await render_screen(callback, "paypal",
        caption=(
            f"<b>⚠️ Удалить все PayPal за {day}?</b>\n\n"
            f"Будет удалено: <b>{len(reqs)}</b>\n\n"
            "Удаляются только PayPal, которые всё ещё имеют статус «выдан». "
            "Заявки на проверке оплаты, выплате и завершённые операции не затрагиваются."
        ),
        reply_markup=working_delete_day_confirm_menu(day),
    )
    await callback.answer()


@router.callback_query(F.data.startswith("working_delete_day_confirm:"))
async def working_delete_day_confirm_handler(callback: CallbackQuery) -> None:
    if not is_admin(callback.from_user.id):
        await callback.answer("Нет доступа", show_alert=True)
        return
    day = callback.data.split(":", 1)[1]
    affected = await bulk_delete_working_day(day, callback.from_user.id)
    for user_id, paypal_tag in affected:
        try:
            await callback.bot.send_message(
                user_id,
                "ℹ️ Администратор отозвал и удалил выданный вам PayPal.\n\n"
                f"💳 <code>{paypal_tag}</code>\n\n"
                "Если вам нужен новый PayPal, создайте новую заявку.",
                reply_markup=back_home(),
            )
        except Exception:
            pass
    await render_screen(callback, "paypal",
        caption=f"✅ <b>Очистка за {day} завершена</b>\n\nУдалено PayPal: <b>{len(affected)}</b>",
        reply_markup=working_dates_menu(await get_working_dates()),
    )
    await callback.answer(f"Удалено: {len(affected)}", show_alert=True)


@router.callback_query(F.data.startswith("working_export:"))
async def working_export_handler(callback: CallbackQuery) -> None:
    if not is_admin(callback.from_user.id):
        await callback.answer("Нет доступа", show_alert=True)
        return
    day = callback.data.split(":", 1)[1]
    reqs = await get_working_requests_by_date(day)
    wb = Workbook()
    ws = wb.active
    ws.title = "PayPal в работе"
    ws.append(["Заявка", "PayPal", "Username", "Telegram ID", "Сумма EUR", "Дата выдачи", "Статус"])
    for req in reqs:
        tag = await get_paypal_tag(req.paypal_tag_id) if req.paypal_tag_id else None
        user = await get_user(req.user_id)
        ws.append([
            req.id,
            tag.tag if tag else "",
            f"@{user.username}" if user and user.username else "",
            req.user_id,
            req.amount,
            format_dt(tag.issued_at) if tag and tag.issued_at else "",
            "Выдан",
        ])
    for column in ws.columns:
        width = min(max(len(str(cell.value or "")) for cell in column) + 2, 35)
        ws.column_dimensions[column[0].column_letter].width = width
    buffer = BytesIO()
    wb.save(buffer)
    await callback.bot.send_document(
        callback.message.chat.id,
        document=BufferedInputFile(buffer.getvalue(), filename=f"paypal_working_{day}.xlsx"),
        caption=f"📄 PayPal в работе за {day}: {len(reqs)}",
    )
    await callback.answer("Экспорт готов")


@router.callback_query(F.data == "working_search")
async def working_search_start_handler(callback: CallbackQuery, state: FSMContext) -> None:
    if not is_admin(callback.from_user.id):
        await callback.answer("Нет доступа", show_alert=True)
        return
    await state.set_state(WorkingSearch.query)
    await render_screen(callback, "paypal",
        caption=(
            "<b>🔍 Поиск PayPal в работе</b>\n\n"
            "Введите PayPal, username, имя пользователя или Telegram ID."
        ),
        reply_markup=working_search_cancel_menu(),
    )
    await callback.answer()


@router.message(WorkingSearch.query)
async def working_search_query_handler(message: Message, state: FSMContext) -> None:
    if not is_admin(message.from_user.id):
        await state.clear()
        return
    query = (message.text or "").strip()
    rows = await search_working_requests(query)
    await state.clear()
    await message.answer_photo(
        photo=FSInputFile(BANNERS["paypal"]),
        caption=f"<b>🔍 Результаты поиска</b>\n\nЗапрос: <code>{escape(query)}</code>\nНайдено: <b>{len(rows)}</b>",
        reply_markup=working_search_results_menu(rows),
    )


@router.callback_query(F.data == "broadcast_start")
async def broadcast_start(callback: CallbackQuery, state: FSMContext) -> None:
    if not is_admin(callback.from_user.id):
        await callback.answer("Нет доступа", show_alert=True)
        return

    await callback.answer()
    await state.clear()
    await state.set_state(BroadcastForm.text)

    cancel_menu = InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="❌ Отмена",
                    callback_data="broadcast_cancel",
                )
            ]
        ]
    )

    await replace_photo_with_text(
        callback,
        "📣 <b>НОВАЯ РАССЫЛКА</b>\n\n"
        "Отправьте текст сообщения одним сообщением.",
        cancel_menu,
    )


@router.message(BroadcastForm.text)
async def broadcast_text(message: Message, state: FSMContext) -> None:
    if not is_admin(message.from_user.id): await state.clear(); return
    text_value=(message.html_text or message.text or '').strip()
    if not text_value: await message.answer("Введите текст сообщения."); return
    await state.update_data(broadcast_text=text_value); await state.set_state(BroadcastForm.photo)
    await message.answer("🖼 Прикрепите картинку или нажмите «Без картинки».", reply_markup=broadcast_photo_menu())


async def _broadcast_preview(message: Message, state: FSMContext):
    data=await state.get_data(); text_value=data.get('broadcast_text',''); photo=data.get('broadcast_photo')
    if photo: await message.answer_photo(photo, caption=text_value, reply_markup=broadcast_confirm_menu())
    else: await message.answer(text_value, reply_markup=broadcast_confirm_menu())


@router.message(BroadcastForm.photo, F.photo)
async def broadcast_photo(message: Message, state: FSMContext) -> None:
    await state.update_data(broadcast_photo=message.photo[-1].file_id); await _broadcast_preview(message,state)


@router.callback_query(F.data == "broadcast_no_photo")
async def broadcast_no_photo(callback: CallbackQuery, state: FSMContext) -> None:
    if not is_admin(callback.from_user.id):
        await callback.answer("Нет доступа", show_alert=True)
        return

    data = await state.get_data()
    if not data.get("broadcast_text"):
        await callback.answer(
            "Сначала создайте новую рассылку и отправьте текст",
            show_alert=True,
        )
        return

    await state.update_data(broadcast_photo=None)
    await _broadcast_preview(callback.message, state)
    await callback.answer()


@router.callback_query(F.data == "broadcast_send")
async def broadcast_send(callback: CallbackQuery, state: FSMContext) -> None:
    if not is_admin(callback.from_user.id): await callback.answer("Нет доступа", show_alert=True); return
    # Delivery to hundreds of recipients outlives Telegram's callback deadline.
    # The completion report below is a normal message, not a second callback.
    await callback.answer()
    data=await state.get_data(); ids=await list_approved_user_ids(); sent=failed=0
    for uid in ids:
        try:
            from app.i18n import original_message
            with original_message():
                if data.get('broadcast_photo'): await callback.bot.send_photo(uid, data['broadcast_photo'], caption=data.get('broadcast_text',''))
                else: await callback.bot.send_message(uid, data.get('broadcast_text',''))
            sent+=1
        except Exception: failed+=1
    await state.clear()
    has_image = bool(await get_app_setting("content_home_image", ""))
    await callback.message.answer(
        f"✅ Доставлено: <b>{sent}</b>\n❌ Не доставлено: <b>{failed}</b>",
        reply_markup=content_menu(has_image),
    )


@router.callback_query(F.data == "broadcast_cancel")
async def broadcast_cancel(callback: CallbackQuery, state: FSMContext) -> None:
    await state.clear()
    home_image = await get_app_setting("content_home_image", "")
    text = (
        "📣 <b>КОНТЕНТ И РАССЫЛКИ</b>\n\n"
        "Здесь можно создавать рассылки, менять основные тексты и картинку главного экрана без обновления кода.\n\n"
        "Подсказка: в приветствии можно использовать <code>{status}</code> — "
        "бот автоматически подставит статус работы."
    )
    await replace_photo_with_text(callback, text, content_menu(bool(home_image)))
    await callback.answer("Отменено")


@router.callback_query(F.data.startswith("admin_gs:"))
async def admin_gs_start(callback: CallbackQuery, state: FSMContext) -> None:
    if not is_admin(callback.from_user.id): await callback.answer("Нет доступа", show_alert=True); return
    request_id=int(callback.data.split(':')[1]); req=await get_request(request_id)
    if req is None or req.status != 'waiting_check': await callback.answer("Заявка недоступна", show_alert=True); return
    await state.set_state(GSForm.screenshot); await state.update_data(gs_request_id=request_id)
    await callback.message.answer("🚫 <b>GS (Goods & Services)</b>\n\nПрикрепите скриншот блокировки PayPal или пропустите.", reply_markup=gs_photo_menu(request_id)); await callback.answer()


async def _finish_gs(message_or_callback, state: FSMContext, screenshot: str | None):
    data = await state.get_data()
    request_id = int(data["gs_request_id"])
    admin_id = message_or_callback.from_user.id
    req = await mark_payment_gs(request_id, admin_id, screenshot)
    await state.clear()
    if req is None:
        return None

    tag = await get_paypal_tag(req.paypal_tag_id)
    notification = (
        "🚫 <b>GS (Goods & Services)</b>\n\n"
        f"PayPal: <code>{tag.tag if tag else '—'}</code>\n"
        "Реквизиты больше не актуальны."
    )

    try:
        if screenshot:
            await message_or_callback.bot.send_photo(
                chat_id=req.user_id,
                photo=screenshot,
                caption=notification,
                reply_markup=back_home(),
            )
        else:
            await message_or_callback.bot.send_message(
                chat_id=req.user_id,
                text=notification,
                reply_markup=back_home(),
            )
    except Exception as exc:
        # Не прерываем обработку GS, если пользователь заблокировал бота
        # или Telegram временно не доставил сообщение.
        print(f"Failed to deliver GS notification to user {req.user_id}: {exc}")

    return req


@router.message(GSForm.screenshot, F.photo)
async def admin_gs_photo(message: Message, state: FSMContext) -> None:
    req=await _finish_gs(message,state,message.photo[-1].file_id)
    await message.answer("🚫 PayPal перемещён в раздел GS." if req else "Заявка уже обработана.", reply_markup=payments_menu(await get_payment_counts()))


@router.callback_query(F.data.startswith("admin_gs_skip:"))
async def admin_gs_skip(callback: CallbackQuery, state: FSMContext) -> None:
    req=await _finish_gs(callback,state,None)
    await callback.message.answer("🚫 PayPal перемещён в раздел GS." if req else "Заявка уже обработана.", reply_markup=payments_menu(await get_payment_counts())); await callback.answer()

# ==================== v1.7.0 CRM ====================
@router.callback_query(F.data == "global_search")
async def global_search_start_handler(callback: CallbackQuery, state: FSMContext) -> None:
    if not is_admin(callback.from_user.id):
        await callback.answer("Нет доступа", show_alert=True); return
    await state.clear()
    await state.set_state(GlobalSearchForm.query)
    await replace_photo_with_text(
        callback,
        "🔍 <b>Глобальный поиск</b>\n\nВведите PayPal-тег, @username, имя, Telegram ID, номер заявки или сумму:",
        global_search_cancel_menu(),
    )
    await callback.answer()


@router.message(GlobalSearchForm.query)
async def global_search_query_handler(message: Message, state: FSMContext) -> None:
    if not is_admin(message.from_user.id): return
    query = (message.text or "").strip()
    results = await global_admin_search(query)
    await state.clear()
    total = sum(len(v) for v in results.values())
    text = f"🔍 <b>Результаты поиска</b>\n\nЗапрос: <code>{escape(query)}</code>\nНайдено: <b>{total}</b>"
    if not total:
        text += "\n\nСовпадений нет."
    await message.answer(text, reply_markup=global_search_results_menu(results))


@router.callback_query(F.data.startswith("crm_user:"))
async def crm_user_card_handler(callback: CallbackQuery, state: FSMContext = None) -> None:
    if not is_admin(callback.from_user.id):
        await callback.answer("Нет доступа", show_alert=True); return
    user_id = int(callback.data.split(":")[1])
    if state is not None:
        await state.clear()
    user = await get_user(user_id)
    if not user:
        await callback.answer("Пользователь не найден", show_alert=True); return
    stats = await get_user_crm_stats(user_id)
    limit_info = await get_user_paypal_work_limit_status(user_id)
    username = f"@{escape(user.username)}" if user.username else "—"
    text = (
        "━━━━━━━━━━━━━━\n"
        "👤 <b>Карточка пользователя</b>\n\n"
        f"Username: <b>{username}</b>\n"
        f"Имя: <b>{escape(user.full_name or '—')}</b>\n"
        f"Telegram ID: <code>{user.id}</code>\n"
        f"Статус: <b>{user.status}</b>\n\n"
        "📊 <b>Статистика</b>\n"
        f"Получено PayPal: <b>{stats['received']}</b>\n"
        f"Успешных оплат: <b>{stats['successful']}</b>\n"
        f"Возвратов: <b>{stats['returned']}</b>\n"
        f"GS: <b>{stats['gs']}</b>\n"
        f"Активных заявок: <b>{stats['active']}</b>\n"
        f"Общая сумма: <b>{stats['total_amount']:.2f} €</b>\n\n"
        + (
            f"🎚 Лимит PayPal в работе: <b>{limit_info['limit']}</b>\n"
            f"📦 Занято слотов: <b>{limit_info['used']}/{limit_info['limit']}</b>\n"
            if limit_info["limit"] is not None
            else
            f"🎚 Лимит PayPal в работе: <b>не установлен</b>\n"
            f"📦 Занято слотов: <b>{limit_info['used']}</b>\n"
        )
        + "━━━━━━━━━━━━━━"
    )
    await replace_photo_with_text(callback, text, crm_user_menu(user.id, user.status))
    await callback.answer()


@router.callback_query(F.data.startswith("crm_user_paypals:"))
async def crm_user_paypals_handler(callback: CallbackQuery) -> None:
    if not is_admin(callback.from_user.id):
        await callback.answer("Нет доступа", show_alert=True); return
    user_id = int(callback.data.split(":")[1])
    user = await get_user(user_id)
    if user is None:
        await callback.answer("Пользователь не найден", show_alert=True); return
    reqs = await get_user_requests(user_id)
    lines = [f"💳 <b>PayPal пользователя</b> · ID <code>{user_id}</code>", ""]
    for req in reqs[:25]:
        tag = await get_paypal_tag(req.paypal_tag_id) if req.paypal_tag_id else None
        lines.append(f"#{req.id} · {req.amount} € · {escape(tag.tag) if tag else 'без PayPal'} · {req.status}")
    if len(lines) == 2: lines.append("Записей нет.")
    await replace_photo_with_text(callback, "\n".join(lines), crm_user_menu(user_id, user.status))
    await callback.answer()



def _dt_admin_identity(item: dict) -> str | None:
    if item["user_id"] is None:
        return None
    if item.get("username"):
        return f"@{escape(item['username'])}"
    if item.get("full_name"):
        return escape(item["full_name"])
    return f"ID {item['user_id']}"


@router.callback_query(F.data == "dt_payments_admin")
async def dt_payments_admin_handler(callback: CallbackQuery, state: FSMContext) -> None:
    if not is_admin(callback.from_user.id):
        await callback.answer("Нет доступа", show_alert=True)
        return

    await state.clear()
    today = await get_dt_payments_ranking("day", limit=10)
    feed = await get_dt_payments_feed(12)

    lines = [
        "💸 <b>DT Payments · АДМИН</b>",
        "",
        f"💶 Оборот сегодня: <b>{today['turnover']:.0f} €</b>",
        f"✅ Подтверждённых оплат: <b>{today['payments']}</b>",
        f"👥 Участников: <b>{today['participants']}</b>",
        "",
        "📡 <b>ПОСЛЕДНИЕ ОПЛАТЫ</b>",
    ]

    if not feed:
        lines.append("Подтверждённых оплат пока нет.")
    else:
        for item in feed:
            details = [f"🟢 <b>{escape(item['tag'])}</b>"]
            identity = _dt_admin_identity(item)
            if identity:
                details.append(identity)
            details.append(f"<b>{item['amount']} €</b>")
            if item["feed_at"]:
                details.append(_dt_payments_feed_time(item["feed_at"]))
            if item["request_id"] is not None:
                details.append(f"#{item['request_id']}")
            lines.append(" · ".join(details))

    lines.extend([
        "",
        "В пользовательской версии реальные Telegram-данные скрыты.",
        f"🕒 Обновлено: {datetime.now(MOSCOW_TZ).strftime('%H:%M:%S')} МСК",
    ])

    await replace_photo_with_text(
        callback,
        "\n".join(lines),
        dt_payments_admin_menu(),
    )
    await callback.answer("DT Payments обновлён")


@router.callback_query(F.data == "dt_channel")
@router.callback_query(F.data == "dt_channel_off")
async def dt_channel_panel(callback: CallbackQuery, state: FSMContext) -> None:
    if not is_admin(callback.from_user.id):
        await callback.answer("Нет доступа", show_alert=True)
        return
    await state.clear()
    if callback.data == "dt_channel_off":
        await dt_payments_channel.set_channel(None)
    channel_id = await get_app_setting(DT_PAYMENTS_CHANNEL)
    counts = await dt_payments_channel.channel_counts()
    enabled = f"Подключён канал <code>{escape(channel_id)}</code>" if channel_id else "Публикации выключены"
    await replace_photo_with_text(
        callback,
        "📣 <b>Канал DT Payments</b>\n\n"
        f"{enabled}\n\n"
        "После подключения новые подтверждённые оплаты появятся в канале. "
        "В посте видны сумма и анонимный DT-тег.\n\n"
        f"Опубликовано: <b>{counts.get('posted', 0) + counts.get('refunded', 0) + counts.get('refund_failed', 0)}</b>\n"
        f"Ожидают публикации: <b>{counts.get('pending', 0) + counts.get('sending', 0)}</b>\n"
        f"Ошибок публикации или правки: <b>{counts.get('failed', 0) + counts.get('refund_failed', 0)}</b>",
        dt_payments_channel_menu(bool(channel_id)),
    )
    await callback.answer()


@router.callback_query(F.data == "dt_channel_preview")
async def dt_channel_preview(callback: CallbackQuery, state: FSMContext) -> None:
    if not is_admin(callback.from_user.id):
        await callback.answer("Нет доступа", show_alert=True)
        return
    await state.clear()
    enabled = bool(await get_app_setting(DT_PAYMENTS_CHANNEL))
    caption = dt_payments_channel.payment_caption(150, "anonim-48271")
    await callback.bot.send_photo(
        callback.message.chat.id, FSInputFile(dt_payments_channel.BANNER),
        caption=f"<i>Пример поста</i>\n\n{caption}", reply_markup=dt_payments_channel_menu(enabled),
    )
    await callback.answer()


def _dt_channel_back():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="⬅️ К настройкам канала", callback_data="dt_channel")]
    ])


@router.callback_query(F.data == "dt_channel_edit")
async def dt_channel_edit(callback: CallbackQuery, state: FSMContext) -> None:
    if not is_admin(callback.from_user.id):
        await callback.answer("Нет доступа", show_alert=True)
        return
    await state.set_state(DTPaymentsChannelForm.channel)
    await replace_photo_with_text(
        callback,
        "🔗 <b>Подключить канал DT Payments</b>\n\n"
        "Добавьте бота в канал администратором с правами на публикацию и редактирование сообщений.\n\n"
        "Пришлите @username канала или его числовой ID вида <code>-100…</code>. "
        "Публикации новых подтверждённых оплат начнутся после успешного подключения.",
        _dt_channel_back(),
    )
    await callback.answer()


@router.message(DTPaymentsChannelForm.channel)
async def dt_channel_save(message: Message, state: FSMContext) -> None:
    if not is_admin(message.from_user.id):
        await state.clear()
        return
    raw = (message.text or "").strip()
    if re.fullmatch(r"-100[0-9]{1,15}", raw):
        target = int(raw)
    elif re.fullmatch(r"@[A-Za-z][A-Za-z0-9_]{3,31}", raw):
        target = raw
    else:
        await message.answer("Пришлите @username канала или его ID вида -100…", reply_markup=_dt_channel_back())
        return

    try:
        chat = await message.bot.get_chat(target, request_timeout=10)
        member = await message.bot.get_chat_member(chat.id, message.bot.id, request_timeout=10)
    except (TelegramAPIError, asyncio.TimeoutError):
        await message.answer("Канал недоступен. Проверьте его ID и права бота.", reply_markup=_dt_channel_back())
        return
    if chat.type != "channel" or not isinstance(member, ChatMemberAdministrator) or not (
        member.can_post_messages and member.can_edit_messages
    ):
        await message.answer("Укажите канал, где бот может публиковать и редактировать сообщения.",
                             reply_markup=_dt_channel_back())
        return
    await dt_payments_channel.set_channel(chat.id)
    await state.clear()
    await message.answer(
        f"✅ Подключён канал <b>{escape(chat.title or str(chat.id))}</b>. "
        "Новые подтверждённые оплаты будут публиковаться автоматически.",
        reply_markup=dt_payments_channel_menu(True),
    )


@router.callback_query(F.data.startswith("dt_payments_admin_top:"))
async def dt_payments_admin_top_handler(callback: CallbackQuery) -> None:
    if not is_admin(callback.from_user.id):
        await callback.answer("Нет доступа", show_alert=True)
        return

    period = callback.data.split(":", 1)[1]
    if period not in {"day", "week", "all"}:
        period = "day"

    ranking = await get_dt_payments_ranking(period, limit=20)

    lines = [
        "💸 <b>DT Payments · АДМИН</b>",
        "",
        f"<b>{_dt_payments_period_title(period)}</b>",
        f"💶 Оборот: <b>{ranking['turnover']:.0f} €</b>",
        f"✅ Оплат: <b>{ranking['payments']}</b>",
        f"👥 Участников: <b>{ranking['participants']}</b>",
        "",
    ]

    if not ranking["top"]:
        lines.append("Данных за этот период нет.")
    else:
        for item in ranking["top"]:
            identity = _dt_admin_identity(item)
            identity_part = f"{identity} · " if identity else ""
            lines.append(
                f"{_dt_payments_medal(item['rank'])} "
                f"<b>{escape(item['tag'])}</b> · {identity_part}"
                f"<b>{item['turnover']:.0f} €</b> · "
                f"{item['payments']} оплат"
            )

    await replace_photo_with_text(
        callback,
        "\n".join(lines),
        dt_payments_admin_menu(),
    )
    await callback.answer()


@router.callback_query(F.data == "statistics_menu")
async def statistics_menu_handler(callback: CallbackQuery) -> None:
    if not is_admin(callback.from_user.id):
        await callback.answer("Нет доступа", show_alert=True); return
    await replace_photo_with_text(
        callback,
        "📈 <b>Расширенная статистика</b>\n\nВыберите период:",
        statistics_period_menu(),
    )
    await callback.answer()


@router.callback_query(F.data.startswith("stats_period:"))
async def statistics_period_handler(callback: CallbackQuery) -> None:
    if not is_admin(callback.from_user.id):
        await callback.answer("Нет доступа", show_alert=True); return
    period = callback.data.split(":")[1]
    data = await get_period_statistics(period)
    labels = {"today":"Сегодня", "yesterday":"Вчера", "7d":"7 дней", "30d":"30 дней", "all":"Всё время"}
    text = (
        f"📈 <b>Статистика · {labels.get(period, period)}</b>\n\n"
        f"📥 Заявок: <b>{data['requests']}</b>\n"
        f"💳 Выдано PayPal: <b>{data['issued']}</b>\n"
        f"✅ Успешных оплат: <b>{data['successful']}</b>\n"
        f"↩️ Возвратов: <b>{data['returns']}</b>\n"
        f"🚫 GS: <b>{data['gs']}</b>\n"
        f"💶 Оборот: <b>{data['turnover']:.2f} €</b>\n"
        f"💸 Выплаты: <b>{data['payout']:.2f} €</b>\n"
        f"👥 Активных пользователей: <b>{data['active_users']}</b>"
    )
    await callback.message.edit_text(text, reply_markup=statistics_period_menu())
    await callback.answer()


@router.callback_query(F.data.startswith("quick_notify_menu:"))
async def quick_notify_menu_handler(callback: CallbackQuery) -> None:
    if not is_admin(callback.from_user.id):
        await callback.answer("Нет доступа", show_alert=True); return
    _, request_id, day = callback.data.split(":", 2)
    await render_screen(callback, "paypal",
        caption="📣 <b>Индивидуальное уведомление</b>\n\nВыберите готовое сообщение или напишите своё.",
        reply_markup=quick_notify_menu(int(request_id), day),
    )
    await callback.answer()


@router.callback_query(F.data.startswith("quick_notify:"))
async def quick_notify_send_handler(callback: CallbackQuery) -> None:
    if not is_admin(callback.from_user.id):
        await callback.answer("Нет доступа", show_alert=True); return
    _, request_id_raw, kind, day = callback.data.split(":", 3)
    req = await get_request(int(request_id_raw))
    if not req or req.status != "paypal_issued":
        await callback.answer("PayPal уже не в работе", show_alert=True); return
    tag = await get_paypal_tag(req.paypal_tag_id) if req.paypal_tag_id else None
    tag_text = tag.tag if tag else "этот PayPal"
    messages = {
        "friends": f"⚠️ Оплачивайте на <code>{tag_text}</code> только через <b>Friends & Family</b>.",
        "checking": f"🔍 Платёж на <code>{tag_text}</code> находится на проверке. Пожалуйста, ожидайте.",
        "received": f"✅ Деньги на <code>{tag_text}</code> поступили. Спасибо!",
    }
    try:
        await callback.bot.send_message(req.user_id, messages[kind])
    except Exception:
        await callback.answer("Не удалось отправить", show_alert=True); return
    await callback.answer("Уведомление отправлено", show_alert=True)


@router.callback_query(F.data.startswith("quick_notify_custom:"))
async def quick_notify_custom_start(callback: CallbackQuery, state: FSMContext) -> None:
    if not is_admin(callback.from_user.id):
        await callback.answer("Нет доступа", show_alert=True); return
    _, request_id, day = callback.data.split(":", 2)
    await state.set_state(QuickNotifyForm.text)
    await state.update_data(request_id=int(request_id), day=day)
    await callback.message.answer("✍️ Введите сообщение для этого пользователя:")
    await callback.answer()


@router.message(QuickNotifyForm.text)
async def quick_notify_custom_send(message: Message, state: FSMContext) -> None:
    if not is_admin(message.from_user.id): return
    data = await state.get_data()
    req = await get_request(data["request_id"])
    if not req or req.status != "paypal_issued":
        await state.clear(); await message.answer("PayPal уже не находится в работе."); return
    try:
        await message.bot.send_message(req.user_id, message.text or "")
        await message.answer("✅ Индивидуальное сообщение отправлено.")
    except Exception:
        await message.answer("❌ Не удалось отправить сообщение.")
    await state.clear()


# ==================== v2.2: БАЛАНС И РУЧНЫЕ ВЫПЛАТЫ ====================

@router.callback_query(F.data.in_({"wallet", "my_balance"}))
async def wallet_handler(callback: CallbackQuery) -> None:
    if not await has_access(callback):
        return
    data = await get_user_balance(callback.from_user.id)
    provider = "🤖 CryptoBot" if data["method"] == "cryptobot" else "🚀 xRocket"
    last_text = "пока не было"
    if data["last"] is not None:
        last_text = f"{float(data['last'].total_amount):.2f} USDT · {format_dt(data['last'].created_at)}"
    text = (
        "💰 <b>КОШЕЛЁК</b>\n\n"
        f"💵 Доступно к выплате: <b>{data['available']:.2f} USDT</b>\n"
        f"⏳ Ожидает вывода с PayPal: <b>{data['held']:.2f} USDT</b>\n"
        f"💸 Способ получения: <b>{provider}</b>\n"
        f"✅ Выплачено всего: <b>{data['paid']:.2f} USDT</b>\n"
        f"📦 Количество выплат: <b>{data['count_paid']}</b>\n"
        f"📅 Последняя выплата: <b>{last_text}</b>"
    )
    if data["wheel_next_bonus"]:
        text += (f"\n\n🎮 Игры DT: <b>+{data['wheel_next_bonus']}%</b> к следующей подтверждённой оплате. "
                 f"Бонусов в очереди: <b>{data['wheel_bonus_count']}</b>.")
    await render_screen(callback, "profile", text, wallet_menu())
    await callback.answer()


@router.callback_query(F.data == "payout_method")
async def payout_method_handler(callback: CallbackQuery) -> None:
    if not await has_access(callback):
        return
    current = await get_user_payout_method(callback.from_user.id)
    provider = "🤖 CryptoBot" if current == "cryptobot" else "🚀 xRocket"
    await render_screen(
        callback, "profile",
        "💸 <b>СПОСОБ ПОЛУЧЕНИЯ ВЫПЛАТ</b>\n\n"
        f"Текущий способ: <b>{provider}</b>\n\n"
        "Вы можете изменить его в любой момент. Новый выбор применяется ко всем будущим выплатам.",
        payout_method_wallet_menu(current),
    )
    await callback.answer()


@router.callback_query(F.data.startswith("set_payout_method:"))
async def set_payout_method_handler(callback: CallbackQuery) -> None:
    if not await has_access(callback):
        return
    method = callback.data.split(":", 1)[1]
    if not await set_user_payout_method(callback.from_user.id, method):
        await callback.answer("Не удалось изменить способ", show_alert=True)
        return
    provider = "🤖 CryptoBot" if method == "cryptobot" else "🚀 xRocket"
    await render_screen(
        callback, "profile",
        "✅ <b>Способ выплаты изменён</b>\n\n"
        f"Все последующие выплаты будут отправляться через: <b>{provider}</b>",
        payout_method_wallet_menu(method),
    )
    await callback.answer("Сохранено")


@router.callback_query(F.data.startswith("payout_history:"))
async def payout_history_handler(callback: CallbackQuery) -> None:
    if not await has_access(callback):
        return
    offset = int(callback.data.split(":", 1)[1])
    page_size = 10
    rows = await list_manual_payouts(callback.from_user.id, limit=page_size + 1, offset=offset)
    has_next = len(rows) > page_size
    rows = rows[:page_size]
    for payout in rows:
        local_created = as_moscow(payout.created_at)
        payout._display_date = (
            local_created.strftime("%d.%m.%Y")
            if local_created
            else "—"
        )
    text = "💸 <b>ИСТОРИЯ ВЫПЛАТ</b>\n\n"
    text += "Все отправленные вам выплаты и чеки сохраняются здесь." if rows else "У вас пока нет выплат."
    await render_screen(callback, "profile", text, payout_history_menu(rows, offset, has_next, page_size))
    await callback.answer()


@router.callback_query(F.data.startswith("payout_history_card:"))
async def payout_history_card_handler(callback: CallbackQuery) -> None:
    if not await has_access(callback):
        return
    payout_id = int(callback.data.split(":", 1)[1])
    payout = await get_manual_payout(payout_id)
    if payout is None or payout.user_id != callback.from_user.id:
        await callback.answer("Выплата не найдена", show_alert=True)
        return
    provider = "🤖 CryptoBot" if payout.provider == "cryptobot" else "🚀 xRocket"
    text = (
        f"💸 <b>ВЫПЛАТА #{payout.id}</b>\n\n"
        f"💰 Сумма: <b>{float(payout.total_amount):.2f} USDT</b>\n"
        f"💳 Способ: <b>{provider}</b>\n"
        f"📅 Дата: <b>{format_dt(payout.created_at)}</b>\n"
        f"✅ Статус: <b>Выплачено</b>"
    )
    await render_screen(callback, "profile", text, payout_history_card_menu(payout.id))
    await callback.answer()


@router.callback_query(F.data.startswith("payout_receipt:"))
async def payout_receipt_handler(callback: CallbackQuery) -> None:
    if not await has_access(callback):
        return
    payout_id = int(callback.data.split(":", 1)[1])
    payout = await get_manual_payout(payout_id)
    if payout is None or payout.user_id != callback.from_user.id or not payout.source_message_id:
        await callback.answer("Чек недоступен", show_alert=True)
        return
    try:
        await callback.bot.copy_message(
            chat_id=callback.from_user.id,
            from_chat_id=payout.admin_id,
            message_id=payout.source_message_id,
        )
        await callback.answer("Чек отправлен повторно", show_alert=True)
    except Exception:
        await callback.answer("Не удалось открыть чек. Обратитесь в поддержку.", show_alert=True)


@router.callback_query(F.data.startswith("payouts_v22"))
async def payouts_v22_handler(callback: CallbackQuery) -> None:
    if not is_admin(callback.from_user.id):
        await callback.answer("Нет доступа", show_alert=True); return
    parts = callback.data.split(":")
    offset = int(parts[1]) if len(parts) > 1 else 0
    rows, has_next = await list_users_with_available_balance(offset=offset, limit=10)
    totals = await get_payout_dashboard_counts()
    text = (
        "💼 <b>ЦЕНТР ВЫПЛАТ</b>\n\n"
        f"👥 Нужно выплатить: <b>{totals['users']}</b> пользователям\n"
        f"💰 Общий баланс: <b>{totals['total']:.2f} USDT</b>\n\n"
        f"🤖 К выплате через CryptoBot: <b>{totals['cryptobot_total']:.2f} USDT</b>\n"
        f"🚀 К выплате через xRocket: <b>{totals['xrocket_total']:.2f} USDT</b>\n\n"
        f"✅ Выплат создано: <b>{totals['paid_count']}</b>\n"
        f"💵 Выплачено всего: <b>{totals['paid_total']:.2f} USDT</b>\n\n"
        "Выберите пользователя. Все его доступные начисления будут объединены в один чек."
    )
    await replace_photo_with_text(callback, text, payouts_users_menu(rows, offset, has_next))
    await callback.answer()


@router.callback_query(F.data.startswith("payout_user:"))
async def payout_user_handler(callback: CallbackQuery, state: FSMContext) -> None:
    if not is_admin(callback.from_user.id):
        await callback.answer("Нет доступа", show_alert=True); return
    await state.clear()
    user_id = int(callback.data.split(":")[1])
    data = await get_payout_user_details(user_id)
    if data is None:
        await callback.answer("Пользователь не найден", show_alert=True); return
    user = data["user"]
    name = f"@{user.username}" if user.username else (user.full_name or str(user.id))
    provider = "🤖 CryptoBot" if data["method"] == "cryptobot" else "🚀 xRocket"
    lines = [
        "👤 <b>ВЫПЛАТА ПОЛЬЗОВАТЕЛЮ</b>", "",
        f"Пользователь: <b>{escape(name)}</b>", f"ID: <code>{user.id}</code>",
        f"Способ: <b>{provider}</b>", "",
        f"💰 Общий баланс: <b>{data['total']:.2f} USDT</b>",
        f"🧾 Включено начислений: <b>{len(data['entries'])}</b>",
    ]
    if data["entries"]:
        lines.extend(["", "<b>Начисления:</b>"])
        for e in data["entries"][:15]:
            label = f"Заявка #{e.request_id}" if e.request_id else f"DT Колесо · приз #{e.wheel_spin_id}"
            lines.append(f"• {label} · {float(e.amount):.2f} USDT")
    await replace_photo_with_text(callback, "\n".join(lines), payout_user_menu(user_id, data["total"] > 0))
    await callback.answer()


@router.callback_query(F.data.startswith("manual_payout_start:"))
async def manual_payout_start_handler(callback: CallbackQuery, state: FSMContext) -> None:
    if not is_admin(callback.from_user.id):
        await callback.answer("Нет доступа", show_alert=True); return
    user_id = int(callback.data.split(":")[1])
    data = await get_payout_user_details(user_id)
    if data is None or data["total"] <= 0:
        await callback.answer("У пользователя нет доступного баланса", show_alert=True); return
    provider = "CryptoBot" if data["method"] == "cryptobot" else "xRocket"
    await state.set_state(ManualPayoutForm.check)
    await state.update_data(
        payout_user_id=user_id,
        payout_entries=payout_entries_snapshot(data["entries"]),
        payout_provider=data["method"],
    )
    await replace_photo_with_text(
        callback,
        "💸 <b>РУЧНАЯ ВЫПЛАТА</b>\n\n"
        f"Сумма: <b>{data['total']:.2f} USDT</b>\n"
        f"Способ: <b>{provider}</b>\n\n"
        f"Создайте общий чек на всю сумму в {provider} и пришлите его следующим сообщением. "
        "Можно отправить ссылку, текст, пересланное сообщение или изображение.\n\n"
        "После успешной отправки чека включённые в него начисления перейдут в «Выплачено».",
        manual_payout_cancel_menu(user_id),
    )
    await callback.answer()


@router.message(ManualPayoutForm.check)
async def manual_payout_check_handler(message: Message, state: FSMContext) -> None:
    if not is_admin(message.from_user.id):
        return
    state_data = await state.get_data()
    user_id = int(state_data.get("payout_user_id", 0))
    if "payout_entries" not in state_data or "payout_provider" not in state_data:
        await state.clear()
        await message.answer("Откройте выплату заново, чтобы проверить актуальные начисления.")
        return
    async def deliver_receipt():
        from app.i18n import original_message
        with original_message():
            return await message.send_copy(chat_id=user_id)

    try:
        payout = await complete_manual_payout(
            user_id, message.from_user.id, message.message_id,
            expected_entries=state_data["payout_entries"],
            expected_provider=state_data["payout_provider"],
            deliver_check=deliver_receipt,
        )
    except Exception:
        await state.clear()
        await message.answer("❌ Не удалось завершить выплату. Проверьте доставку чека и баланс перед повторной отправкой.")
        return
    if payout is None:
        await state.clear()
        await message.answer(
            "❌ Начисления или способ выплаты изменились. Чек не отправлен. "
            "Откройте выплату заново и подготовьте чек на актуальную сумму.",
            reply_markup=manual_payout_cancel_menu(user_id),
        )
        return
    provider = "CryptoBot" if payout.provider == "cryptobot" else "xRocket"
    try:
        await message.bot.send_message(
            user_id,
            "✅ <b>ВЫПЛАТА ВЫПОЛНЕНА</b>\n\n"
            f"Сумма: <b>{float(payout.total_amount):.2f} USDT</b>\n"
            f"Способ: <b>{provider}</b>\n\n"
            "Чек отправлен сообщением выше. В него включены начисления, выбранные при подготовке выплаты.",
            reply_markup=back_home(),
        )
    except Exception:
        pass
    await state.clear()
    await message.answer(
        "✅ <b>Выплата завершена</b>\n\n"
        f"Пользователь ID: <code>{user_id}</code>\n"
        f"Сумма: <b>{float(payout.total_amount):.2f} USDT</b>\n"
        f"Способ: <b>{provider}</b>\n\n"
        "Начисления из чека списаны. Связанные заявки перенесены в категорию «Выплачено»."
    )


async def show_wheel_admin(callback):
    from app import wheel
    data = await wheel.state(callback.from_user.id, admin=True)
    stats = data["statistics"]
    status = "ВКЛЮЧЕНА" if data["enabled"] else "ВЫКЛЮЧЕНА"
    text = (
        f"🎡 <b>ИГРЫ DT · {status}</b>\n\n"
        "1 € = 1 балл. Трос — 100 баллов, колесо — 150. Учитываются оплаты, подтверждённые во время акции. "
        "Прогресс начисляется после вывода с PayPal. Старые подтверждения не участвуют.\n\n"
        "При паузе новые игры закрыты. Начатый забег можно завершить. "
        "Уже участвующие оплаты засчитываются после вывода; баллы и бонусы сохраняются.\n\n"
        "Трос даёт один бонус +1%, +3%, +7% или +12%. Бонусы обеих игр идут по одному на оплату. "
        "Денежные призы: 20 и 500 USDT, через обычный центр выплат.\n"
        f"Главный приз: {'разыгран' if data['jackpot_claimed'] else '1 × 500 $ доступен'}.\n\n"
        f"Участников: <b>{stats['participants']}</b> · Вращений: <b>{stats['spins']}</b>\n"
        f"Начислено денежных призов: <b>{stats['cash']} USDT</b>"
    )
    rows = [[InlineKeyboardButton(
        text="⏹ Выключить акцию" if data["enabled"] else "▶️ Включить акцию",
        callback_data=f"wheel_toggle:{0 if data['enabled'] else 1}:{data['revision']}")]]
    if data["enabled"]:
        rows.append([InlineKeyboardButton(text="🎡 Открыть колесо", callback_data="wheel")])
    rows.extend([[InlineKeyboardButton(text="🔄 Обновить", callback_data="wheel_admin")],
                 [InlineKeyboardButton(text="⬅️ В админ-панель", callback_data="admin_home")]])
    await render_screen(callback, "admin", text, InlineKeyboardMarkup(inline_keyboard=rows))


@router.callback_query(F.data == "wheel_admin")
async def wheel_admin_handler(callback: CallbackQuery, state: FSMContext):
    if not is_admin(callback.from_user.id):
        await callback.answer("Нет доступа", show_alert=True)
        return
    await state.clear()
    await show_wheel_admin(callback)
    await callback.answer()


@router.callback_query(F.data.startswith("wheel_toggle:"))
async def wheel_toggle_handler(callback: CallbackQuery, state: FSMContext):
    if not is_admin(callback.from_user.id):
        await callback.answer("Нет доступа", show_alert=True)
        return
    from app import wheel
    try:
        _, enabled, revision = callback.data.split(":")
        if enabled not in {"0", "1"}:
            raise ValueError()
        result = await wheel.set_enabled(enabled == "1", callback.from_user.id, int(revision))
    except ValueError:
        await callback.answer("Обновите экран", show_alert=True)
        return
    await state.clear()
    await show_wheel_admin(callback)
    await callback.answer("Экран устарел. Проверьте состояние акции." if result == "stale" else "Состояние акции сохранено")


@router.callback_query(F.data == "wheel")
async def wheel_home_handler(callback: CallbackQuery, state: FSMContext):
    if not await has_access(callback):
        await callback.answer("Нет доступа", show_alert=True)
        return
    from app import wheel
    data = await wheel.summary(callback.from_user.id)
    await state.clear()
    text = (f"🎡 <b>DT КОЛЕСО</b>\n\nОбщий баланс: {data.get('balance', 0)} баллов. "
            "Откройте игры в Mini App." if data["enabled"] else
            "🎡 Акция сейчас выключена. Заработанные бонусы сохранены.")
    await render_screen(callback, "home", text, main_menu())
    await callback.answer()
