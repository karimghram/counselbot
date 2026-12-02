import hmac
import json
from dataclasses import dataclass

from app.config import USERS_PATH


@dataclass(frozen=True)
class User:
    username: str
    display_name: str
    role: str
    matters: tuple[str, ...]


def _load_seed() -> list[dict]:
    return json.loads(USERS_PATH.read_text())


def get_user(username: str) -> User | None:
    for row in _load_seed():
        if row["username"] == username:
            return User(row["username"], row["display_name"], row["role"], tuple(row["matters"]))
    return None


def authenticate(username: str, password: str) -> User | None:
    for row in _load_seed():
        # compare_digest takes the same time for a right and a wrong password.
        if row["username"] == username and hmac.compare_digest(row["password"], password):
            return get_user(username)
    return None


def all_users() -> list[User]:
    return [get_user(row["username"]) for row in _load_seed()]
