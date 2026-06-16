"""Player ship + currency-tier progression.

Player has a current currency tier (Seashells through Satoshi Laser). Each tier has
different damage; tier unlocks happen when the player's lifetime point total crosses
the unlock threshold. Power-up: orange-glow target hit temporarily promotes player
to Satoshi Laser mode regardless of permanent tier.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from cantillon_crush import constants as C


@dataclass
class Player:
    """The player ship.

    Attributes:
        x: horizontal position (pixels)
        y: vertical position (pixels)
        permanent_tier: highest tier permanently unlocked (the equipped weapon)
        points_lifetime: total points earned across all runs; drives tier unlocks
        points_current_run: points earned in current run/level
        lives: remaining lives
        powerup_active: whether laser-eye power-up is currently active
        powerup_time_remaining: seconds left on power-up (if active)
        powerup_shots_remaining: shots left on power-up (if active)
    """

    x: float = 0.0
    y: float = 0.0
    permanent_tier: C.Tier = C.Tier.SEASHELLS
    points_lifetime: int = 0
    points_current_run: int = 0
    lives: int = field(default_factory=lambda: C.PLAYER_START_LIVES)
    powerup_active: bool = False
    powerup_time_remaining: float = 0.0
    powerup_shots_remaining: int = 0

    @property
    def effective_tier(self) -> C.Tier:
        """Tier to use for damage: power-up overrides permanent tier."""
        if self.powerup_active:
            return C.Tier.SATOSHI_LASER
        return self.permanent_tier

    @property
    def damage_per_shot(self) -> int:
        """Current damage per shot based on effective tier."""
        damage, _unlock_cost, _color = C.TIER_CONFIG[self.effective_tier]
        return damage

    def add_points(self, amount: int) -> list[C.Tier]:
        """Add points and return any tiers newly unlocked by this addition."""
        self.points_current_run += amount
        self.points_lifetime += amount

        newly_unlocked: list[C.Tier] = []
        for tier, (_dmg, unlock_cost, _color) in C.TIER_CONFIG.items():
            if unlock_cost == 0:
                continue
            # If we just crossed the threshold this tick, mark as unlocked
            if (
                self.points_lifetime >= unlock_cost
                and self.points_lifetime - amount < unlock_cost
            ):
                newly_unlocked.append(tier)

        return newly_unlocked

    def activate_powerup(self) -> None:
        """Trigger the orange-glow laser-eye power-up."""
        self.powerup_active = True
        self.powerup_time_remaining = C.POWERUP_DURATION_SECONDS
        self.powerup_shots_remaining = C.POWERUP_MAX_SHOTS

    def tick_powerup(self, dt: float) -> None:
        """Decrement power-up timer; deactivate when expired."""
        if not self.powerup_active:
            return
        self.powerup_time_remaining -= dt
        if self.powerup_time_remaining <= 0 or self.powerup_shots_remaining <= 0:
            self.powerup_active = False
            self.powerup_time_remaining = 0.0
            self.powerup_shots_remaining = 0
