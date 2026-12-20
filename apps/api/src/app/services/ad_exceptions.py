from app.services.exceptions import ServiceError


class AdNotFoundError(ServiceError):
    pass


class AdPermissionDeniedError(ServiceError):
    pass


class InvalidAdContactsError(ServiceError):
    pass


class InvalidAdImageError(ServiceError):
    pass


class AdGalleryConflictError(ServiceError):
    pass
