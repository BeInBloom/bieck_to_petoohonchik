"""Revoke password reset tokens when users are deactivated."""

from alembic import op

revision = "c4d8e6f20a17"
down_revision = "b7c2a91e4d60"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        CREATE FUNCTION revoke_password_reset_tokens_on_deactivation()
        RETURNS TRIGGER AS $$
        BEGIN
            IF OLD.is_active AND NOT NEW.is_active THEN
                UPDATE password_reset_token
                SET used_at = CURRENT_TIMESTAMP
                WHERE user_id = NEW.id
                    AND used_at IS NULL;
            END IF;
            RETURN NEW;
        END;
        $$ LANGUAGE plpgsql
    """)
    op.execute("""
        CREATE TRIGGER revoke_password_reset_tokens_on_deactivation
        AFTER UPDATE OF is_active ON "user"
        FOR EACH ROW
        WHEN (OLD.is_active AND NOT NEW.is_active)
        EXECUTE FUNCTION revoke_password_reset_tokens_on_deactivation()
    """)


def downgrade() -> None:
    op.execute('DROP TRIGGER revoke_password_reset_tokens_on_deactivation ON "user"')
    op.execute("DROP FUNCTION revoke_password_reset_tokens_on_deactivation()")
