"""Smoke tests — verify the package imports and basic models work."""

from __future__ import annotations

import pytest

from cantillon_crush import __version__, constants as C
from cantillon_crush.levels import get_level, replay_reward
from cantillon_crush.player import Player


def test_version() -> None:
    assert __version__ == "0.0.1"


def test_tier_config_completeness() -> None:
    """Every Tier enum value must have a TIER_CONFIG entry."""
    for tier in C.Tier:
        assert tier in C.TIER_CONFIG, f"Missing TIER_CONFIG for {tier}"


def test_tier_unlock_thresholds() -> None:
    """Confirm unlock thresholds (tuned so each tier takes ~2-3 levels)."""
    assert C.TIER_CONFIG[C.Tier.SEASHELLS][1] == 0
    assert C.TIER_CONFIG[C.Tier.SILVER][1] == 500
    assert C.TIER_CONFIG[C.Tier.GOLD][1] == 1800
    assert C.TIER_CONFIG[C.Tier.BITCOIN][1] == 4000
    assert C.TIER_CONFIG[C.Tier.SATOSHI_LASER][1] == 8000
    # Strictly increasing
    costs = [C.TIER_CONFIG[t][1] for t in C.Tier]
    assert costs == sorted(costs)


def test_tier_damage_curve() -> None:
    """Damage: 1 → 2 → 3 → 5 → 10."""
    assert C.TIER_CONFIG[C.Tier.SEASHELLS][0] == 1
    assert C.TIER_CONFIG[C.Tier.SILVER][0] == 2
    assert C.TIER_CONFIG[C.Tier.GOLD][0] == 3
    assert C.TIER_CONFIG[C.Tier.BITCOIN][0] == 5
    assert C.TIER_CONFIG[C.Tier.SATOSHI_LASER][0] == 10


def test_laser_pierce_finite() -> None:
    """Laser-eye Satoshi pierces a finite number of enemies, not infinite."""
    assert C.LASER_PIERCE_MAX > 0
    assert C.LASER_PIERCE_MAX < 100  # sanity: finite


def test_powerup_duration() -> None:
    assert C.POWERUP_DURATION_SECONDS == 7.0
    assert C.POWERUP_MAX_SHOTS > 0


def test_player_starts_at_seashells() -> None:
    p = Player()
    assert p.permanent_tier == C.Tier.SEASHELLS
    assert p.points_lifetime == 0
    assert p.lives == C.PLAYER_START_LIVES
    assert p.damage_per_shot == 1


def test_unlocks_happen_at_bank_not_during_run() -> None:
    """add_run_score does NOT unlock; bank_run does (so unlocks happen at level end)."""
    p = Player()
    p.add_run_score(500)  # enough for silver, but not banked yet
    assert p.permanent_tier == C.Tier.SEASHELLS  # not unlocked mid-run
    unlocked = p.bank_run()  # bank at level end
    assert C.Tier.SILVER in unlocked
    assert p.permanent_tier == C.Tier.SILVER


def test_bank_run_completion_bonus_counts() -> None:
    p = Player()
    p.add_run_score(450)
    # 450 + 100 bonus = 550 >= 500 silver threshold
    unlocked = p.bank_run(bonus=100)
    assert C.Tier.SILVER in unlocked


def test_player_unlocks_satoshi_at_8000_points() -> None:
    p = Player()
    p.add_run_score(8000)
    unlocked = p.bank_run()
    assert C.Tier.SATOSHI_LASER in unlocked
    assert p.permanent_tier == C.Tier.SATOSHI_LASER


def test_powerup_is_insta_kill_damage() -> None:
    p = Player()
    assert not p.powerup_active
    base_damage = p.damage_per_shot  # seashells = 1
    assert base_damage == 1
    p.activate_powerup()
    assert p.powerup_active
    assert p.effective_tier == C.Tier.SATOSHI_LASER  # ship shows Satoshi form
    assert p.damage_per_shot == C.POWERUP_DAMAGE  # insta-kill
    p.tick_powerup(C.POWERUP_DURATION_SECONDS + 0.1)
    assert not p.powerup_active


def test_satoshi_tier_damage_not_insta_kill() -> None:
    """The permanent red-laser Satoshi tier is strong but NOT the insta-kill power-up."""
    p = Player()
    p.selected_tier = C.Tier.SATOSHI_LASER
    assert p.damage_per_shot == 10  # normal tier damage, not POWERUP_DAMAGE
    assert p.damage_per_shot < C.POWERUP_DAMAGE


def test_level_config() -> None:
    """Level 1 uses the first banker in BANKER_BLOCKS."""
    lc = get_level(1)
    assert lc.level_number == 1
    assert lc.banker_archetype == C.BANKER_BLOCKS[0]
    assert lc.target_score == C.LEVEL_BASE_TARGET


def test_level_target_scales() -> None:
    lc1 = get_level(1)
    lc5 = get_level(5)
    assert lc5.target_score > lc1.target_score


def test_replay_reward_is_proportionally_less() -> None:
    """Redoing a level earns less than completing the latest level."""
    full = 100
    reduced = replay_reward(latest_level=10, replayed_level=5, original_reward=full)
    assert reduced < full
    assert reduced == int(full * C.REPLAY_REWARD_MULTIPLIER)


