import datetime as dt

from sqlalchemy import (
    Boolean,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


def now_utc() -> dt.datetime:
    # SQLite has no native timezone-aware storage, so we keep naive UTC
    # everywhere to avoid aware/naive comparison errors when values round-trip.
    return dt.datetime.utcnow()


class PermissionTier(Base):
    __tablename__ = "permission_tiers"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(50), unique=True)
    level: Mapped[int] = mapped_column(Integer, default=0)
    can_view: Mapped[bool] = mapped_column(Boolean, default=True)
    can_view_history: Mapped[bool] = mapped_column(Boolean, default=True)
    can_manual_check: Mapped[bool] = mapped_column(Boolean, default=False)
    can_customize: Mapped[bool] = mapped_column(Boolean, default=True)
    is_builtin: Mapped[bool] = mapped_column(Boolean, default=False)

    users: Mapped[list["User"]] = relationship(back_populates="tier")
    group_links: Mapped[list["TierGroupMap"]] = relationship(
        back_populates="tier", cascade="all, delete-orphan"
    )


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    display_name: Mapped[str] = mapped_column(String(100))
    tier_id: Mapped[int | None] = mapped_column(ForeignKey("permission_tiers.id"), nullable=True)
    is_admin: Mapped[bool] = mapped_column(Boolean, default=False)
    status: Mapped[str] = mapped_column(String(20), default="pending")  # pending/active/disabled
    theme: Mapped[str] = mapped_column(String(10), default="light")
    failed_login_count: Mapped[int] = mapped_column(Integer, default=0)
    locked_until: Mapped[dt.datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True), default=now_utc)

    tier: Mapped[PermissionTier | None] = relationship(back_populates="users")
    extra_groups: Mapped[list["UserGroupMap"]] = relationship(
        back_populates="user", cascade="all, delete-orphan"
    )
    layout: Mapped["DashboardLayout | None"] = relationship(
        back_populates="user", cascade="all, delete-orphan", uselist=False
    )


class ServiceGroup(Base):
    __tablename__ = "service_groups"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100), unique=True)
    description: Mapped[str] = mapped_column(String(255), default="")

    services: Mapped[list["Service"]] = relationship(back_populates="group")
    tier_links: Mapped[list["TierGroupMap"]] = relationship(
        back_populates="group", cascade="all, delete-orphan"
    )


