from domain import security
from domain.errors import AuthenticationError, DuplicateError
from domain.user import Administrator, Customer, clean_email


class AuthService:

    GENERIC_LOGIN_ERROR = "Correo o contraseña incorrectos."

    def __init__(self, repository):
        self.repository = repository
        self._dummy_hash = None

    def _register(self, user_class, full_name, email, password):
        security.validate_password(password)
        user = user_class(full_name, email, security.hash_password(password))
        return self.repository.insert(user)

    def ensure_email_free(self, email):
        if self.repository.find_by_email(clean_email(email)) is not None:
            raise DuplicateError("Ya existe una cuenta con ese correo.")

    def register_customer(self, full_name, email, password):
        return self._register(Customer, full_name, email, password)

    def register_administrator(self, full_name, email, password):
        return self._register(Administrator, full_name, email, password)

    def has_administrator(self):
        return self.repository.count_by_role(Administrator.role) > 0

    def login(self, email, password):
        email = email.strip().lower() if isinstance(email, str) else ""
        user = self.repository.find_by_email(email) if email else None
        if user is None:
            if self._dummy_hash is None:
                self._dummy_hash = security.hash_password("dummy-password-1")
            security.verify_password(password or "", self._dummy_hash)
            raise AuthenticationError(self.GENERIC_LOGIN_ERROR)
        if not user.verify_password(password or ""):
            raise AuthenticationError(self.GENERIC_LOGIN_ERROR)
        return user
