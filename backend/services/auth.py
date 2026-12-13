"""
Authentication service for JWT token management and password hashing.

Handles:
- Password hashing with bcrypt (cost factor 12)
- JWT token generation and validation
- Token refresh logic

PRIVACY NOTE:
Echo collects ONLY email + bcrypt password hash for authentication.
No name, no DOB, no phone number, no profile photo -- nothing else.

JWT tokens contain only:
- sub (subject): user_id (UUID)
- exp (expiration): 7 days from issue
- iat (issued at): timestamp

No sensitive data in JWT payload.
"""

import base64
import binascii
from datetime import UTC, datetime, timedelta

import bcrypt
from jose import jwt
from jose.exceptions import ExpiredSignatureError, JWTClaimsError, JWTError

from config import config

# Bcrypt cost factor
_BCRYPT_ROUNDS = 12


def _is_canonical_base64url(segment: str) -> bool:
    """
    Return True when a JWT segment uses a canonical base64url encoding.

    This rejects alternate textual encodings that decode to the same bytes,
    which closes off signature "tampering" that only mutates unused trailing
    base64url bits.
    """
    if not segment or "=" in segment:
        return False

    try:
        padded = segment + ("=" * (-len(segment) % 4))
        decoded = base64.urlsafe_b64decode(padded.encode("ascii"))
    except (ValueError, binascii.Error):
        return False

    canonical = base64.urlsafe_b64encode(decoded).decode("ascii").rstrip("=")
    return canonical == segment


def _is_canonical_jwt(token: str) -> bool:
    """Return True when a JWT has exactly 3 canonically encoded segments."""
    parts = token.split(".")
    return len(parts) == 3 and all(_is_canonical_base64url(part) for part in parts)


def hash_password(password: str) -> str:
    """
    Hash password using bcrypt with cost factor 12.

    Args:
        password: Plain text password to hash.

    Returns:
        Bcrypt hash string (suitable for database storage).
    """
    hashed = bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt(rounds=_BCRYPT_ROUNDS))
    return hashed.decode("utf-8")


def verify_password(password: str, hashed: str) -> bool:
    """
    Verify password against bcrypt hash.

    Args:
        password: Plain text password to verify.
        hashed: Bcrypt hash from database.

    Returns:
        True if password matches hash, False otherwise.
    """
    return bcrypt.checkpw(password.encode("utf-8"), hashed.encode("utf-8"))


def create_access_token(user_id: str) -> str:
    """
    Create JWT access token for authenticated user.

    Args:
        user_id: User UUID from database.

    Returns:
        JWT token string (valid for 7 days).
    """
    now = datetime.now(UTC)
    payload = {
        "sub": user_id,
        "iat": now,
        "exp": now + timedelta(days=config.JWT_EXPIRATION_DAYS),
    }
    return jwt.encode(payload, config.JWT_SECRET, algorithm=config.JWT_ALGORITHM)


def decode_access_token(token: str | None) -> str | None:
    """
    Decode and validate JWT access token.

    Args:
        token: JWT token string from Authorization header.

    Returns:
        User ID (UUID) if token is valid, None if invalid/expired/missing.
    """
    if not token:
        return None
    if not _is_canonical_jwt(token):
        return None
    try:
        payload = jwt.decode(token, config.JWT_SECRET, algorithms=[config.JWT_ALGORITHM])
        user_id: str | None = payload.get("sub")
        return user_id
    except (JWTError, JWTClaimsError, ExpiredSignatureError):
        return None
