from app.domain import Actor, UserRole
from app.services.exceptions import PermissionDeniedError


def require_staff(actor: Actor, *, message: str = "staff access required") -> None:
    if actor.role != UserRole.STAFF:
        raise PermissionDeniedError(message)
