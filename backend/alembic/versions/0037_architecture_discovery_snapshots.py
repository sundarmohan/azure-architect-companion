"""Keep architecture discovery evidence separate until explicit import."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0037_arch_discovery"
down_revision = "0036_azure_collection_state"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "azure_discovery_jobs",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("client_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("client_workspaces.id", ondelete="CASCADE")),
        sa.Column("architecture_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("architectures.id", ondelete="CASCADE"), nullable=False),
        sa.Column("subscription_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("azure_subscriptions.id", ondelete="CASCADE"), nullable=False),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column("connection_state", sa.String(40), nullable=False),
        sa.Column("message", sa.Text()),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("completed_at", sa.DateTime(timezone=True)),
        sa.CheckConstraint("status IN ('queued', 'running', 'completed', 'failed')", name="ck_azure_discovery_job_status"),
    )
    op.create_index("ix_azure_discovery_jobs_client_id", "azure_discovery_jobs", ["client_id"])
    op.create_index("ix_azure_discovery_jobs_architecture_id", "azure_discovery_jobs", ["architecture_id"])
    op.create_index("ix_azure_discovery_jobs_subscription_id", "azure_discovery_jobs", ["subscription_id"])
    op.create_table(
        "azure_discovery_snapshots",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("job_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("azure_discovery_jobs.id", ondelete="CASCADE"), nullable=False, unique=True),
        sa.Column("resource_groups", postgresql.JSONB(), nullable=False),
        sa.Column("relationships", postgresql.JSONB(), nullable=False),
        sa.Column("source_metadata", postgresql.JSONB(), nullable=False),
        sa.Column("collected_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_azure_discovery_snapshots_job_id", "azure_discovery_snapshots", ["job_id"], unique=True)
    op.create_table(
        "azure_discovered_resources",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("snapshot_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("azure_discovery_snapshots.id", ondelete="CASCADE"), nullable=False),
        sa.Column("azure_resource_id", sa.Text(), nullable=False),
        sa.Column("resource_type", sa.String(100), nullable=False),
        sa.Column("name", sa.String(200), nullable=False),
        sa.Column("resource_group_name", sa.String(200)),
        sa.Column("payload", postgresql.JSONB(), nullable=False),
        sa.UniqueConstraint("snapshot_id", "azure_resource_id", name="uq_azure_discovered_resource"),
    )
    op.create_index("ix_azure_discovered_resources_snapshot_id", "azure_discovered_resources", ["snapshot_id"])


def downgrade():
    op.drop_table("azure_discovered_resources")
    op.drop_table("azure_discovery_snapshots")
    op.drop_table("azure_discovery_jobs")
