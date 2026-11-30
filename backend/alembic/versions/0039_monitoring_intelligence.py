"""Shared monitoring alerts, threshold rules, settings, IP intelligence and unused reviews."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0039_monitoring_intel"
down_revision = "0038_threshold_samples"
branch_labels = None
depends_on = None

def client_fk():
    return sa.ForeignKey("client_workspaces.id", ondelete="CASCADE")


def upgrade():
    op.create_table(
        "monitoring_settings",
        sa.Column("client_id", postgresql.UUID(as_uuid=True), client_fk(), primary_key=True),
        sa.Column("subscription_id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("use_default_thresholds", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("anomaly_enabled", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("anomaly_sensitivity", sa.Float(), nullable=False, server_default="3"),
        sa.Column("prediction_horizon_days", sa.Integer(), nullable=False, server_default="7"),
        sa.Column("prediction_min_days", sa.Integer(), nullable=False, server_default="7"),
        sa.Column("unused_period_days", sa.Integer(), nullable=False, server_default="90"),
        sa.Column("alert_cooldown_minutes", sa.Integer(), nullable=False, server_default="60"),
        sa.Column("excluded_resource_ids", postgresql.JSONB(), nullable=False, server_default="[]"),
        sa.Column("critical_resource_ids", postgresql.JSONB(), nullable=False, server_default="[]"),
        sa.Column("traffic_sources", postgresql.JSONB(), nullable=False, server_default="[]"),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.CheckConstraint("anomaly_sensitivity BETWEEN 1.5 AND 8", name="ck_monitoring_settings_sensitivity"),
        sa.CheckConstraint("prediction_horizon_days IN (1, 3, 7, 14, 30)", name="ck_monitoring_settings_horizon"),
        sa.CheckConstraint("prediction_min_days BETWEEN 3 AND 60", name="ck_monitoring_settings_min_days"),
        sa.CheckConstraint("unused_period_days IN (30, 60, 90)", name="ck_monitoring_settings_unused_period"),
        sa.CheckConstraint("alert_cooldown_minutes BETWEEN 0 AND 10080", name="ck_monitoring_settings_cooldown"),
    )
    op.create_table(
        "monitoring_threshold_rules",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("client_id", postgresql.UUID(as_uuid=True), client_fk(), nullable=False),
        sa.Column("subscription_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("scope_type", sa.String(16), nullable=False),
        sa.Column("scope_value", sa.Text(), nullable=False),
        sa.Column("metric", sa.String(100), nullable=False),
        sa.Column("aggregation", sa.String(12), nullable=False),
        sa.Column("direction", sa.String(8), nullable=False),
        sa.Column("warning", sa.Float()),
        sa.Column("critical", sa.Float(), nullable=False),
        sa.Column("consecutive_samples", sa.Integer(), nullable=False, server_default="2"),
        sa.Column("enabled", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.CheckConstraint("scope_type IN ('resource_type', 'resource')", name="ck_threshold_rule_scope"),
        sa.CheckConstraint("direction IN ('above', 'below')", name="ck_threshold_rule_direction"),
        sa.CheckConstraint("consecutive_samples BETWEEN 1 AND 24", name="ck_threshold_rule_samples"),
    )
    op.create_index("ix_threshold_rules_scope", "monitoring_threshold_rules", ["client_id", "subscription_id"])

    op.create_table(
        "monitoring_intel_alerts",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("client_id", postgresql.UUID(as_uuid=True), client_fk(), nullable=False),
        sa.Column("subscription_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("dedup_key", sa.String(64), nullable=False),
        sa.Column("source_kind", sa.String(64), nullable=False),
        sa.Column("category", sa.String(40), nullable=False),
        sa.Column("severity", sa.String(16), nullable=False),
        sa.Column("detection_method", sa.String(40), nullable=False),
        sa.Column("signal_source", sa.String(40), nullable=False),
        sa.Column("resource_id", sa.Text()),
        sa.Column("resource_name", sa.String(300)),
        sa.Column("title", sa.String(300), nullable=False),
        sa.Column("summary", sa.Text(), nullable=False),
        sa.Column("evidence", postgresql.JSONB(), nullable=False, server_default="{}"),
        sa.Column("recommendation", postgresql.JSONB(), nullable=False, server_default="{}"),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column("assigned_to", sa.String(120)),
        sa.Column("incident_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("azure_health_incidents.id", ondelete="SET NULL")),
        sa.Column("occurrence_count", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("clear_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("first_detected_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("last_detected_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("suppressed_until", sa.DateTime(timezone=True)),
        sa.Column("resolved_at", sa.DateTime(timezone=True)),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.CheckConstraint(
            "status IN ('new', 'acknowledged', 'investigating', 'action_required', 'resolved', 'closed')",
            name="ck_monitoring_alert_status",
        ),
        sa.CheckConstraint(
            "severity IN ('critical', 'high', 'medium', 'low', 'informational')",
            name="ck_monitoring_alert_severity",
        ),
    )
    op.create_index("ix_intel_alerts_scope_status", "monitoring_intel_alerts",
                    ["client_id", "subscription_id", "status", "last_detected_at"])
    op.create_index("ix_intel_alerts_resource", "monitoring_intel_alerts",
                    ["client_id", "subscription_id", "resource_id"])
    op.create_index(
        "uq_intel_alerts_active_key", "monitoring_intel_alerts", ["client_id", "subscription_id", "dedup_key"],
        unique=True, postgresql_where=sa.text("status NOT IN ('resolved', 'closed')"),
    )
    op.create_table(
        "monitoring_alert_events",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("alert_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("monitoring_intel_alerts.id", ondelete="CASCADE"), nullable=False),
        sa.Column("kind", sa.String(32), nullable=False),
        sa.Column("from_status", sa.String(20)),
        sa.Column("to_status", sa.String(20)),
        sa.Column("actor_id", postgresql.UUID(as_uuid=True)),
        sa.Column("note", sa.Text()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    op.create_index("ix_monitoring_alert_events_alert", "monitoring_alert_events", ["alert_id", "created_at"])

    op.create_table(
        "monitoring_ip_records",
        sa.Column("client_id", postgresql.UUID(as_uuid=True), client_fk(), primary_key=True),
        sa.Column("subscription_id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("ip", sa.String(45), primary_key=True),
        sa.Column("first_seen_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("last_seen_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("requests", sa.BigInteger(), nullable=False, server_default="0"),
        sa.Column("bytes_total", sa.BigInteger(), nullable=False, server_default="0"),
        sa.Column("denied", sa.BigInteger(), nullable=False, server_default="0"),
        sa.Column("errors", sa.BigInteger(), nullable=False, server_default="0"),
        sa.Column("auth_failures", sa.BigInteger(), nullable=False, server_default="0"),
        sa.Column("distinct_paths", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("last_resource_id", sa.Text()),
        sa.Column("last_source", sa.String(20)),
        sa.Column("auto_classification", sa.String(24), nullable=False, server_default="unknown"),
        sa.Column("indicators", postgresql.JSONB(), nullable=False, server_default="[]"),
        sa.Column("classification", sa.String(24)),
        sa.Column("classification_note", sa.Text()),
        sa.Column("classified_by", postgresql.UUID(as_uuid=True)),
        sa.Column("classified_at", sa.DateTime(timezone=True)),
    )
    op.create_index("ix_monitoring_ip_records_seen", "monitoring_ip_records",
                    ["client_id", "subscription_id", "last_seen_at"])

    op.create_table(
        "monitoring_unused_reviews",
        sa.Column("client_id", postgresql.UUID(as_uuid=True), client_fk(), primary_key=True),
        sa.Column("subscription_id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("resource_key", sa.String(64), primary_key=True),
        sa.Column("resource_id", sa.Text(), nullable=False),
        sa.Column("status", sa.String(24), nullable=False),
        sa.Column("note", sa.Text()),
        sa.Column("actor_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.CheckConstraint(
            "status IN ('open', 'keep', 'planned_action', 'dismissed')", name="ck_unused_review_status",
        ),
    )


def downgrade():
    op.drop_table("monitoring_unused_reviews")
    op.drop_index("ix_monitoring_ip_records_seen", table_name="monitoring_ip_records")
    op.drop_table("monitoring_ip_records")
    op.drop_index("ix_monitoring_alert_events_alert", table_name="monitoring_alert_events")
    op.drop_table("monitoring_alert_events")
    op.drop_index("uq_intel_alerts_active_key", table_name="monitoring_intel_alerts")
    op.drop_index("ix_intel_alerts_resource", table_name="monitoring_intel_alerts")
    op.drop_index("ix_intel_alerts_scope_status", table_name="monitoring_intel_alerts")
    op.drop_table("monitoring_intel_alerts")
    op.drop_index("ix_threshold_rules_scope", table_name="monitoring_threshold_rules")
    op.drop_table("monitoring_threshold_rules")
    op.drop_table("monitoring_settings")
