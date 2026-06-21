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
    coldcard: bool = False
    speed_modifier: float = 1.0
    points_when_killed: int = 0
    denomination: str = "$"
    # v0.13.77: Coldcard pickups slowly spin while heat-seeking the player.
    coldcard_angle: float = 0.0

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

    # v0.13.77: Coldcard pickups ignore their host-type movement entirely.
    # They home in on the player (like a CBDC drone) and rotate slowly so
    # the orange calculator reads as a special, magnetic collectible.
    COLDCARD_SPEED = 150.0          # px/sec toward the player
    COLDCARD_SPIN = 60.0            # degrees/sec

    def coldcard_update(self, dt: float, player_x: float = 0.0,
                        player_y: float = 0.0) -> None:
        dx = player_x - self.x
        dy = player_y - self.y
        dist = math.hypot(dx, dy) or 1.0
        self.x += (dx / dist) * self.COLDCARD_SPEED * dt
        self.y += (dy / dist) * self.COLDCARD_SPEED * dt
        self.coldcard_angle = (self.coldcard_angle + self.COLDCARD_SPIN * dt) % 360.0

    def get_rect(self) -> pygame.Rect:
        sprite = sprites.enemy_sprite(self.enemy_type, self.denomination, self.orange_glow, self.quantum_bomb, self.coldcard)
        return sprite.get_rect(center=(int(self.x), int(self.y)))

    def is_offscreen(self, screen_height: int) -> bool:
        return self.y > screen_height + 20

    def draw(self, screen: pygame.Surface) -> None:
        sprite = sprites.enemy_sprite(self.enemy_type, self.denomination, self.orange_glow, self.quantum_bomb, self.coldcard)
        if self.coldcard:
            sprite = pygame.transform.rotate(sprite, self.coldcard_angle)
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
    """Red hyperinflation note — fast fall, zigzag with a gentle pull
    toward the player. Data showed hyperinflation passing the player at
    50-85% across the game (camp detector) because the zigzag avoided
    the column the player was standing in. The player-lean keeps the
    zigzag character but biases the path toward the threat (v0.13.70)."""

    enemy_type: C.EnemyType = C.EnemyType.HYPERINFLATION_NOTE
    zigzag_direction: int = 1
    zigzag_timer: float = 0.0

    def update(self, dt: float, player_x: float = 0.0) -> None:
        self.zigzag_timer += dt
        if self.zigzag_timer > 0.7:
            self.zigzag_direction *= -1
            self.zigzag_timer = 0.0
        # Zigzag (dominant) + player-lean (now ~3/4 the speed). The
        # v0.13.70 lean at 30 px/sec wasn't enough — playtest hyper-
        # inflation pass rates were still 55-64% at L15-L16. Doubled in
        # v0.13.72 so players have to actually engage hyperinflation.
        delta = player_x - self.x
        lean = 1.0 if delta > 0 else (-1.0 if delta < 0 else 0.0)
        self.x += (80 * self.zigzag_direction + 60 * lean) * dt * self.speed_modifier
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

    def get_rect(self) -> pygame.Rect:
        # The CBDC sprite is a 4-pointed diamond, but the parent Enemy
        # get_rect returns the full square bounding box — so the corners
        # were absorbing shots / contact damage on transparent pixels.
        # Shrink the hitbox to ~70% of the sprite so collisions match
        # the visible diamond shape (v0.13.69).
        sprite = sprites.enemy_sprite(self.enemy_type, self.denomination,
                                       self.orange_glow, self.quantum_bomb,
                                       self.coldcard)
        full = sprite.get_rect(center=(int(self.x), int(self.y)))
        shrink_w = int(full.width * 0.30)
        shrink_h = int(full.height * 0.30)
        return full.inflate(-shrink_w, -shrink_h)


@dataclass
class Stablecoin(Enemy):
    """Teal pegged token — steady downward drift with a slow lean toward
    the player (v0.13.70). Was 30-60% pass-through in playtests because
    straight-down spawns rarely lined up with the camped player position.
    The lean is slower than hyperinflation's (still mostly vertical) so
    the enemy reads as 'drifting stablecoin' not 'aggressive homing'."""

    enemy_type: C.EnemyType = C.EnemyType.STABLECOIN

    def update(self, dt: float, player_x: float = 0.0) -> None:
        delta = player_x - self.x
        lean = 1.0 if delta > 0 else (-1.0 if delta < 0 else 0.0)
        self.x += 25 * lean * dt * self.speed_modifier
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
            # Reverse at the sweep bound first, then move sweep_x and x by the
            # same delta so the position tracker and the on-screen x stay in
            # lockstep (previously they used different directions on the turn
            # frame and drifted apart over time).
            if abs(self.sweep_x) > 220:
                self.direction *= -1
            delta = self.direction * self.sweep_speed * dt
            self.sweep_x += delta
            self.x += delta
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
        # Coldcard pickups use the base spinning-orange render regardless of
        # the host enemy type (v0.13.77).
        if self.coldcard:
            return Enemy.draw(self, screen)
        sprite = sprites.enemy_sprite(self.enemy_type, self.denomination,
                                       self.orange_glow, self.quantum_bomb,
                                       self.coldcard)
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


# ─────────────────────────────────────────────────────────────────────────────
# World events — asteroid + UFO. Not enemies (they don't take damage and the
# spawn ledger doesn't count them), but they share the per-frame update loop.
# ─────────────────────────────────────────────────────────────────────────────


