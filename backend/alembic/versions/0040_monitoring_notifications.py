"""Monitoring webhook notification channel and per-alert notification state."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0040_monitoring_notify"
down_revision = "0039_monitoring_intel"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "monitoring_notification_channels",
        sa.Column("client_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("client_workspaces.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("subscription_id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("channel_format", sa.String(16), nullable=False),
        sa.Column("ciphertext", sa.Text(), nullable=False),
        sa.Column("host", sa.String(255), nullable=False),
        sa.Column("min_severity", sa.String(16), nullable=False),
        sa.Column("enabled", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("last_status", sa.String(40)),
        sa.Column("last_attempt_at", sa.DateTime(timezone=True)),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.CheckConstraint("channel_format IN ('teams', 'slack', 'generic')", name="ck_notification_channel_format"),
        sa.CheckConstraint("min_severity IN ('critical', 'high', 'medium', 'low')",
                           name="ck_notification_channel_severity"),
    )
    op.add_column("monitoring_intel_alerts", sa.Column("notified_severity", sa.String(16)))
    op.add_column("monitoring_intel_alerts", sa.Column("notified_at", sa.DateTime(timezone=True)))


def downgrade():
    op.drop_column("monitoring_intel_alerts", "notified_at")
    op.drop_column("monitoring_intel_alerts", "notified_severity")
    op.drop_table("monitoring_notification_channels")
