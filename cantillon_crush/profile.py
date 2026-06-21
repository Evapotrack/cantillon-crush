"""Local profile save/load with stdlib password hashing.

Profiles stored as JSON files in PROFILES_DIR. One file per profile, named
{username}.json. No network, no cloud — entirely local.

Password hashing uses Python's built-in hashlib.pbkdf2_hmac (no external
dependency). This is plenty for a local single-player game and avoids the
fragile passlib/bcrypt packaging issues.

Schema:
    {
        "username": str,
        "password_hash": str ("salt_hex$hash_hex"),
        "permanent_tier": str (enum value)   # highest unlocked
        "selected_tier": str (enum value)    # player-chosen for next run
        "points_lifetime": int,
        "highest_level_completed": int,
        "run_history": list[dict],
        "settings": dict,
    }

Player can choose a LOWER tier than permanent_tier for harder gameplay
(e.g., use Silver in Bitcoin-tier levels for a self-imposed challenge).
"""

from __future__ import annotations

import hashlib
import hmac
import json
import os
import re
from dataclasses import asdict, dataclass, field
from pathlib import Path

from cantillon_crush import constants as C


# Allow letters, digits, underscore, hyphen; this is what gets used as the filename
USERNAME_PATTERN = re.compile(r"^[A-Za-z0-9_-]+$")

# PBKDF2 parameters
_PBKDF2_ITERATIONS = 100_000
_SALT_BYTES = 16


# ─────────────────────────────────────────────────────────────────────────────
# Password hashing (stdlib only)
# ─────────────────────────────────────────────────────────────────────────────


def _hash_password(password: str, salt: bytes | None = None) -> str:
    """Return 'salt_hex$hash_hex' using PBKDF2-HMAC-SHA256."""
    if salt is None:
        salt = os.urandom(_SALT_BYTES)
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, _PBKDF2_ITERATIONS)
    return f"{salt.hex()}${dk.hex()}"


def _verify_password(password: str, stored: str) -> bool:
    """Verify a password against a stored 'salt_hex$hash_hex' string."""
    try:
        salt_hex, hash_hex = stored.split("$", 1)
        salt = bytes.fromhex(salt_hex)
    except (ValueError, TypeError):
        return False
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, _PBKDF2_ITERATIONS)
    return hmac.compare_digest(dk.hex(), hash_hex)


# ─────────────────────────────────────────────────────────────────────────────
# Paths
# ─────────────────────────────────────────────────────────────────────────────


def _profiles_dir() -> Path:
    """Return the directory where profile JSON files live; create if missing.

    Resolves to a per-user writable location so a frozen .app (PyInstaller on
    macOS, where cwd is the read-only bundle root) can save profiles:

      macOS:   ~/Library/Application Support/Cantillon Crush/profiles
      Linux:   $XDG_DATA_HOME or ~/.local/share/Cantillon Crush/profiles
      Windows: %APPDATA%/Cantillon Crush/profiles

    Overrides:
    - CANTILLON_CRUSH_PROFILES_DIR env var wins (used by tests to sandbox).
    - A "profiles" dir already in cwd with .json files in it wins next, so
      existing source-run profiles aren't orphaned when a user upgrades.
    """
    import os
    import sys

    env_override = os.environ.get("CANTILLON_CRUSH_PROFILES_DIR")
    # Treat empty-string env var the same as 'unset' here too — the test
    # harness uses monkeypatch.setenv which would otherwise leak writes
    # into the real per-user data dir (code-review #14, low-priority).
    if env_override:
        dir_path = Path(env_override)
        dir_path.mkdir(parents=True, exist_ok=True)
        return dir_path

    # Legacy cwd-relative probe ONLY applies in dev / source-tree mode.
    # In a frozen .app the cwd is unrelated to the project and can hijack
    # the save location if an unrelated 'profiles/' dir happens to exist
    # there (closes code-review #6).
    if not getattr(sys, "frozen", False):
        legacy = Path(C.PROFILES_DIR)
        if legacy.is_dir() and any(legacy.glob("*.json")):
            return legacy

    app_name = "Cantillon Crush"
    if sys.platform == "darwin":
        base = Path.home() / "Library" / "Application Support" / app_name
    elif sys.platform.startswith("win"):
        base = Path(os.environ.get("APPDATA",
                                   str(Path.home() / "AppData" / "Roaming"))) / app_name
    else:
        base = Path(os.environ.get("XDG_DATA_HOME",
                                   str(Path.home() / ".local" / "share"))) / app_name

    dir_path = base / C.PROFILES_DIR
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


# ─────────────────────────────────────────────────────────────────────────────
# Profile model
# ─────────────────────────────────────────────────────────────────────────────


_TIER_ORDER = list(C.Tier)


