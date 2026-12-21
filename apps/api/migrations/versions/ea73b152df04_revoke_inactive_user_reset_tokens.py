"""Revoke outstanding password reset tokens of already inactive users."""

from alembic import op

revision = "ea73b152df04"
down_revision = "d9f2a4b7c613"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        UPDATE password_reset_token AS token
        SET used_at = CURRENT_TIMESTAMP
        FROM "user" AS account
        WHERE token.user_id = account.id
          AND NOT account.is_active
          AND token.used_at IS NULL
    """)


def downgrade() -> None:
    # Revoked reset links must stay invalid across downgrades.
    pass
