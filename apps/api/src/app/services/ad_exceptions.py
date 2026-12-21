from app.services.exceptions import InvalidAdDataError, PermissionDeniedError, ServiceError


class AdNotFoundError(ServiceError):
    pass


class AdPermissionDeniedError(PermissionDeniedError):
    pass


class InvalidAdContactsError(InvalidAdDataError):
    pass


class InvalidAdImageError(ServiceError):
    pass


class AdGalleryConflictError(ServiceError):
    pass
