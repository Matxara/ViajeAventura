import hashlib
import hmac
import secrets

from domain.errors import ValidationError

ALGORITHM = "pbkdf2_sha256"
ITERATIONS = 600_000
PASSWORD_MIN = 1
PASSWORD_MAX = 4


def validate_password(plain):
    if not isinstance(plain, str) or not plain:
        raise ValidationError("La contraseña es obligatoria.")
    if not (plain.isascii() and plain.isdigit()):
        raise ValidationError("La contraseña solo puede tener números (0 a 9).")
    if not PASSWORD_MIN <= len(plain) <= PASSWORD_MAX:
        raise ValidationError(f"La contraseña debe tener entre {PASSWORD_MIN} y {PASSWORD_MAX} dígitos.")


def hash_password(plain):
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
