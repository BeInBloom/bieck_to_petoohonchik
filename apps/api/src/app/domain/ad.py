from datetime import datetime, timezone
from enum import StrEnum

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.domain.actor import Actor
from app.domain.category import Category
from app.domain.user import User, UserRole


class AdLifecycle(StrEnum):
    ACTIVE = "active"
    HIDDEN = "hidden"
    DELETED = "deleted"


class Ad(Base):
    __tablename__ = "ad"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    title: Mapped[str] = mapped_column(String(256), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    contacts: Mapped[str] = mapped_column(Text, nullable=False)
    price_minor: Mapped[int] = mapped_column(BigInteger, nullable=False)

    category_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("category.id"),
        nullable=False,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now(),
    )

    hidden_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    category: Mapped[Category] = relationship()
    images: Mapped[list["AdImage"]] = relationship(
        back_populates="ad",
        cascade="all, delete-orphan",
        order_by="AdImage.position",
        lazy="selectin",
    )

    owner_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("user.id"),
        nullable=False,
        index=True,
    )
    owner: Mapped["User"] = relationship(back_populates="ads")

    __table_args__ = (
        CheckConstraint("price_minor >= 0", name="ck_ad_price_minor_nonnegative"),
        Index(
            "ix_ad_catalog_created_at_id",
            created_at.desc(),
            id.desc(),
            postgresql_where=deleted_at.is_(None),
        ),
    )

    @property
    def lifecycle(self) -> AdLifecycle:
        if self.deleted_at is not None:
            return AdLifecycle.DELETED
        if self.hidden_at is not None:
            return AdLifecycle.HIDDEN
        return AdLifecycle.ACTIVE

    def hide(self) -> None:
        self.hidden_at = datetime.now(timezone.utc)

    def unhide(self) -> None:
        self.hidden_at = None

    def delete(self) -> None:
        self.deleted_at = datetime.now(timezone.utc)

    def can_manage(self, viewer: Actor | None) -> bool:
        return (
            self.lifecycle is not AdLifecycle.DELETED
            and viewer is not None
            and (self.owner_id == viewer.user_id or viewer.role == UserRole.STAFF)
        )

    def is_visible_to(self, viewer: Actor | None) -> bool:
        if self.lifecycle is AdLifecycle.DELETED:
            return viewer is not None and viewer.role == UserRole.STAFF
        return self.lifecycle is AdLifecycle.ACTIVE or self.can_manage(viewer)

    def can_moderate(self, viewer: Actor | None) -> bool:
        return (
            self.lifecycle is not AdLifecycle.DELETED
            and viewer is not None
            and viewer.role == UserRole.STAFF
        )

    def can_view_comments(self, viewer: Actor | None) -> bool:
        return self.lifecycle is not AdLifecycle.DELETED and self.is_visible_to(viewer)

    def can_comment(self, viewer: Actor | None) -> bool:
        return viewer is not None and self.lifecycle is AdLifecycle.ACTIVE


class AdImage(Base):
    __tablename__ = "ad_image"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    ad_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("ad.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    storage_key: Mapped[str] = mapped_column(String(512), nullable=False, unique=True)
    original_filename: Mapped[str] = mapped_column(String(256), nullable=False)
    content_type: Mapped[str] = mapped_column(String(32), nullable=False)
    size_bytes: Mapped[int] = mapped_column(Integer, nullable=False)
    position: Mapped[int] = mapped_column(Integer, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )

    ad: Mapped[Ad] = relationship(back_populates="images")

    __table_args__ = (
        CheckConstraint("size_bytes > 0", name="ck_ad_image_size_positive"),
        CheckConstraint("position >= 0", name="ck_ad_image_position_nonnegative"),
        UniqueConstraint(
            "ad_id",
            "position",
            name="uq_ad_image_ad_id_position",
            deferrable=True,
            initially="DEFERRED",
        ),
    )
