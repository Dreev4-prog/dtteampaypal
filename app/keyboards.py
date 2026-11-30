from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup, WebAppInfo
from datetime import datetime
from app.ui import withdrawal_wait_text


def user_identity_label(user) -> str:
    name = f"@{user.username}" if user.username else (getattr(user, "full_name", None) or "Без username")
    name = " ".join(name.split())
    if len(name) > 36:
        name = name[:35] + "…"
    return f"{name} · ID {user.id}"


def main_menu() -> InlineKeyboardMarkup:
    from app.config import settings
    rows = [
        [InlineKeyboardButton(text="💳 Получить PayPal", callback_data="paypal_request")],
        [InlineKeyboardButton(text="📂 Мои PayPal", callback_data="my_paypals"),
         InlineKeyboardButton(text="💰 Кошелёк", callback_data="wallet")],
        [InlineKeyboardButton(text="🏆 DT Payments", callback_data="dt_payments"),
         InlineKeyboardButton(text="👤 Кабинет", callback_data="profile")],
        [InlineKeyboardButton(text="🛟 Поддержка", callback_data="support")],
    ]
    rows.insert(3, [language_button()])
    if settings.mini_app_url:
        rows.append([InlineKeyboardButton(text="🚀 Открыть Mini App", web_app=WebAppInfo(url=settings.mini_app_url))])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def dt_payments_menu() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(
                text="🏆 ТОП ДНЯ",
                callback_data="dt_payments_top:day",
            ),
            InlineKeyboardButton(
                text="📅 ТОП НЕДЕЛИ",
                callback_data="dt_payments_top:week",
            ),
        ],
        [
            InlineKeyboardButton(
                text="👑 ТОП ЗА ВСЁ ВРЕМЯ",
                callback_data="dt_payments_top:all",
            )
        ],
        [
            InlineKeyboardButton(
                text="🏷 МОЙ DT-ТЕГ",
                callback_data="dt_payments_tag",
            )
        ],
        [
            InlineKeyboardButton(
                text="🔄 ОБНОВИТЬ ЛЕНТУ",
                callback_data="dt_payments",
            )
        ],
        [
            InlineKeyboardButton(
                text="⬅️ Главное меню",
                callback_data="home",
            )
        ],
    ])


def dt_payments_ranking_menu() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(
                text="🏆 День",
                callback_data="dt_payments_top:day",
            ),
            InlineKeyboardButton(
                text="📅 Неделя",
                callback_data="dt_payments_top:week",
            ),
        ],
        [
            InlineKeyboardButton(
                text="👑 Всё время",
                callback_data="dt_payments_top:all",
            )
        ],
        [
            InlineKeyboardButton(
                text="⬅️ DT Payments",
                callback_data="dt_payments",
            )
        ],
    ])


def dt_payments_tag_menu(can_change: bool = True) -> InlineKeyboardMarkup:
    rows = []
    if can_change:
        rows.append([
            InlineKeyboardButton(
                text="✏️ Изменить DT-тег",
                callback_data="dt_payments_tag_edit",
            )
        ])
    rows.append([
        InlineKeyboardButton(
            text="⬅️ DT Payments",
            callback_data="dt_payments",
        )
    ])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def dt_payments_tag_cancel_menu() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(
                text="❌ Отмена",
                callback_data="dt_payments_tag_cancel",
            )
        ]
    ])


def dt_payments_admin_menu() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="📣 Канал DT Payments", callback_data="dt_channel")],
        [
            InlineKeyboardButton(
                text="📡 Живая лента",
                callback_data="dt_payments_admin",
            )
        ],
        [
            InlineKeyboardButton(
                text="🏆 День",
                callback_data="dt_payments_admin_top:day",
            ),
            InlineKeyboardButton(
                text="📅 Неделя",
                callback_data="dt_payments_admin_top:week",
            ),
        ],
        [
            InlineKeyboardButton(
                text="👑 Всё время",
                callback_data="dt_payments_admin_top:all",
            )
        ],
        [
            InlineKeyboardButton(
                text="⬅️ Пользователи и статистика",
                callback_data="members_menu",
            )
        ],
    ])


def dt_payments_channel_menu(enabled=False) -> InlineKeyboardMarkup:
    buttons = [
        [InlineKeyboardButton(text="🔗 Подключить канал" if not enabled else "🔗 Сменить канал",
                              callback_data="dt_channel_edit")],
        [InlineKeyboardButton(text="👁 Посмотреть пример поста", callback_data="dt_channel_preview")],
    ]
    if enabled:
        buttons.append([InlineKeyboardButton(text="⏸ Отключить публикации", callback_data="dt_channel_off")])
    buttons.append([InlineKeyboardButton(text="⬅️ DT Payments", callback_data="dt_payments_admin")])
    return InlineKeyboardMarkup(inline_keyboard=buttons)


def membership_apply_menu() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="📝 Подать заявку на вступление", callback_data="membership_apply")]
    ])


def membership_admin_menu(user_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="✅ Одобрить", callback_data=f"membership_approve:{user_id}"),
            InlineKeyboardButton(text="❌ Отклонить", callback_data=f"membership_reject:{user_id}"),
        ],
        [InlineKeyboardButton(text="🚫 Заблокировать", callback_data=f"membership_block:{user_id}")],
        [InlineKeyboardButton(text="👤 Открыть карточку", callback_data=f"member_card:{user_id}")],
    ])


def admin_main_menu(
    pending_count: int = 0,
    queue_count: int = 0,
    auto_issue_enabled: bool = False,
) -> InlineKeyboardMarkup:
    queue_label = f"📥 ОЧЕРЕДЬ PAYPAL ({queue_count})"
    work_label = (
        "▶️ START / ⏹ STOP · 🤖 AUTO 🟢"
        if auto_issue_enabled
        else "▶️ START / ⏹ STOP · 🤖 AUTO 🔴"
    )
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text=queue_label, callback_data="paypal_queue:0")],
        [
            InlineKeyboardButton(text="💳 РАБОТА С PAYPAL", callback_data="paypal_payments_hub"),
            InlineKeyboardButton(text="💼 ВЫПЛАТЫ", callback_data="payouts_v22"),
        ],
        [InlineKeyboardButton(text="👥 ПОЛЬЗОВАТЕЛИ И СТАТИСТИКА", callback_data="members_menu")],
        [InlineKeyboardButton(text="📣 КОНТЕНТ И РАССЫЛКИ", callback_data="content_menu")],
        [
            InlineKeyboardButton(text="⚙️ ПРОЦЕНТЫ", callback_data="rates_menu"),
            InlineKeyboardButton(text=work_label, callback_data="work_control"),
        ],
        [InlineKeyboardButton(text="🔥 HAPPY HOURS", callback_data="happy_hours_menu")],
        [InlineKeyboardButton(text="🎮 Игры DT · Колесо и трос", callback_data="wheel_admin")],
        [InlineKeyboardButton(text="📅 АВТОПОСТЫ", callback_data="ap:list:0")],
        [InlineKeyboardButton(text="🔍 ОБЩИЙ ПОИСК", callback_data="global_search")],
        [InlineKeyboardButton(text="👤 ПОЛЬЗОВАТЕЛЬ ПО ID / @USERNAME", callback_data="member_tag_search")],
        [InlineKeyboardButton(text="🔄 ОБНОВИТЬ", callback_data="admin_home")],
        [language_button()],
    ])


def paypal_payments_hub_menu(
    payment_counts: dict[str, int] | None = None,
    database_counts: dict[str, int] | None = None,
) -> InlineKeyboardMarkup:
    payment_counts = payment_counts or {}
    database_counts = database_counts or {}
    return InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(
                text=f"🟠 Проверка оплат ({payment_counts.get('check', 0)})",
                callback_data="payments_list:check:0",
            ),
            InlineKeyboardButton(
                text=f"🟡 PayPal в работе ({database_counts.get('issued', 0)})",
                callback_data="working_dates",
            ),
        ],
        [
            InlineKeyboardButton(
                text=f"💸 Вывести с PayPal ({payment_counts.get('payout', 0)})",
                callback_data="payments_list:payout:0",
            ),
        ],
        [InlineKeyboardButton(text=f"⏳ Ждём 24 часа ({payment_counts.get('withdraw_wait', 0)}) · 🔄 {payment_counts.get('retry_ready', 0)}", callback_data="payments_list:withdraw_wait:0")],
        [InlineKeyboardButton(text=f"💰 Готовы к выплате ({payment_counts.get('ready', 0)})", callback_data="payments_list:ready:0")],
        [InlineKeyboardButton(text=f"⏳ На выдержке ({database_counts.get('warming', 0)})", callback_data="paypal_db_list:warming:0")],
        [
            InlineKeyboardButton(
                text=f"🟢 Свободные ({database_counts.get('available', 0)})",
                callback_data="paypal_db_list:available:0",
            ),
            InlineKeyboardButton(
                text=f"↩️ Возвраты ({database_counts.get('return_pending', 0)})",
                callback_data="returns_menu",
            ),
        ],
        [
            InlineKeyboardButton(
                text=f"🚫 Gestop ({database_counts.get('gestoppt', 0)})",
                callback_data="paypal_db_list:gestoppt:0",
            ),
            InlineKeyboardButton(
                text=f"🚫 GS ({database_counts.get('gs', 0)})",
                callback_data="paypal_db_list:gs:0",
            ),
        ],
        [
            InlineKeyboardButton(text="➕ Добавить PayPal", callback_data="paypal_add_single"),
            InlineKeyboardButton(text="📥 Массовое добавление", callback_data="paypal_add_bulk"),
        ],
        [
            InlineKeyboardButton(
                text=f"🗑 Корзина ({database_counts.get('deleted', 0)})",
                callback_data="paypal_db_list:deleted:0",
            ),
        ],
        [InlineKeyboardButton(text="📋 Вся база PayPal", callback_data="paypal_database")],
        [InlineKeyboardButton(text="⬅️ В админ-панель", callback_data="admin_home")],
    ])


