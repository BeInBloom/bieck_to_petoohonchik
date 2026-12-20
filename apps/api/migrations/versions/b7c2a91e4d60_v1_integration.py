"""Add ad contacts, moderation, images, comments and password resets."""

import sqlalchemy as sa
from alembic import op

revision = "b7c2a91e4d60"
down_revision = "f31ea1d35207"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("ad", sa.Column("contacts", sa.Text(), nullable=True))
    op.execute(
        sa.text(
            "UPDATE ad SET contacts = 'Contact information not provided' WHERE contacts IS NULL"
        )
    )
    op.alter_column(
        "ad",
        "contacts",
        existing_type=sa.Text(),
        nullable=False,
    )
    op.add_column("ad", sa.Column("hidden_at", sa.DateTime(timezone=True), nullable=True))

    op.create_table(
        "ad_image",
        sa.Column("id", sa.BigInteger(), nullable=False),
        sa.Column("ad_id", sa.BigInteger(), nullable=False),
        sa.Column("storage_key", sa.String(length=512), nullable=False),
        sa.Column("original_filename", sa.String(length=256), nullable=False),
        sa.Column("content_type", sa.String(length=32), nullable=False),
        sa.Column("size_bytes", sa.Integer(), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.CheckConstraint("position >= 0", name="ck_ad_image_position_nonnegative"),
        sa.CheckConstraint("size_bytes > 0", name="ck_ad_image_size_positive"),
        sa.ForeignKeyConstraint(["ad_id"], ["ad.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "ad_id",
            "position",
            name="uq_ad_image_ad_id_position",
            deferrable=True,
            initially="DEFERRED",
        ),
        sa.UniqueConstraint("storage_key"),
    )
    op.create_index(op.f("ix_ad_image_ad_id"), "ad_image", ["ad_id"], unique=False)

    op.create_table(
        "comment",
        sa.Column("id", sa.BigInteger(), nullable=False),
        sa.Column("ad_id", sa.BigInteger(), nullable=False),
        sa.Column("author_id", sa.BigInteger(), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.Column("hidden_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["ad_id"], ["ad.id"]),
        sa.ForeignKeyConstraint(["author_id"], ["user.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_comment_author_id"), "comment", ["author_id"], unique=False)
    op.create_index(
        "ix_comment_ad_visibility_created_at_id",
        "comment",
        ["ad_id", "hidden_at", "created_at", "id"],
        unique=False,
    )

    op.create_table(
        "password_reset_token",
        sa.Column("id", sa.BigInteger(), nullable=False),
        sa.Column("user_id", sa.BigInteger(), nullable=False),
        sa.Column("token_hash", sa.String(length=64), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("used_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["user_id"], ["user.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_password_reset_token_token_hash"),
        "password_reset_token",
        ["token_hash"],
        unique=True,
    )
    op.create_index(
        op.f("ix_password_reset_token_user_id"),
        "password_reset_token",
        ["user_id"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_table("password_reset_token")
    op.drop_table("comment")
    op.drop_table("ad_image")
    op.drop_column("ad", "hidden_at")
    op.drop_column("ad", "contacts")