class TierGroupMap(Base):
    __tablename__ = "tier_group_map"
    __table_args__ = (UniqueConstraint("tier_id", "group_id"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    tier_id: Mapped[int] = mapped_column(ForeignKey("permission_tiers.id"))
    group_id: Mapped[int] = mapped_column(ForeignKey("service_groups.id"))

    tier: Mapped[PermissionTier] = relationship(back_populates="group_links")
    group: Mapped[ServiceGroup] = relationship(back_populates="tier_links")


class UserGroupMap(Base):
    __tablename__ = "user_group_map"
    __table_args__ = (UniqueConstraint("user_id", "group_id"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    group_id: Mapped[int] = mapped_column(ForeignKey("service_groups.id"))

    user: Mapped[User] = relationship(back_populates="extra_groups")
    group: Mapped[ServiceGroup] = relationship()


class Service(Base):
    __tablename__ = "services"

    id: Mapped[int] = mapped_column(primary_key=True)
    group_id: Mapped[int] = mapped_column(ForeignKey("service_groups.id"))
    name: Mapped[str] = mapped_column(String(100))
    description: Mapped[str] = mapped_column(String(255), default="")
    icon: Mapped[str] = mapped_column(String(50), default="server")
    check_type: Mapped[str] = mapped_column(String(20), default="http")  # http/tcp/ping
    target: Mapped[str] = mapped_column(String(500))  # URL or host:port
    expected_status: Mapped[int] = mapped_column(Integer, default=200)
    keyword: Mapped[str] = mapped_column(String(200), default="")
    interval_sec: Mapped[int] = mapped_column(Integer, default=60)
    timeout_sec: Mapped[int] = mapped_column(Integer, default=5)
    fail_threshold: Mapped[int] = mapped_column(Integer, default=2)
    link_url: Mapped[str] = mapped_column(String(500), default="")
    enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    sort_order: Mapped[int] = mapped_column(Integer, default=0)

    # Runtime status cache (avoids recomputing from history on every query)
    current_status: Mapped[str] = mapped_column(String(20), default="unknown")
    consecutive_fails: Mapped[int] = mapped_column(Integer, default=0)
    last_checked_at: Mapped[dt.datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_response_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)

    group: Mapped[ServiceGroup] = relationship(back_populates="services")
    results: Mapped[list["CheckResult"]] = relationship(
        back_populates="service", cascade="all, delete-orphan"
    )


class CheckResult(Base):
    __tablename__ = "check_results"

    id: Mapped[int] = mapped_column(primary_key=True)
    service_id: Mapped[int] = mapped_column(ForeignKey("services.id"), index=True)
    status: Mapped[str] = mapped_column(String(20))  # up/down/degraded
    response_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)
    checked_at: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True), default=now_utc, index=True)

    service: Mapped[Service] = relationship(back_populates="results")


class StatusEvent(Base):
    __tablename__ = "status_events"

    id: Mapped[int] = mapped_column(primary_key=True)
    service_id: Mapped[int] = mapped_column(ForeignKey("services.id"), index=True)
    from_status: Mapped[str] = mapped_column(String(20))
    to_status: Mapped[str] = mapped_column(String(20))
    occurred_at: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True), default=now_utc)


class DashboardLayout(Base):
    __tablename__ = "dashboard_layouts"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), unique=True)
    layout_json: Mapped[str] = mapped_column(Text, default="{}")
    updated_at: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True), default=now_utc, onupdate=now_utc)

    user: Mapped[User] = relationship(back_populates="layout")


class NotificationChannel(Base):
    __tablename__ = "notification_channels"

    id: Mapped[int] = mapped_column(primary_key=True)
    type: Mapped[str] = mapped_column(String(20))  # email/webhook
    name: Mapped[str] = mapped_column(String(100))
    target: Mapped[str] = mapped_column(String(500))  # webhook URL or comma-separated recipient emails
    enabled: Mapped[bool] = mapped_column(Boolean, default=True)

    group_links: Mapped[list["NotificationChannelGroupMap"]] = relationship(
        back_populates="channel", cascade="all, delete-orphan"
    )


class NotificationChannelGroupMap(Base):
    __tablename__ = "notification_channel_group_map"
    __table_args__ = (UniqueConstraint("channel_id", "group_id"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    channel_id: Mapped[int] = mapped_column(ForeignKey("notification_channels.id"))
    group_id: Mapped[int] = mapped_column(ForeignKey("service_groups.id"))

    channel: Mapped[NotificationChannel] = relationship(back_populates="group_links")
    group: Mapped[ServiceGroup] = relationship()


class SmtpSettings(Base):
    __tablename__ = "smtp_settings"

    id: Mapped[int] = mapped_column(primary_key=True)
    host: Mapped[str] = mapped_column(String(255), default="")
    port: Mapped[int] = mapped_column(Integer, default=587)
    username: Mapped[str] = mapped_column(String(255), default="")
    password: Mapped[str] = mapped_column(String(255), default="")
    from_addr: Mapped[str] = mapped_column(String(255), default="")
    use_tls: Mapped[bool] = mapped_column(Boolean, default=True)
    enabled: Mapped[bool] = mapped_column(Boolean, default=False)


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id: Mapped[int] = mapped_column(primary_key=True)
    actor_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    action: Mapped[str] = mapped_column(String(100))
    target: Mapped[str] = mapped_column(String(200), default="")
    detail: Mapped[str] = mapped_column(String(500), default="")
    created_at: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True), default=now_utc)
