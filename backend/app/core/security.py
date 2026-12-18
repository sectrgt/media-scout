"""
Security utilities — API key auth, JWT tokens, password hashing.

Supports two auth modes:
1. API key (header: X-API-Key) — for internal container-to-container calls
2. JWT (header: Authorization: Bearer <token>) — for web UI sessions

The setup wizard creates the initial admin account and generates an API key.
"""

from __future__ import annotations

import secrets
from datetime import datetime, timedelta, timezone
from typing import Any

import jwt
from fastapi import Depends, HTTPException, Security
from fastapi.security import APIKeyHeader, HTTPBearer
from passlib.context import CryptContext

from app.core.config import settings
from app.core.database import get_config_value

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

api_key_header = APIKeyHeader(name="X-API-Key", required=False)
bearer_scheme = HTTPBearer(auto_error=False)


def hash_password(password: str) -> str:
    """Hash a password using bcrypt."""
    return pwd_context.hash(password)


def verify_password(password: str, hashed: str) -> bool:
    """Verify a password against a bcrypt hash."""
    return pwd_context.verify(password, hashed)


def create_jwt_token(data: dict[str, Any]) -> str:
    """Create a JWT token with the configured secret and expiry."""
    # Ensure we have a JWT secret
    secret = settings.jwt_secret or "media-scout-default-secret-change-me"
    expire = datetime.now(timezone.utc) + timedelta(hours=settings.jwt_expire_hours)
    payload = {**data, "exp": expire}
    return jwt.encode(payload, secret, algorithm=settings.jwt_algorithm)


def decode_jwt_token(token: str) -> dict[str, Any] | None:
    """Decode and verify a JWT token."""
    secret = settings.jwt_secret or "media-scout-default-secret-change-me"
    try:
        return jwt.decode(token, secret, algorithms=[settings.jwt_algorithm])
    except jwt.PyJWTError:
        return None


def generate_api_key() -> str:
    """Generate a random API key."""
    return f"ms_{secrets.token_urlsafe(32)}"


async def get_current_user(
    api_key: str | None = Security(api_key_header),
    bearer_token: HTTPBearer = Security(bearer_scheme),
) -> dict[str, Any]:
    """
    Dependency that validates either API key or JWT token.
    Returns user info dict on success.
    """
    # Try API key first
    if api_key:
        stored_key = await get_config_value("api_key")
        if stored_key and secrets.compare_digest(api_key, stored_key):
            return {"user_id": 0, "username": "api", "is_admin": True}
        raise HTTPException(status_code=401, detail="Invalid API key")

    # Try JWT
    if bearer_token and bearer_token.credentials:
        payload = decode_jwt_token(bearer_token.credentials)
        if payload:
            return {
                "user_id": payload.get("user_id", 0),
                "username": payload.get("username", ""),
                "is_admin": payload.get("is_admin", False),
            }
        raise HTTPException(status_code=401, detail="Invalid or expired token")

    raise HTTPException(status_code=401, detail="Authentication required")
