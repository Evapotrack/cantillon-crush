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
    assert __version__ == "0.13.86"


def test_tier_config_completeness() -> None:
    for tier in C.Tier:
        assert tier in C.TIER_CONFIG


def test_tier_energy_costs_grindy() -> None:
    """Tier unlocks now cost Energy, not the previous currency."""
    # Rebalanced 2026-06-17 v0.13.1: doubled with longer levels.
    assert C.TIER_ENERGY_COST[C.Tier.SEASHELLS] == 0
    assert C.TIER_ENERGY_COST[C.Tier.SILVER] == 600
    assert C.TIER_ENERGY_COST[C.Tier.GOLD] == 3_000
    assert C.TIER_ENERGY_COST[C.Tier.BITCOIN] == 15_000
    # v0.13.70: Laser tier cut 70K -> 45K so it's actually reachable
    # before L15-L17 at realistic death rates.
    assert C.TIER_ENERGY_COST[C.Tier.SATOSHI_LASER] == 45_000


def test_level_blocks_cover_all_levels() -> None:
    """Every standard level 1..STANDARD_FINAL_LEVEL belongs to some tier
    block. The Kardashev bonus level (L18) sits above the standard ladder
    and isn't required to map to a block."""
    for n in range(1, C.STANDARD_FINAL_LEVEL + 1):
        t = C.tier_for_level(n)
        lo, hi = C.LEVEL_TIER_BLOCKS[t]
        assert lo <= n <= hi


def test_energy_per_kill_scales_geometrically() -> None:
    """Higher levels pay more Energy per kill (geometric ×1.25 on a base of 5)."""
    assert C.energy_per_kill(1) == 7    # base = 7 (forfeit-balance bump v0.13.67)
    assert C.energy_per_kill(5) >= 14
    assert C.energy_per_kill(17) > C.energy_per_kill(10) > C.energy_per_kill(5)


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


def test_base_dimensions_fixed_for_layouts() -> None:
    """Layouts depend on BASE_WIDTH/HEIGHT being exactly 1280x720;
    the OS window may be smaller (set via WINDOW_SCALE) — main.py
    scale-blits the render target to the window at frame end."""
    assert C.BASE_WIDTH == 1280
    assert C.BASE_HEIGHT == 720
    assert C.WINDOW_WIDTH == int(C.BASE_WIDTH * C.WINDOW_SCALE)
    assert C.WINDOW_HEIGHT == int(C.BASE_HEIGHT * C.WINDOW_SCALE)
    assert 0 < C.WINDOW_SCALE <= 1.0


# ─────────────────────────────────────────────────────────────────────────────
# Player economy (currency ladder)
# ─────────────────────────────────────────────────────────────────────────────


def test_player_starts_at_seashells() -> None:
    p = Player()
    assert p.permanent_tier == C.Tier.SEASHELLS
    assert p.selected_tier == C.Tier.SEASHELLS
    assert p.energy_current == 0
    assert p.energy_lifetime == 0
    assert p.damage_per_shot == 1
    assert p.next_unlock_tier() == C.Tier.SILVER
    assert p.next_unlock_cost() == C.TIER_ENERGY_COST[C.Tier.SILVER]


def test_coldcard_gain_life_caps_at_max() -> None:
    p = Player()
    p.lives = 1
    # Each pickup adds one life until the cap, then no-ops.
    added = []
    for _ in range(10):
        added.append(p.gain_life())
    assert p.lives == C.PLAYER_MAX_LIVES
    # Exactly (MAX - 1) successful adds from a starting 1 life.
    assert sum(added) == C.PLAYER_MAX_LIVES - 1
    assert p.gain_life() is False


def test_earning_is_banked_at_level_end_not_mid_run() -> None:
    p = Player()
    p.add_run_energy(500)
    # Wallet does NOT update mid-run.
    assert p.energy_current == 0
    p.bank_run()
    assert p.energy_current == 500
    assert p.energy_lifetime == 500


