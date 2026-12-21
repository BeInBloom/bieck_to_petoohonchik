from dataclasses import dataclass
from typing import TYPE_CHECKING, Self

from app.domain.user import UserRole

if TYPE_CHECKING:
    from app.domain.user import User


@dataclass(frozen=True, slots=True)
class Actor:
    user_id: int
    role: UserRole

    @classmethod
    def from_user(cls, user: "User") -> Self | None:
        if not user.is_active:
            return None
        return cls(user_id=user.id, role=user.role)