@dataclass
class Asteroid:
    """Streak of rock that arcs across the screen, aimed at the player's
    last known position with some jitter (so they actually threaten the
    player instead of skimming overhead). Telegraphed by a brief warning
    trail, then sweeps at high speed destroying any enemy it touches and
    1-shotting the player on contact (bypasses invuln)."""

    x: float
    y: float
    vx: float
    vy: float = 0.0
    state: str = "telegraph"   # "telegraph" → "active" → "done"
    timer: float = 0.0
    radius: float = field(default_factory=lambda: C.ASTEROID_SIZE / 2)

    def update(self, dt: float) -> None:
        self.timer += dt
        if self.state == "telegraph":
            if self.timer >= C.ASTEROID_TELEGRAPH_SEC:
                self.state = "active"
                self.timer = 0.0
        elif self.state == "active":
            self.x += self.vx * dt
            self.y += self.vy * dt
            # Exits any edge of the screen + a buffer.
            buf = self.radius * 2
            if (self.x < -buf or self.x > C.BASE_WIDTH + buf
                    or self.y > C.BASE_HEIGHT + buf
                    or self.y < -buf):
                self.state = "done"

    @property
    def is_done(self) -> bool:
        return self.state == "done"

    @property
    def is_active(self) -> bool:
        return self.state == "active"

    def get_rect(self) -> pygame.Rect:
        # The asteroid sprite has a hot glow halo + irregular silhouette,
        # so the full bounding square overestimates the rock's collision
        # area — especially at the TOP where the leading-edge glow lives
        # but the rock itself is set back. Narrow the top 35% and shave
        # 15% off each side so the hitbox matches the visible rock body
        # instead of the glow (v0.13.69).
        full_size = int(self.radius * 2)
        top_inset = int(full_size * 0.35)
        side_inset = int(full_size * 0.15)
        return pygame.Rect(
            int(self.x - self.radius + side_inset),
            int(self.y - self.radius + top_inset),
            full_size - side_inset * 2,
            full_size - top_inset)


@dataclass
class UFO:
    """Flying saucer that slides in, drops alien scatter orbs mid-field,
    then slides off. Doesn't damage the player directly — the threat is
    what it drops."""

    x: float
    y: float
    direction: int = 1         # +1 from left, -1 from right
    state: str = "entering"    # "entering" → "paused" → "leaving" → "done"
    timer: float = 0.0
    dropped: bool = False
    width: float = 130.0
    height: float = 50.0

    def update(self, dt: float) -> None:
        target = C.BASE_WIDTH / 2
        if self.state == "entering":
            self.x += C.UFO_SLIDE_SPEED * self.direction * dt
            crossed = ((self.direction > 0 and self.x >= target)
                        or (self.direction < 0 and self.x <= target))
            if crossed:
                self.x = target
                self.state = "paused"
                self.timer = 0.0
        elif self.state == "paused":
            self.timer += dt
            if self.timer >= C.UFO_PAUSE_SEC:
                self.state = "leaving"
        elif self.state == "leaving":
            self.x += C.UFO_SLIDE_SPEED * self.direction * dt
            if self.direction > 0 and self.x > C.BASE_WIDTH + self.width:
                self.state = "done"
            elif self.direction < 0 and self.x < -self.width:
                self.state = "done"

    @property
    def is_done(self) -> bool:
        return self.state == "done"

    @property
    def ready_to_drop(self) -> bool:
        """True once the UFO has hovered briefly and hasn't dropped yet."""
        return (self.state == "paused" and not self.dropped
                and self.timer >= 0.5)


def spawn_enemy(enemy_type: C.EnemyType, x: float, y: float, *, orange_glow: bool = False,
                quantum_bomb: bool = False, coldcard: bool = False,
                denomination: str = "$") -> Enemy:
    """Factory: create an enemy of the given type with appropriate subclass."""
    if enemy_type == C.EnemyType.DOLLAR_BILL:
        e = DollarBill(x=x, y=y, orange_glow=orange_glow, quantum_bomb=quantum_bomb,
                       coldcard=coldcard, denomination=denomination)
        # v0.13.88: anti-camp tuning — was 40% probability / 30-60px amplitude,
        # which let an attachment user with wide AoE camp one column. Now 65%
        # shuffle / 80-180px amplitude (peak-to-peak 160-360px ≈ 13-28% of
        # the 1280-wide playfield). Forces lateral movement even on lucky
        # no-UFO/no-asteroid runs.
        if random.random() < 0.65:
            e.sine_amplitude = 80 + random.random() * 100
            e.sine_frequency = 1.0 + random.random() * 1.5
        return e
    elif enemy_type == C.EnemyType.HYPERINFLATION_NOTE:
        return HyperinflationNote(x=x, y=y, orange_glow=orange_glow, quantum_bomb=quantum_bomb,
                                  coldcard=coldcard, denomination=denomination)
    elif enemy_type == C.EnemyType.STABLECOIN:
        return Stablecoin(x=x, y=y, orange_glow=orange_glow, quantum_bomb=quantum_bomb,
                          coldcard=coldcard, denomination=denomination)
    elif enemy_type == C.EnemyType.CBDC_DRONE:
        return CBDCDrone(x=x, y=y, orange_glow=orange_glow, quantum_bomb=quantum_bomb,
                         coldcard=coldcard, denomination=denomination)
    elif enemy_type == C.EnemyType.KARDASHEV_ALIEN:
        return KardashevAlien(x=x, y=y, orange_glow=orange_glow,
                              quantum_bomb=quantum_bomb, coldcard=coldcard,
                              denomination=denomination)
    elif enemy_type == C.EnemyType.KARDASHEV_SCATTER:
        return KardashevScatter(x=x, y=y, orange_glow=orange_glow,
                                quantum_bomb=quantum_bomb, coldcard=coldcard,
                                denomination=denomination)
    else:
        raise ValueError(f"Unknown enemy type: {enemy_type}")
