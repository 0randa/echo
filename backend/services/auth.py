"""Bcrypt password hashing (cost 12) and canonical-base64url HS256 JWT tokens."""

import base64
from datetime import UTC, datetime, timedelta

import bcrypt
from jose import jwt
from jose.exceptions import JWTError

from config import config

_BCRYPT_ROUNDS = 12


def _is_canonical_base64url(segment: str) -> bool:
    """Reject alternate base64url encodings that mutate unused trailing signature bits."""
    if not segment or "=" in segment:
        return False
    try:
        padded = segment + ("=" * (-len(segment) % 4))
        decoded = base64.urlsafe_b64decode(padded.encode("ascii"))
    except ValueError:
        return False
    return base64.urlsafe_b64encode(decoded).decode("ascii").rstrip("=") == segment


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt(rounds=_BCRYPT_ROUNDS)).decode(
        "utf-8"
    )


def verify_password(password: str, hashed: str) -> bool:
    return bcrypt.checkpw(password.encode("utf-8"), hashed.encode("utf-8"))


def create_access_token(user_id: str) -> str:
    now = datetime.now(UTC)
    payload = {
        "sub": user_id,
        "iat": now,
        "exp": now + timedelta(days=config.JWT_EXPIRATION_DAYS),
    }
    return jwt.encode(payload, config.JWT_SECRET, algorithm=config.JWT_ALGORITHM)


def decode_access_token(token: str | None) -> str | None:
    """Return the user ID from a valid, canonically encoded access token."""
    if not token:
        return None
    parts = token.split(".")
    if len(parts) != 3 or not all(_is_canonical_base64url(part) for part in parts):
        return None
    try:
        payload = jwt.decode(token, config.JWT_SECRET, algorithms=[config.JWT_ALGORITHM])
        return payload.get("sub")
    except JWTError:
        return None