def members_menu(counts: dict[str, int]) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="📊 Подробная статистика", callback_data="statistics_menu")],
        [InlineKeyboardButton(text="💸 DT Payments", callback_data="dt_payments_admin")],
        [InlineKeyboardButton(text=f"📋 Все ({counts.get('all', 0)})", callback_data="members_list:all:0")],
        [
            InlineKeyboardButton(text=f"🟢 Активные ({counts.get('approved', 0)})", callback_data="members_list:approved:0"),
            InlineKeyboardButton(text=f"🟡 Ожидают ({counts.get('pending', 0)})", callback_data="members_list:pending:0"),
        ],
        [
            InlineKeyboardButton(text=f"❌ Отклонённые ({counts.get('rejected', 0)})", callback_data="members_list:rejected:0"),
            InlineKeyboardButton(text=f"🚫 Заблокированные ({counts.get('blocked', 0)})", callback_data="members_list:blocked:0"),
        ],
        [InlineKeyboardButton(text="🔎 Поиск по ID / @username", callback_data="member_tag_search")],
        [InlineKeyboardButton(text="🔍 Расширенный поиск", callback_data="member_search")],
        [InlineKeyboardButton(text="⬅️ В админ-панель", callback_data="admin_home")],
    ])


def members_list_menu(users: list, status: str, offset: int, page_size: int, has_next: bool) -> InlineKeyboardMarkup:
    rows: list[list[InlineKeyboardButton]] = []
    for user in users:
        username = user_identity_label(user)
        rows.append([InlineKeyboardButton(text=username, callback_data=f"member_card:{user.id}")])

    navigation: list[InlineKeyboardButton] = []
    if offset > 0:
        navigation.append(InlineKeyboardButton(text="⬅️", callback_data=f"members_list:{status}:{max(0, offset-page_size)}"))
    if has_next:
        navigation.append(InlineKeyboardButton(text="➡️", callback_data=f"members_list:{status}:{offset+page_size}"))
    if navigation:
        rows.append(navigation)

    rows.append([InlineKeyboardButton(text="⬅️ Участники", callback_data="members_menu")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def member_card_menu(user_id: int, status: str) -> InlineKeyboardMarkup:
    rows: list[list[InlineKeyboardButton]] = []
    if status != "approved":
        rows.append([InlineKeyboardButton(text="✅ Одобрить", callback_data=f"member_set:approved:{user_id}")])
    if status != "rejected":
        rows.append([InlineKeyboardButton(text="❌ Отклонить", callback_data=f"member_set:rejected:{user_id}")])
    if status != "blocked":
        rows.append([InlineKeyboardButton(text="🚫 Заблокировать", callback_data=f"member_set:blocked:{user_id}")])
    if status == "blocked":
        rows.append([InlineKeyboardButton(text="🔓 Разблокировать", callback_data=f"member_set:approved:{user_id}")])
    if status == "approved":
        rows.append([InlineKeyboardButton(text="↩️ Отозвать доступ", callback_data=f"member_set:pending:{user_id}")])
    rows.append([
        InlineKeyboardButton(
            text="🎚 Лимит PayPal в работе",
            callback_data=f"user_paypal_limit:{user_id}:member",
        )
    ])
    rows.append([InlineKeyboardButton(text="💬 Сообщение через бота", callback_data=f"user_message_start:{user_id}")])
    rows.append([InlineKeyboardButton(text="💳 PayPal пользователя", callback_data=f"crm_user_paypals:{user_id}")])
    rows.append([InlineKeyboardButton(text="💰 Баланс и выплаты", callback_data=f"payout_user:{user_id}")])
    rows.append([InlineKeyboardButton(text="⬅️ К участникам", callback_data="members_menu")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def cancel_search_menu() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="❌ Отмена", callback_data="members_menu")]
    ])


def request_cancel_menu() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="❌ Отменить заявку", callback_data="request_cancel")],
        [InlineKeyboardButton(text="⬅️ Главное меню", callback_data="home")],
    ])


def paypal_queue_menu(requests: list, offset: int, page_size: int, has_next: bool) -> InlineKeyboardMarkup:
    rows: list[list[InlineKeyboardButton]] = []
    for req in requests:
        rows.append([InlineKeyboardButton(
            text=f"#{req.id} · {req.amount} € · ID {req.user_id}",
            callback_data=f"queue_card:{req.id}"
        )])
    navigation: list[InlineKeyboardButton] = []
    if offset > 0:
        navigation.append(InlineKeyboardButton(text="⬅️", callback_data=f"paypal_queue:{max(0, offset-page_size)}"))
    if has_next:
        navigation.append(InlineKeyboardButton(text="➡️", callback_data=f"paypal_queue:{offset+page_size}"))
    if navigation:
        rows.append(navigation)
    rows.append([InlineKeyboardButton(text="🔄 ОБНОВИТЬ", callback_data=f"paypal_queue:{offset}")])
    rows.append([InlineKeyboardButton(text="⬅️ В админ-панель", callback_data="admin_home")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def queue_request_menu(request_id: int, user_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="✅ Выдать PayPal", callback_data=f"admin_issue:{request_id}"),
            InlineKeyboardButton(text="❌ Отказать", callback_data=f"admin_reject:{request_id}"),
        ],
        [InlineKeyboardButton(text="🚫 Заблокировать", callback_data=f"queue_block:{request_id}:{user_id}")],
        [InlineKeyboardButton(text="👤 Карточка пользователя", callback_data=f"member_card:{user_id}")],
        [InlineKeyboardButton(text="💬 Сообщение через бота", callback_data=f"user_message_start:{user_id}")],
        [InlineKeyboardButton(text="⬅️ К очереди", callback_data="paypal_queue:0")],
    ])


def admin_request_menu(request_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="✅ Выдать PayPal", callback_data=f"admin_issue:{request_id}"),
            InlineKeyboardButton(text="❌ Отклонить", callback_data=f"admin_reject:{request_id}"),
        ]
    ])


def paid_button(request_id: int) -> InlineKeyboardMarkup:
    return paid_or_return_menu(request_id)


def admin_check_menu(request_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="✅ Подтвердить", callback_data=f"admin_confirm:{request_id}"),
            InlineKeyboardButton(text="❌ Денег нет", callback_data=f"admin_not_found:{request_id}"),
        ],
        [
            InlineKeyboardButton(
                text="☠️ PayPal умер / лимит",
                callback_data=f"payment_problem:dead:{request_id}",
            ),
        ],
        [InlineKeyboardButton(text="🚫 GS (Goods & Services)", callback_data=f"admin_gs:{request_id}")]
    ])


def payment_problem_photo_menu(request_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(
                text="❌ Отмена",
                callback_data=f"payment_problem_cancel:{request_id}",
            )
        ]
    ])


def back_home() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="⬅️ Главное меню", callback_data="home")]
    ])


def payments_menu(counts: dict[str, int]) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text=f"🟠 Проверить оплату ({counts.get('check', 0)})", callback_data="payments_list:check:0")],
        [InlineKeyboardButton(text=f"💸 Вывести с PayPal ({counts.get('payout', 0)})", callback_data="payments_list:payout:0")],
        [InlineKeyboardButton(text=f"⏳ Ждём 24 часа ({counts.get('withdraw_wait', 0)}) · 🔄 {counts.get('retry_ready', 0)}", callback_data="payments_list:withdraw_wait:0")],
        [InlineKeyboardButton(text=f"💰 Готовы к выплате ({counts.get('ready', 0)})", callback_data="payments_list:ready:0")],
        [InlineKeyboardButton(text=f"✅ Выплаченные ({counts.get('paidout', 0)})", callback_data="payments_list:paidout:0")],
        [InlineKeyboardButton(text=f"🕓 Ожидают оплаты ({counts.get('waiting', 0)})", callback_data="payments_list:waiting:0")],
        [InlineKeyboardButton(text=f"🔴 Оплата не найдена ({counts.get('notfound', 0)})", callback_data="payments_list:notfound:0")],
        [InlineKeyboardButton(text=f"↩️ Возвращённые оплаты ({counts.get('refunded', 0)})", callback_data="payments_list:refunded:0")],
        [InlineKeyboardButton(text=f"📋 Все ({counts.get('all', 0)})", callback_data="payments_list:all:0")],
        [InlineKeyboardButton(text="🔄 ОБНОВИТЬ", callback_data="payments_menu")],
        [InlineKeyboardButton(text="⬅️ Работа с PayPal", callback_data="paypal_payments_hub")],
    ])


