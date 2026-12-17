from dataclasses import dataclass
from datetime import date, datetime, timedelta
from decimal import Decimal
import re

from typing import Awaitable, Callable, Optional
from zoneinfo import ZoneInfo

from sqlalchemy import BigInteger, DateTime, ForeignKey, Float, Integer, Numeric, String, UniqueConstraint, CheckConstraint, Index, select, text, func, or_, and_, case, literal, null, union_all, update, delete
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

from app.config import settings
from app.rules import MIN_PAYPAL_AMOUNT, valid_paypal_request_amount
from app.identity import user_id_query, literal_like


MOSCOW_TZ = ZoneInfo("Europe/Moscow")
UTC_TZ = ZoneInfo("UTC")


def _moscow_day_utc_bounds(day: date) -> tuple[datetime, datetime]:
    start_msk = datetime.combine(
        day,
        datetime.min.time(),
        tzinfo=MOSCOW_TZ,
    )
    end_msk = start_msk + timedelta(days=1)
    return (
        start_msk.astimezone(UTC_TZ).replace(tzinfo=None),
        end_msk.astimezone(UTC_TZ).replace(tzinfo=None),
    )


def _moscow_today() -> date:
    return datetime.now(UTC_TZ).astimezone(MOSCOW_TZ).date()


class Base(DeclarativeBase):
    pass


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    username: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    full_name: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    status: Mapped[str] = mapped_column(String(20), default="pending", index=True)
    applied_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    decided_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    decided_by: Mapped[Optional[int]] = mapped_column(BigInteger, nullable=True)
    payout_method: Mapped[str] = mapped_column(String(20), default="cryptobot", index=True)
    dt_payments_tag: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    dt_payments_tag_changed_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    language_selected_version: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    language_code: Mapped[str] = mapped_column(String(2), default="ru", server_default="ru")
    paypal_work_limit: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)


class PaypalTag(Base):
    __tablename__ = "paypal_tags"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    tag: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    status: Mapped[str] = mapped_column(String(20), default="available", index=True)
    issued_to_user_id: Mapped[Optional[int]] = mapped_column(BigInteger, nullable=True)
    issued_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    photo_file_id: Mapped[Optional[str]] = mapped_column(String(512), nullable=True)
    gender: Mapped[str] = mapped_column(String(12), default="male", index=True)
    gs_screenshot_file_id: Mapped[Optional[str]] = mapped_column(String(512), nullable=True)
    gestop_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True, index=True)
    gestop_date_source: Mapped[Optional[str]] = mapped_column(String(16), nullable=True)
    had_gestop: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    available_from: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    stock_announced_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)


class Request(Base):
    __tablename__ = "requests"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("users.id"), index=True)
    amount: Mapped[int] = mapped_column(Integer)
    status: Mapped[str] = mapped_column(String(32), default="waiting_issue", index=True)
    paypal_tag_id: Mapped[Optional[int]] = mapped_column(Integer, ForeignKey("paypal_tags.id"), nullable=True)
    # Snapshot at issuance: later Gestop must not relabel an earlier payment.
    paypal_was_gestop: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    screenshot_file_id: Mapped[Optional[str]] = mapped_column(String(512), nullable=True)
    admin_result_screenshot_file_id: Mapped[Optional[str]] = mapped_column(String(512), nullable=True)
    paypal_gender: Mapped[str] = mapped_column(String(12), default="male", index=True)
    processed_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    processed_by: Mapped[Optional[int]] = mapped_column(BigInteger, nullable=True)
    paid_clicked_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    payment_confirmed_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    payment_confirmed_by: Mapped[Optional[int]] = mapped_column(BigInteger, nullable=True)
    payment_refunded_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    payment_refunded_by: Mapped[Optional[int]] = mapped_column(BigInteger, nullable=True)
    payout_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    payout_by: Mapped[Optional[int]] = mapped_column(BigInteger, nullable=True)
    payout_percent: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    payout_amount: Mapped[Optional[float]] = mapped_column(Numeric(12, 2), nullable=True)
    paypal_withdrawn_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    paypal_withdrawn_by: Mapped[Optional[int]] = mapped_column(BigInteger, nullable=True)
    withdrawal_retry_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True, index=True)
    withdrawal_wait_count: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    happy_hours_campaign_id: Mapped[Optional[int]] = mapped_column(Integer, nullable=True, index=True)
    happy_hours_percent: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    happy_hours_locked_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    happy_hours_applied: Mapped[int] = mapped_column(Integer, default=0)
    wheel_bonus_percent: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    collection_notified_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    keep_confirmed_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    working_bucket_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)


class PaypalStockWaitlist(Base):
    __tablename__ = "paypal_stock_waitlist"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("users.id"), index=True)
    gender: Mapped[str] = mapped_column(String(12), index=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime,
        default=datetime.utcnow,
        server_default=func.now(),
    )
    # Pending through STOP, network failures and restarts. A short lease in
    # next_attempt_at also keeps competing workers from sending the same alert.
    attempts: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    next_attempt_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)


class UserPaypalExclusion(Base):
    """A PayPal that must never be issued to this user again."""
    __tablename__ = "user_paypal_exclusions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("users.id"), index=True)
    paypal_tag_id: Mapped[int] = mapped_column(Integer, ForeignKey("paypal_tags.id"), index=True)
    reason_code: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    reason_text: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime,
        default=datetime.utcnow,
        server_default=func.now(),
    )


class PaypalReturn(Base):
    __tablename__ = "paypal_returns"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    request_id: Mapped[int] = mapped_column(Integer, ForeignKey("requests.id"), unique=True, index=True)
    user_id: Mapped[int] = mapped_column(BigInteger, index=True)
    paypal_tag_id: Mapped[int] = mapped_column(Integer, ForeignKey("paypal_tags.id"), index=True)
    reason_code: Mapped[str] = mapped_column(String(32))
    reason_text: Mapped[str] = mapped_column(String(500))
    status: Mapped[str] = mapped_column(String(24), default="pending", index=True)
    admin_reason: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, server_default=func.now())
    resolved_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    resolved_by: Mapped[Optional[int]] = mapped_column(BigInteger, nullable=True)


class BalanceEntry(Base):
    __tablename__ = "balance_entries"
    __table_args__ = (CheckConstraint(
        "(request_id IS NOT NULL AND wheel_spin_id IS NULL) OR "
        "(request_id IS NULL AND wheel_spin_id IS NOT NULL)", name="ck_balance_origin"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("users.id"), index=True)
    request_id: Mapped[Optional[int]] = mapped_column(Integer, ForeignKey("requests.id"), unique=True, index=True, nullable=True)
    wheel_spin_id: Mapped[Optional[int]] = mapped_column(Integer, ForeignKey("wheel_spins.id"), unique=True, nullable=True)
    amount: Mapped[float] = mapped_column(Numeric(12, 2))
    status: Mapped[str] = mapped_column(String(20), default="available", index=True)
    payout_id: Mapped[Optional[int]] = mapped_column(Integer, nullable=True, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, server_default=func.now())
    paid_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)


class ManualPayout(Base):
    __tablename__ = "manual_payouts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("users.id"), index=True)
    total_amount: Mapped[float] = mapped_column(Numeric(12, 2))
    provider: Mapped[str] = mapped_column(String(20), index=True)
    admin_id: Mapped[int] = mapped_column(BigInteger)
    source_message_id: Mapped[Optional[int]] = mapped_column(BigInteger, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, server_default=func.now())


class WheelCampaign(Base):
    """One persistent promotion. Pausing never resets its prizes or balances."""
    __tablename__ = "wheel_campaign"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    enabled: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    revision: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    started_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    changed_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    changed_by: Mapped[Optional[int]] = mapped_column(BigInteger, nullable=True)
    jackpot_spin_id: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)


class WheelPeriod(Base):
    __tablename__ = "wheel_periods"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    started_at: Mapped[datetime] = mapped_column(DateTime)
    ended_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    started_by: Mapped[int] = mapped_column(BigInteger)
    ended_by: Mapped[Optional[int]] = mapped_column(BigInteger, nullable=True)


class WheelPayment(Base):
    """Eligibility is recorded only in the payment-confirmation transaction."""
    __tablename__ = "wheel_payments"
    request_id: Mapped[int] = mapped_column(Integer, ForeignKey("requests.id"), primary_key=True)
    user_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("users.id"), index=True)
    period_id: Mapped[int] = mapped_column(Integer, ForeignKey("wheel_periods.id"))
    amount: Mapped[int] = mapped_column(Integer)
    confirmed_at: Mapped[datetime] = mapped_column(DateTime)
    credited_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    cancelled_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)


class AdminWheelTrial(Base):
    __tablename__ = "admin_wheel_trials"
    __table_args__ = (
        UniqueConstraint("admin_id", "nonce", name="uq_admin_wheel_trial_nonce"),
        CheckConstraint("slot BETWEEN 1 AND 3", name="ck_admin_wheel_trial_slot"),
    )
    admin_id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    slot: Mapped[int] = mapped_column(Integer, primary_key=True)
    nonce: Mapped[Optional[str]] = mapped_column(String(80), nullable=True)
    prize: Mapped[Optional[str]] = mapped_column(String(16), nullable=True)


class WheelSpin(Base):
    __tablename__ = "wheel_spins"
    __table_args__ = (
        UniqueConstraint("user_id", "nonce", name="uq_wheel_user_nonce"),
        Index("ux_wheel_single_jackpot", "prize", unique=True,
              postgresql_where=text("prize = 'jackpot'"), sqlite_where=text("prize = 'jackpot'")),
    )
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("users.id"), index=True)
    nonce: Mapped[str] = mapped_column(String(80))
    prize: Mapped[str] = mapped_column(String(16))
    points: Mapped[int] = mapped_column(Integer, default=0)
    cash: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    used_request_id: Mapped[Optional[int]] = mapped_column(Integer, ForeignKey("requests.id"), unique=True, nullable=True)
    used_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)


class RopeProgress:
    state: Mapped[str] = mapped_column(String(10), default="ready")
    level: Mapped[int] = mapped_column(Integer, default=0)
    version: Mapped[int] = mapped_column(Integer, default=0)
    swing_at: Mapped[Optional[datetime]] = mapped_column(DateTime)
    landing_x: Mapped[Optional[float]] = mapped_column(Float)
    finished_at: Mapped[Optional[datetime]] = mapped_column(DateTime)
    points: Mapped[int] = mapped_column(Integer, default=0)


class AdminRopeTrial(RopeProgress, Base):
    __tablename__ = "admin_rope_trials"
    __table_args__ = (
        UniqueConstraint("admin_id", "slot", name="uq_admin_rope_slot"),
        UniqueConstraint("admin_id", "nonce", name="uq_admin_rope_nonce"),
        CheckConstraint("slot BETWEEN 1 AND 3", name="ck_admin_rope_slot"),
    )
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    admin_id: Mapped[int] = mapped_column(BigInteger)
    slot: Mapped[int] = mapped_column(Integer)
    nonce: Mapped[Optional[str]] = mapped_column(String(80))


class RopeRun(RopeProgress, Base):
    __tablename__ = "rope_runs"
    __table_args__ = (
        UniqueConstraint("user_id", "nonce", name="uq_rope_user_nonce"),
        Index("ux_rope_open_run", "user_id", unique=True,
              postgresql_where=text("state IN ('ready','swing','landed')"),
              sqlite_where=text("state IN ('ready','swing','landed')")),
        CheckConstraint("level BETWEEN 0 AND 3 AND points IN (0,1,3,7,12)", name="ck_rope_reward"),
    )
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("users.id"), index=True)
    nonce: Mapped[str] = mapped_column(String(80))
    cost: Mapped[int] = mapped_column(Integer)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    used_request_id: Mapped[Optional[int]] = mapped_column(Integer, ForeignKey("requests.id"), unique=True)
    used_at: Mapped[Optional[datetime]] = mapped_column(DateTime)


class HappyHoursCampaign(Base):
    __tablename__ = "happy_hours_campaigns"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    start_at: Mapped[datetime] = mapped_column(DateTime, index=True)
    end_at: Mapped[datetime] = mapped_column(DateTime, index=True)
    min_amount: Mapped[int] = mapped_column(Integer)
    percent: Mapped[int] = mapped_column(Integer)
    broadcast_text: Mapped[str] = mapped_column(String(4096))
    photo_file_id: Mapped[Optional[str]] = mapped_column(String(512), nullable=True)
    is_enabled: Mapped[int] = mapped_column(Integer, default=1, index=True)
    activated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    activated_by: Mapped[int] = mapped_column(BigInteger)
    ended_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    ended_by: Mapped[Optional[int]] = mapped_column(BigInteger, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class RateRule(Base):
    __tablename__ = "rate_rules"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    min_amount: Mapped[int] = mapped_column(Integer, unique=True, index=True)
    percent: Mapped[int] = mapped_column(Integer)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, server_default=func.now())


class AppSetting(Base):
    __tablename__ = "app_settings"

    key: Mapped[str] = mapped_column(String(64), primary_key=True)
    value: Mapped[str] = mapped_column(String(4096), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


DT_PAYMENTS_CHANNEL = "dt_payments_channel"


class DTPaymentsDelivery:
    channel_id: Mapped[int] = mapped_column(BigInteger)
    tag: Mapped[str] = mapped_column(String(32))
    amount: Mapped[int] = mapped_column(Integer)
    status: Mapped[str] = mapped_column(String(16), default="pending", index=True)
    next_attempt_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    message_id: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)


class DTPaymentsPost(DTPaymentsDelivery, Base):
    __tablename__ = "dt_payments_posts"

    request_id: Mapped[int] = mapped_column(ForeignKey("requests.id"), primary_key=True)
    confirmed_at: Mapped[datetime] = mapped_column(DateTime)


class DTPaymentsManual(DTPaymentsDelivery, Base):
    """Documented off-bot payments. These records don't participate in balances."""

    __tablename__ = "dt_payments_manual"
    __table_args__ = (
        UniqueConstraint("batch_key", "position", name="uq_dt_payments_manual_batch_position"),
        CheckConstraint("amount > 0 AND position > 0", name="ck_dt_payments_manual_positive"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    batch_key: Mapped[str] = mapped_column(String(64))
    position: Mapped[int] = mapped_column(Integer)
    recorded_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, index=True)


class AutoPost(Base):
    __tablename__ = "auto_posts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    creation_key: Mapped[str] = mapped_column(String(64), unique=True)
    name: Mapped[str] = mapped_column(String(80))
    body: Mapped[str] = mapped_column(String(4096))
    photo: Mapped[str] = mapped_column(String(512), default="")
    minute: Mapped[int] = mapped_column(Integer, index=True)
    enabled: Mapped[int] = mapped_column(Integer, default=1)
    revision: Mapped[int] = mapped_column(Integer, default=1)
    schedule_changed_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    deleted_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class AutoPostRun(Base):
    __tablename__ = "auto_post_runs"

    # A durable daily claim precedes any Telegram call, including across processes.
    post_id: Mapped[int] = mapped_column(Integer, ForeignKey("auto_posts.id"), primary_key=True)
    day: Mapped[str] = mapped_column(String(10), primary_key=True)
    revision: Mapped[int] = mapped_column(Integer)
    scheduled_at: Mapped[datetime] = mapped_column(DateTime)
    status: Mapped[str] = mapped_column(String(20))
    reason: Mapped[str] = mapped_column(String(120), default="")
    total: Mapped[int] = mapped_column(Integer, default=0)
    sent: Mapped[int] = mapped_column(Integer, default=0)
    failed: Mapped[int] = mapped_column(Integer, default=0)
    started_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    finished_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)


engine = create_async_engine(settings.database_url, pool_pre_ping=True, pool_recycle=1800)
SessionLocal = async_sessionmaker(engine, expire_on_commit=False, class_=AsyncSession)


async def grant_three_admin_trials(conn, admin_ids, marker, table):
    if not admin_ids:
        return False
    first = await conn.scalar(text("""
        INSERT INTO app_settings (key, value, updated_at)
        VALUES (:marker, 'granted', CURRENT_TIMESTAMP)
        ON CONFLICT (key) DO NOTHING RETURNING key
    """), {"marker": marker})
    if not first:
        return False
    await conn.execute(table.insert(), [
        {"admin_id": uid, "slot": slot} for uid in sorted(admin_ids) for slot in range(1, 4)
    ])
    return True


