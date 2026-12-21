from dataclasses import dataclass, field
from typing import NewType

NormalizedEmail = NewType("NormalizedEmail", str)
RawSessionToken = NewType("RawSessionToken", str)
SessionTokenHash = NewType("SessionTokenHash", str)
RawPasswordResetToken = NewType("RawPasswordResetToken", str)
PasswordResetTokenHash = NewType("PasswordResetTokenHash", str)


@dataclass(frozen=True, slots=True)
class NewPassword:
    value: str = field(repr=False)

    def __post_init__(self) -> None:
        if not 8 <= len(self.value) <= 256:
            raise ValueError("new password must contain between 8 and 256 characters")


def normalize_email(raw: str) -> NormalizedEmail:
    return NormalizedEmail(raw.strip().casefold())