def payments_list_menu(requests: list, filter_name: str, offset: int, page_size: int, has_next: bool) -> InlineKeyboardMarkup:
    status_icons = {
        "paypal_issued": "🕓", "waiting_check": "🟠", "payout_pending": "🟢", "withdrawal_pending": "⏳",
        "paid_out": "✅", "not_found": "🔴", "payment_refunded": "↩️",
    }
    rows = []
    for req in requests:
        icon = status_icons.get(req.status, "•")
        username = getattr(req, "_display_username", f"ID {req.user_id}")
        paypal_tag = getattr(req, "_display_tag", "—")

        if filter_name == "payout":
            withdraw_icon = "🟢" if getattr(req, "paypal_withdrawn_at", None) else "🔴"
            withdraw_text = "ВЫВЕДЕНО" if getattr(req, "paypal_withdrawn_at", None) else "НЕ ВЫВЕДЕНО"
            button_text = (
                f"{withdraw_icon} {withdraw_text} · 👤 {username} · "
                f"💳 {paypal_tag} · 💶 {req.amount} €"
            )
        else:
            button_text = (
                f"{icon} 👤 {username} · 💳 {paypal_tag} · 💶 {req.amount} €"
            )

        if filter_name == "withdraw_wait":
            button_text = withdrawal_wait_text(req) + " · " + button_text
        if getattr(req, "paypal_was_gestop", 0):
            button_text = "♻️ GeS · " + button_text
        rows.append([InlineKeyboardButton(
            text=button_text,
            callback_data=f"payment_card:{req.id}:{filter_name}:{offset}",
        )])
    nav = []
    if offset > 0:
        nav.append(InlineKeyboardButton(text="⬅️", callback_data=f"payments_list:{filter_name}:{max(0, offset-page_size)}"))
    if has_next:
        nav.append(InlineKeyboardButton(text="➡️", callback_data=f"payments_list:{filter_name}:{offset+page_size}"))
    if nav:
        rows.append(nav)
    rows.append([InlineKeyboardButton(text="🔄 ОБНОВИТЬ", callback_data=f"payments_list:{filter_name}:{offset}")])
    if filter_name in {"check", "payout", "withdraw_wait", "ready"}:
        rows.append([
            InlineKeyboardButton(
                text="⬅️ Работа с PayPal",
                callback_data="paypal_payments_hub",
            )
        ])
    else:
        rows.append([
            InlineKeyboardButton(
                text="⬅️ К категориям платежей",
                callback_data="payments_menu",
            )
        ])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def payment_card_menu(
    request_id: int,
    user_id: int,
    status: str,
    filter_name: str = "all",
    offset: int = 0,
    paypal_withdrawn: bool = False,
    withdrawal_retry_at=None,
    withdrawal_wait_count: int = 0,
) -> InlineKeyboardMarkup:
    rows = []
    if status == "waiting_check":
        rows.append([
            InlineKeyboardButton(text="✅ Подтвердить оплату", callback_data=f"admin_confirm:{request_id}"),
            InlineKeyboardButton(text="❌ Не найдено", callback_data=f"admin_not_found:{request_id}"),
        ])
        rows.append([
            InlineKeyboardButton(
                text="☠️ PayPal умер / лимит",
                callback_data=f"payment_problem:dead:{request_id}",
            ),
        ])
        rows.append([
            InlineKeyboardButton(
                text="🚫 GS (Goods & Services)",
                callback_data=f"admin_gs:{request_id}",
            ),
        ])
    elif status in {"withdrawal_pending", "payout_pending"}:
        if not paypal_withdrawn:
            rows.append([
                InlineKeyboardButton(
                    text="✅ Сделано — деньги выведены",
                    callback_data=f"paypal_withdraw_done:{request_id}:{filter_name}:{offset}",
                )
            ])
        else:
            rows.append([
                InlineKeyboardButton(
                    text="🟢 Деньги уже выведены",
                    callback_data=f"paypal_withdraw_info:{request_id}",
                )
            ])
        if status == "withdrawal_pending" and (withdrawal_retry_at is None or withdrawal_retry_at <= datetime.utcnow()):
            rows.append([InlineKeyboardButton(
                text="⏳ Ещё 24 часа" if withdrawal_retry_at else "⏳ Ждём 24 часа",
                callback_data=f"wd_wait:{request_id}:{withdrawal_wait_count}:{filter_name}:{offset}",
            )])
        rows.append([
            InlineKeyboardButton(
                text="💼 Открыть выплаты пользователя",
                callback_data=f"payout_user:{user_id}",
            )
        ])
        rows.append([InlineKeyboardButton(
            text="↩️ Оплата возвращена — отменить начисление",
            callback_data=f"payment_refund_ask:{request_id}:{filter_name}:{offset}",
        )])
    elif status == "not_found":
        rows.append([InlineKeyboardButton(text="↩️ Вернуть на проверку", callback_data=f"payment_recheck:{request_id}")])
    rows.append([InlineKeyboardButton(text="👤 Карточка пользователя", callback_data=f"member_card:{user_id}")])
    rows.append([InlineKeyboardButton(text="💬 Сообщение через бота", callback_data=f"user_message_start:{user_id}")])
    rows.append([InlineKeyboardButton(text="🔄 Обновить карточку", callback_data=f"payment_card:{request_id}:{filter_name}:{offset}")])
    rows.append([InlineKeyboardButton(text="⬅️ К списку", callback_data=f"payments_list:{filter_name}:{offset}")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def payment_refund_confirmation_menu(request_id: int, filter_name: str, offset: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="✅ Да, отменить начисление", callback_data=f"payment_refund_yes:{request_id}:{filter_name}:{offset}")],
        [InlineKeyboardButton(text="❌ Отмена", callback_data=f"payment_card:{request_id}:{filter_name}:{offset}")],
    ])


def payout_confirmation_menu(request_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="✅ Да, выплатил", callback_data=f"payout_done:{request_id}")],
        [InlineKeyboardButton(text="↩️ Отмена", callback_data=f"payment_card:{request_id}:payout:0")],
    ])


def user_amount_confirmation_menu(request_id: int, amount: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text=f"✅ Подтвердить {amount} €", callback_data=f"user_paid_confirm:{request_id}")],
        [InlineKeyboardButton(text="✏️ Изменить сумму", callback_data=f"user_paid_change:{request_id}")],
        [InlineKeyboardButton(text="↩️ Отмена", callback_data="home")],
    ])


def admin_amount_confirmation_menu(request_id: int, amount: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text=f"✅ Подтвердить {amount} €", callback_data=f"admin_confirm_same:{request_id}")],
        [InlineKeyboardButton(text="✏️ Изменить сумму", callback_data=f"admin_confirm_change:{request_id}")],
        [InlineKeyboardButton(text="↩️ Отмена", callback_data=f"payment_card:{request_id}:check:0")],
    ])


def rates_menu(rules: list) -> InlineKeyboardMarkup:
    rows = []
    for rule in rules:
        rows.append([
            InlineKeyboardButton(text=f"От {rule.min_amount} € — {rule.percent}%", callback_data=f"rate_edit:{rule.id}"),
            InlineKeyboardButton(text="🗑", callback_data=f"rate_delete:{rule.id}"),
        ])
    rows.append([InlineKeyboardButton(text="➕ Добавить диапазон", callback_data="rate_add")])
    rows.append([InlineKeyboardButton(text="⬅️ В админ-панель", callback_data="admin_home")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def happy_hours_menu(is_open: bool, has_photo: bool = False) -> InlineKeyboardMarkup:
    if is_open:
        return InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="🛑 Завершить Happy Hours", callback_data="happy_hours_stop")],
            [InlineKeyboardButton(text="🔄 Обновить статистику", callback_data="happy_hours_menu")],
            [InlineKeyboardButton(text="✏️ Пост следующей акции", callback_data="happy_hours_edit_text")],
            [InlineKeyboardButton(text="📜 История акций", callback_data="happy_hours_history")],
            [InlineKeyboardButton(text="⬅️ В админ-панель", callback_data="admin_home")],
        ])

    photo_label = "🖼 Картинка ✅" if has_photo else "🖼 Картинка"
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🚀 Запустить Happy Hours", callback_data="happy_hours_launch_ask")],
        [
            InlineKeyboardButton(text="🕐 Начало", callback_data="happy_hours_edit_start"),
            InlineKeyboardButton(text="🕔 Окончание", callback_data="happy_hours_edit_end"),
        ],
        [
            InlineKeyboardButton(text="💶 Минимальная сумма", callback_data="happy_hours_edit_min"),
            InlineKeyboardButton(text="📈 Процент", callback_data="happy_hours_edit_percent"),
        ],
        [
            InlineKeyboardButton(text="✏️ Изменить текст поста", callback_data="happy_hours_edit_text"),
            InlineKeyboardButton(text=photo_label, callback_data="happy_hours_edit_photo"),
        ],
        [InlineKeyboardButton(text="👁 Предпросмотр рассылки", callback_data="happy_hours_preview")],
        [InlineKeyboardButton(text="📜 История акций", callback_data="happy_hours_history")],
        [InlineKeyboardButton(text="⬅️ В админ-панель", callback_data="admin_home")],
    ])


