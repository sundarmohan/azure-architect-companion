"""Allow sustained monitoring thresholds."""

import sqlalchemy as sa
from alembic import op

revision = "0038_threshold_samples"
down_revision = "0037_arch_discovery"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("azure_metric_thresholds", sa.Column(
        "consecutive_samples", sa.Integer(), nullable=False, server_default="1",
    ))
    op.create_check_constraint(
        "ck_metric_threshold_consecutive_samples", "azure_metric_thresholds",
        "consecutive_samples BETWEEN 1 AND 24",
    )


def downgrade():
    op.drop_constraint("ck_metric_threshold_consecutive_samples", "azure_metric_thresholds", type_="check")
    op.drop_column("azure_metric_thresholds", "consecutive_samples")
