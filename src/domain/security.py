import hashlib
import hmac
import re
import secrets

from domain.errors import ValidationError

ALGORITHM = "pbkdf2_sha256"
ITERATIONS = 600_000
PASSWORD_MIN = 8
PASSWORD_MAX = 128


def validate_password(plain):
    if not isinstance(plain, str) or len(plain) < PASSWORD_MIN:
        raise ValidationError(f"La contraseña debe tener al menos {PASSWORD_MIN} caracteres.")
    if len(plain) > PASSWORD_MAX:
        raise ValidationError(f"La contraseña no puede superar los {PASSWORD_MAX} caracteres.")
    if not re.search(r"[A-Za-z]", plain) or not re.search(r"\d", plain):
        raise ValidationError("La contraseña debe incluir al menos una letra y un número.")


def hash_password(plain):
    """Returns 'pbkdf2_sha256$iterations$salt$hash'. The original password is never stored."""
    salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", plain.encode("utf-8"), salt, ITERATIONS)
    return f"{ALGORITHM}${ITERATIONS}${salt.hex()}${digest.hex()}"


def verify_password(plain, stored):
    try:
        algorithm, iterations, salt_hex, hash_hex = stored.split("$")
        if algorithm != ALGORITHM:
            return False
        digest = hashlib.pbkdf2_hmac("sha256", plain.encode("utf-8"), bytes.fromhex(salt_hex), int(iterations))
    except (ValueError, AttributeError):
        return False
    return hmac.compare_digest(digest.hex(), hash_hex)