def happy_hours_cancel_menu() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="❌ Отмена", callback_data="happy_hours_menu")]
    ])


def happy_hours_photo_menu(has_photo: bool) -> InlineKeyboardMarkup:
    rows = []
    if has_photo:
        rows.append([
            InlineKeyboardButton(
                text="🗑 Удалить картинку",
                callback_data="happy_hours_photo_delete",
            )
        ])
    rows.append([InlineKeyboardButton(text="❌ Отмена", callback_data="happy_hours_menu")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def happy_hours_launch_confirm_menu(draft_id: str = "") -> InlineKeyboardMarkup:
    confirm = f"happy_hours_launch_confirm:{draft_id}" if draft_id else "happy_hours_launch_confirm"
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="✏️ Изменить текст поста", callback_data="happy_hours_edit_text")],
        [InlineKeyboardButton(text="✅ Запустить и разослать", callback_data=confirm)],
        [InlineKeyboardButton(text="❌ Отмена", callback_data="happy_hours_menu")],
    ])


def happy_hours_preview_menu(can_launch: bool = True) -> InlineKeyboardMarkup:
    rows = [
        [InlineKeyboardButton(text="✏️ Изменить текст поста", callback_data="happy_hours_edit_text")],
    ]
    if can_launch:
        rows.append([InlineKeyboardButton(text="🚀 К запуску", callback_data="happy_hours_launch_ask")])
    rows.append([InlineKeyboardButton(text="⬅️ К Happy Hours", callback_data="happy_hours_menu")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def finance_menu() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🔄 ОБНОВИТЬ", callback_data="finance_menu")],
        [InlineKeyboardButton(text="⬅️ В админ-панель", callback_data="admin_home")],
    ])

def rate_cancel_menu() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="❌ Отмена", callback_data="rates_menu")]])


def my_paypals_menu(counts: dict[str, int]) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text=f"📨 Запросы на PayPal ({counts.get('requests', 0)})", callback_data="my_paypals_list:requests")],
        [InlineKeyboardButton(text=f"💳 Ожидают оплаты ({counts.get('waiting', 0)})", callback_data="my_paypals_list:waiting")],
        [InlineKeyboardButton(text=f"🟠 На проверке ({counts.get('check', 0)})", callback_data="my_paypals_list:check")],
        [InlineKeyboardButton(text=f"⏳ Ожидают вывода ({counts.get('withdrawal', 0)})", callback_data="my_paypals_list:withdrawal")],
        [InlineKeyboardButton(text=f"🟢 Ожидают выплату ({counts.get('payout', 0)})", callback_data="my_paypals_list:payout")],
        [InlineKeyboardButton(text=f"✅ Выплаченные ({counts.get('paid', 0)})", callback_data="my_paypals_list:paid")],
        [InlineKeyboardButton(text=f"⚠️ Закрытые / проблемные ({counts.get('closed', 0)})", callback_data="my_paypals_list:closed")],
        [InlineKeyboardButton(text="⬅️ Главное меню", callback_data="home")],
    ])


def my_paypals_back_menu() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="⬅️ Мои PayPal", callback_data="my_paypals")],
        [InlineKeyboardButton(text="🏠 Главное меню", callback_data="home")],
    ])


def my_paypals_history_menu(
    group: str,
    offset: int,
    page_size: int,
    total: int,
) -> InlineKeyboardMarkup:
    rows = []
    navigation = []
    if offset > 0:
        navigation.append(InlineKeyboardButton(
            text="⬅️ Назад",
            callback_data=f"my_paypals_list:{group}:{max(0, offset - page_size)}",
        ))
    if offset + page_size < total:
        navigation.append(InlineKeyboardButton(
            text="Далее ➡️",
            callback_data=f"my_paypals_list:{group}:{offset + page_size}",
        ))
    if navigation:
        rows.append(navigation)
    if group == "withdrawal":
        rows.append([InlineKeyboardButton(text="🔄 Обновить ожидание", callback_data=f"my_paypals_list:{group}:{offset}")])
    rows.extend(my_paypals_back_menu().inline_keyboard)
    return InlineKeyboardMarkup(inline_keyboard=rows)


def my_paypals_waiting_list_menu(requests: list) -> InlineKeyboardMarkup:
    rows = []
    for req in requests:
        paypal_tag = getattr(req, "_display_tag", "—")
        rows.append([
            InlineKeyboardButton(
                text=(
                    f"{'🔥 ' if getattr(req, '_happy_hours_badge', False) else ''}"
                    f"💳 {paypal_tag} · 💶 {req.amount} €"
                ),
                callback_data=f"my_paypal_card:{req.id}",
            )
        ])

    rows.extend([
        [InlineKeyboardButton(text="🔄 Обновить", callback_data="my_paypals_list:waiting")],
        [InlineKeyboardButton(text="⬅️ Мои PayPal", callback_data="my_paypals")],
        [InlineKeyboardButton(text="🏠 Главное меню", callback_data="home")],
    ])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def my_paypal_waiting_card_menu(request_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(
                text="✅ Я оплатил",
                callback_data=f"user_paid:{request_id}",
            )
        ],
        [
            InlineKeyboardButton(
                text="↩️ Вернуть PayPal",
                callback_data=f"return_start:{request_id}",
            )
        ],
        [
            InlineKeyboardButton(
                text="⬅️ К ожидающим оплаты",
                callback_data="my_paypals_list:waiting",
            )
        ],
        [InlineKeyboardButton(text="🏠 Главное меню", callback_data="home")],
    ])


def paid_or_return_menu(request_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="✅ Я оплатил", callback_data=f"user_paid:{request_id}")],
        [InlineKeyboardButton(text="↩️ Вернуть PayPal", callback_data=f"return_start:{request_id}")],
        [InlineKeyboardButton(text="⬅️ Главное меню", callback_data="home")],
    ])


def return_reasons_menu(request_id: int) -> InlineKeyboardMarkup:
    reasons = [
        ("❌ Передумал", "changed_mind"),
        ("🚫 Gestop", "gestop"),
        ("✍️ Другая причина", "other"),
    ]
    rows = [[InlineKeyboardButton(text=label, callback_data=f"return_reason:{request_id}:{code}")] for label, code in reasons]
    rows.append([InlineKeyboardButton(text="❌ Отмена", callback_data="my_paypals")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def return_confirm_menu(request_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="✅ Подтвердить возврат", callback_data=f"return_confirm:{request_id}")],
        [InlineKeyboardButton(text="❌ Отмена", callback_data="my_paypals")],
    ])


def returns_menu(items: list) -> InlineKeyboardMarkup:
    rows = [[InlineKeyboardButton(
        text=f"↩️ {getattr(item, '_display_username', item.user_id)} · {getattr(item, '_display_tag', '—')} · {getattr(item, '_display_amount', 0)} €",
        callback_data=f"return_card:{item.id}",
    )] for item in items]
    rows += [[InlineKeyboardButton(text="🔄 ОБНОВИТЬ", callback_data="returns_menu")], [InlineKeyboardButton(text="⬅️ Работа с PayPal", callback_data="paypal_payments_hub")]]
    return InlineKeyboardMarkup(inline_keyboard=rows)


def return_card_menu(return_id: int, user_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🔍 Проверил PayPal", callback_data=f"return_checked:{return_id}")],
        [InlineKeyboardButton(text="👤 Карточка пользователя", callback_data=f"member_card:{user_id}")],
        [InlineKeyboardButton(text="💬 Сообщение через бота", callback_data=f"user_message_start:{user_id}")],
        [InlineKeyboardButton(text="⬅️ К возвратам", callback_data="returns_menu")],
    ])


def return_checked_menu(return_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="↩️ Вернуть в работу", callback_data=f"return_release:{return_id}")],
        [InlineKeyboardButton(text="🚫 Gestop", callback_data=f"return_gestoppt:{return_id}")],
        [InlineKeyboardButton(text="🗑 Удалить PayPal", callback_data=f"return_delete:{return_id}")],
        [InlineKeyboardButton(text="❌ Отмена", callback_data=f"return_card:{return_id}")],
    ])



