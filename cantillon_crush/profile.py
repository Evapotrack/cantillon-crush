"""Local profile save/load with bcrypt password hashing.

Profiles stored as JSON files in PROFILES_DIR. One file per profile, named
{username}.json. No network, no cloud — entirely local.

Schema:
    {
        "username": str,
        "password_hash": str (bcrypt),
        "permanent_tier": str (enum value),
        "points_lifetime": int,
        "highest_level_completed": int,
        "run_history": list[dict],
        "settings": dict,
    }
"""

from __future__ import annotations

import json
import re
from dataclasses import asdict, dataclass, field
from pathlib import Path

from passlib.hash import bcrypt

from cantillon_crush import constants as C


# Allow letters, digits, underscore, hyphen; this is what gets used as the filename
USERNAME_PATTERN = re.compile(r"^[A-Za-z0-9_-]+$")


def _profiles_dir() -> Path:
    """Return the directory where profile JSON files live; create if missing."""
    dir_path = Path(C.PROFILES_DIR)
    dir_path.mkdir(parents=True, exist_ok=True)
    return dir_path


def _profile_path(username: str) -> Path:
    return _profiles_dir() / f"{username}.json"


def _validate_username(username: str) -> None:
    if not username:
        raise ValueError("Username cannot be empty")
    if len(username) > C.MAX_USERNAME_LENGTH:
        raise ValueError(
            f"Username too long ({len(username)} > {C.MAX_USERNAME_LENGTH})"
        )
    if not USERNAME_PATTERN.match(username):
        raise ValueError(
            "Username must contain only letters, digits, underscore, hyphen"
        )


def _validate_password(password: str) -> None:
    if len(password) < C.MIN_PASSWORD_LENGTH:
        raise ValueError(
            f"Password must be at least {C.MIN_PASSWORD_LENGTH} characters"
        )


@dataclass
class Profile:
    """In-memory profile model."""

    username: str
    password_hash: str
    permanent_tier: str = C.Tier.SEASHELLS.value
    points_lifetime: int = 0
    highest_level_completed: int = 0
    run_history: list = field(default_factory=list)
    settings: dict = field(default_factory=dict)

    def save(self) -> None:
        """Write profile JSON to disk."""
        path = _profile_path(self.username)
        with path.open("w", encoding="utf-8") as f:
            json.dump(asdict(self), f, indent=2)

    @classmethod
    def load(cls, username: str) -> "Profile":
        """Read profile JSON from disk."""
        path = _profile_path(username)
        if not path.exists():
            raise FileNotFoundError(f"No profile for {username}")
        with path.open("r", encoding="utf-8") as f:
            data = json.load(f)
        return cls(**data)


def profile_exists(username: str) -> bool:
    return _profile_path(username).exists()


def create_profile(username: str, password: str) -> Profile:
    """Create + save a new profile. Raises if username exists."""
    _validate_username(username)
    _validate_password(password)
    if profile_exists(username):
        raise ValueError(f"Profile {username} already exists")

    password_hash = bcrypt.using(rounds=C.BCRYPT_ROUNDS).hash(password)
    profile = Profile(username=username, password_hash=password_hash)
    profile.save()
    return profile


def login(username: str, password: str) -> Profile:
    """Load profile + verify password. Returns Profile on success."""
    _validate_username(username)
    if not profile_exists(username):
        raise ValueError(f"No profile for {username}")
    profile = Profile.load(username)
    if not bcrypt.verify(password, profile.password_hash):
        raise ValueError("Invalid password")
    return profile


def list_profiles() -> list[str]:
    """Return usernames of all profiles."""
    return [p.stem for p in _profiles_dir().glob("*.json")]
