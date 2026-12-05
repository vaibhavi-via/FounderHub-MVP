from datetime import datetime, timedelta, timezone
from uuid import UUID

import jwt
from pwdlib import PasswordHash
from pwdlib.exceptions import UnknownHashError

from .core.config import settings

password_hasher = PasswordHash.recommended()
DUMMY_PASSWORD_HASH = password_hasher.hash("not-a-real-user-password")
ACCESS_TOKEN_LIFETIME = timedelta(minutes=30)


def hash_password(password: str) -> str:
    return password_hasher.hash(password)


def verify_password(password: str, password_hash: str | None) -> bool:
    if password_hash is None:
        password_hasher.verify(password, DUMMY_PASSWORD_HASH)
        return False
    try:
        return password_hasher.verify(password, password_hash)
    except (ValueError, TypeError, UnknownHashError):
        password_hasher.verify(password, DUMMY_PASSWORD_HASH)
        return False


def create_access_token(user_id: UUID) -> str:
    now = datetime.now(timezone.utc)
    return jwt.encode(
        {
            "sub": str(user_id),
            "iss": "founderhub",
            "iat": now,
            "exp": now + ACCESS_TOKEN_LIFETIME,
        },
        settings.secret_key,
        algorithm="HS256",
    )
