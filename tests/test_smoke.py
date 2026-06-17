"""Smoke tests — verify package logic (currency ladder, profiles, history)."""

from __future__ import annotations

import json

import pytest

from cantillon_crush import __version__, constants as C
from cantillon_crush.levels import get_level, replay_reward
from cantillon_crush.player import Player


# ─────────────────────────────────────────────────────────────────────────────
# Config
# ─────────────────────────────────────────────────────────────────────────────


def test_version() -> None:
    assert __version__ == "0.5.0"


def test_tier_config_completeness() -> None:
    for tier in C.Tier:
        assert tier in C.TIER_CONFIG


def test_unlock_costs_in_previous_currency() -> None:
    """Silver costs cowrie shells, Gold costs silver, etc."""
    assert C.TIER_CONFIG[C.Tier.SILVER][1] == 45
    assert C.TIER_CONFIG[C.Tier.GOLD][1] == 55
    assert C.TIER_CONFIG[C.Tier.BITCOIN][1] == 65
    assert C.TIER_CONFIG[C.Tier.SATOSHI_LASER][1] == 75
    assert C.PREV_TIER[C.Tier.SILVER] == C.Tier.SEASHELLS
    assert C.PREV_TIER[C.Tier.GOLD] == C.Tier.SILVER
    assert C.PREV_TIER[C.Tier.BITCOIN] == C.Tier.GOLD
    assert C.PREV_TIER[C.Tier.SATOSHI_LASER] == C.Tier.BITCOIN


def test_tier_damage_curve() -> None:
    assert C.TIER_CONFIG[C.Tier.SEASHELLS][0] == 1
    assert C.TIER_CONFIG[C.Tier.SILVER][0] == 2
    assert C.TIER_CONFIG[C.Tier.GOLD][0] == 3
    assert C.TIER_CONFIG[C.Tier.BITCOIN][0] == 5
    assert C.TIER_CONFIG[C.Tier.SATOSHI_LASER][0] == 10


def test_currency_names_present() -> None:
    for tier in C.Tier:
        assert tier in C.CURRENCY_NAME and C.CURRENCY_NAME[tier]


def test_powerup_is_insta_kill_value() -> None:
    assert C.POWERUP_DAMAGE > C.TIER_CONFIG[C.Tier.SATOSHI_LASER][0]
    assert C.LASER_PIERCE_MAX > 0


def test_no_we_will_be_patient() -> None:
    assert "We will be patient" not in C.BANKER_PHRASES[C.BankerArchetype.OLD_FED]
    assert "Higher for longer" in C.BANKER_PHRASES[C.BankerArchetype.OLD_FED]


def test_base_equals_window() -> None:
    assert C.BASE_WIDTH == C.WINDOW_WIDTH == 1280
    assert C.BASE_HEIGHT == C.WINDOW_HEIGHT == 720


# ─────────────────────────────────────────────────────────────────────────────
# Player economy (currency ladder)
# ─────────────────────────────────────────────────────────────────────────────


def test_player_starts_at_seashells() -> None:
    p = Player()
    assert p.permanent_tier == C.Tier.SEASHELLS
    assert p.selected_tier == C.Tier.SEASHELLS
    assert p.balance == 0
    assert p.damage_per_shot == 1
    assert p.next_unlock_tier() == C.Tier.SILVER
    assert p.next_unlock_cost() == 45


def test_earning_is_banked_at_level_end_not_mid_run() -> None:
    p = Player()
    p.add_run_coins(45)
    # Not unlocked mid-run
    assert p.permanent_tier == C.Tier.SEASHELLS
    tier, _skins = p.bank_run()
    assert tier == C.Tier.SILVER
    assert p.permanent_tier == C.Tier.SILVER
    assert p.balance == 0  # spent on the unlock


def test_completion_bonus_counts() -> None:
    p = Player()
    p.add_run_coins(40)
    tier, _skins = p.bank_run(bonus=5)  # 45 total == silver cost
    assert tier == C.Tier.SILVER


def test_sequential_unlocks_one_per_level() -> None:
    """Each level banks once; you can unlock at most one tier per level."""
    p = Player()
    # Earn way more than silver cost in one run
    p.add_run_coins(1000)
    first, _ = p.bank_run()
    assert first == C.Tier.SILVER
    assert p.permanent_tier == C.Tier.SILVER
    assert p.balance == 0  # excess not carried across currencies
    # Next run earns silver toward gold
    p.add_run_coins(55)
    second, _ = p.bank_run()
    assert second == C.Tier.GOLD


def test_earning_currency_is_latest_unlocked_regardless_of_equipped() -> None:
    p = Player()
    p.add_run_coins(45)
    p.bank_run()  # now Silver unlocked & earning
    assert p.permanent_tier == C.Tier.SILVER
    # Downgrade equipped to seashells for a challenge
    p.selected_tier = C.Tier.SEASHELLS
    assert p.damage_per_shot == 1  # weaker
    # Still earns silver toward gold
    assert p.next_unlock_tier() == C.Tier.GOLD


def test_max_tier_has_no_next_unlock() -> None:
    p = Player()
    p.permanent_tier = C.Tier.SATOSHI_LASER
    assert p.next_unlock_tier() is None
    assert p.next_unlock_cost() is None
    tier, _skins = p.bank_run(100)
    assert tier is None