async def init_db() -> None:
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
        from app.wheel import migrate
        await migrate(conn)
        from app.rope import grant_admin_trials
        await grant_admin_trials(conn, settings.admin_ids)
        await _migrate_paypal_warmup(conn)
        await _migrate_stock_notifications(conn)
        await conn.execute(text("ALTER TABLE users ADD COLUMN IF NOT EXISTS language_code VARCHAR(2) NOT NULL DEFAULT 'ru'"))
        await conn.execute(text("ALTER TABLE users ADD COLUMN IF NOT EXISTS language_selected_version INTEGER NOT NULL DEFAULT 0"))

        # create_all не добавляет новые столбцы в уже существующие таблицы.
        # Поэтому обновляем таблицу users безопасными ALTER TABLE.
        await conn.execute(text("ALTER TABLE users ADD COLUMN IF NOT EXISTS full_name VARCHAR(255)"))
        await conn.execute(text("ALTER TABLE users ADD COLUMN IF NOT EXISTS status VARCHAR(20)"))
        await conn.execute(text("ALTER TABLE users ADD COLUMN IF NOT EXISTS applied_at TIMESTAMP"))
        await conn.execute(text("ALTER TABLE users ADD COLUMN IF NOT EXISTS decided_at TIMESTAMP"))
        await conn.execute(text("ALTER TABLE users ADD COLUMN IF NOT EXISTS decided_by BIGINT"))
        await conn.execute(text("ALTER TABLE users ADD COLUMN IF NOT EXISTS payout_method VARCHAR(20)"))
        await conn.execute(text("UPDATE users SET payout_method = 'cryptobot' WHERE payout_method IS NULL"))
        await conn.execute(text("ALTER TABLE users ALTER COLUMN payout_method SET DEFAULT 'cryptobot'"))
        await conn.execute(text("CREATE INDEX IF NOT EXISTS ix_users_payout_method ON users (payout_method)"))

        # v2.4.0: DT Payments public anonymous identity.
        await conn.execute(text("ALTER TABLE users ADD COLUMN IF NOT EXISTS dt_payments_tag VARCHAR(32)"))
        await conn.execute(text("ALTER TABLE users ADD COLUMN IF NOT EXISTS dt_payments_tag_changed_at TIMESTAMP"))
        await conn.execute(text(
            "CREATE UNIQUE INDEX IF NOT EXISTS ux_users_dt_payments_tag_lower "
            "ON users (lower(dt_payments_tag)) "
            "WHERE dt_payments_tag IS NOT NULL"
        ))

        # Все пользователи, которые были в базе до v1.3, сохраняют доступ.
        await conn.execute(text("UPDATE users SET status = 'approved' WHERE status IS NULL"))
        await conn.execute(text("ALTER TABLE users ALTER COLUMN status SET DEFAULT 'pending'"))
        await conn.execute(text("ALTER TABLE users ALTER COLUMN status SET NOT NULL"))
        await conn.execute(text("CREATE INDEX IF NOT EXISTS ix_users_status ON users (status)"))
        # v2.5.11: выборочный индивидуальный лимит PayPal в работе.
        # NULL = без индивидуального лимита, применяются обычные правила.
        await conn.execute(text(
            "ALTER TABLE users ADD COLUMN IF NOT EXISTS paypal_work_limit INTEGER"
        ))

        # v1.4: произвольная сумма, скриншот и история обработки заявок.
        await conn.execute(text("ALTER TABLE requests ADD COLUMN IF NOT EXISTS screenshot_file_id VARCHAR(512)"))
        await conn.execute(text("ALTER TABLE requests ADD COLUMN IF NOT EXISTS processed_at TIMESTAMP"))
        await conn.execute(text("ALTER TABLE requests ADD COLUMN IF NOT EXISTS processed_by BIGINT"))

        # v1.5: постоянная CRM оплат и контроль выплат клиентам.
        await conn.execute(text("ALTER TABLE requests ADD COLUMN IF NOT EXISTS paid_clicked_at TIMESTAMP"))
        await conn.execute(text("ALTER TABLE requests ADD COLUMN IF NOT EXISTS payment_confirmed_at TIMESTAMP"))
        await conn.execute(text("ALTER TABLE requests ADD COLUMN IF NOT EXISTS payment_confirmed_by BIGINT"))
        # v2.5.17: audit of a returned payment and cancelled unpaid accrual.
        await conn.execute(text("ALTER TABLE requests ADD COLUMN IF NOT EXISTS payment_refunded_at TIMESTAMP"))
        await conn.execute(text("ALTER TABLE requests ADD COLUMN IF NOT EXISTS payment_refunded_by BIGINT"))
        await conn.execute(text("ALTER TABLE requests ADD COLUMN IF NOT EXISTS payout_at TIMESTAMP"))
        await conn.execute(text("ALTER TABLE requests ADD COLUMN IF NOT EXISTS payout_by BIGINT"))
        # Старые подтверждённые оплаты становятся ожидающими выплаты.
        await conn.execute(text("UPDATE requests SET status = 'payout_pending' WHERE status = 'paid'"))
        await conn.execute(text("CREATE INDEX IF NOT EXISTS ix_requests_status ON requests (status)"))

        # v1.6: автоматический расчёт процентов и суммы к выплате.
        await conn.execute(text("ALTER TABLE requests ADD COLUMN IF NOT EXISTS payout_percent INTEGER"))
        await conn.execute(text("ALTER TABLE requests ADD COLUMN IF NOT EXISTS payout_amount NUMERIC(12,2)"))
        # v2.2.24: внутренний статус вывода денег с конкретного PayPal.
        await conn.execute(text("ALTER TABLE requests ADD COLUMN IF NOT EXISTS paypal_withdrawn_at TIMESTAMP"))
        await conn.execute(text("ALTER TABLE requests ADD COLUMN IF NOT EXISTS paypal_withdrawn_by BIGINT"))
        await conn.execute(text("ALTER TABLE requests ADD COLUMN IF NOT EXISTS withdrawal_retry_at TIMESTAMP"))
        await conn.execute(text("ALTER TABLE requests ADD COLUMN IF NOT EXISTS withdrawal_wait_count INTEGER NOT NULL DEFAULT 0"))
        await conn.execute(text("CREATE INDEX IF NOT EXISTS ix_requests_withdrawal_retry_at ON requests (withdrawal_retry_at)"))
        # v2.3.0: Happy Hours snapshot fields on requests.
        await conn.execute(text("ALTER TABLE requests ADD COLUMN IF NOT EXISTS happy_hours_campaign_id INTEGER"))
        await conn.execute(text("ALTER TABLE requests ADD COLUMN IF NOT EXISTS happy_hours_percent INTEGER"))
        await conn.execute(text("ALTER TABLE requests ADD COLUMN IF NOT EXISTS happy_hours_locked_at TIMESTAMP"))
        await conn.execute(text("ALTER TABLE requests ADD COLUMN IF NOT EXISTS happy_hours_applied INTEGER DEFAULT 0"))
        await conn.execute(text("UPDATE requests SET happy_hours_applied = 0 WHERE happy_hours_applied IS NULL"))
        await conn.execute(text("CREATE INDEX IF NOT EXISTS ix_requests_happy_hours_campaign_id ON requests (happy_hours_campaign_id)"))
        # v1.6.8: изображение, прикреплённое к отдельному PayPal.
        await conn.execute(text("ALTER TABLE paypal_tags ADD COLUMN IF NOT EXISTS photo_file_id VARCHAR(512)"))
        # v1.6.9: пол PayPal и GS-архив.
        await conn.execute(text("ALTER TABLE paypal_tags ADD COLUMN IF NOT EXISTS gender VARCHAR(12) DEFAULT 'male'"))
        await conn.execute(text("ALTER TABLE paypal_tags ADD COLUMN IF NOT EXISTS gs_screenshot_file_id VARCHAR(512)"))
        # v2.5.15: date of the current Gestop period; old dates may be unknown.
        await conn.execute(text("ALTER TABLE paypal_tags ADD COLUMN IF NOT EXISTS gestop_at TIMESTAMP"))
        await conn.execute(text("ALTER TABLE paypal_tags ADD COLUMN IF NOT EXISTS gestop_date_source VARCHAR(16)"))
        await conn.execute(text("CREATE INDEX IF NOT EXISTS ix_paypal_tags_gestop_at ON paypal_tags (gestop_at)"))
        # v2.5.16: permanent tag history and an admin-only request snapshot.
        await conn.execute(text("ALTER TABLE paypal_tags ADD COLUMN IF NOT EXISTS had_gestop INTEGER NOT NULL DEFAULT 0"))
        # NULL distinguishes existing requests during the one-time backfill.
        await conn.execute(text("ALTER TABLE requests ADD COLUMN IF NOT EXISTS paypal_was_gestop INTEGER"))
        await conn.execute(text("ALTER TABLE requests ADD COLUMN IF NOT EXISTS paypal_gender VARCHAR(12) DEFAULT 'male'"))
        # v2.5.2: доказательство результата проверки (возврат / PayPal умер).
        await conn.execute(text("ALTER TABLE requests ADD COLUMN IF NOT EXISTS admin_result_screenshot_file_id VARCHAR(512)"))
        await conn.execute(text("CREATE INDEX IF NOT EXISTS ix_paypal_tags_gender ON paypal_tags (gender)"))
        await conn.execute(text("CREATE INDEX IF NOT EXISTS ix_requests_paypal_gender ON requests (paypal_gender)"))

        # v2.5.7: персональный стоп-лист PayPal для пользователя.
        # Если пользователь отказался от конкретного PayPal с указанной
        # причиной, этот PayPal больше никогда не выдаётся именно ему.
        await conn.execute(text("""
            CREATE TABLE IF NOT EXISTS user_paypal_exclusions (
                id SERIAL PRIMARY KEY,
                user_id BIGINT NOT NULL REFERENCES users(id),
                paypal_tag_id INTEGER NOT NULL REFERENCES paypal_tags(id),
                reason_code VARCHAR(32),
                reason_text VARCHAR(500),
                created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
            )
        """))
        await conn.execute(text("""
            CREATE UNIQUE INDEX IF NOT EXISTS ux_user_paypal_exclusions_user_tag
            ON user_paypal_exclusions (user_id, paypal_tag_id)
        """))
        await conn.execute(text("""
            CREATE INDEX IF NOT EXISTS ix_user_paypal_exclusions_user_id
            ON user_paypal_exclusions (user_id)
        """))
        await conn.execute(text("""
            CREATE INDEX IF NOT EXISTS ix_user_paypal_exclusions_paypal_tag_id
            ON user_paypal_exclusions (paypal_tag_id)
        """))

        # Backfill old explicit returns too. The 30-minute collection return
        # has no user-selected reason, so it is intentionally excluded.
        await conn.execute(text("""
            INSERT INTO user_paypal_exclusions (
                user_id,
                paypal_tag_id,
                reason_code,
                reason_text,
                created_at
            )
            SELECT
                pr.user_id,
                pr.paypal_tag_id,
                pr.reason_code,
                pr.reason_text,
                pr.created_at
            FROM paypal_returns pr
            WHERE pr.reason_code NOT IN ('warning_return', 'admin_recall')
            ON CONFLICT (user_id, paypal_tag_id) DO NOTHING
        """))

        # v2.5.8: remove exclusions accidentally created by admin recalls.
        # Admin taking a PayPal is not a user refusal.
        await conn.execute(text("""
            DELETE FROM user_paypal_exclusions
            WHERE reason_code = 'admin_recall'
        """))

        # v1.6.4: возвраты и массовый сбор PayPal.
        await conn.execute(text("ALTER TABLE requests ADD COLUMN IF NOT EXISTS collection_notified_at TIMESTAMP"))
        await conn.execute(text("ALTER TABLE requests ADD COLUMN IF NOT EXISTS keep_confirmed_at TIMESTAMP"))
        # v2.3.1: отдельная дата группировки PayPal в разделе «В работе».
        # Реальное время выдачи processed_at не переписывается.
        await conn.execute(text("ALTER TABLE requests ADD COLUMN IF NOT EXISTS working_bucket_at TIMESTAMP"))
        # v1.6.5: режим Start Work / Stop Work и редактируемые уведомления.
        await conn.execute(text("""
            INSERT INTO app_settings (key, value, updated_at) VALUES
            ('work_enabled', '0', CURRENT_TIMESTAMP),
            ('auto_issue_enabled', '0', CURRENT_TIMESTAMP),
            ('start_work_message', '🚀 <b>START WORK</b>\n\nПриём заявок на PayPal открыт. Можно создавать новые заявки.', CURRENT_TIMESTAMP),
            ('stop_work_message', '🛑 <b>STOP WORK</b>\n\nПриём новых заявок на PayPal остановлен. Продолжайте работу только с уже выданными PayPal.', CURRENT_TIMESTAMP),
            ('start_work_image', '', CURRENT_TIMESTAMP),
            ('stop_work_image', '', CURRENT_TIMESTAMP),
            ('content_home_text', '━━━━━━━━━━━━━━━━━━\n<b>DT TEAM · PAYPAL SERVICE</b>\n━━━━━━━━━━━━━━━━━━\n\n👋 Добро пожаловать в закрытый сервис DT Team.\n\nПолучайте PayPal, отслеживайте заявки и выплаты в одном месте.\n\n{status}\n\n━━━━━━━━━━━━━━━━━━', CURRENT_TIMESTAMP),
            ('content_home_image', '', CURRENT_TIMESTAMP),
            ('content_paypal_text', '━━━━━━━━━━━━━━━━━━\n<b>💳 НОВАЯ ЗАЯВКА</b>\n━━━━━━━━━━━━━━━━━━\n\nВведите необходимую сумму в евро одним числом.\n\nПример: <code>150</code>\n\nСледующий шаг — выбор типа PayPal\n\n━━━━━━━━━━━━━━━━━━', CURRENT_TIMESTAMP),
            ('content_support_text', '🆘 <b>ПОДДЕРЖКА</b>\n\nЕсли у вас возникли вопросы,\nобратитесь в службу поддержки.\n\n💬 <b>Чат поддержки:</b>\n@workzin\n@profitgeld', CURRENT_TIMESTAMP)
            ON CONFLICT (key) DO NOTHING
        """))
        # v2.3.0: Happy Hours draft configuration. Times are entered/displayed as Europe/Moscow.
        await conn.execute(text("""
            INSERT INTO app_settings (key, value, updated_at) VALUES
            ('happy_hours_start_time', '13:00', CURRENT_TIMESTAMP),
            ('happy_hours_end_time', '17:00', CURRENT_TIMESTAMP),
            ('happy_hours_min_amount', '100', CURRENT_TIMESTAMP),
            ('happy_hours_percent', '80', CURRENT_TIMESTAMP),
            ('happy_hours_text', '🔥 <b>СЧАСТЛИВЫЕ ЧАСЫ DT TEAM</b>\n\nТолько с {start} до {end} МСК!\n\n💶 От {min_amount} €\n🚀 Выплата — {percent}%\n\nПолучите PayPal во время акции и отправьте оплату на проверку до {end} МСК, чтобы повышенный процент зафиксировался.', CURRENT_TIMESTAMP),
            ('happy_hours_photo', '', CURRENT_TIMESTAMP)
            ON CONFLICT (key) DO NOTHING
        """))
        await conn.execute(text("CREATE INDEX IF NOT EXISTS ix_paypal_returns_status ON paypal_returns (status)"))
        # Для существующей таблицы задаём серверное значение даты: raw SQL INSERT иначе не применяет Python default.
        await conn.execute(text("ALTER TABLE rate_rules ALTER COLUMN created_at SET DEFAULT CURRENT_TIMESTAMP"))
        await conn.execute(text("INSERT INTO rate_rules (min_amount, percent, created_at) VALUES (50, 60, CURRENT_TIMESTAMP) ON CONFLICT (min_amount) DO NOTHING"))
        await conn.execute(text("INSERT INTO rate_rules (min_amount, percent, created_at) VALUES (100, 70, CURRENT_TIMESTAMP) ON CONFLICT (min_amount) DO NOTHING"))
        await _migrate_personal_home(conn)
        await _migrate_home_rates_v2522(conn)
        await conn.execute(text("""
            WITH matched_rates AS (
                SELECT req.id AS request_id, rule.percent
                FROM requests AS req
                JOIN LATERAL (
                    SELECT rr.percent
                    FROM rate_rules AS rr
                    WHERE rr.min_amount <= req.amount
                    ORDER BY rr.min_amount DESC
                    LIMIT 1
                ) AS rule ON TRUE
                WHERE req.status IN ('withdrawal_pending', 'payout_pending', 'paid_out')
                  AND (req.payout_percent IS NULL OR req.payout_amount IS NULL)
            )
            UPDATE requests AS req
            SET payout_percent = matched_rates.percent,
                payout_amount = ROUND((req.amount * matched_rates.percent / 100.0)::numeric, 2)
            FROM matched_rates
            WHERE req.id = matched_rates.request_id
        """))


        # v2.2: переносим существующие начисления в журнал баланса.
        await conn.execute(text("""
            INSERT INTO balance_entries (user_id, request_id, amount, status, created_at, paid_at)
            SELECT r.user_id, r.id, r.payout_amount,
                   CASE WHEN r.status = 'paid_out' THEN 'paid'
                        WHEN r.status = 'withdrawal_pending' THEN 'held' ELSE 'available' END,
                   COALESCE(r.payment_confirmed_at, r.updated_at, CURRENT_TIMESTAMP),
                   CASE WHEN r.status = 'paid_out' THEN COALESCE(r.payout_at, r.updated_at, CURRENT_TIMESTAMP) ELSE NULL END
            FROM requests r
            WHERE r.status IN ('withdrawal_pending', 'payout_pending', 'paid_out')
              AND r.payout_amount IS NOT NULL
              AND NOT EXISTS (SELECT 1 FROM balance_entries b WHERE b.request_id = r.id)
        """))

    await _backfill_withdrawal_holds()
    # Replace automatic legacy tags while preserving tags chosen by users.
    await _backfill_dt_payments_tags()
    await _backfill_gestop_dates()
    await _backfill_gestop_history()
    async with engine.begin() as conn:
        await conn.execute(text("ALTER TABLE requests ALTER COLUMN paypal_was_gestop SET DEFAULT 0"))
        await conn.execute(text("ALTER TABLE requests ALTER COLUMN paypal_was_gestop SET NOT NULL"))


async def _migrate_personal_home(conn) -> None:
    """Apply the approved home and 40 EUR tier once, preserving old content."""
    from app.ui import HOME_SUMMARY_TEMPLATE, request_amount_caption

    claimed = await conn.scalar(text("""
        INSERT INTO app_settings (key, value, updated_at)
        VALUES ('migration_personal_home_v2521', '1', CURRENT_TIMESTAMP)
        ON CONFLICT (key) DO NOTHING RETURNING key
    """))
    if claimed is None:
        return
    replacements = {
        "content_home_text": HOME_SUMMARY_TEMPLATE,
        "content_home_image": "",
        "content_paypal_text": request_amount_caption(),
    }
    for key, value in replacements.items():
        await conn.execute(text("""
            INSERT INTO app_settings (key, value, updated_at)
            SELECT :backup, value, CURRENT_TIMESTAMP FROM app_settings WHERE key = :key
            ON CONFLICT (key) DO NOTHING
        """), {"backup": key + "_before_v2521", "key": key})
        await conn.execute(text("""
            INSERT INTO app_settings (key, value, updated_at) VALUES (:key, :value, CURRENT_TIMESTAMP)
            ON CONFLICT (key) DO UPDATE SET value = EXCLUDED.value, updated_at = CURRENT_TIMESTAMP
        """), {"key": key, "value": value})
    await conn.execute(text("""
        INSERT INTO rate_rules (min_amount, percent, created_at) VALUES (40, 50, CURRENT_TIMESTAMP)
        ON CONFLICT (min_amount) DO UPDATE SET percent = 50
    """))


async def _migrate_home_rates_v2522(conn) -> None:
    """Remove obsolete user-facing rate blocks and set the requested base rate once."""
    from app.ui import remove_old_placeholder

    claimed = await conn.scalar(text("""
        INSERT INTO app_settings (key, value, updated_at)
        VALUES ('migration_home_rates_v2522', '1', CURRENT_TIMESTAMP)
        ON CONFLICT (key) DO NOTHING RETURNING key
    """))
    if claimed is None:
        return
    for key, token in (("content_home_text", "rates"), ("content_paypal_text", "minimum")):
        old = await conn.scalar(text("SELECT value FROM app_settings WHERE key = :key"), {"key": key})
        if old is None:
            continue
        await conn.execute(text("""
            INSERT INTO app_settings (key, value, updated_at) VALUES (:key, :value, CURRENT_TIMESTAMP)
            ON CONFLICT (key) DO NOTHING
        """), {"key": key + "_before_v2522", "value": old})
        await conn.execute(text("""
            UPDATE app_settings SET value = :value, updated_at = CURRENT_TIMESTAMP WHERE key = :key
        """), {"key": key, "value": remove_old_placeholder(old, token)})
    await conn.execute(text("""
        INSERT INTO app_settings (key, value, updated_at)
        SELECT 'rate_100_before_v2522', CAST(percent AS VARCHAR), CURRENT_TIMESTAMP
        FROM rate_rules WHERE min_amount = 100
        ON CONFLICT (key) DO NOTHING
    """))
    await conn.execute(text("""
        INSERT INTO rate_rules (min_amount, percent, created_at) VALUES (100, 70, CURRENT_TIMESTAMP)
        ON CONFLICT (min_amount) DO UPDATE SET percent = 70
    """))