def request_gender_choice_menu(counts: dict[str, int]) -> InlineKeyboardMarkup:
    """Show only PayPal genders currently available for new requests."""
    rows = []
    gender_row = []

    if counts.get("male", 0) > 0:
        gender_row.append(
            InlineKeyboardButton(
                text=f"👨 Мужской ({counts['male']})",
                callback_data="request_gender:male",
            )
        )
    if counts.get("female", 0) > 0:
        gender_row.append(
            InlineKeyboardButton(
                text=f"👩 Женский ({counts['female']})",
                callback_data="request_gender:female",
            )
        )
    if gender_row:
        rows.append(gender_row)

    if counts.get("male", 0) <= 0 and counts.get("female", 0) > 0:
        rows.append([
            InlineKeyboardButton(
                text="🔔 Сообщить, когда будут мужские",
                callback_data="paypal_stock_wait:male",
            )
        ])
    if counts.get("female", 0) <= 0 and counts.get("male", 0) > 0:
        rows.append([
            InlineKeyboardButton(
                text="🔔 Сообщить, когда будут женские",
                callback_data="paypal_stock_wait:female",
            )
        ])

    if counts.get("total", 0) <= 0:
        rows.append([
            InlineKeyboardButton(
                text="🔔 Уведомить о пополнении",
                callback_data="paypal_stock_wait:any",
            )
        ])

    rows.append([
        InlineKeyboardButton(
            text="❌ Отмена",
            callback_data="request_cancel",
        )
    ])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def paypal_stock_empty_menu() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(
                text="🔔 Уведомить о пополнении",
                callback_data="paypal_stock_wait:any",
            )
        ],
        [
            InlineKeyboardButton(
                text="🏠 Главное меню",
                callback_data="home",
            )
        ],
    ])


def paypal_stock_missing_menu(gender: str) -> InlineKeyboardMarkup:
    label = (
        "мужские"
        if gender == "male"
        else "женские"
    )
    return InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(
                text=f"🔔 Сообщить, когда будут {label}",
                callback_data=f"paypal_stock_wait:{gender}",
            )
        ],
        [
            InlineKeyboardButton(
                text="💳 Попробовать другую заявку",
                callback_data="paypal_request",
            )
        ],
        [
            InlineKeyboardButton(
                text="🏠 Главное меню",
                callback_data="home",
            )
        ],
    ])


def paypal_stock_available_menu() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(
                text="💳 Получить PayPal",
                callback_data="paypal_request",
            )
        ],
        [
            InlineKeyboardButton(
                text="🏠 Главное меню",
                callback_data="home",
            )
        ],
    ])


def gender_choice_menu(prefix: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="👨 Мужской", callback_data=f"{prefix}:male"),
         InlineKeyboardButton(text="👩 Женский", callback_data=f"{prefix}:female")],
        [InlineKeyboardButton(text="❌ Отмена", callback_data="request_cancel" if prefix == "request_gender" else "paypal_add_cancel")],
    ])


def broadcast_photo_menu() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="⏭ Без картинки", callback_data="broadcast_no_photo")],
        [InlineKeyboardButton(text="❌ Отмена", callback_data="broadcast_cancel")],
    ])


def broadcast_confirm_menu() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="📤 Отправить всем", callback_data="broadcast_send")],
        [InlineKeyboardButton(text="❌ Отмена", callback_data="broadcast_cancel")],
    ])


def gs_photo_menu(request_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="⏭ Без скриншота", callback_data=f"admin_gs_skip:{request_id}")],
        [InlineKeyboardButton(text="❌ Отмена", callback_data=f"payment_card:{request_id}:check:0")],
    ])


def paypal_add_photo_menu() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="⏭ Пропустить", callback_data="paypal_add_skip_photo")],
        [InlineKeyboardButton(text="❌ Отмена", callback_data="paypal_add_cancel")],
    ])


def paypal_add_confirm_menu() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="✅ Сохранить", callback_data="paypal_add_save")],
        [InlineKeyboardButton(text="✏️ Изменить", callback_data="paypal_add_restart")],
        [InlineKeyboardButton(text="❌ Отмена", callback_data="paypal_add_cancel")],
    ])


def paypal_add_cancel_menu() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="❌ Отмена", callback_data="paypal_add_cancel")],
    ])


def paypal_add_timing_menu() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🟢 Сразу в работу", callback_data="paypal_add_timing:0")],
        [InlineKeyboardButton(text="⏳ Через 24 часа", callback_data="paypal_add_timing:24")],
        [InlineKeyboardButton(text="❌ Отмена", callback_data="paypal_add_cancel")],
    ])


def paypal_database_menu(counts: dict[str, int]) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="➕ Добавить PayPal", callback_data="paypal_add_single"), InlineKeyboardButton(text="📥 Массовое добавление", callback_data="paypal_add_bulk")],
        [InlineKeyboardButton(text=f"🟢 Свободные ({counts.get('available', 0)})", callback_data="paypal_db_list:available:0")],
        [InlineKeyboardButton(text=f"⏳ На выдержке ({counts.get('warming', 0)})", callback_data="paypal_db_list:warming:0")],
        [InlineKeyboardButton(text=f"👤 В работе ({counts.get('issued', 0)})", callback_data="working_dates")],
        [InlineKeyboardButton(text=f"↩️ Возвраты ({counts.get('return_pending', 0)})", callback_data="returns_menu")],
        [InlineKeyboardButton(text=f"🚫 Gestop ({counts.get('gestoppt', 0)})", callback_data="paypal_db_list:gestoppt:0")],
        [InlineKeyboardButton(text=f"🚫 GS ({counts.get('gs', 0)})", callback_data="paypal_db_list:gs:0")],
        [InlineKeyboardButton(text=f"🗑 Корзина ({counts.get('deleted', 0)})", callback_data="paypal_db_list:deleted:0")],
        [InlineKeyboardButton(text=f"📋 Все ({counts.get('all', 0)})", callback_data="paypal_db_list:all:0")],
        [InlineKeyboardButton(text="⬅️ Работа с PayPal", callback_data="paypal_payments_hub")],
    ])


def paypal_list_menu(tags: list, filter_name: str) -> InlineKeyboardMarkup:
    rows = [[InlineKeyboardButton(text=f"💳 {tag.tag}", callback_data=f"paypal_card:{tag.id}:{filter_name}")] for tag in tags]
    rows.append([InlineKeyboardButton(text="⬅️ Работа с PayPal", callback_data="paypal_payments_hub")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def gestop_dates_menu(data: dict) -> InlineKeyboardMarkup:
    rows = [[InlineKeyboardButton(
        text="📋 Все Gestop: от старых к новым",
        callback_data=f"gestop_list:all:0:{data['offset']}",
    )]]
    for day, count in data["rows"]:
        label = "❓ Дата неизвестна" if day == "unknown" else f"📅 {'.'.join(reversed(day.split('-')))}"
        rows.append([InlineKeyboardButton(
            text=f"{label} · {count}",
            callback_data=f"gestop_list:{day}:0:{data['offset']}",
        )])
    navigation = []
    if data["offset"] > 0:
        navigation.append(InlineKeyboardButton(
            text="⬅️ Раньше",
            callback_data=f"gestop_dates:{max(0, data['offset'] - data['page_size'])}",
        ))
    if data["has_next"]:
        navigation.append(InlineKeyboardButton(
            text="Позже ➡️",
            callback_data=f"gestop_dates:{data['offset'] + data['page_size']}",
        ))
    if navigation:
        rows.append(navigation)
    rows.extend([
        [InlineKeyboardButton(text="🔄 Обновить", callback_data=f"gestop_dates:{data['offset']}")],
        [InlineKeyboardButton(text="⬅️ Работа с PayPal", callback_data="paypal_payments_hub")],
    ])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def gestop_tags_menu(data: dict, day: str, dates_offset: int) -> InlineKeyboardMarkup:
    rows = []
    for tag in data["rows"]:
        label = tag.tag if len(tag.tag) <= 45 else tag.tag[:44] + "…"
        rows.append([InlineKeyboardButton(
            text=f"{tag._gestop_display_date} · {label}",
            callback_data=f"gestop_card:{tag.id}:{day}:{data['offset']}:{dates_offset}",
        )])
    navigation = []
    if data["offset"] > 0:
        navigation.append(InlineKeyboardButton(
            text="⬅️ Назад",
            callback_data=f"gestop_list:{day}:{max(0, data['offset'] - data['page_size'])}:{dates_offset}",
        ))
    if data["has_next"]:
        navigation.append(InlineKeyboardButton(
            text="Далее ➡️",
            callback_data=f"gestop_list:{day}:{data['offset'] + data['page_size']}:{dates_offset}",
        ))
    if navigation:
        rows.append(navigation)
    rows.extend([
        [InlineKeyboardButton(text="🔄 Обновить", callback_data=f"gestop_list:{day}:{data['offset']}:{dates_offset}")],
        [InlineKeyboardButton(text="⬅️ Gestop по датам", callback_data=f"gestop_dates:{dates_offset}")],
        [InlineKeyboardButton(text="⬅️ Работа с PayPal", callback_data="paypal_payments_hub")],
    ])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def gestop_card_menu(tag_id: int, day: str, offset: int, dates_offset: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🟢 Сделать свободным", callback_data=f"paypal_mark_available:{tag_id}:gestoppt")],
        [InlineKeyboardButton(text="🗑 Удалить PayPal", callback_data=f"ges_del_ask:{tag_id}:{day}:{offset}:{dates_offset}")],
        [InlineKeyboardButton(text="⬅️ К списку Gestop", callback_data=f"gestop_list:{day}:{offset}:{dates_offset}")],
    ])


def gestop_delete_confirm_menu(tag_id: int, day: str, offset: int, dates_offset: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="✅ Да, в корзину", callback_data=f"ges_del_yes:{tag_id}:{day}:{offset}:{dates_offset}")],
        [InlineKeyboardButton(text="❌ Отмена", callback_data=f"gestop_card:{tag_id}:{day}:{offset}:{dates_offset}")],
    ])