def test_energy_accumulates_and_unlocks_skins() -> None:
    p = Player()
    p.add_run_coins(30)
    tier, skins = p.bank_run()
    assert p.energy_total == 30
    assert "pirate" in skins  # pirate costs 25


def test_mewtwo_requires_all_others() -> None:
    assert C.MEWTWO_KEY not in C.unlocked_skins(2999)
    # at the top threshold every cheaper skin is already unlocked -> mewtwo too
    assert C.MEWTWO_KEY in C.unlocked_skins(3000)
    assert len(C.unlocked_skins(3000)) == len(C.SKINS)


def test_skin_count_is_twelve() -> None:
    assert len(C.SKINS) == 12


def test_powerup_overrides_damage() -> None:
    p = Player()
    assert p.damage_per_shot == 1
    p.activate_powerup()
    assert p.powerup_active
    assert p.effective_tier == C.Tier.SATOSHI_LASER
    assert p.damage_per_shot == C.POWERUP_DAMAGE
    p.tick_powerup(C.POWERUP_DURATION_SECONDS + 0.1)
    assert not p.powerup_active


def test_satoshi_tier_damage_not_insta_kill() -> None:
    p = Player()
    p.selected_tier = C.Tier.SATOSHI_LASER
    assert p.damage_per_shot == 10
    assert p.damage_per_shot < C.POWERUP_DAMAGE


# ─────────────────────────────────────────────────────────────────────────────
# Levels
# ─────────────────────────────────────────────────────────────────────────────


def test_level_config() -> None:
    lc = get_level(1)
    assert lc.level_number == 1
    assert lc.banker_archetype == C.BANKER_BLOCKS[0]


def test_banker_blocks_cycle() -> None:
    deep = len(C.BANKER_BLOCKS) * C.LEVELS_PER_BANKER_BLOCK + 3
    assert get_level(deep).level_number == deep


def test_replay_reward_less() -> None:
    assert replay_reward(10, 5, 100) == int(100 * C.REPLAY_REWARD_MULTIPLIER)
    assert replay_reward(10, 10, 100) == 100


# ─────────────────────────────────────────────────────────────────────────────
# Tier history
# ─────────────────────────────────────────────────────────────────────────────


def test_every_tier_has_history() -> None:
    from cantillon_crush.tier_history import TIER_HISTORY
    for tier in C.Tier:
        assert tier in TIER_HISTORY


def test_history_fields_nonempty() -> None:
    from cantillon_crush.tier_history import TIER_HISTORY
    for tier, h in TIER_HISTORY.items():
        assert h.display_name and h.began and h.ended
        assert len(h.uses) >= 1 and len(h.limits) >= 1


# ─────────────────────────────────────────────────────────────────────────────
# Profiles
# ─────────────────────────────────────────────────────────────────────────────


def test_password_round_trip(tmp_path, monkeypatch) -> None:
    monkeypatch.chdir(tmp_path)
    from cantillon_crush.profile import create_profile, login
    create_profile("alice", "secret")
    p = login("alice", "secret")
    assert p.username == "alice"
    with pytest.raises(ValueError):
        login("alice", "wrong")


def test_new_profile_only_seashells_unlocked(tmp_path, monkeypatch) -> None:
    monkeypatch.chdir(tmp_path)
    from cantillon_crush.profile import create_profile
    p = create_profile("bob", "pw12")
    assert p.get_unlocked_tiers() == [C.Tier.SEASHELLS]


def test_profile_all_unlocked_at_top_tier(tmp_path, monkeypatch) -> None:
    monkeypatch.chdir(tmp_path)
    from cantillon_crush.profile import create_profile
    p = create_profile("carol", "pw12")
    p.permanent_tier = C.Tier.SATOSHI_LASER.value
    assert set(p.get_unlocked_tiers()) == set(C.Tier)


def test_select_lower_tier_allowed(tmp_path, monkeypatch) -> None:
    monkeypatch.chdir(tmp_path)
    from cantillon_crush.profile import create_profile
    p = create_profile("dave", "pw12")
    p.permanent_tier = C.Tier.SATOSHI_LASER.value
    p.select_tier(C.Tier.SILVER)  # downgrade allowed
    assert p.selected_tier == C.Tier.SILVER.value


def test_select_locked_tier_rejected(tmp_path, monkeypatch) -> None:
    monkeypatch.chdir(tmp_path)
    from cantillon_crush.profile import create_profile
    p = create_profile("erin", "pw12")
    with pytest.raises(ValueError):
        p.select_tier(C.Tier.BITCOIN)


def test_profile_backward_compat_old_fields(tmp_path, monkeypatch) -> None:
    """Old profile JSON with points_lifetime and no balance still loads."""
    monkeypatch.chdir(tmp_path)
    from cantillon_crush.profile import Profile, _profiles_dir
    _profiles_dir().mkdir(parents=True, exist_ok=True)
    old = {
        "username": "legacy", "password_hash": "deadbeef$cafef00d",
        "permanent_tier": "gold", "points_lifetime": 9999,
        "highest_level_completed": 7, "run_history": [], "settings": {},
    }
    (_profiles_dir() / "legacy.json").write_text(json.dumps(old))
    p = Profile.load("legacy")
    assert p.balance == 0
    assert p.selected_tier == "gold"
    assert not hasattr(p, "points_lifetime")
