"""Enemy classes — 3 base types per design spec.

DollarBill: straight-down or simple sine; 1 HP.
HyperinflationNote: faster, zigzag; 2 HP.
CBDCDrone: tracks player position; 3 HP.

Some enemies are flagged orange_glow=True; hitting one triggers the player power-up.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from cantillon_crush import constants as C


@dataclass
class Enemy:
    """Base enemy. Subclass for behavior; use enemy_type for damage calc."""

    x: float
    y: float
    enemy_type: C.EnemyType
    hp: int = 0
    orange_glow: bool = False
    speed_modifier: float = 1.0
    points_when_killed: int = 0

    def __post_init__(self) -> None:
        hp, speed_mod, points = C.ENEMY_CONFIG[self.enemy_type]
        if self.hp == 0:
            self.hp = hp
        self.speed_modifier = speed_mod
        self.points_when_killed = points

    def take_damage(self, damage: int) -> bool:
        """Apply damage; return True if killed."""
        self.hp -= damage
        return self.hp <= 0

    def update(self, dt: float, player_x: float = 0.0) -> None:
        """Override in subclasses for movement behavior."""
        raise NotImplementedError


@dataclass
class DollarBill(Enemy):
    """Plain dollar bill — straight-down or simple sine."""

    enemy_type: C.EnemyType = C.EnemyType.DOLLAR_BILL

    def update(self, dt: float, player_x: float = 0.0) -> None:
        # Straight down; level config provides patterns
        self.y += 60 * dt * self.speed_modifier


@dataclass
class HyperinflationNote(Enemy):
    """Red hyperinflation note — faster fall, sometimes zigzag."""

    enemy_type: C.EnemyType = C.EnemyType.HYPERINFLATION_NOTE
    # Denomination grows with level: $100, $1,000, $1M, $1Q
    denomination: str = "$100"

    def update(self, dt: float, player_x: float = 0.0) -> None:
        self.y += 90 * dt * self.speed_modifier
        # TODO: zigzag pattern


@dataclass
class CBDCDrone(Enemy):
    """Blue CBDC drone — tracks player position; slow homing."""

    enemy_type: C.EnemyType = C.EnemyType.CBDC_DRONE

    def update(self, dt: float, player_x: float = 0.0) -> None:
        # Slow homing on player x
        delta = player_x - self.x
        if abs(delta) > 1:
            self.x += (delta / abs(delta)) * 40 * dt * self.speed_modifier
        self.y += 50 * dt * self.speed_modifier