def test_completion_bonus_counts() -> None:
    p = Player()
    p.add_run_energy(40)
    p.bank_run(bonus=5)
    assert p.energy_current == 45
    assert p.energy_lifetime == 45


def test_unlocking_a_tier_spends_wallet_grants_damage_only() -> None:
    """Tier unlock = explicit Energy spend that grants damage; levels are now
    unlocked sequentially by completion, NOT by tier purchase."""
    p = Player()
    p.add_run_energy(C.TIER_ENERGY_COST[C.Tier.SILVER])
    p.bank_run()
    assert p.can_unlock_next_tier()
    unlocked = p.unlock_next_tier()
    assert unlocked == C.Tier.SILVER
    assert p.permanent_tier == C.Tier.SILVER
    assert p.energy_current == 0


def test_levels_unlock_sequentially_by_completion() -> None:
    """Sequential model: only completed-levels + 1 are playable, regardless of tier."""
    # Fresh profile: only L1 unlocked.
    assert C.highest_unlocked_level(0) == 1
    assert C.unlocked_levels(0) == [1]
    # After beating L1: L1 + L2 available.
    assert C.highest_unlocked_level(1) == 2
    assert C.unlocked_levels(1) == [1, 2]
    # After beating L10: L1..L11 available.
    assert C.highest_unlocked_level(10) == 11
    # Without all skins, sequential unlocking caps at STANDARD_FINAL_LEVEL.
    assert C.highest_unlocked_level(C.STANDARD_FINAL_LEVEL) == C.STANDARD_FINAL_LEVEL
    # If somehow completed beyond the bonus level, still caps at BONUS_LEVEL_NUMBER.
    assert C.highest_unlocked_level(C.BONUS_LEVEL_NUMBER + 5) == C.BONUS_LEVEL_NUMBER


def test_bonus_level_requires_all_skins() -> None:
    """L18 (Kardashev I) only appears once L17 is beaten AND every main skin
    is owned. Beating L17 alone is not enough."""
    # L17 beaten, no skins -> L18 still locked.
    assert C.highest_unlocked_level(C.STANDARD_FINAL_LEVEL) == C.STANDARD_FINAL_LEVEL
    # L17 beaten + all skins -> L18 unlocks.
    assert C.highest_unlocked_level(
        C.STANDARD_FINAL_LEVEL,
        all_skins_owned=True) == C.BONUS_LEVEL_NUMBER
    # Already beat L18 -> replayable regardless of skins.
    assert C.highest_unlocked_level(C.BONUS_LEVEL_NUMBER) == C.BONUS_LEVEL_NUMBER
    # Only L5 beaten + all skins -> still just L6 (skins don't fast-forward).
    assert C.highest_unlocked_level(5, all_skins_owned=True) == 6


def test_cannot_unlock_without_enough_energy() -> None:
    p = Player()
    p.add_run_energy(C.TIER_ENERGY_COST[C.Tier.SILVER] - 1)
    p.bank_run()
    assert not p.can_unlock_next_tier()
    assert p.unlock_next_tier() is None
    assert p.permanent_tier == C.Tier.SEASHELLS


def test_lifetime_energy_is_monotonic() -> None:
    """Lifetime Energy never decreases, even when the wallet is spent down."""
    p = Player()
    p.add_run_energy(C.TIER_ENERGY_COST[C.Tier.SILVER] + 100)
    p.bank_run()
    lifetime_before = p.energy_lifetime
    p.unlock_next_tier()
    assert p.energy_lifetime == lifetime_before
    assert p.energy_current == 100


def test_earning_currency_is_independent_of_equipped() -> None:
    p = Player()
    p.add_run_energy(C.TIER_ENERGY_COST[C.Tier.SILVER])
    p.bank_run()
    p.unlock_next_tier()
    p.selected_tier = C.Tier.SEASHELLS    # downgrade for challenge
    assert p.damage_per_shot == 1
    assert p.next_unlock_tier() == C.Tier.GOLD


