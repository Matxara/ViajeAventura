class AppError(Exception):
    pass


class ValidationError(AppError):
    pass


class NotFoundError(AppError):
    pass


class DuplicateError(AppError):
    pass


class BusinessRuleError(AppError):
    pass


class PersistenceError(AppError):
    pass


class AuthenticationError(AppError):
    pass


class PermissionDeniedError(AppError):
    pass


class CancelledError(AppError):
    pass
