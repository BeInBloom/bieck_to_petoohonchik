"""Remove the unused ad publication timestamp."""

import sqlalchemy as sa
from alembic import op

revision = "d9f2a4b7c613"
down_revision = "c4d8e6f20a17"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.drop_column("ad", "published_at")


def downgrade() -> None:
    op.add_column("ad", sa.Column("published_at", sa.DateTime(timezone=True), nullable=True))
