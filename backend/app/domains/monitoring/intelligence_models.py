"""Persistence for the Infrastructure Monitoring & Network Intelligence engine.

PostgreSQL keeps operational state only: configuration, active and recent alerts with
their lifecycle history, compact IP summaries and review decisions. Raw metrics and
network logs stay in Azure Monitor and Log Analytics.
"""

from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import BigInteger, DateTime, ForeignKey, Index, String, Text, func, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from . import observation_models  # noqa: F401  # registers azure_health_incidents for the FK


class MonitoringSettings(Base):
    __tablename__ = "monitoring_settings"

    client_id: Mapped[UUID] = mapped_column(ForeignKey("client_workspaces.id", ondelete="CASCADE"), primary_key=True)
    subscription_id: Mapped[UUID] = mapped_column(primary_key=True)
    use_default_thresholds: Mapped[bool] = mapped_column(default=True, server_default=text("true"))
    anomaly_enabled: Mapped[bool] = mapped_column(default=True, server_default=text("true"))
    anomaly_sensitivity: Mapped[float] = mapped_column(default=3.0, server_default=text("3"))
    prediction_horizon_days: Mapped[int] = mapped_column(default=7, server_default=text("7"))
    prediction_min_days: Mapped[int] = mapped_column(default=7, server_default=text("7"))
    unused_period_days: Mapped[int] = mapped_column(default=90, server_default=text("90"))
    alert_cooldown_minutes: Mapped[int] = mapped_column(default=60, server_default=text("60"))
    excluded_resource_ids: Mapped[list] = mapped_column(JSONB, default=list, server_default=text("'[]'"))
    critical_resource_ids: Mapped[list] = mapped_column(JSONB, default=list, server_default=text("'[]'"))
    traffic_sources: Mapped[list] = mapped_column(JSONB, default=list, server_default=text("'[]'"))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class MonitoringThresholdRule(Base):
    __tablename__ = "monitoring_threshold_rules"
    __table_args__ = (Index("ix_threshold_rules_scope", "client_id", "subscription_id"),)

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    client_id: Mapped[UUID] = mapped_column(ForeignKey("client_workspaces.id", ondelete="CASCADE"))
    subscription_id: Mapped[UUID]
    scope_type: Mapped[str] = mapped_column(String(16))
    scope_value: Mapped[str] = mapped_column(Text)
    metric: Mapped[str] = mapped_column(String(100))
    aggregation: Mapped[str] = mapped_column(String(12))
    direction: Mapped[str] = mapped_column(String(8))
    warning: Mapped[float | None]
    critical: Mapped[float]
    consecutive_samples: Mapped[int] = mapped_column(default=2, server_default=text("2"))
    enabled: Mapped[bool] = mapped_column(default=True, server_default=text("true"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class MonitoringAlert(Base):
    __tablename__ = "monitoring_intel_alerts"
    __table_args__ = (
        Index("ix_intel_alerts_scope_status", "client_id", "subscription_id", "status", "last_detected_at"),
        Index("ix_intel_alerts_resource", "client_id", "subscription_id", "resource_id"),
        Index("uq_intel_alerts_active_key", "client_id", "subscription_id", "dedup_key", unique=True,
              postgresql_where=text("status NOT IN ('resolved', 'closed')")),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    client_id: Mapped[UUID] = mapped_column(ForeignKey("client_workspaces.id", ondelete="CASCADE"))
    subscription_id: Mapped[UUID]
    dedup_key: Mapped[str] = mapped_column(String(64))
    source_kind: Mapped[str] = mapped_column(String(64))
    category: Mapped[str] = mapped_column(String(40))
    severity: Mapped[str] = mapped_column(String(16))
    detection_method: Mapped[str] = mapped_column(String(40))
    signal_source: Mapped[str] = mapped_column(String(40))
    resource_id: Mapped[str | None] = mapped_column(Text)
    resource_name: Mapped[str | None] = mapped_column(String(300))
    title: Mapped[str] = mapped_column(String(300))
    summary: Mapped[str] = mapped_column(Text)
    evidence: Mapped[dict] = mapped_column(JSONB, default=dict)
    recommendation: Mapped[dict] = mapped_column(JSONB, default=dict)
    status: Mapped[str] = mapped_column(String(20))
    assigned_to: Mapped[str | None] = mapped_column(String(120))
    incident_id: Mapped[UUID | None] = mapped_column(ForeignKey("azure_health_incidents.id", ondelete="SET NULL"))
    occurrence_count: Mapped[int] = mapped_column(default=1)
    clear_count: Mapped[int] = mapped_column(default=0)
    first_detected_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    last_detected_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    suppressed_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    notified_severity: Mapped[str | None] = mapped_column(String(16))
    notified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class MonitoringAlertEvent(Base):
    __tablename__ = "monitoring_alert_events"
    __table_args__ = (Index("ix_monitoring_alert_events_alert", "alert_id", "created_at"),)

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    alert_id: Mapped[UUID] = mapped_column(ForeignKey("monitoring_intel_alerts.id", ondelete="CASCADE"))
    kind: Mapped[str] = mapped_column(String(32))
    from_status: Mapped[str | None] = mapped_column(String(20))
    to_status: Mapped[str | None] = mapped_column(String(20))
    actor_id: Mapped[UUID | None]
    note: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class MonitoringIpRecord(Base):
    __tablename__ = "monitoring_ip_records"
    __table_args__ = (Index("ix_monitoring_ip_records_seen", "client_id", "subscription_id", "last_seen_at"),)

    client_id: Mapped[UUID] = mapped_column(ForeignKey("client_workspaces.id", ondelete="CASCADE"), primary_key=True)
    subscription_id: Mapped[UUID] = mapped_column(primary_key=True)
    ip: Mapped[str] = mapped_column(String(45), primary_key=True)
    first_seen_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    last_seen_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    requests: Mapped[int] = mapped_column(BigInteger, default=0)
    bytes_total: Mapped[int] = mapped_column(BigInteger, default=0)
    denied: Mapped[int] = mapped_column(BigInteger, default=0)
    errors: Mapped[int] = mapped_column(BigInteger, default=0)
    auth_failures: Mapped[int] = mapped_column(BigInteger, default=0)
    distinct_paths: Mapped[int] = mapped_column(default=0)
    last_resource_id: Mapped[str | None] = mapped_column(Text)
    last_source: Mapped[str | None] = mapped_column(String(20))
    auto_classification: Mapped[str] = mapped_column(String(24), default="unknown")
    indicators: Mapped[list] = mapped_column(JSONB, default=list)
    classification: Mapped[str | None] = mapped_column(String(24))
    classification_note: Mapped[str | None] = mapped_column(Text)
    classified_by: Mapped[UUID | None]
    classified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class MonitoringUnusedReview(Base):
    __tablename__ = "monitoring_unused_reviews"

    client_id: Mapped[UUID] = mapped_column(ForeignKey("client_workspaces.id", ondelete="CASCADE"), primary_key=True)
    subscription_id: Mapped[UUID] = mapped_column(primary_key=True)
    resource_key: Mapped[str] = mapped_column(String(64), primary_key=True)
    resource_id: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(24))
    note: Mapped[str | None] = mapped_column(Text)
    actor_id: Mapped[UUID]
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class MonitoringNotificationChannel(Base):
    """One outbound webhook per client subscription. The URL is encrypted because webhook URLs embed secrets."""

    __tablename__ = "monitoring_notification_channels"

    client_id: Mapped[UUID] = mapped_column(ForeignKey("client_workspaces.id", ondelete="CASCADE"), primary_key=True)
    subscription_id: Mapped[UUID] = mapped_column(primary_key=True)
    channel_format: Mapped[str] = mapped_column(String(16))
    ciphertext: Mapped[str] = mapped_column(Text)
    host: Mapped[str] = mapped_column(String(255))
    min_severity: Mapped[str] = mapped_column(String(16), default="high")
    enabled: Mapped[bool] = mapped_column(default=True, server_default=text("true"))
    last_status: Mapped[str | None] = mapped_column(String(40))
    last_attempt_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
