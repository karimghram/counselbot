"""Sign and read the session token. The token is the only source of identity."""

import os
from datetime import UTC, datetime, timedelta

import jwt

from app.users import User

ALGORITHM = "HS256"
TOKEN_LIFETIME = timedelta(hours=8)


class InvalidToken(Exception):
    """The token is missing, expired, or not signed by this server."""


def _secret() -> str:
    secret = os.getenv("JWT_SECRET")
    if not secret:
        raise RuntimeError("JWT_SECRET is not set. Add it to .env.")
    return secret


def create_token(user: User) -> str:
    now = datetime.now(UTC)
    claims = {
        "sub": user.username,
        "name": user.display_name,
        "role": user.role,
        "matters": list(user.matters),
        "iat": now,
        "exp": now + TOKEN_LIFETIME,
    }
    return jwt.encode(claims, _secret(), algorithm=ALGORITHM)


def read_token(token: str) -> User:
    try:
        # algorithms is a fixed list, so a token that says "alg": "none" is refused.
        claims = jwt.decode(token, _secret(), algorithms=[ALGORITHM], options={"require": ["sub", "role", "exp"]})
    except jwt.PyJWTError as error:
        raise InvalidToken(str(error)) from error
    return User(claims["sub"], claims.get("name", claims["sub"]), claims["role"], tuple(claims.get("matters", [])))
