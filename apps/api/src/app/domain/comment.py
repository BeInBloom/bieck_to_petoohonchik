from datetime import datetime

from sqlalchemy import BigInteger, DateTime, ForeignKey, Index, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.domain.ad import Ad
from app.domain.user import User


class Comment(Base):
    __tablename__ = "comment"
    __table_args__ = (
        Index(
            "ix_comment_ad_visibility_created_at_id",
            "ad_id",
            "hidden_at",
            "created_at",
            "id",
        ),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    ad_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("ad.id"), nullable=False)
    author_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("user.id"),
        nullable=False,
        index=True,
    )
    content: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )
    hidden_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    ad: Mapped[Ad] = relationship()
    author: Mapped[User] = relationship()