def test_max_tier_has_no_next_unlock() -> None:
    p = Player()
    p.permanent_tier = C.Tier.SATOSHI_LASER
    assert p.next_unlock_tier() is None
    assert p.next_unlock_cost() is None
    p.add_run_energy(100)
    p.bank_run()
    assert p.energy_current == 100  # still earns Energy at max tier


def test_attachment_buy_equip_and_spark_damage() -> None:
    p = Player()
    cheapest = C.ATTACHMENT_KEYS[0]
    # Need enough Energy.
    p.add_run_energy(C.ATTACHMENT_COST[cheapest])
    p.bank_run()
    assert p.can_buy_attachment(cheapest)
    assert p.buy_attachment(cheapest)
    assert cheapest in p.owned_attachments
    assert p.energy_current == 0
    assert p.equip_attachment(cheapest)
    assert p.attachment == cheapest
    # Spark damage is mult * damage_per_shot, min 1.
    expected = max(1, int(round(C.ATTACHMENT_DAMAGE_MULT[cheapest] * p.damage_per_shot)))
    assert p.attachment_spark_damage() == expected


def test_cannot_equip_unowned_attachment() -> None:
    p = Player()
    expensive = C.ATTACHMENT_KEYS[-1]
    assert not p.equip_attachment(expensive)
    # Empty key always allowed (removes equip).
    assert p.equip_attachment("")
    assert p.attachment == ""


def test_attachment_tier_pricing_is_monotonic() -> None:
    """Higher tiers cost more AND deal more damage per spark."""
    costs = [C.ATTACHMENT_COST[k] for k in C.ATTACHMENT_KEYS]
    mults = [C.ATTACHMENT_DAMAGE_MULT[k] for k in C.ATTACHMENT_KEYS]
    assert costs == sorted(costs)
    assert mults == sorted(mults)


def test_skin_buying_is_explicit() -> None:
    p = Player()
    p.add_run_energy(C.SKIN_COST["pirate"] + 10)
    p.bank_run()
    assert p.can_buy_skin("pirate")
    assert p.buy_skin("pirate")
    assert "pirate" in p.owned_skins
    assert p.energy_current == 10
    # Mewtwo gated on owning all others.
    assert not p.can_buy_skin(C.MEWTWO_KEY)


def test_mewtwo_requires_all_others() -> None:
    # Prices rebalanced v0.13.4 — Mewtwo now 50_000 (was 3_000).
    mewtwo_cost = C.SKIN_COST[C.MEWTWO_KEY]
    assert C.MEWTWO_KEY not in C.unlocked_skins(mewtwo_cost - 1)
    # at the top threshold every cheaper skin is already unlocked -> mewtwo too
    assert C.MEWTWO_KEY in C.unlocked_skins(mewtwo_cost)
    assert len(C.unlocked_skins(mewtwo_cost)) == len(C.SKINS)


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
    monkeypatch.setenv("CANTILLON_CRUSH_PROFILES_DIR", str(tmp_path))
    from cantillon_crush.profile import create_profile, login
    create_profile("alice", "secret")
    p = login("alice", "secret")
    assert p.username == "alice"
    with pytest.raises(ValueError):
        login("alice", "wrong")


