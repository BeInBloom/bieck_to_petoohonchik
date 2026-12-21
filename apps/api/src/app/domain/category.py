import re
from typing import NewType

from sqlalchemy import BigInteger, CheckConstraint, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

CategorySlug = NewType("CategorySlug", str)
_CATEGORY_SLUG_PATTERN = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")


def parse_category_slug(value: str) -> CategorySlug:
    if len(value) > 128 or _CATEGORY_SLUG_PATTERN.fullmatch(value) is None:
        raise ValueError("category slug must contain lowercase letters, digits and single hyphens")
    return CategorySlug(value)


class Category(Base):
    __tablename__ = "category"
    __table_args__ = (
        CheckConstraint(
            "parent_id IS NULL OR parent_id <> id",
            name="ck_category_parent_not_self",
        ),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    name: Mapped[str] = mapped_column(String(128), nullable=False)
    slug: Mapped[str] = mapped_column(String(128), nullable=False, unique=True, index=True)
    parent_id: Mapped[int | None] = mapped_column(
        BigInteger,
        ForeignKey("category.id"),
        nullable=True,
    )

    parent: Mapped["Category | None"] = relationship(
        back_populates="children",
        remote_side=[id],
    )
    children: Mapped[list["Category"]] = relationship(
        back_populates="parent",
        passive_deletes=True,
    )
