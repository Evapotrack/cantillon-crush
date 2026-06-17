"""Enemy classes — 3 base types per design spec."""

from __future__ import annotations

import math
import random
from dataclasses import dataclass, field

import pygame

from cantillon_crush import constants as C
from cantillon_crush import sprites


@dataclass
class Enemy:
    """Generic enemy. Subclasses override update() for movement behavior."""

    x: float
    y: float
    enemy_type: C.EnemyType
    hp: int = 0
    orange_glow: bool = False
    quantum_bomb: bool = False
    speed_modifier: float = 1.0
    points_when_killed: int = 0
    spawn_time: float = 0.0
    denomination: str = "$"

    def __post_init__(self) -> None:
        hp, speed_mod, points = C.ENEMY_CONFIG[self.enemy_type]
        if self.hp == 0:
            self.hp = hp
        self.speed_modifier = speed_mod
        # Quantum-bomb dollars fall significantly faster than their host
        # type — they're a moving target the player can't catch easily
        # (v0.13.8 per user request).
        if self.quantum_bomb:
            self.speed_modifier *= C.QUANTUM_BOMB_SPEED_MULT
        self.points_when_killed = points

    def take_damage(self, damage: int) -> bool:
        """Apply damage; return True if killed."""
        self.hp -= damage
        return self.hp <= 0

    def update(self, dt: float, player_x: float = 0.0) -> None:
        # Default: straight down
        self.y += 60 * dt * self.speed_modifier

    def get_rect(self) -> pygame.Rect:
        sprite = sprites.enemy_sprite(self.enemy_type, self.denomination, self.orange_glow, self.quantum_bomb)
        return sprite.get_rect(center=(int(self.x), int(self.y)))

    def is_offscreen(self, screen_height: int) -> bool:
        return self.y > screen_height + 20

    def draw(self, screen: pygame.Surface) -> None:
        sprite = sprites.enemy_sprite(self.enemy_type, self.denomination, self.orange_glow, self.quantum_bomb)
        rect = sprite.get_rect(center=(int(self.x), int(self.y)))
        screen.blit(sprite, rect)


@dataclass
class DollarBill(Enemy):
    """Plain dollar bill — straight-down or sine."""

    enemy_type: C.EnemyType = C.EnemyType.DOLLAR_BILL
    sine_amplitude: float = 0.0  # 0 = straight down; >0 = sine wave
    sine_frequency: float = 2.0
    start_x: float = 0.0
    elapsed: float = 0.0

    def __post_init__(self) -> None:
        super().__post_init__()
        self.start_x = self.x

    def update(self, dt: float, player_x: float = 0.0) -> None:
        self.elapsed += dt
        self.y += 160 * dt * self.speed_modifier
        if self.sine_amplitude > 0:
            self.x = self.start_x + math.sin(self.elapsed * self.sine_frequency) * self.sine_amplitude


@dataclass
class HyperinflationNote(Enemy):
    """Red hyperinflation note — faster fall, zigzag."""

    enemy_type: C.EnemyType = C.EnemyType.HYPERINFLATION_NOTE
    zigzag_direction: int = 1
    zigzag_timer: float = 0.0

    def update(self, dt: float, player_x: float = 0.0) -> None:
        self.zigzag_timer += dt
        if self.zigzag_timer > 0.7:
            self.zigzag_direction *= -1
            self.zigzag_timer = 0.0
        self.x += 80 * dt * self.zigzag_direction * self.speed_modifier
        self.y += 200 * dt * self.speed_modifier


@dataclass
class CBDCDrone(Enemy):
    """Blue CBDC drone — slow homing on player."""

    enemy_type: C.EnemyType = C.EnemyType.CBDC_DRONE

    def update(self, dt: float, player_x: float = 0.0) -> None:
        delta = player_x - self.x
        if abs(delta) > 1:
            self.x += (delta / abs(delta)) * 90 * dt * self.speed_modifier
        self.y += 100 * dt * self.speed_modifier


@dataclass
class Stablecoin(Enemy):
    """Teal pegged token — steady downward drift (the Bitcoin-era foe)."""

    enemy_type: C.EnemyType = C.EnemyType.STABLECOIN

    def update(self, dt: float, player_x: float = 0.0) -> None:
        self.y += 130 * dt * self.speed_modifier


def spawn_enemy(enemy_type: C.EnemyType, x: float, y: float, *, orange_glow: bool = False,
                quantum_bomb: bool = False, denomination: str = "$") -> Enemy:
    """Factory: create an enemy of the given type with appropriate subclass."""
    if enemy_type == C.EnemyType.DOLLAR_BILL:
        e = DollarBill(x=x, y=y, orange_glow=orange_glow, quantum_bomb=quantum_bomb, denomination=denomination)
        if random.random() < 0.4:
            e.sine_amplitude = 30 + random.random() * 30
            e.sine_frequency = 1.0 + random.random() * 1.5
        return e
    elif enemy_type == C.EnemyType.HYPERINFLATION_NOTE:
        return HyperinflationNote(x=x, y=y, orange_glow=orange_glow, quantum_bomb=quantum_bomb, denomination=denomination)
    elif enemy_type == C.EnemyType.STABLECOIN:
        return Stablecoin(x=x, y=y, orange_glow=orange_glow, quantum_bomb=quantum_bomb, denomination=denomination)
    elif enemy_type == C.EnemyType.CBDC_DRONE:
        return CBDCDrone(x=x, y=y, orange_glow=orange_glow, quantum_bomb=quantum_bomb, denomination=denomination)
    else:
        raise ValueError(f"Unknown enemy type: {enemy_type}")