def test_new_profile_only_seashells_unlocked(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("CANTILLON_CRUSH_PROFILES_DIR", str(tmp_path))
    from cantillon_crush.profile import create_profile
    p = create_profile("bob", "pw12")
    assert p.get_unlocked_tiers() == [C.Tier.SEASHELLS]


def test_profile_all_unlocked_at_top_tier(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("CANTILLON_CRUSH_PROFILES_DIR", str(tmp_path))
    from cantillon_crush.profile import create_profile
    p = create_profile("carol", "pw12")
    p.permanent_tier = C.Tier.SATOSHI_LASER.value
    assert set(p.get_unlocked_tiers()) == set(C.Tier)


def test_select_lower_tier_allowed(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("CANTILLON_CRUSH_PROFILES_DIR", str(tmp_path))
    from cantillon_crush.profile import create_profile
    p = create_profile("dave", "pw12")
    p.permanent_tier = C.Tier.SATOSHI_LASER.value
    p.select_tier(C.Tier.SILVER)  # downgrade allowed
    assert p.selected_tier == C.Tier.SILVER.value


def test_select_locked_tier_rejected(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("CANTILLON_CRUSH_PROFILES_DIR", str(tmp_path))
    from cantillon_crush.profile import create_profile
    p = create_profile("erin", "pw12")
    with pytest.raises(ValueError):
        p.select_tier(C.Tier.BITCOIN)


# ─────────────────────────────────────────────────────────────────────────────
# Milestones (Stink'n) + Jekyll Island secret level
# ─────────────────────────────────────────────────────────────────────────────


def test_milestones_have_strain_per_card() -> None:
    """Every milestone references a real Stink'n strain (or the Lambo)."""
    valid = set(C.STINKN_STRAIN_KEYS) | {"orange_lambo"}
    for _k, _t, _d, strain, _kind, _thr in C.MILESTONES:
        assert strain in valid, strain


def test_secret_level_constants() -> None:
    assert C.SECRET_LEVEL_NUMBER == 99
    assert len(C.SECRET_LEVEL_BANKERS) == 3
    assert C.SECRET_POWERUP_PROBABILITY_MULT > 1
    # v0.13.15: quantum-bomb spawn rate intentionally pulled below 1.0 so
    # the secret level isn't trivially cleared by screen-clear specials.
    assert C.SECRET_QUANTUM_PROBABILITY_MULT < 1


def test_triple_crown_requires_all_skins_levels_ammo() -> None:
    """Triple Crown gate (v0.13.13) = beat every level (including the L18
    bonus level), own every main skin, and own every ammo tier. Attachments
    are no longer part of the gate."""
    from cantillon_crush.milestones import MilestoneState, triple_crown_met
    full = MilestoneState(
        permanent_tier=C.Tier.SATOSHI_LASER,
        owned_skins=frozenset(C.SKIN_KEYS),
        owned_attachments=frozenset(C.ATTACHMENT_KEYS),
        energy_lifetime=10_000_000,
        highest_level_completed=C.FINAL_LEVEL,
    )
    assert triple_crown_met(full)
    # Drop one ammo tier -> not met
    no_ammo = MilestoneState(**{**full.__dict__,
                                 "permanent_tier": C.Tier.BITCOIN})
    assert not triple_crown_met(no_ammo)
    # Drop a skin -> not met
    no_skin = MilestoneState(**{**full.__dict__,
                                 "owned_skins": frozenset(C.SKIN_KEYS[:-1])})
    assert not triple_crown_met(no_skin)
    # Only completed up to L17 (no bonus level) -> not met.
    no_bonus = MilestoneState(**{**full.__dict__,
                                  "highest_level_completed": C.STANDARD_FINAL_LEVEL})
    assert not triple_crown_met(no_bonus)
    # Dropping attachments alone no longer breaks the gate.
    no_att = MilestoneState(**{**full.__dict__,
                                "owned_attachments": frozenset()})
    assert triple_crown_met(no_att)


def test_death_on_final_frame_does_not_unlock_next_level(monkeypatch, tmp_path) -> None:
    """Regression for v0.13.18: a player whose last life expires on the same
    tick the last enemy clears must see GAME OVER, not LEVEL COMPLETE — and
    must not have highest_level_completed bumped."""
    import os
    os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
    os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
    import pygame
    pygame.init()
    pygame.display.set_mode((100, 100))
    from cantillon_crush.game import GameEngine, GameState
    from cantillon_crush.profile import Profile

    monkeypatch.setenv("CANTILLON_CRUSH_PROFILES_DIR", str(tmp_path))
    screen = pygame.display.set_mode((C.BASE_WIDTH, C.BASE_HEIGHT))
    ge = GameEngine(screen)
    ge.profile = Profile(username="freshie", password_hash="hash$salt")
    ge._init_player_from_profile()
    ge.start_level(1)
    # Force the both-conditions-fire race.
    ge.current_level.enemies = []
    ge.current_level.enemies_remaining_to_spawn = 0
    ge.player.lives = 0
    ge._update_level(1 / 60.0)
    assert ge.state == GameState.GAME_OVER
    assert ge.profile.highest_level_completed == 0


def test_profile_stats_track_and_persist(tmp_path, monkeypatch) -> None:
    """Per-profile metrics: kills, deaths, completions persist across
    save/load round-trips and accumulate correctly across runs (v0.13.65).
    v0.13.68: deaths now record the loadout used."""
    monkeypatch.setenv("CANTILLON_CRUSH_PROFILES_DIR", str(tmp_path))
    from cantillon_crush.profile import Profile, _profiles_dir
    _profiles_dir().mkdir(parents=True, exist_ok=True)

    p = Profile(username="metricsguy", password_hash="x$y")
    p.record_run_started()
    # 5 dollars spawned, all impacted, 3 killed, 2 passed
    for _ in range(5):
        p.record_enemy_spawn(1, "dollar_bill")
    for _ in range(5):
        p.record_enemy_impact(1, "dollar_bill")
    p.record_enemy_kill(1, "dollar_bill")
    p.record_enemy_kill(1, "dollar_bill")
    p.record_enemy_kill(1, "dollar_bill")
    p.record_enemy_passed(1, "dollar_bill")
    p.record_enemy_passed(1, "dollar_bill")
    # 1 hyperinflation, impacted + killed
    p.record_enemy_spawn(1, "hyperinflation")
    p.record_enemy_impact(1, "hyperinflation")
    p.record_enemy_kill(1, "hyperinflation")
    p.record_event_kill("asteroid")
    p.record_event_kill("quantum_bomb")
    p.record_death(1, tier="cowrie_shells", attachment="")
    p.record_death(1, tier="silver", attachment="cannabis_leaves")
    p.record_completion(level_number=1, tier="silver",
                         attachment="cannabis_leaves",
                         energy_earned=234, lives_left=1)
    p.save()

    p2 = Profile.load("metricsguy")
    s = p2.stats
    assert s["kills_by_level"]["1"]["dollar_bill"] == 3
    assert s["kills_by_level"]["1"]["hyperinflation"] == 1
    assert s["enemies_spawned_by_level"]["1"]["dollar_bill"] == 5
    assert s["enemies_impacted_by_level"]["1"]["dollar_bill"] == 5
    assert s["enemies_passed_by_level"]["1"]["dollar_bill"] == 2
    deaths = s["deaths_by_level"]["1"]
    assert isinstance(deaths, list) and len(deaths) == 2
    assert deaths[0] == {"tier": "cowrie_shells", "attachment": ""}
    assert deaths[1] == {"tier": "silver", "attachment": "cannabis_leaves"}
    assert s["event_kills"]["asteroid"] == 1
    assert s["event_kills"]["quantum_bomb"] == 1
    assert s["totals"]["kills"] == 4
    assert s["totals"]["spawned"] == 6
    assert s["totals"]["impacted"] == 6
    assert s["totals"]["passed"] == 2
    assert s["totals"]["deaths"] == 2
    assert s["totals"]["completions"] == 1
    assert s["totals"]["runs"] == 1
    completion = s["completions_by_level"]["1"][0]
    assert completion["tier"] == "silver"
    assert completion["attachment"] == "cannabis_leaves"
    assert completion["energy"] == 234


def test_profile_stats_migrate_legacy_death_counts(tmp_path, monkeypatch) -> None:
    """Older profiles saved deaths_by_level as int counts. Loading them
    should upgrade in place to the new list-of-records schema with
    unknown loadouts so historical totals stay accurate (v0.13.68)."""
    import json
    monkeypatch.setenv("CANTILLON_CRUSH_PROFILES_DIR", str(tmp_path))
    from cantillon_crush.profile import Profile, _profile_path, _profiles_dir
    _profiles_dir().mkdir(parents=True, exist_ok=True)
    legacy = {
        "username": "legacy",
        "password_hash": "x$y",
        "stats": {
            "deaths_by_level": {"7": 6, "8": 9},
            "totals": {"deaths": 15},
        },
    }
    _profile_path("legacy").write_text(json.dumps(legacy))

    p = Profile.load("legacy")
    deaths_l7 = p.stats["deaths_by_level"]["7"]
    deaths_l8 = p.stats["deaths_by_level"]["8"]
    assert isinstance(deaths_l7, list) and len(deaths_l7) == 6
    assert isinstance(deaths_l8, list) and len(deaths_l8) == 9
    # Migrated entries are tagged as unknown.
    assert all(d == {"tier": "?", "attachment": "?"} for d in deaths_l7)
    # New deaths recorded after migration should append cleanly.
    p.record_death(7, tier="gold", attachment="cannabis_leaves")
    assert p.stats["deaths_by_level"]["7"][-1] == {
        "tier": "gold", "attachment": "cannabis_leaves"}


def test_secret_skin_lookup_in_all_skin_name() -> None:
    """ALL_SKIN_NAME must cover the secret stinkn_candle key.

    Regression for v0.13.16: the main-menu footer used SKIN_NAME (12 main
    skins only) to resolve the equipped-skin label, which KeyError'd for
    players whose Jekyll Survivor clear had auto-equipped the secret skin.
    """
    assert C.SECRET_SKIN_KEY in C.ALL_SKIN_NAME
    assert C.ALL_SKIN_NAME[C.SECRET_SKIN_KEY] == C.SECRET_SKIN_NAME


def test_jekyll_survivor_only_after_secret_completed() -> None:
    from cantillon_crush.milestones import MilestoneState, met_milestones
    base = MilestoneState(
        permanent_tier=C.Tier.SATOSHI_LASER,
        owned_skins=frozenset(C.SKIN_KEYS),
        owned_attachments=frozenset(C.ATTACHMENT_KEYS),
        energy_lifetime=10_000_000,
        highest_level_completed=C.FINAL_LEVEL,
        secret_completed=False,
    )
    assert "jekyll_survivor" not in met_milestones(base)
    won = MilestoneState(**{**base.__dict__, "secret_completed": True})
    assert "jekyll_survivor" in met_milestones(won)


def test_menu_theme_asset_exists() -> None:
    """The menu theme MP3 must ship with the package."""
    from cantillon_crush import audio
    path = audio._track_path("menu_theme")
    assert path is not None, "menu_theme audio asset is missing"
    assert path.is_file()
    assert path.stat().st_size > 0


def test_gameplay_track_routing_per_tier() -> None:
    """Each tier picks its own track; level 99 takes the secret track."""
    from cantillon_crush.audio import _gameplay_track_for
    assert _gameplay_track_for(1) == "gameplay_cowrie"      # cowrie tier
    assert _gameplay_track_for(3) == "gameplay_cowrie"
    assert _gameplay_track_for(4) == "gameplay_silver"      # silver tier
    assert _gameplay_track_for(7) == "gameplay_silver"
    assert _gameplay_track_for(8) == "gameplay_gold"        # gold tier
    assert _gameplay_track_for(10) == "gameplay_gold"
    assert _gameplay_track_for(11) == "gameplay_bitcoin"    # bitcoin tier
    assert _gameplay_track_for(14) == "gameplay_bitcoin"
    assert _gameplay_track_for(15) == "gameplay_laser"      # laser tier
    assert _gameplay_track_for(17) == "gameplay_laser"
    # Secret level (#99) gets its own dedicated track (overrides the tier).
    assert _gameplay_track_for(C.SECRET_LEVEL_NUMBER) == "gameplay_secret"


def test_gameplay_track_assets_all_present() -> None:
    """Every tier track + the secret + menu_theme must ship with the package."""
    from cantillon_crush import audio
    required = [
        "menu_theme", "gameplay_cowrie", "gameplay_silver", "gameplay_gold",
        "gameplay_bitcoin", "gameplay_laser", "gameplay_secret",
    ]
    for key in required:
        path = audio._track_path(key)
        assert path is not None, f"missing audio asset for {key}"
        assert path.is_file() and path.stat().st_size > 0


def test_impact_sfx_assets_present() -> None:
    """The three short impact SFX must ship with the package (v0.13.46).
    Sparks deliberately do NOT play SFX — only main projectile + banker
    hits, plus aliens get their own laser-zap variant."""
    from cantillon_crush import audio
    for key in ("impact", "banker_ouch", "alien_laser"):
        path = audio._track_path(key)
        assert path is not None, f"missing SFX asset for {key}"
        assert path.is_file() and path.stat().st_size > 0


def test_play_sfx_safe_without_mixer() -> None:
    """play_sfx must never raise even if the mixer is dead / SFX missing."""
    from cantillon_crush import audio
    audio.play_sfx("impact")
    audio.play_sfx("banker_ouch")
    audio.play_sfx("alien_laser")
    audio.play_sfx("nonexistent")


def test_audio_module_no_crash_when_mixer_unavailable() -> None:
    """All audio functions must be safe to call even with no audio device."""
    from cantillon_crush import audio
    # play / stop / set_volume must never raise, even on headless / no-audio
    # hosts. They become silent no-ops.
    audio.play_menu_music()
    audio.set_menu_volume(0.3)
    audio.stop_music()


def test_secret_buyout_is_ridiculous_but_finite() -> None:
    """Secret items have a steep but reachable buyout (25M Energy)."""
    # v0.13.1: doubled with the rest of the economy.
    assert C.SECRET_BUYOUT_ENERGY == 300_000
    assert C.SECRET_SKIN_BUYOUT_ENERGY == C.SECRET_BUYOUT_ENERGY


def test_capstone_requires_all_others() -> None:
    from cantillon_crush.milestones import (
        MilestoneState, met_milestones, MILESTONE_NON_CAPSTONE_KEYS,
    )
    st = MilestoneState(
        permanent_tier=C.Tier.SATOSHI_LASER,
        owned_skins=frozenset(C.SKIN_KEYS),
        owned_attachments=frozenset(C.ATTACHMENT_KEYS),
        energy_lifetime=10_000_000,
        highest_level_completed=C.FINAL_LEVEL,
        secret_completed=True,
    )
    met = met_milestones(st)
    for k in MILESTONE_NON_CAPSTONE_KEYS:
        assert k in met
    assert "all_done" in met


def test_profile_backward_compat_old_fields(tmp_path, monkeypatch) -> None:
    """Old profile JSON (balance + energy_total) migrates into the new wallet."""
    monkeypatch.setenv("CANTILLON_CRUSH_PROFILES_DIR", str(tmp_path))
    from cantillon_crush.profile import Profile, _profiles_dir
    _profiles_dir().mkdir(parents=True, exist_ok=True)
    old = {
        "username": "legacy", "password_hash": "deadbeef$cafef00d",
        "permanent_tier": "gold", "points_lifetime": 9999,
        "balance": 7, "energy_total": 4200, "selected_skin": "pirate",
        "highest_level_completed": 7, "run_history": [], "settings": {},
    }
    (_profiles_dir() / "legacy.json").write_text(json.dumps(old))
    p = Profile.load("legacy")
    assert p.selected_tier == "gold"
    assert p.permanent_tier == "gold"
    assert p.energy_current == 4200
    assert p.energy_lifetime == 4200
    assert p.selected_skin == "pirate"
    assert p.owned_skins == []
    assert p.milestones_met == []
    assert not hasattr(p, "points_lifetime")