def paypal_card_admin_menu(
    tag_id: int,
    filter_name: str,
    status: str,
    restore_working_count: int = 0,
) -> InlineKeyboardMarkup:
    if status == "deleted":
        rows = []
        if restore_working_count == 1:
            rows.append([
                InlineKeyboardButton(
                    text="↩️ Вернуть прежнему пользователю",
                    callback_data=f"paypal_restore_working_ask:{tag_id}",
                )
            ])
        elif restore_working_count > 1:
            rows.append([
                InlineKeyboardButton(
                    text=f"👥 Выбрать пользователя ({restore_working_count})",
                    callback_data=f"paypal_restore_working_users:{tag_id}",
                )
            ])
        rows.append([
            InlineKeyboardButton(
                text="♻️ Восстановить свободным",
                callback_data=f"paypal_restore_ask:{tag_id}",
            )
        ])
        rows.append([
            InlineKeyboardButton(
                text="⬅️ К корзине",
                callback_data="paypal_db_list:deleted:0",
            )
        ])
        return InlineKeyboardMarkup(inline_keyboard=rows)

    rows = [
        [
            InlineKeyboardButton(
                text="🚻 Изменить пол",
                callback_data=f"paypal_gender_edit:{tag_id}:{filter_name}",
            )
        ],
        [InlineKeyboardButton(text="🚫 Пометить Gestop", callback_data=f"paypal_mark_gestoppt:{tag_id}:{filter_name}")],
        [InlineKeyboardButton(text="🟢 Сделать свободным", callback_data=f"paypal_mark_available:{tag_id}:{filter_name}")],
    ]
    if status == "warming":
        rows = [
            [InlineKeyboardButton(text="🟢 Снять выдержку", callback_data=f"paypal_warmup_release:{tag_id}:{filter_name}")],
            rows[0],
        ]
    if status in {"available", "warming"}:
        rows.append([InlineKeyboardButton(text="🗑 Удалить PayPal", callback_data=f"paypal_delete_ask:{tag_id}:{filter_name}")])
    rows.append([InlineKeyboardButton(text="⬅️ Назад", callback_data=f"paypal_db_list:{filter_name}:0")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def paypal_gender_edit_menu(
    tag_id: int,
    filter_name: str,
    current_gender: str,
) -> InlineKeyboardMarkup:
    male_label = "✅ 👨 Мужской" if current_gender == "male" else "👨 Мужской"
    female_label = "✅ 👩 Женский" if current_gender == "female" else "👩 Женский"
    return InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(
                text=male_label,
                callback_data=f"paypal_gender_set:{tag_id}:male:{filter_name}",
            ),
            InlineKeyboardButton(
                text=female_label,
                callback_data=f"paypal_gender_set:{tag_id}:female:{filter_name}",
            ),
        ],
        [
            InlineKeyboardButton(
                text="❌ Отмена",
                callback_data=f"paypal_card:{tag_id}:{filter_name}",
            )
        ],
    ])


def paypal_delete_confirm_menu(tag_id: int, filter_name: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="✅ Да, удалить", callback_data=f"paypal_delete_confirm:{tag_id}:{filter_name}")],
        [InlineKeyboardButton(text="❌ Отмена", callback_data=f"paypal_card:{tag_id}:{filter_name}")],
    ])


def paypal_restore_confirm_menu(tag_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(
                text="✅ Да, восстановить",
                callback_data=f"paypal_restore_confirm:{tag_id}",
            )
        ],
        [
            InlineKeyboardButton(
                text="❌ Отмена",
                callback_data=f"paypal_card:{tag_id}:deleted",
            )
        ],
    ])


def paypal_restore_working_users_menu(
    tag_id: int,
    requests: list,
) -> InlineKeyboardMarkup:
    rows = [
        [
            InlineKeyboardButton(
                text=(
                    f"👤 {getattr(req, '_display_username', req.user_id)}"
                    f" · {req.amount} €"
                ),
                callback_data=f"paypal_restore_working_ask:{tag_id}:{req.id}",
            )
        ]
        for req in requests
    ]
    rows.append([
        InlineKeyboardButton(
            text="⬅️ К карточке PayPal",
            callback_data=f"paypal_card:{tag_id}:deleted",
        )
    ])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def paypal_restore_working_confirm_menu(
    tag_id: int,
    request_id: int | None = None,
) -> InlineKeyboardMarkup:
    suffix = f":{request_id}" if request_id is not None else ""
    return InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(
                text="✅ Да, вернуть в работу",
                callback_data=f"paypal_restore_working_confirm:{tag_id}{suffix}",
            )
        ],
        [
            InlineKeyboardButton(
                text="❌ Отмена",
                callback_data=f"paypal_card:{tag_id}:deleted",
            )
        ],
    ])


def working_dates_menu(rows: list[tuple[str, int]]) -> InlineKeyboardMarkup:
    buttons = [[InlineKeyboardButton(text=f"📅 {date_label} — {count}", callback_data=f"working_day:{date_label}")] for date_label, count in rows]
    buttons.append([InlineKeyboardButton(text="⬅️ Работа с PayPal", callback_data="paypal_payments_hub")])
    return InlineKeyboardMarkup(inline_keyboard=buttons)


def working_day_menu(date_label: str, requests: list) -> InlineKeyboardMarkup:
    rows = [[InlineKeyboardButton(
        text=(
            ("⚠️ ДУБЛЬ · " if getattr(req, "_display_duplicate_count", 1) > 1 else "")
            + f"👤 {getattr(req, '_display_username', req.user_id)}"
            + f" · 💳 {getattr(req, '_display_tag', '—')}"
            + f" · 💶 {req.amount} €"
        ),
        callback_data=f"working_card:{req.id}:{date_label}",
    )] for req in requests[:50]]
    rows += [
        [InlineKeyboardButton(text="🔔 Уведомить: сбор через 30 минут", callback_data=f"collect_notify:{date_label}")],
        [InlineKeyboardButton(text="📥 Забрать PayPal в ожидании оплаты", callback_data=f"collect_take_ask:{date_label}")],
        [InlineKeyboardButton(text="🗑 Удалить все PayPal за день", callback_data=f"working_delete_day_ask:{date_label}")],
        [InlineKeyboardButton(text="📄 Экспорт Excel", callback_data=f"working_export:{date_label}")],
        [InlineKeyboardButton(text="⬅️ К датам", callback_data="working_dates")],
    ]
    return InlineKeyboardMarkup(inline_keyboard=rows)



def collect_take_confirm_menu(date_label: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="✅ Забрать", callback_data=f"collect_take_confirm:{date_label}")],
        [InlineKeyboardButton(text="❌ Отмена", callback_data=f"working_day:{date_label}")],
    ])

def working_card_menu(
    request_id: int,
    day: str,
    user_id: int,
    duplicate_count: int = 1,
) -> InlineKeyboardMarkup:
    rows = [
        [InlineKeyboardButton(text="✅ Деньги поступили", callback_data=f"working_money_received:{request_id}:{day}")],
        [InlineKeyboardButton(text="📣 Уведомить пользователя", callback_data=f"quick_notify_menu:{request_id}:{day}")],
    ]
    if duplicate_count > 1:
        rows.append([
            InlineKeyboardButton(
                text="❌ Отменить эту ошибочную выдачу",
                callback_data=f"duplicate_cancel_ask:{request_id}:{day}",
            )
        ])
    rows.extend([
        [InlineKeyboardButton(text="📥 Забрать в возвраты", callback_data=f"working_recall_ask:{request_id}:available:{day}")],
        [InlineKeyboardButton(text="🚫 Gestop", callback_data=f"working_recall_ask:{request_id}:gestoppt:{day}")],
        [InlineKeyboardButton(text="🗑 Удалить PayPal", callback_data=f"working_recall_ask:{request_id}:deleted:{day}")],
        [InlineKeyboardButton(text="👤 Карточка пользователя", callback_data=f"member_card:{user_id}")],
        [InlineKeyboardButton(text="💬 Сообщение через бота", callback_data=f"user_message_start:{user_id}")],
        [InlineKeyboardButton(text="⬅️ К списку за день", callback_data=f"working_day:{day}")],
    ])
    return InlineKeyboardMarkup(inline_keyboard=rows)



