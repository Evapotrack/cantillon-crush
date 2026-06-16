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


def test_tier_unlock_thresholds_are_simple() -> None:
    """Confirm unlock thresholds match the simple-but-sensible spec."""
    assert C.TIER_CONFIG[C.Tier.SEASHELLS][1] == 0
    assert C.TIER_CONFIG[C.Tier.SILVER][1] == 100
    assert C.TIER_CONFIG[C.Tier.GOLD][1] == 500
    assert C.TIER_CONFIG[C.Tier.BITCOIN][1] == 1500
    assert C.TIER_CONFIG[C.Tier.SATOSHI_LASER][1] == 5000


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


def test_player_unlocks_silver_at_100_points() -> None:
    p = Player()
    unlocked = p.add_points(100)
    assert C.Tier.SILVER in unlocked


def test_player_unlocks_satoshi_at_5000_points() -> None:
    p = Player()
    unlocked = p.add_points(5000)
    # Crossing the threshold for satoshi tier in one big jump should report it
    assert C.Tier.SATOSHI_LASER in unlocked


def test_player_powerup_activation() -> None:
    p = Player()
    assert not p.powerup_active
    p.activate_powerup()
    assert p.powerup_active
    assert p.effective_tier == C.Tier.SATOSHI_LASER  # power-up overrides tier
    assert p.damage_per_shot == 10
    # Tick past the duration; power-up should deactivate
    p.tick_powerup(C.POWERUP_DURATION_SECONDS + 0.1)
    assert not p.powerup_active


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