def test_replay_at_latest_level_full_reward() -> None:
    """If replayed_level == latest_level, no penalty (player is just playing latest)."""
    full = 100
    assert replay_reward(latest_level=10, replayed_level=10, original_reward=full) == full


def test_banker_blocks_cycles() -> None:
    """After exhausting BANKER_BLOCKS, levels keep cycling without error."""
    # Get a level deep into the second cycle
    deep_level = len(C.BANKER_BLOCKS) * C.LEVELS_PER_BANKER_BLOCK + 3
    lc = get_level(deep_level)
    assert lc.level_number == deep_level
    # Should not raise


# ─────────────────────────────────────────────────────────────────────────────
# Tier history (character-select panel content)
# ─────────────────────────────────────────────────────────────────────────────


def test_every_tier_has_history() -> None:
    """Every Tier enum value must have a TIER_HISTORY entry."""
    from cantillon_crush.tier_history import TIER_HISTORY

    for tier in C.Tier:
        assert tier in TIER_HISTORY, f"Missing TIER_HISTORY for {tier}"


def test_tier_history_fields_nonempty() -> None:
    """Each tier history should have non-empty display name, began, ended, and at least 1 use + limit."""
    from cantillon_crush.tier_history import TIER_HISTORY

    for tier, history in TIER_HISTORY.items():
        assert history.display_name, f"Empty display_name for {tier}"
        assert history.began, f"Empty began for {tier}"
        assert history.ended, f"Empty ended for {tier}"
        assert len(history.uses) >= 1, f"No uses listed for {tier}"
        assert len(history.limits) >= 1, f"No limits listed for {tier}"


def test_get_history_returns_correct_tier() -> None:
    """get_history() returns the right TierHistory object."""
    from cantillon_crush.tier_history import get_history

    assert "Bitcoin" in get_history(C.Tier.BITCOIN).display_name
    assert "Gold" in get_history(C.Tier.GOLD).display_name
    assert "Seashells" in get_history(C.Tier.SEASHELLS).display_name


# ─────────────────────────────────────────────────────────────────────────────
# Profile tier-selection (player can choose lower tier for harder play)
# ─────────────────────────────────────────────────────────────────────────────


def test_profile_get_unlocked_tiers_only_seashells_at_start(tmp_path, monkeypatch) -> None:
    """A new profile (0 points) has only Seashells unlocked."""
    monkeypatch.chdir(tmp_path)
    from cantillon_crush.profile import create_profile

    p = create_profile("alice", "pw1234")
    unlocked = p.get_unlocked_tiers()
    assert unlocked == [C.Tier.SEASHELLS]


def test_profile_get_unlocked_tiers_at_max_includes_all(tmp_path, monkeypatch) -> None:
    """At the top threshold, all 5 tiers are unlocked."""
    monkeypatch.chdir(tmp_path)
    from cantillon_crush.profile import create_profile

    p = create_profile("alice", "pw1234")
    p.points_lifetime = 8000
    unlocked = p.get_unlocked_tiers()
    assert C.Tier.SEASHELLS in unlocked
    assert C.Tier.SILVER in unlocked
    assert C.Tier.GOLD in unlocked
    assert C.Tier.BITCOIN in unlocked
    assert C.Tier.SATOSHI_LASER in unlocked


def test_profile_select_tier_allows_lower_choice(tmp_path, monkeypatch) -> None:
    """Player can choose a LOWER tier than highest-unlocked (self-imposed challenge)."""
    monkeypatch.chdir(tmp_path)
    from cantillon_crush.profile import create_profile

    p = create_profile("alice", "pw1234")
    p.points_lifetime = 8000  # all unlocked
    p.permanent_tier = C.Tier.SATOSHI_LASER.value

    # Player picks Silver for harder play despite having Satoshi laser unlocked
    p.select_tier(C.Tier.SILVER)
    assert p.selected_tier == C.Tier.SILVER.value


def test_profile_select_tier_rejects_locked_tier(tmp_path, monkeypatch) -> None:
    """Cannot select a tier that's not unlocked yet."""
    monkeypatch.chdir(tmp_path)
    from cantillon_crush.profile import create_profile

    p = create_profile("alice", "pw1234")
    # 0 points: only Seashells unlocked
    with pytest.raises(ValueError, match="not unlocked"):
        p.select_tier(C.Tier.BITCOIN)


def test_profile_backward_compat_no_selected_tier(tmp_path, monkeypatch) -> None:
    """Old profile JSON without selected_tier field still loads cleanly."""
    monkeypatch.chdir(tmp_path)
    import json
    from cantillon_crush.profile import Profile, _profiles_dir

    # Simulate an old profile file
    _profiles_dir().mkdir(parents=True, exist_ok=True)
    old_data = {
        "username": "legacy",
        "password_hash": "deadbeef$cafef00d",
        "permanent_tier": "gold",
        "points_lifetime": 1000,
        "highest_level_completed": 7,
        "run_history": [],
        "settings": {},
    }
    old_path = _profiles_dir() / "legacy.json"
    with old_path.open("w") as f:
        json.dump(old_data, f)

    p = Profile.load("legacy")
    # Should default selected_tier to permanent_tier
    assert p.selected_tier == p.permanent_tier == "gold"
