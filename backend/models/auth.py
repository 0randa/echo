"""Authentication schemas (email + password only)."""

import re

from pydantic import BaseModel, Field, field_validator

_EMAIL_REGEX = re.compile(r"^[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}$")


class AuthCredentials(BaseModel):
    email: str = Field(..., description="Account email address")
    password: str = Field(..., min_length=8, max_length=72, description="Account password")

    @field_validator("email")
    @classmethod
    def validate_email_format(cls, v: str) -> str:
        normalised = v.strip().lower()
        if not _EMAIL_REGEX.match(normalised):
            raise ValueError("Invalid email address format")
        return normalised

    @field_validator("password")
    @classmethod
    def validate_bcrypt_byte_length(cls, v: str) -> str:
        if len(v.encode("utf-8")) > 72:
            raise ValueError("Password exceeds 72 UTF-8 bytes")
        return v


class AuthResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