async def _backfill_withdrawal_holds() -> None:
    """Hold only unpaid legacy accruals without evidence of PayPal withdrawal.

    Idempotent; paid, cancelled and already withdrawn rows are untouched.
    No retry deadline is invented for old requests.
    """
    async with SessionLocal() as session:
        await session.execute(text("""
            UPDATE balance_entries SET status = 'held'
            WHERE status = 'available' AND payout_id IS NULL AND paid_at IS NULL
              AND request_id IN (
                  SELECT id FROM requests WHERE status = 'payout_pending'
                    AND paypal_withdrawn_at IS NULL AND payout_at IS NULL
              )
        """))
        await session.execute(text("""
            UPDATE requests SET status = 'withdrawal_pending'
            WHERE status = 'payout_pending' AND paypal_withdrawn_at IS NULL AND payout_at IS NULL
              AND id IN (SELECT request_id FROM balance_entries WHERE status = 'held'
                         AND payout_id IS NULL AND paid_at IS NULL)
        """))
        await session.commit()


async def _backfill_gestop_dates() -> None:
    """Recover only evidenced dates, without changing statuses or existing dates.

    Old manual marks did not save timestamps. A historical event may precede
    the latest manual mark, so recovered dates are explicitly approximate.
    """
    async with SessionLocal() as session:
        await session.execute(text("""
            UPDATE paypal_tags AS tag
            SET gestop_at = history.gestop_at, gestop_date_source = 'history'
            FROM (
                SELECT paypal_tag_id, MAX(occurred_at) AS gestop_at
                FROM (
                    SELECT paypal_tag_id, resolved_at AS occurred_at
                    FROM paypal_returns
                    WHERE status = 'gestoppt'
                    UNION ALL
                    SELECT r.paypal_tag_id,
                        CASE WHEN r.status = 'returned_gestoppt' THEN COALESCE(pr.resolved_at, r.updated_at)
                             ELSE COALESCE(r.processed_at, r.updated_at) END AS occurred_at
                    FROM requests r
                    LEFT JOIN paypal_returns pr
                      ON pr.request_id = r.id AND pr.status = 'gestoppt'
                    WHERE r.status IN (
                        'returned_gestoppt', 'admin_recalled_gestoppt',
                        'paypal_limited', 'payment_returned'
                    )
                ) AS events
                WHERE occurred_at IS NOT NULL
                GROUP BY paypal_tag_id
            ) AS history
            WHERE tag.id = history.paypal_tag_id
              AND tag.status = 'gestoppt'
              AND tag.gestop_at IS NULL
        """))
        await session.commit()


async def _backfill_gestop_history() -> None:
    """Keep evidence even for old Gestops whose exact date is unknown.

    Only open, already reissued requests inherit the marker on upgrade.
    Closed payments cannot reliably be dated relative to old manual Gestops.
    NULL request snapshots are migrated once, never reinterpreted on restart.
    """
    async with SessionLocal() as session:
        await session.execute(text("""
            UPDATE paypal_tags SET had_gestop = 1
            WHERE status = 'gestoppt' OR gestop_at IS NOT NULL
               OR id IN (SELECT paypal_tag_id FROM paypal_returns WHERE status = 'gestoppt')
               OR id IN (
                   SELECT paypal_tag_id FROM requests
                   WHERE status IN ('returned_gestoppt', 'admin_recalled_gestoppt',
                                    'paypal_limited', 'payment_returned')
               )
        """))
        await session.execute(text("""
            UPDATE requests SET paypal_was_gestop = 1
            WHERE paypal_was_gestop IS NULL
              AND status IN ('paypal_issued', 'waiting_check', 'not_found')
              AND paypal_tag_id IN (
                  SELECT id FROM paypal_tags
                  WHERE had_gestop = 1 AND status != 'gestoppt'
              )
        """))
        await session.execute(text("UPDATE requests SET paypal_was_gestop = 0 WHERE paypal_was_gestop IS NULL"))
        await session.commit()


def _mark_tag_gestop(tag: PaypalTag, now: datetime) -> None:
    # Clicking Gestop again must not reset its age or invent a missing date.
    if tag.status != "gestoppt":
        tag.gestop_at = now
        tag.gestop_date_source = "exact"
    tag.status = "gestoppt"
    tag.had_gestop = 1


DT_PAYMENTS_ANON_PREFIX = "anonim-"
DT_PAYMENTS_TAG_CHANGE_COOLDOWN = timedelta(days=7)
DT_PAYMENTS_RESERVED_TAGS = {
    "ADMIN", "ADMINISTRATOR", "OWNER", "SUPPORT",
    "DTTEAM", "DT_TEAM", "DTPAYMENTS", "DT_PAYMENTS",
}


def _needs_anonymous_dt_payments_tag(user: User) -> bool:
    return not user.dt_payments_tag or (
        user.dt_payments_tag_changed_at is None
        and not user.dt_payments_tag.startswith(DT_PAYMENTS_ANON_PREFIX)
    )


async def _assign_anonymous_dt_payments_tag(session: AsyncSession) -> str:
    # Allocate a public serial independently of the Telegram user ID.
    while True:
        number = await session.scalar(text("""
            INSERT INTO app_settings (key, value, updated_at)
            VALUES ('dt_payments_anon_number', '10000', CURRENT_TIMESTAMP)
            ON CONFLICT (key) DO UPDATE SET
                value = CAST(CAST(app_settings.value AS BIGINT) + 1 AS TEXT),
                updated_at = CURRENT_TIMESTAMP
            RETURNING value
        """))
        tag = f"{DT_PAYMENTS_ANON_PREFIX}{number}"
        reserved = await session.scalar(select(DTPaymentsManual.id).where(DTPaymentsManual.tag == tag).limit(1))
        if reserved is None:
            return tag


async def _backfill_dt_payments_tags() -> None:
    async with SessionLocal() as session, session.begin():
        users = await session.scalars(
            select(User).where(or_(
                User.dt_payments_tag.is_(None),
                User.dt_payments_tag == "",
                and_(User.dt_payments_tag_changed_at.is_(None),
                     ~User.dt_payments_tag.startswith(DT_PAYMENTS_ANON_PREFIX)),
            )).order_by(User.id).with_for_update()
        )
        for user in users:
            user.dt_payments_tag = await _assign_anonymous_dt_payments_tag(session)


async def get_or_create_user(user_id: int, username: str | None, full_name: str | None = None) -> User:
    async with SessionLocal() as session:
        user = await session.get(User, user_id, with_for_update=True)
        if user is None:
            user = User(
                id=user_id,
                username=username,
                full_name=full_name,
                status="pending",
                dt_payments_tag=await _assign_anonymous_dt_payments_tag(session),
            )
            session.add(user)
        else:
            user.username = username
            user.full_name = full_name
            if _needs_anonymous_dt_payments_tag(user):
                user.dt_payments_tag = await _assign_anonymous_dt_payments_tag(session)
        await session.commit()
        await session.refresh(user)
        return user


async def get_user(user_id: int) -> User | None:
    async with SessionLocal() as session:
        return await session.get(User, user_id)


async def set_user_language(user_id: int, language: str) -> bool:
    if language not in {"ru", "en"}:
        return False
    async with SessionLocal() as session, session.begin():
        user = await session.get(User, user_id, with_for_update=True)
        if user is None:
            return False
        user.language_code = language
        if user.status == "approved":
            from app.onboarding import VERSION
            user.language_selected_version = VERSION
        return True


async def sync_user_profile(
    user_id: int,
    username: str | None,
    full_name: str | None,
) -> User | None:
    """Refresh Telegram profile fields without changing access/status."""
    async with SessionLocal() as session:
        user = await session.get(User, user_id)
        if user is None:
            return None

        changed = False
        if user.username != username:
            user.username = username
            changed = True
        if user.full_name != full_name:
            user.full_name = full_name
            changed = True

        if changed:
            await session.commit()
            await session.refresh(user)
        return user


async def submit_membership_application(user_id: int) -> User | None:
    async with SessionLocal() as session:
        user = await session.get(User, user_id)
        if user is None or user.status in {"approved", "blocked"}:
            return user
        if user.applied_at is None:
            user.applied_at = datetime.utcnow()
        user.status = "pending"
        await session.commit()
        await session.refresh(user)
        return user


async def set_user_access_status(user_id: int, status: str, admin_id: int) -> User | None:
    if status not in {"approved", "rejected", "blocked", "pending"}:
        raise ValueError("Unsupported user status")

    async with SessionLocal() as session:
        user = await session.get(User, user_id)
        if user is None:
            return None
        user.status = status
        user.decided_at = datetime.utcnow()
        user.decided_by = admin_id
        await session.commit()
        await session.refresh(user)
        return user


def paypal_stock_now() -> datetime:
    return datetime.utcnow()


async def _migrate_paypal_warmup(conn) -> None:
    # Existing stock stays immediately available: no backfill or deadline reset.
    if conn.dialect.name == "sqlite":
        columns = {row[1] for row in (await conn.execute(text("PRAGMA table_info(paypal_tags)"))).all()}
        for column in ("available_from", "stock_announced_at"):
            if column not in columns:
                await conn.execute(text(f"ALTER TABLE paypal_tags ADD COLUMN {column} TIMESTAMP"))
    else:
        for column in ("available_from", "stock_announced_at"):
            await conn.execute(text(f"ALTER TABLE paypal_tags ADD COLUMN IF NOT EXISTS {column} TIMESTAMP"))
    await conn.execute(text(
        "CREATE INDEX IF NOT EXISTS ix_paypal_tags_available_from ON paypal_tags (available_from)"
    ))


async def _migrate_stock_notifications(conn) -> None:
    table = "paypal_stock_waitlist"
    sqlite = conn.dialect.name == "sqlite"
    if sqlite:
        existing = {row[1] for row in await conn.execute(text(f"PRAGMA table_info({table})"))}
    for name, kind in (("attempts", "INTEGER NOT NULL DEFAULT 0"), ("next_attempt_at", "TIMESTAMP")):
        if sqlite and name in existing:
            continue
        guard = "" if sqlite else "IF NOT EXISTS "
        await conn.execute(text(f"ALTER TABLE {table} ADD COLUMN {guard}{name} {kind}"))


def paypal_is_warming(tag: PaypalTag) -> bool:
    return tag.available_from is not None and tag.available_from > paypal_stock_now()


def _paypal_available_condition(now: datetime | None = None):
    return and_(
        PaypalTag.status == "available",
        or_(PaypalTag.available_from.is_(None), PaypalTag.available_from <= (now or paypal_stock_now())),
    )


def _paypal_warming_condition(now: datetime | None = None):
    return and_(PaypalTag.status == "available", PaypalTag.available_from > (now or paypal_stock_now()))


def _paypal_stock_condition(status: str, now: datetime | None = None):
    if status == "available":
        return _paypal_available_condition(now)
    if status == "warming":
        return _paypal_warming_condition(now)
    return PaypalTag.status == status


def _paypal_availability_deadline(delay_hours: int) -> datetime | None:
    if type(delay_hours) is not int or delay_hours not in (0, 24):
        raise ValueError("PayPal delay must be 0 or 24 hours")
    return paypal_stock_now() + timedelta(hours=24) if delay_hours else None


async def claim_matured_paypal_stock() -> set[str]:
    """Mark matured tags once. Actual delivery is tracked separately per subscriber."""
    async with SessionLocal() as session:
        async with session.begin():
            now = paypal_stock_now()
            tags = list(await session.scalars(
                select(PaypalTag).where(
                    _paypal_available_condition(now),
                    PaypalTag.available_from.is_not(None),
                    PaypalTag.stock_announced_at.is_(None),
                ).order_by(PaypalTag.id).with_for_update(skip_locked=True).limit(1000)
            ))
            for tag in tags:
                tag.stock_announced_at = now
            return {tag.gender for tag in tags if tag.gender in {"male", "female"}}


async def release_warming_paypals(*, tag_id: int | None = None) -> int:
    """End the wait for eligible stock, optionally restricted to one PayPal."""
    async with SessionLocal() as session, session.begin():
        now = paypal_stock_now()
        query = update(PaypalTag).where(_paypal_warming_condition(now))
        if tag_id is not None:
            query = query.where(PaypalTag.id == tag_id)
        result = await session.execute(query.values(available_from=now))
        return result.rowcount


