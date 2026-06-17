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


@dataclass
class KardashevAlien(Enemy):
    """Green humanoid alien — slow horizontal sweep, charged scatter attack.

    Cycle: drifts L<->R while falling slowly. Every ~4 seconds enters a
    2.5s charge state (glows green); at end-of-charge spawns a fan of
    Scatter orbs aimed downward. Reset cycle and repeat.
    """

    enemy_type: C.EnemyType = C.EnemyType.KARDASHEV_ALIEN
    direction: int = 1
    sweep_x: float = 0.0
    sweep_speed: float = 60.0
    cycle_timer: float = 0.0
    charging: bool = False
    charge_remaining: float = 0.0
    pending_scatter: bool = False

    # v0.13.17: alien was firing scatter once every ~6.5s — barely a threat
    # at the bonus level's enemy density. Cycle pulled in so the charge
    # telegraph happens roughly every 4.5s.
    CYCLE_PERIOD: float = 2.0
    CHARGE_DURATION: float = 2.5

    def update(self, dt: float, player_x: float = 0.0) -> None:
        # Slow downward drift.
        self.y += 35 * dt * self.speed_modifier
        # Horizontal sweep — pause while charging so it telegraphs the blast.
        if not self.charging:
            self.sweep_x += self.direction * self.sweep_speed * dt
            if abs(self.sweep_x) > 220:
                self.direction *= -1
            self.x += self.direction * self.sweep_speed * dt
        # Cycle timer drives charge / fire.
        self.cycle_timer += dt
        if self.charging:
            self.charge_remaining -= dt
            if self.charge_remaining <= 0:
                self.charging = False
                self.pending_scatter = True   # game.py drains this each frame
                self.cycle_timer = 0.0
        elif self.cycle_timer >= self.CYCLE_PERIOD:
            self.charging = True
            self.charge_remaining = self.CHARGE_DURATION

    def take_charge_pulse(self) -> float:
        """0..1 progress through the charge — used by the sprite for green
        glow intensity. 0 when not charging."""
        if not self.charging or self.CHARGE_DURATION <= 0:
            return 0.0
        return 1.0 - (self.charge_remaining / self.CHARGE_DURATION)

    def draw(self, screen: pygame.Surface) -> None:
        sprite = sprites.enemy_sprite(self.enemy_type, self.denomination,
                                       self.orange_glow, self.quantum_bomb)
        rect = sprite.get_rect(center=(int(self.x), int(self.y)))
        # While charging, paint an expanding green halo BEHIND the alien.
        pulse = self.take_charge_pulse()
        if pulse > 0.01:
            halo = sprites.kardashev_alien_glow(pulse, sprite.get_width())
            screen.blit(halo, halo.get_rect(center=rect.center))
        screen.blit(sprite, rect)


@dataclass
class KardashevScatter(Enemy):
    """Small green orb spawned by the alien's scatter blast. Straight-line
    motion in the direction it was fired."""

    enemy_type: C.EnemyType = C.EnemyType.KARDASHEV_SCATTER
    vx: float = 0.0
    vy: float = 360.0

    def update(self, dt: float, player_x: float = 0.0) -> None:
        self.x += self.vx * dt
        self.y += self.vy * dt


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
    elif enemy_type == C.EnemyType.KARDASHEV_ALIEN:
        return KardashevAlien(x=x, y=y, orange_glow=orange_glow,
                              quantum_bomb=quantum_bomb,
                              denomination=denomination)
    elif enemy_type == C.EnemyType.KARDASHEV_SCATTER:
        return KardashevScatter(x=x, y=y, orange_glow=orange_glow,
                                quantum_bomb=quantum_bomb,
                                denomination=denomination)
    else:
        raise ValueError(f"Unknown enemy type: {enemy_type}")
