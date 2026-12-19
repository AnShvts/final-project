import base64
import hashlib
import hmac
import json
import secrets
import time

from app.errors import unauthorized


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

def _signature(payload: str, secret: str) -> str:
    return hmac.new(
        secret.encode(),
        payload.encode(),
        hashlib.sha256,
    ).hexdigest()


def issue_token(user_id: int, secret: str, ttl: int) -> str:
    data = json.dumps(
        {
            "sub": user_id,
            "exp": int(time.time()) + ttl,
        },
        separators=(",", ":"),
    )

    payload = base64.urlsafe_b64encode(
        data.encode()
    ).decode()

    return f"{payload}.{_signature(payload, secret)}"


def decode_token(token: str, secret: str) -> int:
    try:
        payload, signature = token.split(".")

        if not hmac.compare_digest(
            _signature(payload, secret),
            signature,
        ):
            raise ValueError

        data = json.loads(
            base64.urlsafe_b64decode(payload)
        )

        if (
            data["exp"] <= int(time.time())
            or type(data["sub"]) is not int
            or data["sub"] < 1
        ):
            raise ValueError

        return data["sub"]

    except (ValueError, TypeError, KeyError, UnicodeError):
        raise unauthorized() from None