def duplicate_cancel_confirm_menu(
    request_id: int,
    day: str,
) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(
                text="✅ Да, отменить эту выдачу",
                callback_data=f"duplicate_cancel_confirm:{request_id}:{day}",
            )
        ],
        [
            InlineKeyboardButton(
                text="❌ Отмена",
                callback_data=f"working_card:{request_id}:{day}",
            )
        ],
    ])


def working_notify_confirm_menu(request_id: int, day: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="✅ Отправить уведомление", callback_data=f"working_notify_confirm:{request_id}:{day}")],
        [InlineKeyboardButton(text="❌ Отмена", callback_data=f"working_card:{request_id}:{day}")],
    ])


def collection_return_confirm_menu(request_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="✅ Да, вернуть PayPal", callback_data=f"collect_return_confirm:{request_id}")],
        [InlineKeyboardButton(text="❌ Отмена", callback_data=f"collect_return_cancel:{request_id}")],
    ])

def working_recall_confirm_menu(request_id: int, action: str, day: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="✅ Подтвердить", callback_data=f"working_recall_confirm:{request_id}:{action}:{day}")],
        [InlineKeyboardButton(text="❌ Отмена", callback_data=f"working_card:{request_id}:{day}")],
    ])


def working_delete_day_confirm_menu(day: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="✅ Да, удалить все", callback_data=f"working_delete_day_confirm:{day}")],
        [InlineKeyboardButton(text="❌ Отмена", callback_data=f"working_day:{day}")],
    ])


def working_search_results_menu(requests: list) -> InlineKeyboardMarkup:
    rows = [[InlineKeyboardButton(
        text=(
            ("⚠️ ДУБЛЬ · " if getattr(req, "_display_duplicate_count", 1) > 1 else "")
            + f"👤 {getattr(req, '_display_username', req.user_id)}"
            + f" · 💳 {getattr(req, '_display_tag', '—')}"
            + f" · 💶 {req.amount} €"
        ),
        callback_data=f"working_card:{req.id}:search",
    )] for req in requests]
    rows.append([InlineKeyboardButton(text="🔍 Новый поиск", callback_data="working_search")])
    rows.append([InlineKeyboardButton(text="⬅️ К датам", callback_data="working_dates")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def collection_choice_menu(request_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="✅ Я оплатил", callback_data=f"user_paid:{request_id}")],
        [InlineKeyboardButton(text="🟢 Ещё нужен", callback_data=f"collect_keep:{request_id}")],
        [InlineKeyboardButton(text="↩️ Вернуть PayPal", callback_data=f"collect_return_ask:{request_id}")],
    ])


def working_search_cancel_menu() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="❌ Отмена", callback_data="working_dates")]
    ])


def work_control_menu(
    enabled: bool,
    auto_issue_enabled: bool = False,
) -> InlineKeyboardMarkup:
    status = "🟢 Работа запущена" if enabled else "🔴 Работа остановлена"
    action = (
        InlineKeyboardButton(text="🛑 STOP WORK", callback_data="work_stop")
        if enabled else
        InlineKeyboardButton(text="🚀 START WORK", callback_data="work_start")
    )
    auto_action = (
        InlineKeyboardButton(
            text="⛔ Выключить автовыдачу",
            callback_data="auto_issue_off",
        )
        if auto_issue_enabled
        else InlineKeyboardButton(
            text="🤖 Включить автовыдачу",
            callback_data="auto_issue_on",
        )
    )
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text=status, callback_data="work_control")],
        [action],
        [auto_action],
        [InlineKeyboardButton(text="📅 Автопосты", callback_data="ap:list:0")],
        [InlineKeyboardButton(text="✏️ Текст Start Work", callback_data="work_edit:start")],
        [InlineKeyboardButton(text="🖼 Картинка Start Work", callback_data="work_image:start")],
        [InlineKeyboardButton(text="✏️ Текст Stop Work", callback_data="work_edit:stop")],
        [InlineKeyboardButton(text="🖼 Картинка Stop Work", callback_data="work_image:stop")],
        [InlineKeyboardButton(text="⬅️ В админ-панель", callback_data="admin_home")],
    ])


def work_edit_cancel_menu() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="❌ Отмена", callback_data="work_control")]
    ])


def work_image_edit_menu(kind: str, has_image: bool) -> InlineKeyboardMarkup:
    rows = []
    if has_image:
        rows.append([InlineKeyboardButton(text="🗑 Удалить картинку", callback_data=f"work_image_delete:{kind}")])
    rows.append([InlineKeyboardButton(text="❌ Отмена", callback_data="work_control")])
    return InlineKeyboardMarkup(inline_keyboard=rows)

# v1.7.0 CRM keyboards
def global_search_cancel_menu() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="❌ Отмена", callback_data="admin_home")]])


def global_search_results_menu(results: dict) -> InlineKeyboardMarkup:
    rows = []
    for user in results.get("users", [])[:10]:
        label = f"👤 {user_identity_label(user)}"
        rows.append([InlineKeyboardButton(text=label, callback_data=f"crm_user:{user.id}")])
    for req in results.get("requests", [])[:10]:
        rows.append([InlineKeyboardButton(text=f"📄 Заявка #{req.id} · {req.amount} €", callback_data=f"payment_card:{req.id}:all:0")])
    for tag in results.get("tags", [])[:10]:
        rows.append([InlineKeyboardButton(text=f"💳 {tag.tag} · {tag.status}", callback_data=f"paypal_card:{tag.id}:all")])
    rows.append([InlineKeyboardButton(text="🔍 Новый поиск", callback_data="global_search")])
    rows.append([InlineKeyboardButton(text="⬅️ В админ-панель", callback_data="admin_home")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def crm_user_menu(user_id: int, status: str) -> InlineKeyboardMarkup:
    rows = [
        [InlineKeyboardButton(text="💬 Сообщение через бота", callback_data=f"user_message_start:{user_id}")],
        [InlineKeyboardButton(text="💳 PayPal пользователя", callback_data=f"crm_user_paypals:{user_id}")],
        [InlineKeyboardButton(text="💰 Баланс и выплаты", callback_data=f"payout_user:{user_id}")],
        [
            InlineKeyboardButton(
                text="🎚 Лимит PayPal в работе",
                callback_data=f"user_paypal_limit:{user_id}:crm",
            )
        ],
    ]
    if status == "blocked":
        rows.append([InlineKeyboardButton(text="🔓 Разблокировать", callback_data=f"member_set:approved:{user_id}")])
    else:
        rows.append([InlineKeyboardButton(text="🚫 Заблокировать", callback_data=f"member_set:blocked:{user_id}")])
    rows.append([InlineKeyboardButton(text="⬅️ В админ-панель", callback_data="admin_home")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def user_paypal_limit_menu(
    user_id: int,
    current_limit: int | None,
    origin: str = "member",
) -> InlineKeyboardMarkup:
    origin = "crm" if origin == "crm" else "member"
    rows = [
        [
            InlineKeyboardButton(
                text="1",
                callback_data=f"user_paypal_limit_set:{user_id}:1:{origin}",
            ),
            InlineKeyboardButton(
                text="2",
                callback_data=f"user_paypal_limit_set:{user_id}:2:{origin}",
            ),
            InlineKeyboardButton(
                text="3",
                callback_data=f"user_paypal_limit_set:{user_id}:3:{origin}",
            ),
        ],
        [
            InlineKeyboardButton(
                text="5",
                callback_data=f"user_paypal_limit_set:{user_id}:5:{origin}",
            ),
            InlineKeyboardButton(
                text="10",
                callback_data=f"user_paypal_limit_set:{user_id}:10:{origin}",
            ),
            InlineKeyboardButton(
                text="20",
                callback_data=f"user_paypal_limit_set:{user_id}:20:{origin}",
            ),
        ],
        [
            InlineKeyboardButton(
                text="✏️ Ввести своё число",
                callback_data=f"user_paypal_limit_custom:{user_id}:{origin}",
            )
        ],
    ]
    if current_limit is not None:
        rows.append([
            InlineKeyboardButton(
                text="♻️ Убрать индивидуальный лимит",
                callback_data=f"user_paypal_limit_clear:{user_id}:{origin}",
            )
        ])
    back_callback = (
        f"crm_user:{user_id}"
        if origin == "crm"
        else f"member_card:{user_id}"
    )
    rows.append([
        InlineKeyboardButton(
            text="⬅️ К профилю",
            callback_data=back_callback,
        )
    ])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def statistics_period_menu() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="Сегодня", callback_data="stats_period:today"), InlineKeyboardButton(text="Вчера", callback_data="stats_period:yesterday")],
        [InlineKeyboardButton(text="7 дней", callback_data="stats_period:7d"), InlineKeyboardButton(text="30 дней", callback_data="stats_period:30d")],
        [InlineKeyboardButton(text="Всё время", callback_data="stats_period:all")],
        [InlineKeyboardButton(text="⬅️ В админ-панель", callback_data="admin_home")],
    ])