@dataclass
class Profile:
    """In-memory profile model.

    Unified Energy economy: `energy_current` is a spendable wallet (spent on
    ammo-tier unlocks + skins); `energy_lifetime` only ever increases (drives
    milestones). Unlocking a tier also unlocks its block of levels.
    """

    username: str
    password_hash: str
    permanent_tier: str = C.Tier.SEASHELLS.value   # highest unlocked tier
    selected_tier: str = C.Tier.SEASHELLS.value    # equipped currency
    energy_current: int = 0                        # spendable Energy wallet
    energy_lifetime: int = 0                       # lifetime Energy earned
    owned_skins: list = field(default_factory=list)  # purchased skin keys
    selected_skin: str = ""                        # equipped skin key ("" = tier sprite)
    owned_attachments: list = field(default_factory=list)  # purchased attachment keys
    selected_attachment: str = ""                  # equipped attachment ("" = none)
    milestones_met: list = field(default_factory=list)  # achievement keys earned
    highest_level_completed: int = 0
    run_history: list = field(default_factory=list)
    settings: dict = field(default_factory=dict)
    # v0.13.65: per-profile metrics for balance tuning. Schema:
    #   stats = {
    #     "kills_by_level":      {"<lvl>": {<enemy_type>: count}},
    #     "deaths_by_level":     {"<lvl>": count},
    #     "completions_by_level":{"<lvl>": [{tier, attachment, energy,
    #                                        lives_left}, ...]},
    #     "event_kills":         {"asteroid": n, "quantum_bomb": n,
    #                              "ufo_alien_drop": n},
    #     "totals":              {kills, deaths, completions, runs},
    #   }
    stats: dict = field(default_factory=dict)
    # v0.13.75: when True, the player has equipped the Stink'n Purple
    # special ammo (granted by unlocking the Stink'n Candle skin). Picking
    # any normal tier on the Currency screen clears the flag.
    stinkn_ammo_selected: bool = False
    # Ephemeral flag (NOT persisted to JSON): True for Guest profile, which
    # lives in memory only and wipes on quit. Set after construction by
    # the engine's _finish_guest_login.
    is_guest: bool = False

    def save(self) -> None:
        """Write profile JSON to disk.

        No-op for Guest profiles — they live in memory only and intentionally
        leave no on-disk trace.
        """
        if self.is_guest:
            return
        path = _profile_path(self.username)
        # Strip ephemeral-only fields from the serialized form so they don't
        # accidentally persist or break older loaders.
        payload = {k: v for k, v in asdict(self).items() if k != "is_guest"}
        # Write atomically: dump to a temp file in the same dir, then replace.
        # A crash mid-write would otherwise leave a truncated file that fails
        # to load on next launch.
        tmp = path.with_name(path.name + ".tmp")
        with tmp.open("w", encoding="utf-8") as f:
            json.dump(payload, f, indent=2)
        os.replace(tmp, path)

    @classmethod
    def load(cls, username: str) -> "Profile":
        """Read profile JSON from disk; tolerate older profiles missing/extra fields."""
        path = _profile_path(username)
        if not path.exists():
            raise FileNotFoundError(f"No profile for {username}")
        try:
            with path.open("r", encoding="utf-8") as f:
                data = json.load(f)
        except (json.JSONDecodeError, OSError) as exc:
            raise ValueError(f"Profile for {username} is corrupt: {exc}") from exc
        if not isinstance(data, dict):
            raise ValueError(f"Profile for {username} is corrupt: not a JSON object")
        # Migrate from older schemas. Old "balance" was a sub-balance toward the
        # next tier; old "energy_total" was the lifetime/skin counter. We fold
        # both into the new spendable wallet so existing players don't lose
        # progress, and seed lifetime from energy_total when present.
        def _as_int(value: object) -> int:
            try:
                return int(value or 0)
            except (TypeError, ValueError):
                return 0
        legacy_energy_total = _as_int(data.pop("energy_total", 0))
        legacy_balance = _as_int(data.pop("balance", 0))
        data.pop("points_lifetime", None)
        if "selected_tier" not in data:
            data["selected_tier"] = data.get("permanent_tier", C.Tier.SEASHELLS.value)
        data.setdefault("energy_current",
                        legacy_energy_total if legacy_energy_total else legacy_balance)
        data.setdefault("energy_lifetime",
                        legacy_energy_total if legacy_energy_total else legacy_balance)
        data.setdefault("owned_skins", [])
        data.setdefault("selected_skin", "")
        data.setdefault("owned_attachments", [])
        data.setdefault("selected_attachment", "")
        data.setdefault("milestones_met", [])
        data.setdefault("stats", {})
        if not isinstance(data["stats"], dict):
            data["stats"] = {}
        data.setdefault("stinkn_ammo_selected", False)
        # v0.13.68: deaths_by_level schema migrated from int counts to
        # a list of {tier, attachment} records per death. Convert any
        # legacy int values to lists of "unknown"-loadout records so
        # historical totals stay accurate.
        dbl = data["stats"].get("deaths_by_level")
        if isinstance(dbl, dict):
            for lvl_key, val in list(dbl.items()):
                if isinstance(val, int):
                    dbl[lvl_key] = [
                        {"tier": "?", "attachment": "?"}
                        for _ in range(val)]
        # Drop any other unexpected keys to avoid TypeError
        allowed = {
            "username", "password_hash", "permanent_tier", "selected_tier",
            "energy_current", "energy_lifetime", "owned_skins", "selected_skin",
            "owned_attachments", "selected_attachment",
            "milestones_met", "highest_level_completed", "run_history",
            "settings", "stats", "stinkn_ammo_selected",
        }
        data = {k: v for k, v in data.items() if k in allowed}
        return cls(**data)

    def _permanent_tier_enum(self) -> C.Tier:
        for t in C.Tier:
            if t.value == self.permanent_tier:
                return t
        return C.Tier.SEASHELLS

    def get_unlocked_tiers(self) -> list[C.Tier]:
        """All tiers from Seashells up to and including the highest unlocked."""
        idx = _TIER_ORDER.index(self._permanent_tier_enum())
        return _TIER_ORDER[: idx + 1]

    def select_tier(self, tier: C.Tier) -> None:
        """Equip a tier (may be lower than highest for a challenge). Raises if locked."""
        if tier not in self.get_unlocked_tiers():
            raise ValueError(f"Tier {tier.value} is not unlocked yet")
        self.selected_tier = tier.value

    def get_unlocked_skins(self) -> list[str]:
        """Skin keys this profile has purchased."""
        return list(self.owned_skins)

    def get_unlocked_levels(self) -> list[int]:
        """Level numbers playable: sequential, gated by highest_level_completed.

        The Kardashev bonus level (L18) only appears once the player owns
        every main skin in addition to clearing the prior level (L17).
        """
        return C.unlocked_levels(
            self.highest_level_completed,
            all_skins_owned=self.all_main_skins_owned(),
        )

    def all_main_skins_owned(self) -> bool:
        """True when every main (non-secret) skin has been purchased.

        The secret Stink'n Candle skin is intentionally excluded — it
        auto-grants from the Jekyll Survivor milestone, so requiring it
        for the bonus-level gate would create a deadlock.
        """
        return set(C.SKIN_KEYS) <= set(self.owned_skins)

    def select_skin(self, skin_key: str) -> None:
        """Equip a skin ('' = default tier sprite). Raises if not owned."""
        if skin_key and skin_key not in self.owned_skins:
            raise ValueError(f"Skin {skin_key} is not unlocked yet")
        self.selected_skin = skin_key

    # ─── Metrics / stats (v0.13.65) ──────────────────────────────────
    # Used for balance tuning — kill counts per enemy type per level,
    # death counts per level, level-completion records with the loadout
    # used, world-event kills (asteroid sweep, quantum bomb, UFO drop).

    def _ensure_stats(self) -> None:
        self.stats.setdefault("kills_by_level", {})
        self.stats.setdefault("deaths_by_level", {})
        self.stats.setdefault("completions_by_level", {})
        self.stats.setdefault("event_kills", {})
        # v0.13.68: per-enemy-type lifecycle counters.
        # spawned: how many of this type the level produced
        # impacted: how many took damage at least once (killed or not)
        # passed: how many exited off-bottom without being killed
        # kills_by_level already tracks "killed".
        self.stats.setdefault("enemies_spawned_by_level", {})
        self.stats.setdefault("enemies_impacted_by_level", {})
        self.stats.setdefault("enemies_passed_by_level", {})
        self.stats.setdefault(
            "totals",
            {"kills": 0, "deaths": 0, "completions": 0, "runs": 0,
             "spawned": 0, "impacted": 0, "passed": 0})

    def record_enemy_kill(self, level_number: int, enemy_type_value: str) -> None:
        """Increment per-level + per-enemy-type kill count."""
        self._ensure_stats()
        lvl_key = str(level_number)
        lvl_kills = self.stats["kills_by_level"].setdefault(lvl_key, {})
        lvl_kills[enemy_type_value] = lvl_kills.get(enemy_type_value, 0) + 1
        self.stats["totals"]["kills"] = self.stats["totals"].get("kills", 0) + 1

    def record_enemy_spawn(self, level_number: int, enemy_type_value: str) -> None:
        """Increment per-level + per-enemy-type spawn count."""
        self._ensure_stats()
        lvl_key = str(level_number)
        spawns = self.stats["enemies_spawned_by_level"].setdefault(lvl_key, {})
        spawns[enemy_type_value] = spawns.get(enemy_type_value, 0) + 1
        self.stats["totals"]["spawned"] = (
            self.stats["totals"].get("spawned", 0) + 1)

    def record_enemy_impact(self, level_number: int, enemy_type_value: str) -> None:
        """Increment per-level + per-enemy-type impact count (damage landed,
        kill or not). The killing blow is also an impact, so killed
        <= impacted. impacted - killed = enemies that absorbed damage but
        escaped or are still alive when level ended."""
        self._ensure_stats()
        lvl_key = str(level_number)
        impacts = self.stats["enemies_impacted_by_level"].setdefault(lvl_key, {})
        impacts[enemy_type_value] = impacts.get(enemy_type_value, 0) + 1
        self.stats["totals"]["impacted"] = (
            self.stats["totals"].get("impacted", 0) + 1)

    def record_enemy_passed(self, level_number: int, enemy_type_value: str) -> None:
        """Increment per-level + per-enemy-type pass-through count
        (enemy exited off-bottom without being killed)."""
        self._ensure_stats()
        lvl_key = str(level_number)
        passes = self.stats["enemies_passed_by_level"].setdefault(lvl_key, {})
        passes[enemy_type_value] = passes.get(enemy_type_value, 0) + 1
        self.stats["totals"]["passed"] = (
            self.stats["totals"].get("passed", 0) + 1)

    def record_event_kill(self, event_type: str) -> None:
        """Track special-event kills (asteroid, quantum_bomb, ufo_alien_drop)."""
        self._ensure_stats()
        ek = self.stats["event_kills"]
        ek[event_type] = ek.get(event_type, 0) + 1

    def record_death(self, level_number: int, tier: str = "",
                      attachment: str = "") -> None:
        """Append a death record with the loadout the player died with.

        Schema (v0.13.68): deaths_by_level["<lvl>"] is now a list of
        records [{tier, attachment}, ...] instead of an int count. Lets
        balance analysis see when a player was forced to upgrade vs when
        they chose to. Older profiles using int counts are migrated on
        load (each int becomes a list of N "unknown"-loadout records)."""
        self._ensure_stats()
        lvl_key = str(level_number)
        dbl = self.stats["deaths_by_level"]
        # Migrate old int format on the fly if it sneaks through.
        if isinstance(dbl.get(lvl_key), int):
            dbl[lvl_key] = [{"tier": "?", "attachment": "?"}
                            for _ in range(dbl[lvl_key])]
        records = dbl.setdefault(lvl_key, [])
        records.append({"tier": tier or "?",
                        "attachment": attachment or ""})
        self.stats["totals"]["deaths"] = self.stats["totals"].get("deaths", 0) + 1

    def record_run_started(self) -> None:
        """Increment total runs counter (a new level attempt)."""
        self._ensure_stats()
        self.stats["totals"]["runs"] = self.stats["totals"].get("runs", 0) + 1

    def record_completion(self, level_number: int, tier: str,
                           attachment: str, energy_earned: int,
                           lives_left: int) -> None:
        """Append a completion record with the loadout that cleared it."""
        self._ensure_stats()
        lvl_key = str(level_number)
        cbl = self.stats["completions_by_level"].setdefault(lvl_key, [])
        cbl.append({
            "tier": tier,
            "attachment": attachment or "",
            "energy": int(energy_earned),
            "lives_left": int(lives_left),
        })
        self.stats["totals"]["completions"] = (
            self.stats["totals"].get("completions", 0) + 1)


