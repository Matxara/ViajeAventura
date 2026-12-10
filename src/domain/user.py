import re
from datetime import datetime

from domain.errors import ValidationError
from domain.security import verify_password

EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
NAME_MIN, NAME_MAX, EMAIL_MAX = 2, 100, 150


def clean_name(value):
    value = (value or "").strip() if isinstance(value, str) or value is None else None
    if value is None:
        raise ValidationError("El nombre debe ser texto.")
    if not value:
        raise ValidationError("El nombre es obligatorio.")
    if not NAME_MIN <= len(value) <= NAME_MAX:
        raise ValidationError(f"El nombre debe tener entre {NAME_MIN} y {NAME_MAX} caracteres.")
    if not any(c.isalpha() for c in value):
        raise ValidationError("El nombre debe incluir letras.")
    return value


def clean_email(value):
    value = (value or "").strip().lower() if isinstance(value, str) or value is None else None
    if value is None:
        raise ValidationError("El correo debe ser texto.")
    if not value:
        raise ValidationError("El correo es obligatorio.")
    if len(value) > EMAIL_MAX or not EMAIL_PATTERN.match(value):
        raise ValidationError("El correo no tiene un formato válido, por ejemplo ana@correo.cl.")
    return value


class User:

    role = None

    def __init__(self, full_name, email, password_hash, id=None, registered_at=None):
        self.id = id
        self.full_name = clean_name(full_name)
        self.email = clean_email(email)
        self.password_hash = password_hash
        self.registered_at = registered_at or datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    def verify_password(self, plain):
        return verify_password(plain, self.password_hash)

    def can_manage_catalog(self):
        raise NotImplementedError


class Administrator(User):
    role = "ADMIN"

    def can_manage_catalog(self):
        return True


class Customer(User):
    role = "CUSTOMER"

    def can_manage_catalog(self):
        return False


ROLES = {Administrator.role: Administrator, Customer.role: Customer}