def quick_notify_menu(request_id: int, day: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="⏳ Заберу через 30 минут", callback_data=f"working_notify_ask:{request_id}:{day}")],
        [InlineKeyboardButton(text="⚠️ Только Friends & Family", callback_data=f"quick_notify:{request_id}:friends:{day}")],
        [InlineKeyboardButton(text="🔍 Платёж проверяется", callback_data=f"quick_notify:{request_id}:checking:{day}")],
        [InlineKeyboardButton(text="✅ Деньги поступили", callback_data=f"quick_notify:{request_id}:received:{day}")],
        [InlineKeyboardButton(text="✍️ Своё сообщение", callback_data=f"quick_notify_custom:{request_id}:{day}")],
        [InlineKeyboardButton(text="⬅️ Назад", callback_data=f"working_card:{request_id}:{day}")],
    ])


def content_menu(has_home_image: bool = False) -> InlineKeyboardMarkup:
    image_label = "🖼 Картинка приветствия ✅" if has_home_image else "🖼 Картинка приветствия"
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="📢 Создать рассылку", callback_data="broadcast_start")],
        [InlineKeyboardButton(text="🏠 Текст приветствия", callback_data="content_edit:home")],
        [InlineKeyboardButton(text=image_label, callback_data="content_home_image")],
        [InlineKeyboardButton(text="💳 Текст Получить PayPal", callback_data="content_edit:paypal")],
        [InlineKeyboardButton(text="🆘 Текст поддержки", callback_data="content_edit:support")],
        [InlineKeyboardButton(text="♻️ Сбросить приветствие", callback_data="content_reset:home")],
        [InlineKeyboardButton(text="♻️ Сбросить Получить PayPal", callback_data="content_reset:paypal")],
        [InlineKeyboardButton(text="♻️ Сбросить поддержку", callback_data="content_reset:support")],
        [InlineKeyboardButton(text="⬅️ В админ-панель", callback_data="admin_home")],
    ])


def content_cancel_menu() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="❌ Отмена", callback_data="content_menu")]])


def content_image_menu(has_image: bool) -> InlineKeyboardMarkup:
    rows = []
    if has_image:
        rows.append([InlineKeyboardButton(text="🗑 Удалить пользовательскую картинку", callback_data="content_home_image_delete")])
    rows.append([InlineKeyboardButton(text="❌ Отмена", callback_data="content_menu")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


# ==================== v2.2: БАЛАНС И РУЧНЫЕ ВЫПЛАТЫ ====================

def payout_method_menu(current: str) -> InlineKeyboardMarkup:
    crypto = "✅ CryptoBot" if current == "cryptobot" else "🤖 CryptoBot"
    rocket = "✅ xRocket" if current == "xrocket" else "🚀 xRocket"
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text=crypto, callback_data="set_payout_method:cryptobot")],
        [InlineKeyboardButton(text=rocket, callback_data="set_payout_method:xrocket")],
        [InlineKeyboardButton(text="⬅️ Главное меню", callback_data="home")],
    ])



def wallet_menu() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="⏳ ОЖИДАЮТ ВЫВОДА С PAYPAL", callback_data="my_paypals_list:withdrawal:0")],
        [InlineKeyboardButton(text="🔄 ОБНОВИТЬ БАЛАНС", callback_data="wallet")],
        [InlineKeyboardButton(text="💸 ИЗМЕНИТЬ СПОСОБ ВЫПЛАТЫ", callback_data="payout_method")],
        [InlineKeyboardButton(text="📜 ИСТОРИЯ ВЫПЛАТ", callback_data="payout_history:0")],
        [InlineKeyboardButton(text="⬅️ ГЛАВНОЕ МЕНЮ", callback_data="home")],
    ])


def payout_method_wallet_menu(current: str) -> InlineKeyboardMarkup:
    crypto = "✅ CryptoBot" if current == "cryptobot" else "🤖 CryptoBot"
    rocket = "✅ xRocket" if current == "xrocket" else "🚀 xRocket"
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text=crypto, callback_data="set_payout_method:cryptobot")],
        [InlineKeyboardButton(text=rocket, callback_data="set_payout_method:xrocket")],
        [InlineKeyboardButton(text="⬅️ В КОШЕЛЁК", callback_data="wallet")],
    ])


def payout_history_menu(rows, offset: int, has_next: bool, page_size: int = 10) -> InlineKeyboardMarkup:
    buttons = []
    for payout in rows:
        provider = "🤖" if payout.provider == "cryptobot" else "🚀"
        date = getattr(payout, "_display_date", "—")
        buttons.append([InlineKeyboardButton(
            text=f"✅ {date} · {float(payout.total_amount):.2f} USDT · {provider}",
            callback_data=f"payout_history_card:{payout.id}",
        )])
    nav = []
    if offset > 0:
        nav.append(InlineKeyboardButton(text="⬅️", callback_data=f"payout_history:{max(0, offset-page_size)}"))
    if has_next:
        nav.append(InlineKeyboardButton(text="➡️", callback_data=f"payout_history:{offset+page_size}"))
    if nav:
        buttons.append(nav)
    buttons.append([InlineKeyboardButton(text="⬅️ В КОШЕЛЁК", callback_data="wallet")])
    return InlineKeyboardMarkup(inline_keyboard=buttons)


def payout_history_card_menu(payout_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🎫 ПОЛУЧИТЬ ЧЕК ЕЩЁ РАЗ", callback_data=f"payout_receipt:{payout_id}")],
        [InlineKeyboardButton(text="⬅️ К ИСТОРИИ", callback_data="payout_history:0")],
    ])

def payouts_users_menu(rows, offset: int, has_next: bool, page_size: int = 10) -> InlineKeyboardMarkup:
    buttons = []
    for user, balance, entries in rows:
        name = user_identity_label(user)
        buttons.append([InlineKeyboardButton(
            text=f"{name} · {float(balance):.2f} USDT · {entries} начисл.",
            callback_data=f"payout_user:{user.id}",
        )])
    nav=[]
    if offset > 0:
        nav.append(InlineKeyboardButton(text="⬅️", callback_data=f"payouts_v22:{max(0, offset-page_size)}"))
    if has_next:
        nav.append(InlineKeyboardButton(text="➡️", callback_data=f"payouts_v22:{offset+page_size}"))
    if nav: buttons.append(nav)
    buttons.append([InlineKeyboardButton(text="🔄 Обновить", callback_data=f"payouts_v22:{offset}")])
    buttons.append([InlineKeyboardButton(text="⬅️ Админ-панель", callback_data="paypal_payments_hub")])
    return InlineKeyboardMarkup(inline_keyboard=buttons)


def payout_user_menu(user_id: int, has_balance: bool) -> InlineKeyboardMarkup:
    rows=[]
    if has_balance:
        rows.append([InlineKeyboardButton(text="💸 ВЫПЛАТИТЬ ОБЩИЙ БАЛАНС", callback_data=f"manual_payout_start:{user_id}")])
    rows.append([InlineKeyboardButton(text="👤 Открыть пользователя", callback_data=f"member_card:{user_id}")])
    rows.append([InlineKeyboardButton(text="💬 Сообщение через бота", callback_data=f"user_message_start:{user_id}")])
    rows.append([InlineKeyboardButton(text="⬅️ К выплатам", callback_data="payouts_v22:0")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def manual_payout_cancel_menu(user_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="❌ Отмена", callback_data=f"payout_user:{user_id}")]
    ])


def language_button():
    return InlineKeyboardButton(text="🌐 Language / Язык", callback_data="language")


def language_menu(current="ru"):
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text=("✅ " if current == "ru" else "") + "🇷🇺 Русский", callback_data="language_set:ru"),
         InlineKeyboardButton(text=("✅ " if current == "en" else "") + "🇬🇧 English", callback_data="language_set:en")],
        [InlineKeyboardButton(text="⬅️ Главное меню", callback_data="home")],
    ])


def with_language(markup=None):
    rows = list(markup.inline_keyboard) if markup else []
    return InlineKeyboardMarkup(inline_keyboard=[*rows, [language_button()]])