def profile_exists(username: str) -> bool:
    return _profile_path(username).exists()


def create_profile(username: str, password: str) -> Profile:
    """Create + save a new profile. Raises if username exists."""
    _validate_username(username)
    _validate_password(password)
    if profile_exists(username):
        raise ValueError(f"Profile {username} already exists")

    profile = Profile(username=username, password_hash=_hash_password(password))
    profile.save()
    return profile


def login(username: str, password: str) -> Profile:
    """Load profile + verify password. Returns Profile on success."""
    _validate_username(username)
    if not profile_exists(username):
        raise ValueError(f"No profile for {username}")
    profile = Profile.load(username)
    if not _verify_password(password, profile.password_hash):
        raise ValueError("Invalid password")
    return profile


def list_profiles() -> list[str]:
    """Return usernames of all profiles, ordered alphabetically.

    Sorting by mtime (the previous strategy) was unstable: every save()
    rewrites the JSON via os.replace, which produces a new inode with a
    fresh mtime. The "original" profile sank to whichever slot was last
    saved, so the [1]/[2]/... numbering on the Choose Player screen
    shuffled mid-session. Alphabetical username order is deterministic
    and immune to save activity.
    """
    paths = list(_profiles_dir().glob("*.json"))
    paths.sort(key=lambda p: p.stem.lower())
    return [p.stem for p in paths]
