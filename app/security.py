import hashlib
import hmac
import secrets


def hash_password(password: str) -> str:
    salt = secrets.token_hex(16)

    value = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode(),
        bytes.fromhex(salt),
        310_000,
    )

    return f"{salt}:{value.hex()}"


def verify_password(password: str, stored: str) -> bool:
    salt, expected = stored.split(":")

    value = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode(),
        bytes.fromhex(salt),
        310_000,
    )

    return hmac.compare_digest(value.hex(), expected)