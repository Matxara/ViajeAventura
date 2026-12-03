class AppError(Exception):
    """Base error. Its message is always written in Spanish and safe to show to the user."""


class ValidationError(AppError):
    """Input data is not valid."""


class NotFoundError(AppError):
    """The requested record does not exist."""


class DuplicateError(AppError):
    """A record with the same unique data already exists."""


class BusinessRuleError(AppError):
    """The operation breaks a business rule."""


class PersistenceError(AppError):
    """The database could not complete the operation."""


class AuthenticationError(AppError):
    """Wrong credentials or no active session."""


class PermissionDeniedError(AppError):
    """The user is not allowed to do this action."""
