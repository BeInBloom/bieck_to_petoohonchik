class ServiceError(Exception):
    pass


class PermissionDeniedError(ServiceError):
    pass


class InvalidAdDataError(ServiceError, ValueError):
    pass


class InvalidAdPriceError(InvalidAdDataError):
    pass


class CategoryNotFoundError(ServiceError):
    pass


class UserAlreadyExistsError(ServiceError):
    # def __init__(self, email: str) -> None:
    #     self.email = email
    pass


class InvalidCredentialsError(ServiceError):
    pass