async def get_warming_paypal_page(offset: int = 0, limit: int = 15) -> dict:
    size = max(1, min(int(limit), 15))
    condition = _paypal_warming_condition()
    async with SessionLocal() as session:
        total = int(await session.scalar(select(func.count(PaypalTag.id)).where(condition)) or 0)
        offset = min(max(0, int(offset)), max(0, ((total - 1) // size) * size))
        rows = list(await session.scalars(select(PaypalTag).where(condition)
            .order_by(PaypalTag.available_from, PaypalTag.id).offset(offset).limit(size)))
        return {"rows": rows, "total": total, "offset": offset, "page_size": size,
                "has_next": offset + size < total}


async def add_paypal_tag(tag: str, photo_file_id: str | None = None, gender: str = "male", *, delay_hours: int = 0) -> tuple[PaypalTag | None, bool]:
    """Добавляет один PayPal. Возвращает (объект, был_дубликат)."""
    available_from = _paypal_availability_deadline(delay_hours)
    async with SessionLocal() as session:
        exists = await session.scalar(select(PaypalTag).where(PaypalTag.tag == tag))
        if exists:
            return exists, True
        item = PaypalTag(tag=tag, photo_file_id=photo_file_id, gender=gender, available_from=available_from)
        if available_from is not None:
            item.created_at = available_from - timedelta(hours=24)
        session.add(item)
        await session.commit()
        await session.refresh(item)
        return item, False


async def add_paypal_tags(tags: list[str], gender: str = "male", *, delay_hours: int = 0) -> tuple[int, int]:
    available_from = _paypal_availability_deadline(delay_hours)
    added = 0
    duplicates = 0
    async with SessionLocal() as session:
        for tag in tags:
            exists = await session.scalar(select(PaypalTag).where(PaypalTag.tag == tag))
            if exists:
                duplicates += 1
                continue
            item = PaypalTag(tag=tag, gender=gender, available_from=available_from)
            if available_from is not None:
                item.created_at = available_from - timedelta(hours=24)
            session.add(item)
            added += 1
        await session.commit()
    return added, duplicates


async def count_active_requests(user_id: int) -> int:
    active_statuses = {"waiting_issue"}
    async with SessionLocal() as session:
        return int(await session.scalar(
            select(func.count()).select_from(Request).where(
                Request.user_id == user_id, Request.status.in_(active_statuses)
            )
        ) or 0)


PAYPAL_WORK_LIMIT_STATUSES = (
    "waiting_issue",
    "paypal_issued",
    "waiting_check",
)


async def get_user_paypal_work_limit_status(user_id: int) -> dict:
    """Return personal limit and currently occupied PayPal work slots.

    A slot is occupied while the request:
    - waits for PayPal issuance;
    - has an issued PayPal and waits for payment;
    - waits for payment verification.

    withdrawal_pending/payout_pending/paid_out do not occupy a slot because work with that
    PayPal is already finished from the user's side.
    """
    async with SessionLocal() as session:
        user = await session.get(User, user_id)
        if user is None:
            return {
                "exists": False,
                "limit": None,
                "used": 0,
                "remaining": None,
                "reached": False,
            }

        used = int(
            await session.scalar(
                select(func.count(Request.id)).where(
                    Request.user_id == user_id,
                    Request.status.in_(PAYPAL_WORK_LIMIT_STATUSES),
                )
            )
            or 0
        )
        limit = (
            int(user.paypal_work_limit)
            if user.paypal_work_limit is not None
            else None
        )
        return {
            "exists": True,
            "limit": limit,
            "used": used,
            "remaining": (
                max(0, limit - used)
                if limit is not None
                else None
            ),
            "reached": bool(limit is not None and used >= limit),
        }


async def set_user_paypal_work_limit(
    user_id: int,
    limit: int | None,
) -> User | None:
    if limit is not None and not (1 <= int(limit) <= 999):
        raise ValueError("PayPal work limit must be between 1 and 999")

    async with SessionLocal() as session:
        user = await session.get(User, user_id, with_for_update=True)
        if user is None:
            return None
        user.paypal_work_limit = int(limit) if limit is not None else None
        await session.commit()
        await session.refresh(user)
        return user


async def create_request_with_work_limit(
    user_id: int,
    amount: int,
    screenshot_file_id: str | None = None,
    paypal_gender: str = "male",
) -> tuple[Request | None, dict]:
    """Atomically create a request while respecting a personal work limit."""
    if not valid_paypal_request_amount(amount):
        return None, {"reason": "invalid_amount", "minimum": MIN_PAYPAL_AMOUNT}
    async with SessionLocal() as session:
        async with session.begin():
            user = await session.get(User, user_id, with_for_update=True)
            if user is None:
                return None, {
                    "reason": "user_not_found",
                    "limit": None,
                    "used": 0,
                }

            limit = (
                int(user.paypal_work_limit)
                if user.paypal_work_limit is not None
                else None
            )
            used = int(
                await session.scalar(
                    select(func.count(Request.id)).where(
                        Request.user_id == user_id,
                        Request.status.in_(PAYPAL_WORK_LIMIT_STATUSES),
                    )
                )
                or 0
            )

            if limit is not None and used >= limit:
                return None, {
                    "reason": "work_limit",
                    "limit": limit,
                    "used": used,
                }

            req = Request(
                user_id=user_id,
                amount=amount,
                screenshot_file_id=screenshot_file_id,
                paypal_gender=paypal_gender,
            )
            session.add(req)

        await session.refresh(req)
        return req, {
            "reason": "created",
            "limit": limit,
            "used": used + 1,
        }


async def create_request(user_id: int, amount: int, screenshot_file_id: str | None = None, paypal_gender: str = "male") -> Request:
    if not valid_paypal_request_amount(amount):
        raise ValueError("PayPal request amount must be an integer from 40 to 100000 EUR")
    async with SessionLocal() as session:
        req = Request(user_id=user_id, amount=amount, screenshot_file_id=screenshot_file_id, paypal_gender=paypal_gender)
        session.add(req)
        await session.commit()
        await session.refresh(req)
        return req


async def get_request(request_id: int) -> Request | None:
    async with SessionLocal() as session:
        return await session.get(Request, request_id)


async def issue_paypal(request_id: int) -> tuple[Request | None, PaypalTag | None]:
    async with SessionLocal() as session:
        async with session.begin():
            req = await session.get(Request, request_id, with_for_update=True)
            if req is None or req.status != "waiting_issue":
                return req, None
            if not valid_paypal_request_amount(req.amount):
                return req, None

            # Lock the user row too, so two manual/auto issuances for the
            # same user cannot race past the individual limit.
            user = await session.get(User, req.user_id, with_for_update=True)
            if user is not None and user.paypal_work_limit is not None:
                limit = int(user.paypal_work_limit)
                used = int(
                    await session.scalar(
                        select(func.count(Request.id)).where(
                            Request.user_id == req.user_id,
                            Request.status.in_(PAYPAL_WORK_LIMIT_STATUSES),
                        )
                    )
                    or 0
                )
                # The current waiting_issue request already occupies one slot.
                # Conversion waiting_issue -> paypal_issued does not increase
                # used, so equality is allowed; only overflow is blocked.
                if used > limit:
                    return req, None

            refused_by_user = (
                select(UserPaypalExclusion.id)
                .where(
                    UserPaypalExclusion.user_id == req.user_id,
                    UserPaypalExclusion.paypal_tag_id == PaypalTag.id,
                )
                .exists()
            )
            tag = await session.scalar(
                select(PaypalTag)
                .where(
                    _paypal_available_condition(),
                    PaypalTag.gender == req.paypal_gender,
                    ~refused_by_user,
                )
                .order_by(PaypalTag.id)
                .with_for_update(skip_locked=True)
                .limit(1)
            )
            if tag is None:
                return req, None

            now = datetime.utcnow()
            tag.status = "issued"
            tag.issued_to_user_id = req.user_id
            tag.issued_at = now

            req.paypal_tag_id = tag.id
            req.paypal_was_gestop = int(bool(tag.had_gestop))
            req.status = "paypal_issued"
            req.processed_at = now
            req.updated_at = now
            req.working_bucket_at = now

            # Happy Hours applies only to PayPal actually issued while the
            # manually launched campaign is active. Older PayPal never become
            # promo-eligible retroactively.
            campaign = await session.scalar(
                select(HappyHoursCampaign)
                .where(
                    HappyHoursCampaign.is_enabled == 1,
                    HappyHoursCampaign.start_at <= now,
                    HappyHoursCampaign.end_at > now,
                )
                .order_by(HappyHoursCampaign.id.desc())
                .limit(1)
            )
            req.happy_hours_campaign_id = campaign.id if campaign else None
            req.happy_hours_percent = None
            req.happy_hours_locked_at = None
            req.happy_hours_applied = 0

        await session.refresh(req)
        await session.refresh(tag)
        return req, tag


async def update_request_amount(request_id: int, amount: int, user_id: int | None = None) -> Request | None:
    """Replace the single current amount for a request.

    When user_id is supplied, only the request owner may change it and only
    while PayPal has been issued and within the user's permitted amount range.
    Admin flows call it without user_id to record the actual received amount.
    Confirmed amounts are frozen to match the balance ledger.
    """
    if user_id is not None and not valid_paypal_request_amount(amount):
        return None
    async with SessionLocal() as session:
        req = await session.get(Request, request_id, with_for_update=True)
        if req is None:
            return None
        if user_id is not None and (req.user_id != user_id or req.status != "paypal_issued"):
            return None
        if req.status not in {"waiting_issue", "paypal_issued", "waiting_check"}:
            return None
        req.amount = amount
        req.updated_at = datetime.utcnow()
        await session.commit()
        await session.refresh(req)
        return req


async def mark_paid_by_user(request_id: int, user_id: int) -> bool:
    async with SessionLocal() as session:
        req = await session.get(Request, request_id, with_for_update=True)
        if req is None or req.user_id != user_id or req.status != "paypal_issued":
            return False
        # Old buttons and already stored amounts must obey the same policy as edits.
        if not valid_paypal_request_amount(req.amount):
            return False

        now = datetime.utcnow()
        req.status = "waiting_check"
        req.paid_clicked_at = now
        req.updated_at = now

        # A previously locked Happy Hours rate survives a later re-check.
        # Otherwise lock it only when ALL conditions are true:
        # PayPal was issued during this campaign, amount meets the threshold,
        # and the user sends the payment to check before the campaign ends.
        if req.happy_hours_percent is None and req.happy_hours_campaign_id is not None:
            campaign = await session.get(
                HappyHoursCampaign,
                req.happy_hours_campaign_id,
            )
            if (
                campaign is not None
                and campaign.is_enabled == 1
                # campaign_id is assigned only by issue_paypal while the
                # campaign is active, so it is the authoritative proof that
                # this PayPal was taken during Happy Hours.
                and campaign.start_at <= now < campaign.end_at
                and req.amount >= campaign.min_amount
            ):
                req.happy_hours_percent = campaign.percent
                req.happy_hours_locked_at = now

        await session.commit()
        return True


async def set_request_status(request_id: int, status: str, admin_id: int | None = None) -> Request | None:
    async with SessionLocal() as session:
        req = await session.get(Request, request_id)
        if req is None:
            return None
        req.status = status
        req.updated_at = datetime.utcnow()
        if admin_id is not None:
            req.processed_by = admin_id
            req.processed_at = datetime.utcnow()
        await session.commit()
        await session.refresh(req)
        return req


async def get_user_requests(user_id: int) -> list[Request]:
    async with SessionLocal() as session:
        rows = await session.scalars(
            select(Request)
            .where(Request.user_id == user_id)
            .order_by(Request.id.desc())
            .limit(10)
        )
        return list(rows)


async def count_user_requests_by_statuses(user_id: int, statuses: tuple[str, ...]) -> int:
    async with SessionLocal() as session:
        return int(await session.scalar(
            select(func.count(Request.id)).where(
                Request.user_id == user_id,
                Request.status.in_(statuses),
            )
        ) or 0)


async def get_user_requests_by_statuses(
    user_id: int,
    statuses: tuple[str, ...],
    limit: int = 50,
    offset: int = 0,
) -> list[Request]:
    async with SessionLocal() as session:
        rows = await session.scalars(
            select(Request)
            .where(Request.user_id == user_id, Request.status.in_(statuses))
            .order_by(Request.updated_at.desc(), Request.id.desc())
            .offset(offset)
            .limit(limit)
        )
        return list(rows)


async def get_user_profit_summary(user_id: int) -> dict[str, float | int | datetime | None]:
    async with SessionLocal() as session:
        total, count, last_at = (await session.execute(
            select(
                func.coalesce(func.sum(Request.payout_amount), 0),
                func.count(Request.id),
                func.max(Request.payout_at),
            ).where(Request.user_id == user_id, Request.status == "paid_out")
        )).one()
        pending = await session.scalar(
            select(func.coalesce(func.sum(Request.payout_amount), 0)).where(
                Request.user_id == user_id, Request.status == "payout_pending"
            )
        )
        held = await session.scalar(
            select(func.coalesce(func.sum(BalanceEntry.amount), 0)).where(
                BalanceEntry.user_id == user_id, BalanceEntry.status == "held"
            )
        )
        count_int = int(count or 0)
        total_float = float(total or 0)
        return {
            "total": total_float,
            "count": count_int,
            "average": total_float / count_int if count_int else 0.0,
            "last_at": last_at,
            "pending": float(pending or 0), "held": float(held or 0),
        }


async def get_requestable_paypal_gender_counts(
    user_id: int | None = None,
) -> dict[str, int]:
    """Stock available for NEW requests.

    When user_id is supplied, PayPals previously refused by that specific
    user are excluded from their personal stock count.

    waiting_issue requests reserve one PayPal of their selected gender.
    This prevents the bot from accepting more requests than the current
    physical stock can satisfy before the admin issues them.
    """
    async with SessionLocal() as session:
        return await _requestable_paypal_gender_counts(session, user_id)


async def _requestable_paypal_gender_counts(session: AsyncSession, user_id: int | None) -> dict[str, int]:
    free_stmt = select(
        PaypalTag.gender,
        func.count(PaypalTag.id),
    ).where(_paypal_available_condition())

    if user_id is not None:
        refused_by_user = (
            select(UserPaypalExclusion.id)
            .where(
                UserPaypalExclusion.user_id == user_id,
                UserPaypalExclusion.paypal_tag_id == PaypalTag.id,
            )
            .exists()
        )
        free_stmt = free_stmt.where(~refused_by_user)

    free_rows = (
        await session.execute(
            free_stmt.group_by(PaypalTag.gender)
        )
    ).all()
    pending_rows = (
        await session.execute(
            select(Request.paypal_gender, func.count(Request.id))
            .where(Request.status == "waiting_issue")
            .group_by(Request.paypal_gender)
        )
    ).all()

    free = {"male": 0, "female": 0}
    pending = {"male": 0, "female": 0}

    for gender, count in free_rows:
        normalized = (gender or "").lower()
        if normalized in free:
            free[normalized] += int(count or 0)

    for gender, count in pending_rows:
        normalized = (gender or "").lower()
        if normalized in pending:
            pending[normalized] += int(count or 0)

    male = max(0, free["male"] - pending["male"])
    female = max(0, free["female"] - pending["female"])
    return {
        "male": male,
        "female": female,
        "total": male + female,
        "free_male": free["male"],
        "free_female": free["female"],
        "reserved_male": pending["male"],
        "reserved_female": pending["female"],
    }


async def subscribe_paypal_stock_waitlist(
    user_id: int,
    gender: str,
) -> bool:
    """Subscribe once to male/female/any stock replenishment."""
    if gender not in {"male", "female", "any"}:
        raise ValueError("Unsupported stock waitlist gender")

    async with SessionLocal() as session:
        # Serialize double taps, including submissions from two surfaces.
        await session.get(User, user_id, with_for_update=True)
        existing = await session.scalar(
            select(PaypalStockWaitlist).where(
                PaypalStockWaitlist.user_id == user_id,
                PaypalStockWaitlist.gender == gender,
            )
        )
        if existing is not None:
            return False

        session.add(
            PaypalStockWaitlist(
                user_id=user_id,
                gender=gender,
            )
        )
        await session.commit()
        return True


async def list_paypal_stock_waiters(gender: str, *, due_only: bool = False) -> list[int]:
    """Users waiting for the selected gender or any PayPal."""
    if gender not in {"male", "female"}:
        return []
    wait = PaypalStockWaitlist
    stmt = select(wait.user_id).where(wait.gender.in_((gender, "any")))
    if due_only:
        stmt = stmt.join(User, User.id == wait.user_id).where(
            User.status == "approved",
            or_(wait.next_attempt_at.is_(None), wait.next_attempt_at <= paypal_stock_now()),
        )
    async with SessionLocal() as session:
        return list(await session.scalars(stmt.distinct().order_by(wait.user_id)))


@dataclass(frozen=True)
class StockNotice:
    ids: tuple[int, ...]
    lease_until: datetime
    attempts: int
    count: int


async def claim_stock_notice(user_id: int, gender: str) -> StockNotice | None:
    """Claim overlapping subscriptions together. Never hold a DB lock during Telegram I/O."""
    if gender not in {"male", "female"}:
        return None
    async with SessionLocal() as session, session.begin():
        user = await session.get(User, user_id, with_for_update={"skip_locked": True})
        if user is None or user.status != "approved":
            return None
        rows = list(await session.scalars(select(PaypalStockWaitlist).where(
            PaypalStockWaitlist.user_id == user_id,
            PaypalStockWaitlist.gender.in_((gender, "any")),
        ).with_for_update()))
        now = paypal_stock_now()
        if not rows or any(row.next_attempt_at and row.next_attempt_at > now for row in rows):
            return None
        count = (await _requestable_paypal_gender_counts(session, user_id))[gender]
        if not count or await session.scalar(select(AppSetting.value).where(AppSetting.key == "work_enabled")) != "1":
            return None
        lease_until = now + timedelta(minutes=2)
        for row in rows:
            row.next_attempt_at = lease_until
        return StockNotice(tuple(row.id for row in rows), lease_until, max(row.attempts for row in rows), count)


async def finish_stock_notice(notice: StockNotice, *, retry_seconds: int | None = None) -> None:
    """A late response cannot clear a newer subscription or another worker's lease."""
    wait = PaypalStockWaitlist
    claimed = (wait.id.in_(notice.ids), wait.next_attempt_at == notice.lease_until)
    async with SessionLocal() as session, session.begin():
        if retry_seconds is None:
            await session.execute(delete(wait).where(*claimed))
        else:
            await session.execute(update(wait).where(*claimed).values(
                attempts=notice.attempts + 1,
                next_attempt_at=paypal_stock_now() + timedelta(seconds=retry_seconds),
            ))


async def get_paypal_stock_waitlist_counts() -> dict[str, int]:
    async with SessionLocal() as session:
        rows = (
            await session.execute(
                select(
                    PaypalStockWaitlist.gender,
                    func.count(PaypalStockWaitlist.id),
                )
                .group_by(PaypalStockWaitlist.gender)
            )
        ).all()
        result = {"male": 0, "female": 0, "any": 0, "total": 0}
        for gender, count in rows:
            normalized = (gender or "").lower()
            if normalized in result:
                result[normalized] = int(count or 0)
        result["total"] = (
            result["male"] + result["female"] + result["any"]
        )
        return result


async def count_available_tags() -> int:
    async with SessionLocal() as session:
        return int(await session.scalar(select(func.count(PaypalTag.id)).where(_paypal_available_condition())) or 0)


async def get_user_counts() -> dict[str, int]:
    from sqlalchemy import func

    counts = {"all": 0, "pending": 0, "approved": 0, "rejected": 0, "blocked": 0}
    async with SessionLocal() as session:
        counts["all"] = int(await session.scalar(select(func.count()).select_from(User)) or 0)
        rows = await session.execute(select(User.status, func.count(User.id)).group_by(User.status))
        for status, count in rows.all():
            if status in counts:
                counts[status] = int(count)
    return counts


async def list_users(status: str = "all", offset: int = 0, limit: int = 10) -> tuple[list[User], bool]:
    async with SessionLocal() as session:
        query = select(User)
        if status != "all":
            query = query.where(User.status == status)
        query = query.order_by(User.created_at.desc(), User.id.desc()).offset(offset).limit(limit + 1)
        rows = list(await session.scalars(query))
        return rows[:limit], len(rows) > limit


async def search_users(query_text: str, limit: int = 10) -> list[User]:
    is_id, user_id = user_id_query(query_text)
    if is_id:
        user = await get_user(user_id) if user_id is not None else None
        return [user] if user else []
    value = query_text.strip().lstrip("@").strip()
    if not value:
        return []
    pattern = f"%{literal_like(value)}%"
    async with SessionLocal() as session:
        conditions = [User.username.ilike(pattern, escape="\\"), User.full_name.ilike(pattern, escape="\\")]
        rows = await session.scalars(
            select(User).where(or_(*conditions)).order_by(
                (func.lower(User.username) == value.lower()).desc().nulls_last(), User.created_at.desc(), User.id.desc()
            ).limit(limit)
        )
        return list(rows)


async def search_users_by_tag(query_text: str, limit: int = 20) -> list[User]:
    """Legacy entry point: accept exact Telegram ID or search usernames."""
    is_id, user_id = user_id_query(query_text)
    if is_id:
        user = await get_user(user_id) if user_id is not None else None
        return [user] if user else []
    value = query_text.strip().lstrip("@").strip()
    if not value:
        return []

    async with SessionLocal() as session:
        rows = await session.scalars(
            select(User)
            .where(User.username.is_not(None), User.username.ilike(f"%{literal_like(value)}%", escape="\\"))
            .order_by(
                # Exact username first, then prefix matches, then newest users.
                (func.lower(User.username) == value.lower()).desc(),
                User.username.ilike(f"{literal_like(value)}%", escape="\\").desc(),
                User.created_at.desc(),
                User.id.desc(),
            )
            .limit(limit)
        )
        return list(rows)


async def count_user_paypals(user_id: int) -> int:
    from sqlalchemy import func

    async with SessionLocal() as session:
        return int(await session.scalar(
            select(func.count()).select_from(PaypalTag).where(PaypalTag.issued_to_user_id == user_id)
        ) or 0)


async def count_waiting_requests() -> int:
    async with SessionLocal() as session:
        return int(await session.scalar(
            select(func.count()).select_from(Request).where(Request.status == "waiting_issue")
        ) or 0)


async def list_waiting_requests(offset: int = 0, limit: int = 10) -> tuple[list[Request], bool]:
    async with SessionLocal() as session:
        rows = list(await session.scalars(
            select(Request)
            .where(Request.status == "waiting_issue")
            .order_by(Request.created_at.asc(), Request.id.asc())
            .offset(offset)
            .limit(limit + 1)
        ))
        return rows[:limit], len(rows) > limit


async def get_paypal_tag(tag_id: int | None) -> PaypalTag | None:
    if tag_id is None:
        return None
    async with SessionLocal() as session:
        return await session.get(PaypalTag, tag_id)


PAYMENT_FILTERS = {
    "check": ("waiting_check",),
    "payout": ("withdrawal_pending",),
    "withdraw_wait": ("withdrawal_pending",),
    "ready": ("payout_pending",),
    "paidout": ("paid_out",),
    "notfound": ("not_found",),
    "refunded": ("payment_refunded",),
    "gs": ("gs",),
    "waiting": ("paypal_issued",),
    "all": ("paypal_issued", "waiting_check", "withdrawal_pending", "payout_pending", "paid_out", "not_found", "gs", "payment_refunded"),
}


async def get_payment_counts() -> dict[str, int]:
    """Счётчики платёжных очередей.

    В активной категории «Выплаченные» показываются только выплаты за последние
    24 часа. Старые записи остаются в БД и продолжают участвовать в статистике.
    """
    counts = {"check": 0, "payout": 0, "paidout": 0, "notfound": 0, "refunded": 0, "waiting": 0, "all": 0}
    paid_cutoff = datetime.utcnow() - timedelta(hours=24)
    async with SessionLocal() as session:
        rows = await session.execute(
            select(Request.status, func.count(Request.id))
            .where(Request.status.in_(PAYMENT_FILTERS["all"]))
            .group_by(Request.status)
        )
        raw = {status: int(count) for status, count in rows.all()}
        recent_paid = int(await session.scalar(
            select(func.count(Request.id)).where(
                Request.status == "paid_out",
                Request.payout_at.is_not(None),
                Request.payout_at >= paid_cutoff,
            )
        ) or 0)
    counts["check"] = raw.get("waiting_check", 0)
    withdrawal = await get_paypal_withdrawal_counts()
    counts["payout"] = withdrawal["first_attempt"]
    counts["withdraw_wait"] = withdrawal["waiting_24"]
    counts["retry_ready"] = withdrawal["retry_ready"]
    counts["ready"] = raw.get("payout_pending", 0)
    counts["paidout"] = recent_paid
    counts["notfound"] = raw.get("not_found", 0)
    counts["refunded"] = raw.get("payment_refunded", 0)
    counts["waiting"] = raw.get("paypal_issued", 0)
    # «Все» остаётся полной историей платёжных заявок, включая старые выплаты.
    counts["all"] = sum(raw.values())
    return counts


async def list_payment_requests(filter_name: str, offset: int = 0, limit: int = 10) -> tuple[list[Request], bool]:
    statuses = PAYMENT_FILTERS.get(filter_name, PAYMENT_FILTERS["all"])
    query = select(Request).where(Request.status.in_(statuses))
    if filter_name == "payout":
        query = query.where(Request.withdrawal_retry_at.is_(None))
    elif filter_name == "withdraw_wait":
        query = query.where(Request.withdrawal_retry_at.is_not(None))
    if filter_name == "paidout":
        # Не удаляем выплату из БД: спустя 24 часа она лишь исчезает из активного списка.
        paid_cutoff = datetime.utcnow() - timedelta(hours=24)
        query = query.where(
            Request.payout_at.is_not(None),
            Request.payout_at >= paid_cutoff,
        )
    async with SessionLocal() as session:
        if filter_name == "withdraw_wait":
            query = query.order_by(Request.withdrawal_retry_at.asc(), Request.id.asc())
        elif filter_name == "payout":
            query = query.order_by(
                Request.paypal_withdrawn_at.is_not(None).asc(),
                Request.updated_at.desc(),
                Request.id.desc(),
            )
        else:
            query = query.order_by(Request.updated_at.desc(), Request.id.desc())

        rows = list(await session.scalars(
            query
            .offset(offset)
            .limit(limit + 1)
        ))
        return rows[:limit], len(rows) > limit


async def get_paypal_withdrawal_counts() -> dict[str, int]:
    async with SessionLocal() as session:
        async def count(*conditions):
            return int(await session.scalar(select(func.count(Request.id)).where(*conditions)) or 0)
        waiting = Request.status == "withdrawal_pending"
        first = await count(waiting, Request.withdrawal_retry_at.is_(None))
        scheduled = await count(waiting, Request.withdrawal_retry_at.is_not(None))
        ready = await count(waiting, Request.withdrawal_retry_at <= datetime.utcnow())
        withdrawn = await count(Request.status == "payout_pending")
        return {"not_withdrawn": first + scheduled, "withdrawn": withdrawn,
                "total": first + scheduled + withdrawn, "first_attempt": first,
                "waiting_24": scheduled, "retry_ready": ready}


async def mark_paypal_withdrawn(request_id: int, admin_id: int) -> tuple[Request | None, str]:
    """Release one held accrual atomically, with payout/refund lock ordering."""
    async with SessionLocal() as session:
        async with session.begin():
            user_id = await session.scalar(select(Request.user_id).where(Request.id == request_id))
            if user_id is None:
                return None, "not_found"
            await session.get(User, user_id, with_for_update=True)
            entry = await session.scalar(select(BalanceEntry).where(BalanceEntry.request_id == request_id).with_for_update())
            req = await session.get(Request, request_id, with_for_update=True)
            if req is None:
                return None, "not_found"
            if req.paypal_withdrawn_at is not None:
                return req, "already_done"
            if req.status != "withdrawal_pending":
                return req, "not_pending"
            if (entry is None or entry.status != "held" or entry.user_id != user_id
                    or entry.payout_id is not None or entry.paid_at is not None or req.payout_at is not None):
                return req, "no_held_entry"
            now = datetime.utcnow()
            entry.status = "available"
            req.status = "payout_pending"
            req.paypal_withdrawn_at = now
            req.paypal_withdrawn_by = admin_id
            req.updated_at = now
            from app.wheel import on_withdrawal
            await on_withdrawal(session, req)
        await session.refresh(req)
        return req, "done"


async def wait_paypal_withdrawal(request_id: int, expected_count: int) -> tuple[Request | None, str]:
    """Start/restart 24 hours once per current button; stale clicks cannot extend it."""
    async with SessionLocal() as session:
        req = await session.get(Request, request_id, with_for_update=True)
        if req is None or req.status != "withdrawal_pending" or req.paypal_withdrawn_at is not None:
            return req, "not_pending"
        if (req.withdrawal_wait_count or 0) != expected_count:
            return req, "stale"
        now = datetime.utcnow()
        if req.withdrawal_retry_at is not None and req.withdrawal_retry_at > now:
            return req, "already_waiting"
        req.withdrawal_wait_count = expected_count + 1
        req.withdrawal_retry_at = now + timedelta(hours=24)
        req.updated_at = now
        await session.commit()
        await session.refresh(req)
        return req, "waiting"


async def _queue_dt_payments_post(session: AsyncSession, req: Request, user: User | None) -> None:
    setting = await session.get(AppSetting, DT_PAYMENTS_CHANNEL)
    if (setting and re.fullmatch(r"-100[0-9]{1,15}", setting.value)
            and user is not None and req.payment_confirmed_at is not None):
        if _needs_anonymous_dt_payments_tag(user):
            user.dt_payments_tag = await _assign_anonymous_dt_payments_tag(session)
        session.add(DTPaymentsPost(request_id=req.id, channel_id=int(setting.value),
                                   tag=user.dt_payments_tag, amount=req.amount,
                                   confirmed_at=req.payment_confirmed_at))


async def confirm_payment(request_id: int, admin_id: int) -> Request | None:
    async with SessionLocal() as session:
        user_id = await session.scalar(select(Request.user_id).where(Request.id == request_id))
        if user_id is None:
            return None
        user = await session.get(User, user_id, with_for_update=True)
        req = await session.get(Request, request_id, with_for_update=True)
        if req is None or req.status != "waiting_check":
            return None
        percent, is_happy = await _get_effective_request_rate(session, req)
        if percent is None:
            return None
        req.status = "withdrawal_pending"
        from app.wheel import on_confirmation
        percent = await on_confirmation(session, req, percent)
        req.payout_percent = percent
        req.payout_amount = round(req.amount * percent / 100, 2)
        req.happy_hours_applied = 1 if is_happy else 0
        req.payment_confirmed_by = admin_id
        req.updated_at = datetime.utcnow()
        existing_entry = await session.scalar(select(BalanceEntry).where(BalanceEntry.request_id == req.id))
        if existing_entry is None:
            session.add(BalanceEntry(
                user_id=req.user_id,
                request_id=req.id,
                amount=req.payout_amount,
                status="held",
            ))
        await _queue_dt_payments_post(session, req, user)
        await session.commit()
        await session.refresh(req)
        return req


async def confirm_working_payment(request_id: int, admin_id: int) -> Request | None:
    """Confirm money directly from the admin card of an issued PayPal.

    The configured rate is applied automatically and one balance entry is
    created for the request. Repeated callback presses cannot duplicate it.
    """
    async with SessionLocal() as session:
        user_id = await session.scalar(select(Request.user_id).where(Request.id == request_id))
        if user_id is None:
            return None
        user = await session.get(User, user_id, with_for_update=True)
        req = await session.get(Request, request_id, with_for_update=True)
        if req is None or req.status != "paypal_issued":
            return None
        percent = await _get_rate_percent(session, req.amount)
        if percent is None:
            return None
        now = datetime.utcnow()
        req.status = "withdrawal_pending"
        from app.wheel import on_confirmation
        percent = await on_confirmation(session, req, percent)
        req.payout_percent = percent
        req.payout_amount = round(req.amount * percent / 100, 2)
        req.happy_hours_applied = 0
        req.payment_confirmed_by = admin_id
        req.updated_at = now
        existing_entry = await session.scalar(
            select(BalanceEntry).where(BalanceEntry.request_id == req.id)
        )
        if existing_entry is None:
            session.add(BalanceEntry(
                user_id=req.user_id,
                request_id=req.id,
                amount=req.payout_amount,
                status="held",
            ))
        if req.paypal_tag_id is not None:
            tag = await session.get(
                PaypalTag,
                req.paypal_tag_id,
                with_for_update=True,
            )
            if tag is not None:
                remaining_req = await session.scalar(
                    select(Request)
                    .where(
                        Request.paypal_tag_id == req.paypal_tag_id,
                        Request.status == "paypal_issued",
                        Request.id != req.id,
                    )
                    .order_by(Request.id.desc())
                    .limit(1)
                )
                if remaining_req is None:
                    tag.status = "used"
                    tag.issued_to_user_id = None
                else:
                    tag.status = "issued"
                    tag.issued_to_user_id = remaining_req.user_id
                    tag.issued_at = (
                        remaining_req.processed_at
                        or remaining_req.updated_at
                        or remaining_req.created_at
                    )
        await _queue_dt_payments_post(session, req, user)
        await session.commit()
        await session.refresh(req)
        return req


async def get_payment_balance_entry(request_id: int) -> BalanceEntry | None:
    async with SessionLocal() as session:
        return await session.scalar(select(BalanceEntry).where(BalanceEntry.request_id == request_id))


async def refund_confirmed_payment(request_id: int, admin_id: int) -> tuple[Request | None, str]:
    """Record a full external refund and cancel exactly one unpaid accrual.

    Lock user -> balance entry -> request, the same order as manual payout.
    Keep the original payment and accrual amounts for audit; only active
    balances exclude the cancelled entry. No PayPal transfer is performed.
    """
    async with SessionLocal() as session:
        async with session.begin():
            user_id = await session.scalar(select(Request.user_id).where(Request.id == request_id))
            if user_id is None:
                return None, "not_found"
            user = await session.get(User, user_id, with_for_update=True)
            if user is None:
                return None, "not_found"
            entry = await session.scalar(
                select(BalanceEntry).where(BalanceEntry.request_id == request_id).with_for_update()
            )
            req = await session.get(Request, request_id, with_for_update=True)
            if req is None:
                return None, "not_found"
            if req.status == "payment_refunded":
                return req, "already_refunded"
            if req.status == "paid_out" or req.payout_at is not None or (
                entry is not None and (entry.status == "paid" or entry.payout_id is not None or entry.paid_at is not None)
            ):
                return req, "already_paid"
            if req.status not in {"withdrawal_pending", "payout_pending"}:
                return req, "not_pending"
            if entry is None or entry.status not in {"held", "available"} or entry.user_id != user_id:
                return req, "no_available_entry"
            now = datetime.utcnow()
            entry.status = "cancelled"
            req.status = "payment_refunded"
            req.payment_refunded_at = now
            req.payment_refunded_by = admin_id
            req.updated_at = now
            from app.wheel import on_refund
            await on_refund(session, req)
        await session.refresh(req)
        return req, "refunded"


async def mark_payment_problem(
    request_id: int,
    admin_id: int,
    outcome: str,
    screenshot_file_id: str,
) -> Request | None:
    """Close a payment-check request because the PayPal became unusable.

    outcome:
      - dead: PayPal died / went into limits and no payout is due

    The PayPal is removed from future issuance by moving the tag into the
    existing `gestoppt` archive. No balance entry is created because this
    action is available only while the request is still waiting_check.
    """
    if outcome != "dead":
        return None
    if not screenshot_file_id:
        return None

    async with SessionLocal() as session:
        async with session.begin():
            req = await session.get(
                Request,
                request_id,
                with_for_update=True,
            )
            if req is None or req.status != "waiting_check":
                return None

            now = datetime.utcnow()
            req.status = "paypal_limited"
            req.admin_result_screenshot_file_id = screenshot_file_id
            req.processed_at = now
            req.processed_by = admin_id
            req.updated_at = now

            if req.paypal_tag_id:
                tag = await session.get(
                    PaypalTag,
                    req.paypal_tag_id,
                    with_for_update=True,
                )
                if tag:
                    # A PayPal closed from this flow is no longer safe for
                    # automatic or manual re-issue.
                    _mark_tag_gestop(tag, now)

        await session.refresh(req)
        return req


async def mark_payment_not_found(request_id: int, admin_id: int) -> Request | None:
    """Return a request to the user without removing the issued PayPal.

    The user can press "Я оплатил" again and resend the same request for
    another payment check.
    """
    async with SessionLocal() as session:
        req = await session.get(Request, request_id, with_for_update=True)
        if req is None or req.status != "waiting_check":
            return None
        req.status = "paypal_issued"
        req.paid_clicked_at = None
        req.processed_at = datetime.utcnow()
        req.processed_by = admin_id
        req.updated_at = datetime.utcnow()
        await session.commit()
        await session.refresh(req)
        return req


async def return_to_payment_check(request_id: int, admin_id: int) -> Request | None:
    async with SessionLocal() as session:
        req = await session.get(Request, request_id, with_for_update=True)
        if req is None or req.status != "not_found":
            return None
        req.status = "waiting_check"
        req.processed_at = datetime.utcnow()
        req.processed_by = admin_id
        req.updated_at = datetime.utcnow()
        await session.commit()
        await session.refresh(req)
        return req


async def mark_payout_done(request_id: int, admin_id: int) -> Request | None:
    """Legacy single-payment button: obey the same withdrawal/ledger rules."""
    async with SessionLocal() as session:
        async with session.begin():
            user_id = await session.scalar(select(Request.user_id).where(Request.id == request_id))
            if user_id is None:
                return None
            user = await session.get(User, user_id, with_for_update=True)
            entry = await session.scalar(select(BalanceEntry).where(BalanceEntry.request_id == request_id).with_for_update())
            req = await session.get(Request, request_id, with_for_update=True)
            if (user is None or req is None or req.status != "payout_pending"
                    or req.paypal_withdrawn_at is None or req.payout_at is not None
                    or entry is None or entry.status != "available" or entry.user_id != user_id
                    or entry.payout_id is not None or entry.paid_at is not None):
                return None
            payout = ManualPayout(user_id=user_id, total_amount=entry.amount,
                                  provider=user.payout_method or "cryptobot", admin_id=admin_id)
            session.add(payout)
            await session.flush()
            now = datetime.utcnow()
            entry.status, entry.payout_id, entry.paid_at = "paid", payout.id, now
            req.status, req.payout_at, req.payout_by = "paid_out", now, admin_id
            req.updated_at = now
        await session.refresh(req)
        return req


async def _get_rate_percent(session: AsyncSession, amount: int) -> int | None:
    return await session.scalar(
        select(RateRule.percent)
        .where(RateRule.min_amount <= amount)
        .order_by(RateRule.min_amount.desc())
        .limit(1)
    )


async def _get_effective_request_rate(
    session: AsyncSession,
    req: Request,
) -> tuple[int | None, bool]:
    """Return rate for a request, respecting a Happy Hours snapshot."""
    if req.happy_hours_percent is not None and req.happy_hours_campaign_id is not None:
        campaign = await session.get(HappyHoursCampaign, req.happy_hours_campaign_id)
        if campaign is not None and req.amount >= campaign.min_amount:
            return int(req.happy_hours_percent), True

    return await _get_rate_percent(session, req.amount), False


async def get_effective_rate_for_request(
    request_id: int,
) -> tuple[int | None, float | None, bool]:
    async with SessionLocal() as session:
        req = await session.get(Request, request_id)
        if req is None:
            return None, None, False
        percent, is_happy = await _get_effective_request_rate(session, req)
        if percent is not None and req.status == "waiting_check":
            from app.wheel import coupons_query
            coupon = (await session.execute(coupons_query(req.user_id).limit(1))).mappings().first()
            percent += coupon["points"] if coupon else 0
        payout = round(req.amount * percent / 100, 2) if percent is not None else None
        return percent, payout, is_happy


async def get_rate_for_amount(amount: int) -> tuple[int | None, float | None]:
    async with SessionLocal() as session:
        percent = await _get_rate_percent(session, amount)
        payout = round(amount * percent / 100, 2) if percent is not None else None
        return percent, payout


async def list_rate_rules() -> list[RateRule]:
    async with SessionLocal() as session:
        return list(await session.scalars(select(RateRule).order_by(RateRule.min_amount.asc())))


async def upsert_rate_rule(min_amount: int, percent: int) -> RateRule:
    async with SessionLocal() as session:
        rule = await session.scalar(select(RateRule).where(RateRule.min_amount == min_amount))
        if rule is None:
            rule = RateRule(min_amount=min_amount, percent=percent)
            session.add(rule)
        else:
            rule.percent = percent
        await session.commit()
        await session.refresh(rule)
        return rule


async def delete_rate_rule(rule_id: int) -> bool:
    async with SessionLocal() as session:
        rule = await session.get(RateRule, rule_id)
        if rule is None:
            return False
        count = int(await session.scalar(select(func.count()).select_from(RateRule)) or 0)
        if count <= 1:
            return False
        await session.delete(rule)
        await session.commit()
        return True


async def get_happy_hours_campaign(
    campaign_id: int | None,
) -> HappyHoursCampaign | None:
    if campaign_id is None:
        return None
    async with SessionLocal() as session:
        return await session.get(HappyHoursCampaign, campaign_id)


async def get_open_happy_hours_campaign(
    now: datetime | None = None,
) -> HappyHoursCampaign | None:
    now = now or datetime.utcnow()
    async with SessionLocal() as session:
        return await session.scalar(
            select(HappyHoursCampaign)
            .where(
                HappyHoursCampaign.is_enabled == 1,
                HappyHoursCampaign.end_at > now,
            )
            .order_by(HappyHoursCampaign.id.desc())
            .limit(1)
        )


async def get_current_happy_hours_campaign(
    now: datetime | None = None,
) -> HappyHoursCampaign | None:
    now = now or datetime.utcnow()
    async with SessionLocal() as session:
        return await session.scalar(
            select(HappyHoursCampaign)
            .where(
                HappyHoursCampaign.is_enabled == 1,
                HappyHoursCampaign.start_at <= now,
                HappyHoursCampaign.end_at > now,
            )
            .order_by(HappyHoursCampaign.id.desc())
            .limit(1)
        )


async def save_happy_hours_post(value: str, original: str) -> bool:
    async with SessionLocal() as session, session.begin():
        key = await session.scalar(text("""
            INSERT INTO app_settings (key, value, updated_at)
            VALUES ('happy_hours_text', :value, CURRENT_TIMESTAMP)
            ON CONFLICT (key) DO UPDATE SET value = excluded.value, updated_at = excluded.updated_at
            WHERE app_settings.value = :original OR app_settings.value = excluded.value
            RETURNING key
        """), {"value": value, "original": original})
        return key is not None


async def create_happy_hours_campaign(
    start_at: datetime,
    end_at: datetime,
    min_amount: int,
    percent: int,
    broadcast_text: str,
    photo_file_id: str | None,
    admin_id: int,
) -> tuple[HappyHoursCampaign | None, str]:
    now = datetime.utcnow()
    async with SessionLocal() as session:
        async with session.begin():
            # Serialize launch confirmations even when there is no campaign row to lock yet.
            await session.execute(select(AppSetting.key).where(
                AppSetting.key == "happy_hours_text").with_for_update())
            # Expired campaigns never block a new manual launch.
            stale = list(await session.scalars(
                select(HappyHoursCampaign).where(
                    HappyHoursCampaign.is_enabled == 1,
                    HappyHoursCampaign.end_at <= now,
                )
            ))
            for item in stale:
                item.is_enabled = 0
                item.ended_at = item.ended_at or item.end_at

            existing = await session.scalar(
                select(HappyHoursCampaign)
                .where(
                    HappyHoursCampaign.is_enabled == 1,
                    HappyHoursCampaign.end_at > now,
                )
                .order_by(HappyHoursCampaign.id.desc())
                .limit(1)
                .with_for_update()
            )
            if existing is not None:
                return None, "already_open"

            campaign = HappyHoursCampaign(
                start_at=start_at,
                end_at=end_at,
                min_amount=min_amount,
                percent=percent,
                broadcast_text=broadcast_text,
                photo_file_id=photo_file_id or None,
                is_enabled=1,
                activated_at=now,
                activated_by=admin_id,
            )
            session.add(campaign)

        await session.refresh(campaign)
        return campaign, "created"


async def stop_happy_hours_campaign(
    admin_id: int,
) -> HappyHoursCampaign | None:
    now = datetime.utcnow()
    async with SessionLocal() as session:
        campaign = await session.scalar(
            select(HappyHoursCampaign)
            .where(
                HappyHoursCampaign.is_enabled == 1,
                HappyHoursCampaign.end_at > now,
            )
            .order_by(HappyHoursCampaign.id.desc())
            .limit(1)
            .with_for_update()
        )
        if campaign is None:
            return None
        campaign.is_enabled = 0
        campaign.ended_at = now
        campaign.ended_by = admin_id
        await session.commit()
        await session.refresh(campaign)
        return campaign


async def list_happy_hours_campaigns(limit: int = 10) -> list[HappyHoursCampaign]:
    async with SessionLocal() as session:
        return list(await session.scalars(
            select(HappyHoursCampaign)
            .order_by(HappyHoursCampaign.id.desc())
            .limit(limit)
        ))


async def get_happy_hours_stats(campaign_id: int) -> dict[str, float | int]:
    async with SessionLocal() as session:
        issued = int(await session.scalar(
            select(func.count(Request.id)).where(
                Request.happy_hours_campaign_id == campaign_id
            )
        ) or 0)
        locked = int(await session.scalar(
            select(func.count(Request.id)).where(
                Request.happy_hours_campaign_id == campaign_id,
                Request.happy_hours_percent.is_not(None),
            )
        ) or 0)
        applied = int(await session.scalar(
            select(func.count(Request.id)).where(
                Request.happy_hours_campaign_id == campaign_id,
                Request.happy_hours_applied == 1,
                Request.status != "payment_refunded",
            )
        ) or 0)
        turnover = float(await session.scalar(
            select(func.coalesce(func.sum(Request.amount), 0)).where(
                Request.happy_hours_campaign_id == campaign_id,
                Request.happy_hours_applied == 1,
                Request.status != "payment_refunded",
            )
        ) or 0)
        return {
            "issued": issued,
            "locked": locked,
            "applied": applied,
            "turnover": turnover,
        }


async def get_finance_summary() -> dict[str, float | int]:
    async with SessionLocal() as session:
        received = float(await session.scalar(
            select(func.coalesce(func.sum(Request.amount), 0)).where(Request.status.in_(("withdrawal_pending", "payout_pending", "paid_out")))
        ) or 0)
        payout = float(await session.scalar(
            select(func.coalesce(func.sum(Request.payout_amount), 0)).where(Request.status.in_(("withdrawal_pending", "payout_pending", "paid_out")))
        ) or 0)
        pending = float(await session.scalar(
            select(func.coalesce(func.sum(Request.payout_amount), 0)).where(Request.status == "payout_pending")
        ) or 0)
        paid = float(await session.scalar(
            select(func.coalesce(func.sum(Request.payout_amount), 0)).where(Request.status == "paid_out")
        ) or 0)
        return {"received": received, "payout": payout, "profit": received-payout, "pending": pending, "paid": paid}


async def create_paypal_return(request_id: int, user_id: int, reason_code: str, reason_text: str) -> PaypalReturn | None:
    async with SessionLocal() as session:
        req = await session.get(Request, request_id, with_for_update=True)
        if req is None or req.user_id != user_id or req.status != "paypal_issued" or req.paypal_tag_id is None:
            return None
        # Permanent personal exclusion is created only when the user
        # explicitly refused this PayPal and selected/entered a reason.
        # Internal admin recalls must never blacklist it for the user.
        user_refusal_reason_codes = {"changed_mind", "gestop", "other"}
        if reason_code in user_refusal_reason_codes:
            existing_exclusion = await session.scalar(
                select(UserPaypalExclusion).where(
                    UserPaypalExclusion.user_id == user_id,
                    UserPaypalExclusion.paypal_tag_id == req.paypal_tag_id,
                )
            )
            if existing_exclusion is None:
                session.add(
                    UserPaypalExclusion(
                        user_id=user_id,
                        paypal_tag_id=req.paypal_tag_id,
                        reason_code=reason_code,
                        reason_text=reason_text,
                    )
                )

        existing = await session.scalar(
            select(PaypalReturn).where(
                PaypalReturn.request_id == request_id
            )
        )
        if existing:
            await session.commit()
            return existing

        item = PaypalReturn(
            request_id=request_id,
            user_id=user_id,
            paypal_tag_id=req.paypal_tag_id,
            reason_code=reason_code,
            reason_text=reason_text,
            status="pending",
        )
        session.add(item)
        req.status = "return_pending"
        req.updated_at = datetime.utcnow()
        tag = await session.get(PaypalTag, req.paypal_tag_id)
        if tag:
            tag.status = "return_pending"
        await session.commit()
        await session.refresh(item)
        return item


async def list_paypal_returns(status: str = "pending", limit: int = 50) -> list[PaypalReturn]:
    async with SessionLocal() as session:
        rows = (await session.execute(
            select(PaypalReturn, Request.amount, User.username, User.full_name, PaypalTag.tag)
            .join(Request, Request.id == PaypalReturn.request_id)
            .join(User, User.id == PaypalReturn.user_id)
            .join(PaypalTag, PaypalTag.id == PaypalReturn.paypal_tag_id)
            .where(PaypalReturn.status == status)
            .order_by(PaypalReturn.created_at.asc())
            .limit(limit)
        )).all()
        result: list[PaypalReturn] = []
        for item, amount, username, full_name, paypal_tag in rows:
            item._display_amount = amount
            item._display_username = f"@{username}" if username else (full_name or str(item.user_id))
            item._display_tag = paypal_tag
            result.append(item)
        return result


async def get_paypal_return(return_id: int) -> PaypalReturn | None:
    async with SessionLocal() as session:
        return await session.get(PaypalReturn, return_id)


async def resolve_paypal_return(return_id: int, action: str, admin_id: int, admin_reason: str) -> PaypalReturn | None:
    async with SessionLocal() as session:
        item = await session.get(PaypalReturn, return_id, with_for_update=True)
        if item is None or item.status != "pending":
            return None
        req = await session.get(Request, item.request_id, with_for_update=True)
        tag = await session.get(PaypalTag, item.paypal_tag_id, with_for_update=True)
        if req is None or tag is None:
            return None
        now = datetime.utcnow()
        item.status = action
        item.admin_reason = admin_reason
        item.resolved_at = now
        item.resolved_by = admin_id
        if action == "returned":
            tag.status = "available"
            tag.issued_to_user_id = None
            tag.issued_at = None
            req.status = "returned"
        elif action == "gestoppt":
            _mark_tag_gestop(tag, now)
            tag.issued_to_user_id = None
            req.status = "returned_gestoppt"
        elif action == "deleted":
            tag.status = "deleted"
            tag.issued_to_user_id = None
            tag.issued_at = None
            req.status = "returned_deleted"
        req.updated_at = now
        await session.commit()
        await session.refresh(item)
        return item


async def get_paypal_database_counts() -> dict[str, int]:
    now = paypal_stock_now()
    async with SessionLocal() as session:
        result = {
            key: int(
                await session.scalar(
                    select(func.count())
                    .select_from(PaypalTag)
                    .where(_paypal_stock_condition(key, now))
                )
                or 0
            )
            for key in (
                "available",
                "warming",
                "return_pending",
                "gestoppt",
                "gs",
                "deleted",
            )
        }

        # «PayPal в работе» должен совпадать с реальным списком заявок.
        # Один статус issued у тега недостаточен: у него должна быть
        # активная связанная заявка paypal_issued.
        result["issued"] = int(
            await session.scalar(
                select(func.count(func.distinct(Request.id)))
                .select_from(Request)
                .join(PaypalTag, PaypalTag.id == Request.paypal_tag_id)
                .where(
                    Request.status == "paypal_issued",
                    Request.paypal_tag_id.is_not(None),
                )
            )
            or 0
        )

        result["all"] = int(
            await session.scalar(
                select(func.count())
                .select_from(PaypalTag)
                .where(PaypalTag.status != "deleted")
            )
            or 0
        )
        return result


async def get_paypal_gender_counts(status: str = "available") -> dict[str, int]:
    """Return exact PayPal counts by gender for the selected status."""
    async with SessionLocal() as session:
        rows = (
            await session.execute(
                select(PaypalTag.gender, func.count(PaypalTag.id))
                .where(_paypal_stock_condition(status))
                .group_by(PaypalTag.gender)
            )
        ).all()

        counts = {
            "male": 0,
            "female": 0,
            "other": 0,
            "total": 0,
        }
        for gender, count in rows:
            value = int(count or 0)
            normalized = (gender or "").lower()
            if normalized == "male":
                counts["male"] += value
            elif normalized == "female":
                counts["female"] += value
            else:
                counts["other"] += value
            counts["total"] += value

        return counts


async def list_paypal_tags(filter_name: str = "all", limit: int = 50) -> list[PaypalTag]:
    async with SessionLocal() as session:
        query = select(PaypalTag).order_by(PaypalTag.id.desc())
        if filter_name == "deleted":
            query = query.where(PaypalTag.status == "deleted")
        elif filter_name == "all":
            query = query.where(PaypalTag.status != "deleted")
        else:
            query = query.where(
                _paypal_stock_condition(filter_name),
                PaypalTag.status != "deleted",
            )
        return list(await session.scalars(query.limit(limit)))


async def get_gestop_date_groups(offset: int = 0, limit: int = 15) -> dict:
    """Current Gestop only, grouped by Moscow day, oldest first; no 50-tag cap."""
    async with SessionLocal() as session:
        if session.get_bind().dialect.name == "sqlite":
            day = func.strftime("%Y-%m-%d", PaypalTag.gestop_at, "+3 hours")
        else:
            day = func.to_char(PaypalTag.gestop_at + text("INTERVAL '3 hours'"), "YYYY-MM-DD")
        rows = (await session.execute(
            select(day.label("day"), func.count(PaypalTag.id).label("tag_count"))
            .where(PaypalTag.status == "gestoppt")
            .group_by(day)
            .order_by(day.asc().nulls_last())
        )).all()
        page_size = max(1, min(int(limit), 20))
        last_offset = max(0, (len(rows) - 1) // page_size) * page_size
        offset = min(max(0, int(offset)) // page_size * page_size, last_offset)
        return {
            "rows": [(row.day or "unknown", int(row.tag_count)) for row in rows[offset:offset + page_size]],
            "total": sum(row.tag_count for row in rows),
            "unknown": sum(row.tag_count for row in rows if row.day is None),
            "groups": len(rows),
            "offset": offset,
            "page_size": page_size,
            "has_next": offset + page_size < len(rows),
        }


async def list_gestop_tags(day: str = "all", offset: int = 0, limit: int = 15) -> dict:
    conditions = [PaypalTag.status == "gestoppt"]
    if day == "unknown":
        conditions.append(PaypalTag.gestop_at.is_(None))
    elif day != "all":
        start, end = _moscow_day_utc_bounds(date.fromisoformat(day))
        conditions.extend([PaypalTag.gestop_at >= start, PaypalTag.gestop_at < end])
    page_size = max(1, min(int(limit), 20))
    async with SessionLocal() as session:
        total = int(await session.scalar(
            select(func.count(PaypalTag.id)).where(*conditions)
        ) or 0)
        last_offset = max(0, (total - 1) // page_size) * page_size
        offset = min(max(0, int(offset)) // page_size * page_size, last_offset)
        rows = list(await session.scalars(
            select(PaypalTag).where(*conditions)
            .order_by(PaypalTag.gestop_at.asc().nulls_last(), PaypalTag.id.asc())
            .offset(offset).limit(page_size)
        ))
        return {
            "rows": rows,
            "total": total,
            "offset": offset,
            "page_size": page_size,
            "has_next": offset + page_size < total,
        }


async def delete_free_paypal_tag(tag_id: int) -> tuple[bool, str]:
    """Move a free PayPal tag to the trash without deleting its database row."""
    async with SessionLocal() as session:
        tag = await session.get(PaypalTag, tag_id, with_for_update=True)
        if tag is None or tag.status == "deleted":
            return False, "not_found"
        if tag.status != "available":
            return False, "not_available"

        tag.status = "deleted"
        tag.issued_to_user_id = None
        tag.issued_at = None

        await session.commit()
        return True, "deleted"


async def delete_gestop_paypal_tag(tag_id: int) -> tuple[bool, str]:
    """Soft-delete only a current Gestop; stale buttons cannot delete live tags."""
    async with SessionLocal() as session:
        tag = await session.get(PaypalTag, tag_id, with_for_update=True)
        if tag is None or tag.status != "gestoppt":
            return False, "not_gestop"
        tag.had_gestop = 1
        tag.status = "deleted"
        tag.issued_to_user_id = None
        tag.issued_at = None
        await session.commit()
        return True, "deleted"


async def get_deleted_working_request(tag_id: int) -> Request | None:
    """Return the latest user request linked to a deleted working PayPal.

    Supports both direct deletion from «PayPal в работе» and deletion after
    the PayPal was sent to the returns section for an administrator check.
    """
    async with SessionLocal() as session:
        return await session.scalar(
            select(Request)
            .where(
                Request.paypal_tag_id == tag_id,
                Request.status.in_(
                    (
                        "admin_recalled_deleted",
                        "returned_deleted",
                    )
                ),
            )
            .order_by(Request.updated_at.desc(), Request.id.desc())
            .limit(1)
        )


async def restore_deleted_paypal_to_work(
    tag_id: int,
    admin_id: int,
    source_request_id: int | None = None,
) -> tuple[Request | None, PaypalTag | None, str]:
    """Restore a deleted PayPal to the same user.

    Directly recalled PayPal restores the original request. A PayPal deleted
    after the returns workflow gets a fresh active request so that the old
    return history remains intact and future returns still work correctly.
    """
    async with SessionLocal() as session:
        tag = await session.get(PaypalTag, tag_id, with_for_update=True)
        if tag is None:
            return None, None, "not_found"
        if tag.status != "deleted":
            return None, None, "not_deleted"
        if paypal_is_warming(tag):
            return None, tag, "warming"

        source_query = select(Request).where(
            Request.paypal_tag_id == tag_id,
            Request.status.in_(
                (
                    "admin_recalled_deleted",
                    "returned_deleted",
                )
            ),
        )
        if source_request_id is not None:
            source_query = source_query.where(Request.id == source_request_id)
        source_req = await session.scalar(
            source_query
            .order_by(Request.updated_at.desc(), Request.id.desc())
            .limit(1)
            .with_for_update()
        )
        if source_req is None:
            return None, tag, "no_working_request"

        now = datetime.utcnow()

        if source_req.status == "returned_deleted":
            # The old request already has a resolved PaypalReturn record with
            # a unique request_id. Preserve that history and create a clean
            # request for the restored work.
            req = Request(
                user_id=source_req.user_id,
                amount=source_req.amount,
                status="paypal_issued",
                paypal_tag_id=tag.id,
                screenshot_file_id=source_req.screenshot_file_id,
                paypal_gender=source_req.paypal_gender,
                created_at=now,
                updated_at=now,
            )
            session.add(req)
            await session.flush()
        else:
            req = source_req
            req.status = "paypal_issued"
            req.processed_at = None
            req.processed_by = None
            req.collection_notified_at = None
            req.keep_confirmed_at = None
            req.updated_at = now

        req.paypal_was_gestop = int(bool(tag.had_gestop))
        tag.status = "issued"
        tag.issued_to_user_id = req.user_id
        tag.issued_at = now

        await session.commit()
        await session.refresh(req)
        await session.refresh(tag)
        return req, tag, "restored_to_work"


async def restore_deleted_paypal_tag(tag_id: int) -> tuple[PaypalTag | None, str]:
    """Restore a PayPal tag from the trash to the free active pool."""
    async with SessionLocal() as session:
        tag = await session.get(PaypalTag, tag_id, with_for_update=True)
        if tag is None:
            return None, "not_found"
        if tag.status != "deleted":
            return None, "not_deleted"

        tag.status = "available"
        tag.issued_to_user_id = None
        tag.issued_at = None

        await session.commit()
        await session.refresh(tag)
        return tag, "restored"


async def set_paypal_tag_gender(
    tag_id: int,
    gender: str,
) -> tuple[PaypalTag | None, str]:
    """Change PayPal gender only when it is genuinely free.

    Returns:
      (tag, "updated")
      (tag, "not_available")
      (tag, "active_request")
      (None, "not_found")
      (tag, "invalid_gender")
    """
    if gender not in {"male", "female"}:
        tag = await get_paypal_tag(tag_id)
        return tag, "invalid_gender"

    async with SessionLocal() as session:
        async with session.begin():
            tag = await session.get(
                PaypalTag,
                tag_id,
                with_for_update=True,
            )
            if tag is None:
                return None, "not_found"

            if tag.status != "available":
                return tag, "not_available"

            active_count = int(
                await session.scalar(
                    select(func.count(Request.id)).where(
                        Request.paypal_tag_id == tag_id,
                        Request.status.in_(
                            (
                                "paypal_issued",
                                "waiting_check",
                                "withdrawal_pending",
                                "payout_pending",
                                "return_pending",
                            )
                        ),
                    )
                )
                or 0
            )
            if active_count:
                return tag, "active_request"

            tag.gender = gender

        await session.refresh(tag)
        return tag, "updated"


async def set_paypal_tag_status(
    tag_id: int, status: str, expected_status: str | None = None,
) -> PaypalTag | None:
    if status not in {"available", "gestoppt"}:
        raise ValueError("Unsupported PayPal status")
    async with SessionLocal() as session:
        tag = await session.get(PaypalTag, tag_id, with_for_update=True)
        if tag is None or (expected_status is not None and tag.status != expected_status):
            return None
        if tag.status == "gestoppt":
            tag.had_gestop = 1
        if status == "gestoppt":
            _mark_tag_gestop(tag, datetime.utcnow())
        else:
            tag.status = status
        if status in {"available", "gestoppt"}:
            tag.issued_to_user_id = None
            if status == "available":
                tag.issued_at = None
        await session.commit()
        await session.refresh(tag)
        return tag


async def get_working_dates() -> list[tuple[str, int]]:
    async with SessionLocal() as session:
        issued_expr = func.coalesce(
            Request.working_bucket_at,
            Request.processed_at,
            Request.updated_at,
            Request.created_at,
        )
        day_expr = func.to_char(
            issued_expr + text("INTERVAL '3 hours'"),
            "YYYY-MM-DD",
        )
        rows = (
            await session.execute(
                select(
                    day_expr.label("day"),
                    func.count(Request.id),
                )
                .select_from(Request)
                .where(
                    Request.status == "paypal_issued",
                    Request.paypal_tag_id.is_not(None),
                )
                .group_by(day_expr)
                .order_by(day_expr.desc())
            )
        ).all()
        return [(str(day), int(count)) for day, count in rows]


async def get_working_requests_by_date(day: str) -> list[Request]:
    async with SessionLocal() as session:
        issued_expr = func.coalesce(
            Request.working_bucket_at,
            Request.processed_at,
            Request.updated_at,
            Request.created_at,
        )
        rows = (
            await session.execute(
                select(Request, User.username, User.full_name, PaypalTag.tag)
                .join(PaypalTag, PaypalTag.id == Request.paypal_tag_id)
                .join(User, User.id == Request.user_id)
                .where(
                    func.to_char(
                        issued_expr + text("INTERVAL '3 hours'"),
                        "YYYY-MM-DD",
                    ) == day,
                    Request.status == "paypal_issued",
                )
                .order_by(issued_expr.asc(), Request.id.asc())
            )
        ).all()

        result: list[Request] = []
        for req, username, full_name, paypal_tag in rows:
            duplicate_count = int(
                await session.scalar(
                    select(func.count(Request.id)).where(
                        Request.paypal_tag_id == req.paypal_tag_id,
                        Request.status == "paypal_issued",
                    )
                )
                or 0
            )
            req._display_username = (
                f"@{username}" if username else (full_name or str(req.user_id))
            )
            req._display_tag = paypal_tag
            req._display_duplicate_count = duplicate_count
            req._display_issued_at = (
                req.processed_at or req.updated_at or req.created_at
            )
            result.append(req)
        return result


async def get_active_requests_for_tag(tag_id: int) -> list[Request]:
    """Return every active request linked to the same PayPal tag."""
    async with SessionLocal() as session:
        rows = (
            await session.execute(
                select(Request, User.username, User.full_name)
                .join(User, User.id == Request.user_id)
                .where(
                    Request.paypal_tag_id == tag_id,
                    Request.status == "paypal_issued",
                )
                .order_by(
                    func.coalesce(
                        Request.processed_at,
                        Request.updated_at,
                        Request.created_at,
                    ).asc(),
                    Request.id.asc(),
                )
            )
        ).all()

        result: list[Request] = []
        for req, username, full_name in rows:
            req._display_username = (
                f"@{username}" if username else (full_name or str(req.user_id))
            )
            result.append(req)
        return result


async def list_deleted_working_requests(tag_id: int) -> list[Request]:
    """Return all previous users linked to a PayPal currently in the trash."""
    async with SessionLocal() as session:
        rows = (
            await session.execute(
                select(Request, User.username, User.full_name)
                .join(User, User.id == Request.user_id)
                .where(
                    Request.paypal_tag_id == tag_id,
                    Request.status.in_(
                        (
                            "admin_recalled_deleted",
                            "returned_deleted",
                        )
                    ),
                )
                .order_by(Request.updated_at.desc(), Request.id.desc())
            )
        ).all()

        result: list[Request] = []
        for req, username, full_name in rows:
            req._display_username = (
                f"@{username}" if username else (full_name or str(req.user_id))
            )
            result.append(req)
        return result


async def cancel_duplicate_working_request(
    request_id: int,
    admin_id: int,
) -> tuple[Request | None, PaypalTag | None, int, str]:
    """Cancel one mistaken duplicate assignment without touching the others."""
    async with SessionLocal() as session:
        req = await session.get(Request, request_id, with_for_update=True)
        if (
            req is None
            or req.status != "paypal_issued"
            or req.paypal_tag_id is None
        ):
            return None, None, 0, "not_active"

        active_requests = list(
            await session.scalars(
                select(Request)
                .where(
                    Request.paypal_tag_id == req.paypal_tag_id,
                    Request.status == "paypal_issued",
                )
                .order_by(Request.id.asc())
                .with_for_update()
            )
        )
        if len(active_requests) <= 1:
            return None, None, len(active_requests), "not_duplicate"

        tag = await session.get(PaypalTag, req.paypal_tag_id, with_for_update=True)
        if tag is None:
            return None, None, 0, "tag_not_found"

        now = datetime.utcnow()
        req.status = "duplicate_cancelled"
        req.processed_at = now
        req.processed_by = admin_id
        req.updated_at = now

        remaining = [item for item in active_requests if item.id != req.id]
        current = remaining[-1]
        tag.status = "issued"
        tag.issued_to_user_id = current.user_id
        tag.issued_at = (
            current.processed_at
            or current.updated_at
            or current.created_at
            or now
        )

        await session.commit()
        await session.refresh(req)
        await session.refresh(tag)
        return req, tag, len(remaining), "cancelled"


async def mark_collection_notified(request_id: int) -> Request | None:
    async with SessionLocal() as session:
        req = await session.get(Request, request_id)
        if req is None or req.status != "paypal_issued":
            return None
        req.collection_notified_at = datetime.utcnow()
        req.keep_confirmed_at = None
        await session.commit(); await session.refresh(req); return req


async def user_return_paypal_after_warning(
    request_id: int,
    user_id: int,
) -> tuple[Request | None, PaypalTag | None, PaypalReturn | None]:
    """Move the PayPal to the existing returns queue after the 30-minute warning."""
    async with SessionLocal() as session:
        req = await session.get(Request, request_id, with_for_update=True)
        if (
            req is None
            or req.user_id != user_id
            or req.status != "paypal_issued"
            or req.paypal_tag_id is None
        ):
            return None, None, None

        tag = await session.get(PaypalTag, req.paypal_tag_id, with_for_update=True)
        if tag is None or tag.status != "issued":
            return None, None, None

        existing = await session.scalar(
            select(PaypalReturn).where(PaypalReturn.request_id == request_id)
        )
        if existing is not None:
            return req, tag, existing

        return_item = PaypalReturn(
            request_id=request_id,
            user_id=user_id,
            paypal_tag_id=req.paypal_tag_id,
            reason_code="warning_return",
            reason_text="Пользователь вернул PayPal после уведомления о сборе через 30 минут.",
            status="pending",
        )
        session.add(return_item)

        req.status = "return_pending"
        req.updated_at = datetime.utcnow()
        tag.status = "return_pending"

        await session.commit()
        await session.refresh(req)
        await session.refresh(tag)
        await session.refresh(return_item)
        return req, tag, return_item


async def confirm_paypal_keep(request_id: int, user_id: int) -> Request | None:
    """Keep PayPal with the user and move it into the current working day.

    processed_at remains the real issue timestamp. working_bucket_at controls
    only the date grouping inside «PayPal в работе».
    """
    async with SessionLocal() as session:
        req = await session.get(Request, request_id, with_for_update=True)
        if (
            req is None
            or req.user_id != user_id
            or req.status != "paypal_issued"
        ):
            return None

        now = datetime.utcnow()
        req.keep_confirmed_at = now
        req.collection_notified_at = None
        req.working_bucket_at = now
        req.updated_at = now

        await session.commit()
        await session.refresh(req)
        return req


async def list_unconfirmed_collection(day: str) -> list[Request]:
    async with SessionLocal() as session:
        working_expr = func.coalesce(
            Request.working_bucket_at,
            Request.processed_at,
            Request.updated_at,
            Request.created_at,
        )
        rows = await session.scalars(
            select(Request)
            .join(PaypalTag, PaypalTag.id == Request.paypal_tag_id)
            .where(
                PaypalTag.status == "issued",
                func.to_char(
                    working_expr + text("INTERVAL '3 hours'"),
                    'YYYY-MM-DD',
                ) == day,
                Request.status == "paypal_issued",
                Request.collection_notified_at.is_not(None),
                Request.keep_confirmed_at.is_(None),
            )
        )
        return list(rows)

async def admin_recall_working_request(request_id: int, action: str, admin_id: int) -> tuple[Request | None, PaypalTag | None]:
    """Take an issued PayPal away from a user and either free, gestop or delete it."""
    if action not in {"available", "gestoppt", "deleted"}:
        raise ValueError("Unsupported recall action")
    async with SessionLocal() as session:
        req = await session.get(Request, request_id, with_for_update=True)
        if req is None or req.status != "paypal_issued" or req.paypal_tag_id is None:
            return None, None
        tag = await session.get(PaypalTag, req.paypal_tag_id, with_for_update=True)
        if tag is None or tag.status != "issued":
            return None, None
        now = datetime.utcnow()
        if action == "gestoppt":
            _mark_tag_gestop(tag, now)
        else:
            tag.status = action
        tag.issued_to_user_id = None
        if action in {"available", "deleted"}:
            tag.issued_at = None
        req.status = {
            "available": "admin_recalled",
            "gestoppt": "admin_recalled_gestoppt",
            "deleted": "admin_recalled_deleted",
        }[action]
        req.processed_at = now
        req.processed_by = admin_id
        req.updated_at = now
        await session.commit()
        await session.refresh(req)
        await session.refresh(tag)
        return req, tag


async def bulk_delete_working_day(day: str, admin_id: int) -> list[tuple[int, str]]:
    """Soft-delete every still-issued PayPal for a selected issue date.

    Returns (user_id, paypal_tag) for notifications.
    """
    async with SessionLocal() as session:
        rows = (await session.execute(
            select(Request, PaypalTag).join(PaypalTag, PaypalTag.id == Request.paypal_tag_id).where(
                PaypalTag.status == "issued",
                func.to_char(
                    PaypalTag.issued_at + text("INTERVAL '3 hours'"),
                    "YYYY-MM-DD",
                ) == day,
                Request.status == "paypal_issued",
            ).with_for_update()
        )).all()
        now = datetime.utcnow()
        result: list[tuple[int, str]] = []
        for req, tag in rows:
            result.append((req.user_id, tag.tag))
            tag.status = "deleted"
            tag.issued_to_user_id = None
            tag.issued_at = None
            req.status = "admin_recalled_deleted"
            req.processed_at = now
            req.processed_by = admin_id
            req.updated_at = now
        await session.commit()
        return result


async def search_working_requests(query: str, limit: int = 50) -> list[Request]:
    value = query.strip()
    if not value:
        return []
    is_id, user_id = user_id_query(value)
    if is_id and user_id is None:
        return []
    pattern = f"%{literal_like(value.lstrip('@'))}%"
    condition = Request.user_id == user_id if is_id else or_(
        PaypalTag.tag.ilike(pattern, escape="\\"),
        User.username.ilike(pattern, escape="\\"),
        User.full_name.ilike(pattern, escape="\\"),
    )
    async with SessionLocal() as session:
        stmt = (
            select(Request, User.username, User.full_name, PaypalTag.tag)
            .join(PaypalTag, PaypalTag.id == Request.paypal_tag_id)
            .join(User, User.id == Request.user_id)
            .where(Request.status == "paypal_issued")
            .where(condition)
            .order_by(PaypalTag.issued_at.desc())
            .limit(limit)
        )
        rows = (await session.execute(stmt)).all()
        result: list[Request] = []
        for req, username, full_name, paypal_tag in rows:
            duplicate_count = int(
                await session.scalar(
                    select(func.count(Request.id)).where(
                        Request.paypal_tag_id == req.paypal_tag_id,
                        Request.status == "paypal_issued",
                    )
                )
                or 0
            )
            req._display_username = (
                f"@{username}" if username else (full_name or str(req.user_id))
            )
            req._display_tag = paypal_tag
            req._display_duplicate_count = duplicate_count
            result.append(req)
        return result


async def get_app_setting(key: str, default: str = "") -> str:
    async with SessionLocal() as session:
        row = await session.get(AppSetting, key)
        return row.value if row else default


async def get_app_settings(defaults: dict[str, str]) -> dict[str, str]:
    """Read related settings together, without caching access decisions."""
    async with SessionLocal() as session:
        rows = await session.execute(
            select(AppSetting.key, AppSetting.value).where(AppSetting.key.in_(defaults))
        )
        return {**defaults, **dict(rows.all())}


async def set_app_setting(key: str, value: str) -> None:
    # One round trip; simultaneous first writes cannot race on the primary key.
    async with SessionLocal() as session, session.begin():
        await session.execute(text("""
            INSERT INTO app_settings (key, value, updated_at)
            VALUES (:key, :value, :updated_at)
            ON CONFLICT (key) DO UPDATE
            SET value = excluded.value, updated_at = excluded.updated_at
        """), {"key": key, "value": value, "updated_at": datetime.utcnow()})


async def is_work_enabled() -> bool:
    return (await get_app_setting("work_enabled", "0")) == "1"


async def set_work_enabled(enabled: bool) -> None:
    # Repeated START/STOP must not look like a new work session to the scheduler.
    async with SessionLocal() as session:
        row = await session.get(AppSetting, "work_enabled", with_for_update=True)
        value = "1" if enabled else "0"
        if row is None:
            session.add(AppSetting(key="work_enabled", value=value, updated_at=datetime.utcnow()))
        elif row.value != value:
            row.value, row.updated_at = value, datetime.utcnow()
        await session.commit()


async def is_auto_issue_enabled() -> bool:
    return (await get_app_setting("auto_issue_enabled", "0")) == "1"


async def set_auto_issue_enabled(enabled: bool) -> None:
    await set_app_setting(
        "auto_issue_enabled",
        "1" if enabled else "0",
    )


async def list_approved_user_ids() -> list[int]:
    async with SessionLocal() as session:
        return list(await session.scalars(select(User.id).where(User.status == "approved")))


async def mark_payment_gs(request_id: int, admin_id: int, screenshot_file_id: str | None = None) -> Request | None:
    async with SessionLocal() as session:
        async with session.begin():
            req = await session.get(Request, request_id, with_for_update=True)
            if req is None or req.status != "waiting_check":
                return None
            req.status = "gs"
            req.processed_at = datetime.utcnow()
            req.processed_by = admin_id
            if req.paypal_tag_id:
                tag = await session.get(PaypalTag, req.paypal_tag_id, with_for_update=True)
                if tag:
                    tag.status = "gs"
                    tag.gs_screenshot_file_id = screenshot_file_id
            return req

# v1.7.0 CRM helpers
async def get_dashboard_summary() -> dict:
    async with SessionLocal() as session:
        async def scalar(stmt):
            return (await session.scalar(stmt)) or 0
        today_start, today_end = _moscow_day_utc_bounds(_moscow_today())
        return {
            "available": await scalar(select(func.count(PaypalTag.id)).where(_paypal_available_condition())),
            "working": await scalar(select(func.count(Request.id)).where(Request.status == "paypal_issued")),
            "waiting_check": await scalar(select(func.count(Request.id)).where(Request.status == "waiting_check")),
            "withdrawal_pending": await scalar(select(func.count(Request.id)).where(Request.status == "withdrawal_pending")),
            "payout_pending": await scalar(select(func.count(Request.id)).where(Request.status == "payout_pending")),
            "paid_today": await scalar(
                select(func.count(Request.id)).where(
                    Request.status == "paid_out",
                    Request.payout_at >= today_start,
                    Request.payout_at < today_end,
                )
            ),
            "gs": await scalar(select(func.count(PaypalTag.id)).where(PaypalTag.status == "gs")),
            "users": await scalar(select(func.count(User.id)).where(User.status == "approved")),
            "queue": await scalar(select(func.count(Request.id)).where(Request.status == "waiting_issue")),
            "auto_issue": 1 if await is_auto_issue_enabled() else 0,
        }

async def get_user_crm_stats(user_id: int) -> dict:
    async with SessionLocal() as session:
        rows = (await session.execute(select(Request.status, func.count(Request.id), func.coalesce(func.sum(Request.amount), 0)).where(Request.user_id == user_id).group_by(Request.status))).all()
        counts = {status: int(count) for status, count, _ in rows}
        total_amount = sum(float(amount or 0) for _, _, amount in rows)
        successful = counts.get("paid_out", 0) + counts.get("payout_pending", 0) + counts.get("withdrawal_pending", 0)
        returned = sum(counts.get(s, 0) for s in ("returned", "admin_recalled", "user_returned", "return_pending"))
        active = sum(counts.get(s, 0) for s in ("waiting_issue", "paypal_issued", "waiting_check", "withdrawal_pending", "payout_pending"))
        return {
            "received": sum(counts.get(s, 0) for s in ("paypal_issued", "waiting_check", "withdrawal_pending", "payout_pending", "paid_out", "gs", "not_found")),
            "successful": successful,
            "returned": returned,
            "gs": counts.get("gs", 0),
            "active": active,
            "total_amount": total_amount,
        }

async def global_admin_search(query: str, limit: int = 30) -> dict:
    value = query.strip().lstrip("@")
    if not value:
        return {"users": [], "requests": [], "tags": []}
    is_id, user_id = user_id_query(query)
    if is_id and user_id is None:
        return {"users": [], "requests": [], "tags": []}
    pattern = f"%{literal_like(value)}%"
    async with SessionLocal() as session:
        if is_id:
            user = await session.get(User, user_id)
            # A known user ID (or explicit ID: prefix) always selects that person.
            # Bare numbers can still find a request/amount when no user has that ID.
            explicit_id = query.strip().lower().startswith("id")
            condition = Request.user_id == user_id
            if not user and not explicit_id and user_id <= 2**31 - 1:
                condition = or_(condition, Request.id == user_id, Request.amount == user_id)
            requests = list(await session.scalars(select(Request).where(condition)
                .order_by(Request.id.desc()).limit(limit)))
            return {"users": [user] if user else [], "requests": requests, "tags": []}
        users = list(await session.scalars(select(User).where(
            User.username.ilike(pattern, escape="\\") | User.full_name.ilike(pattern, escape="\\")
        ).order_by((func.lower(User.username) == value.lower()).desc().nulls_last(), User.id.desc()).limit(limit)))
        requests = list(await session.scalars(select(Request).join(User, User.id == Request.user_id, isouter=True).where(
            User.username.ilike(pattern, escape="\\")
        ).order_by(Request.id.desc()).limit(limit)))
        tags = list(await session.scalars(select(PaypalTag).where(PaypalTag.tag.ilike(pattern, escape="\\")).order_by(PaypalTag.id.desc()).limit(limit)))
        return {"users": users, "requests": requests, "tags": tags}

async def get_period_statistics(period: str) -> dict:
    now = datetime.utcnow()
    start = None
    end = None
    today_msk = _moscow_today()
    if period == "today":
        start, end = _moscow_day_utc_bounds(today_msk)
    elif period == "yesterday":
        start, end = _moscow_day_utc_bounds(
            today_msk - timedelta(days=1)
        )
    elif period == "7d":
        start = now - timedelta(days=7)
    elif period == "30d":
        start = now - timedelta(days=30)
    async with SessionLocal() as session:
        conditions = []
        if start:
            conditions.append(Request.created_at >= start)
        if end:
            conditions.append(Request.created_at < end)
        stmt = select(Request).where(*conditions)
        requests = list(await session.scalars(stmt))
        return {
            "requests": len(requests),
            "issued": sum(r.paypal_tag_id is not None for r in requests),
            "successful": sum(r.status in {"withdrawal_pending", "payout_pending", "paid_out"} for r in requests),
            "returns": sum(r.status in {"returned", "admin_recalled", "user_returned", "return_pending"} for r in requests),
            "gs": sum(r.status == "gs" for r in requests),
            "turnover": sum(float(r.amount or 0) for r in requests if r.status in {"withdrawal_pending", "payout_pending", "paid_out"}),
            "payout": sum(float(r.payout_amount or 0) for r in requests if r.status in {"withdrawal_pending", "payout_pending", "paid_out"}),
            "active_users": len({r.user_id for r in requests}),
        }



# ==================== v2.4.0: DT PAYMENTS ====================

def normalize_dt_payments_tag(raw_value: str) -> tuple[str | None, str | None]:
    """Return normalized public tag and an error code."""
    value = (raw_value or "").strip().upper()
    if value.startswith("@"):
        value = value[1:]
    if value.startswith("DT-"):
        value = value[3:]

    if not re.fullmatch(r"[A-Z0-9_-]{3,12}", value):
        return None, "invalid"
    if value in DT_PAYMENTS_RESERVED_TAGS:
        return None, "reserved"
    return f"DT-{value}", None


async def ensure_dt_payments_tag(user_id: int) -> str | None:
    async with SessionLocal() as session:
        user = await session.get(User, user_id, with_for_update=True)
        if user is None:
            return None
        if _needs_anonymous_dt_payments_tag(user):
            user.dt_payments_tag = await _assign_anonymous_dt_payments_tag(session)
            await session.commit()
            await session.refresh(user)
        return user.dt_payments_tag


async def get_dt_payments_tag_profile(user_id: int) -> dict | None:
    async with SessionLocal() as session:
        user = await session.get(User, user_id, with_for_update=True)
        if user is None:
            return None

        if _needs_anonymous_dt_payments_tag(user):
            user.dt_payments_tag = await _assign_anonymous_dt_payments_tag(session)
            await session.commit()
            await session.refresh(user)

        now = datetime.utcnow()
        changed_at = user.dt_payments_tag_changed_at
        next_change_at = (
            changed_at + DT_PAYMENTS_TAG_CHANGE_COOLDOWN
            if changed_at is not None
            else None
        )
        can_change = next_change_at is None or now >= next_change_at

        return {
            "tag": user.dt_payments_tag,
            "changed_at": changed_at,
            "next_change_at": next_change_at,
            "can_change": can_change,
        }


async def change_dt_payments_tag(user_id: int, raw_value: str) -> dict:
    normalized, error = normalize_dt_payments_tag(raw_value)
    if error:
        return {"ok": False, "reason": error}

    async with SessionLocal() as session:
        user = await session.get(User, user_id, with_for_update=True)
        if user is None:
            return {"ok": False, "reason": "user_not_found"}

        now = datetime.utcnow()
        if user.dt_payments_tag_changed_at is not None:
            next_change_at = (
                user.dt_payments_tag_changed_at
                + DT_PAYMENTS_TAG_CHANGE_COOLDOWN
            )
            if now < next_change_at:
                return {
                    "ok": False,
                    "reason": "cooldown",
                    "next_change_at": next_change_at,
                    "tag": user.dt_payments_tag,
                }

        if (
            user.dt_payments_tag
            and user.dt_payments_tag.lower() == normalized.lower()
        ):
            return {
                "ok": True,
                "reason": "same",
                "tag": user.dt_payments_tag,
                "changed_at": user.dt_payments_tag_changed_at,
            }

        duplicate = await session.scalar(
            select(User.id)
            .where(
                func.lower(User.dt_payments_tag) == normalized.lower(),
                User.id != user_id,
            )
            .limit(1)
        )
        if duplicate is not None:
            return {"ok": False, "reason": "taken"}

        user.dt_payments_tag = normalized
        user.dt_payments_tag_changed_at = now
        await session.commit()
        await session.refresh(user)
        return {
            "ok": True,
            "reason": "changed",
            "tag": user.dt_payments_tag,
            "changed_at": user.dt_payments_tag_changed_at,
        }


def _dt_payments_period_bounds(
    period: str,
) -> tuple[datetime | None, datetime | None]:
    today = _moscow_today()

    if period == "day":
        return _moscow_day_utc_bounds(today)

    if period == "week":
        monday = today - timedelta(days=today.weekday())
        start, _ = _moscow_day_utc_bounds(monday)
        _, end = _moscow_day_utc_bounds(today)
        return start, end

    return None, None


def _dt_payments_success_condition():
    """Successful payment, including legacy rows created before confirmation timestamp."""
    return and_(
        Request.status != "payment_refunded",
        or_(
            Request.payment_confirmed_at.is_not(None),
            Request.status.in_(("withdrawal_pending", "payout_pending", "paid_out")),
            Request.payout_at.is_not(None),
            Request.paypal_withdrawn_at.is_not(None),
        ),
    )


def _dt_payments_effective_confirmed_at():
    """Best available historical timestamp for when a successful payment entered the flow."""
    return func.coalesce(
        Request.payment_confirmed_at,
        Request.paypal_withdrawn_at,
        Request.payout_at,
        Request.updated_at,
        Request.paid_clicked_at,
        Request.processed_at,
        Request.created_at,
    )


def _dt_payments_records():
    automatic = select(
        Request.id.label("entry_id"),
        Request.id.label("request_id"),
        Request.user_id.label("user_id"),
        Request.amount.label("amount"),
        _dt_payments_effective_confirmed_at().label("confirmed_at"),
        User.dt_payments_tag.label("tag"),
        User.username.label("username"),
        User.full_name.label("full_name"),
        literal(False).label("manual"),
        _dt_payments_effective_confirmed_at().label("feed_at"),
    ).join(User, User.id == Request.user_id).where(_dt_payments_success_condition())
    manual = select(
        DTPaymentsManual.id, null(), null(), DTPaymentsManual.amount, DTPaymentsManual.recorded_at,
        DTPaymentsManual.tag, null(), null(), literal(True),
        # For a completed delivery the worker stores the actual send time here.
        case((DTPaymentsManual.status == "posted", DTPaymentsManual.next_attempt_at)),
    )
    return union_all(automatic, manual).subquery()


async def get_dt_payments_feed(limit: int = 12) -> list[dict]:
    safe_limit = max(1, min(int(limit), 50))
    records = _dt_payments_records().c
    async with SessionLocal() as session:
        rows = (await session.execute(
            select(records.request_id, records.user_id, records.amount, records.confirmed_at,
                   records.tag, records.username, records.full_name, records.manual, records.feed_at)
            .order_by(records.confirmed_at.desc(), records.manual.desc(), records.entry_id.desc())
            .limit(safe_limit)
        )).mappings().all()
    return [dict(row, tag=row["tag"] or "DT-?????") for row in rows]


async def get_dt_payments_ranking(
    period: str,
    user_id: int | None = None,
    limit: int = 10,
) -> dict:
    period = period if period in {"day", "week", "all"} else "day"
    start, end = _dt_payments_period_bounds(period)
    records = _dt_payments_records().c
    conditions = []
    if start is not None:
        conditions.append(records.confirmed_at >= start)
    if end is not None:
        conditions.append(records.confirmed_at < end)

    async with SessionLocal() as session:
        rows = (await session.execute(
            select(records.user_id, records.tag, records.username, records.full_name,
                   func.sum(records.amount).label("turnover"), func.count().label("payments"))
            .where(*conditions)
            .group_by(records.user_id, records.tag, records.username, records.full_name)
            .order_by(func.sum(records.amount).desc(), func.count().desc(),
                      records.user_id.asc(), records.tag.asc())
        )).all()

    ranking = []
    for index, row in enumerate(rows, start=1):
        (
            ranked_user_id,
            dt_tag,
            username,
            full_name,
            turnover,
            payments,
        ) = row
        ranking.append({
            "rank": index,
            "user_id": ranked_user_id,
            "tag": dt_tag or "DT-?????",
            "username": username,
            "full_name": full_name,
            "turnover": float(turnover or 0),
            "payments": int(payments or 0),
        })

    me = None
    next_gap = None
    if user_id is not None:
        me = next(
            (item for item in ranking if item["user_id"] == user_id),
            None,
        )
        if me and me["rank"] > 1:
            previous = ranking[me["rank"] - 2]
            next_gap = max(
                0.0,
                float(previous["turnover"]) - float(me["turnover"]),
            )

    return {
        "period": period,
        "top": ranking[:max(1, min(int(limit), 50))],
        "me": me,
        "next_gap": next_gap,
        "participants": len(ranking),
        "turnover": sum(item["turnover"] for item in ranking),
        "payments": sum(item["payments"] for item in ranking),
        "start_at": start,
        "end_at": end,
    }


# ==================== v2.2: БАЛАНС И РУЧНЫЕ ВЫПЛАТЫ ====================

async def get_user_payout_method(user_id: int) -> str:
    async with SessionLocal() as session:
        value = await session.scalar(select(User.payout_method).where(User.id == user_id))
        return value or "cryptobot"


async def set_user_payout_method(user_id: int, method: str) -> bool:
    if method not in {"cryptobot", "xrocket"}:
        return False
    async with SessionLocal() as session:
        user = await session.get(User, user_id)
        if user is None:
            return False
        user.payout_method = method
        await session.commit()
        return True


async def get_user_home_summary(user_id: int) -> dict:
    """One DB snapshot of this user's issued PayPals and separate ledger sums."""
    working = select(func.count(Request.id)).where(
        Request.user_id == user_id, Request.status == "paypal_issued",
        Request.paypal_tag_id.is_not(None),
    ).scalar_subquery()
    def balance(status):
        return select(func.coalesce(func.sum(BalanceEntry.amount), 0)).where(
            BalanceEntry.user_id == user_id, BalanceEntry.status == status,
        ).scalar_subquery()
    async with SessionLocal() as session:
        row = (await session.execute(select(
            working.label("working"), balance("held").label("held"),
            balance("available").label("available"),
        ))).one()
        return dict(row._mapping)


async def get_user_balance(user_id: int) -> dict:
    async with SessionLocal() as session:
        available = float(await session.scalar(
            select(func.coalesce(func.sum(BalanceEntry.amount), 0)).where(
                BalanceEntry.user_id == user_id, BalanceEntry.status == "available"
            )
        ) or 0)
        held = float(await session.scalar(
            select(func.coalesce(func.sum(BalanceEntry.amount), 0)).where(
                BalanceEntry.user_id == user_id, BalanceEntry.status == "held"
            )
        ) or 0)
        paid = float(await session.scalar(
            select(func.coalesce(func.sum(BalanceEntry.amount), 0)).where(
                BalanceEntry.user_id == user_id, BalanceEntry.status == "paid"
            )
        ) or 0)
        count_available = int(await session.scalar(
            select(func.count(BalanceEntry.id)).where(
                BalanceEntry.user_id == user_id, BalanceEntry.status == "available"
            )
        ) or 0)
        count_paid = int(await session.scalar(
            select(func.count(ManualPayout.id)).where(ManualPayout.user_id == user_id)
        ) or 0)
        last = await session.scalar(
            select(ManualPayout).where(ManualPayout.user_id == user_id).order_by(ManualPayout.id.desc()).limit(1)
        )
        method = await session.scalar(select(User.payout_method).where(User.id == user_id)) or "cryptobot"
        from app.wheel import coupons_query
        coupon_points = [row.points for row in await session.execute(coupons_query(user_id))]
        return {
            "wheel_next_bonus": coupon_points[0] if coupon_points else 0,
            "wheel_bonus_count": len(coupon_points),
            "available": available, "held": held, "paid": paid, "count_available": count_available,
            "count_paid": count_paid, "last": last, "method": method,
        }


async def list_users_with_available_balance(offset: int = 0, limit: int = 10):
    async with SessionLocal() as session:
        query = (
            select(User, func.sum(BalanceEntry.amount).label("balance"), func.count(BalanceEntry.id).label("entries"))
            .join(BalanceEntry, BalanceEntry.user_id == User.id)
            .where(BalanceEntry.status == "available")
            .group_by(User.id)
            .order_by(func.sum(BalanceEntry.amount).desc(), User.id)
            .offset(offset).limit(limit + 1)
        )
        rows = list((await session.execute(query)).all())
        return rows[:limit], len(rows) > limit


async def get_payout_user_details(user_id: int) -> dict | None:
    async with SessionLocal() as session:
        user = await session.get(User, user_id)
        if user is None:
            return None
        entries = list(await session.scalars(
            select(BalanceEntry).where(
                BalanceEntry.user_id == user_id, BalanceEntry.status == "available"
            ).order_by(BalanceEntry.id)
        ))
        return {
            "user": user,
            "entries": entries,
            "total": round(sum(float(e.amount) for e in entries), 2),
            "method": user.payout_method or "cryptobot",
        }


def payout_entries_snapshot(entries) -> list[tuple[int, str]]:
    """Serializable exact list of accruals shown when preparing a check."""
    return sorted((entry.id, f"{Decimal(str(entry.amount)):.2f}") for entry in entries)


async def complete_manual_payout(
    user_id: int, admin_id: int, source_message_id: int | None = None,
    *, expected_entries: list | None = None, expected_provider: str | None = None,
    deliver_check: Callable[[], Awaitable] | None = None,
) -> ManualPayout | None:
    async with SessionLocal() as session:
        async with session.begin():
            user = await session.get(User, user_id, with_for_update=True)
            if user is None:
                return None
            entries = list(await session.scalars(
                select(BalanceEntry).where(
                    BalanceEntry.user_id == user_id, BalanceEntry.status == "available"
                ).order_by(BalanceEntry.id).with_for_update()
            ))
            if not entries:
                return None
            if expected_entries is not None and payout_entries_snapshot(entries) != sorted(tuple(item) for item in expected_entries):
                return None
            if expected_provider is not None and (user.payout_method or "cryptobot") != expected_provider:
                return None
            request_ids = [entry.request_id for entry in entries if entry.request_id is not None]
            bonus_entries = [entry for entry in entries if entry.request_id is None]
            # Cash prizes share the wallet, snapshot and provider routing, but
            # are not fabricated PayPal requests. Validate their origin too.
            for bonus in bonus_entries:
                spin = await session.get(WheelSpin, bonus.wheel_spin_id) if bonus.wheel_spin_id else None
                if (spin is None or spin.user_id != user_id or spin.cash <= 0
                        or Decimal(str(bonus.amount)) != Decimal(spin.cash)):
                    return None
            requests = list(await session.scalars(
                select(Request).where(Request.id.in_(request_ids)).order_by(Request.id).with_for_update()
            ))
            if len(requests) != len(request_ids) or any(
                req.user_id != user_id or req.status != "payout_pending" or req.paypal_withdrawn_at is None
                or req.payout_at is not None for req in requests
            ):
                return None
            total = round(sum(float(e.amount) for e in entries), 2)
            payout = ManualPayout(
                user_id=user_id, total_amount=total, provider=user.payout_method or "cryptobot",
                admin_id=admin_id, source_message_id=source_message_id,
            )
            session.add(payout)
            await session.flush()
            # Refunds acquire the same user lock: a check cannot be delivered
            # between cancellation and its balance update. Failure rolls back.
            if deliver_check is not None:
                await deliver_check()
            now = datetime.utcnow()
            for entry in entries:
                entry.status = "paid"
                entry.payout_id = payout.id
                entry.paid_at = now
            for req in requests:
                req.status = "paid_out"
                req.payout_at = now
                req.payout_by = admin_id
                req.updated_at = now
        await session.refresh(payout)
        return payout


async def list_manual_payouts(user_id: int, limit: int = 10, offset: int = 0) -> list[ManualPayout]:
    async with SessionLocal() as session:
        return list(await session.scalars(
            select(ManualPayout)
            .where(ManualPayout.user_id == user_id)
            .order_by(ManualPayout.id.desc())
            .offset(offset)
            .limit(limit)
        ))


async def get_manual_payout(payout_id: int) -> ManualPayout | None:
    async with SessionLocal() as session:
        return await session.get(ManualPayout, payout_id)


async def get_payout_dashboard_counts() -> dict:
    async with SessionLocal() as session:
        # Use the current payout preference, just like complete_manual_payout.
        # All available entries count, independently of the user-list page.
        provider = func.coalesce(func.nullif(User.payout_method, ""), "cryptobot")
        provider_rows = (await session.execute(
            select(
                provider.label("provider"),
                func.sum(BalanceEntry.amount).label("total"),
                func.count(func.distinct(BalanceEntry.user_id)).label("users"),
            )
            .select_from(BalanceEntry)
            .join(User, User.id == BalanceEntry.user_id)
            .where(BalanceEntry.status == "available")
            .group_by(provider)
        )).all()
        provider_totals = {row.provider: row.total for row in provider_rows}
        zero = Decimal("0.00")
        users_count = sum(row.users for row in provider_rows)
        total = sum(provider_totals.values(), zero)
        paid_total = float(await session.scalar(select(func.coalesce(func.sum(ManualPayout.total_amount), 0))) or 0)
        paid_count = int(await session.scalar(select(func.count(ManualPayout.id))) or 0)
        return {
            "users": users_count,
            "total": total,
            "cryptobot_total": provider_totals.get("cryptobot", zero),
            "xrocket_total": provider_totals.get("xrocket", zero),
            "paid_total": paid_total,
            "paid_count": paid_count,
        }
