"""Player ship + currency-tier progression."""

from __future__ import annotations

from dataclasses import dataclass, field

import pygame

from cantillon_crush import constants as C
from cantillon_crush import sprites


@dataclass
class Projectile:
    """A single shot fired by the player."""

    x: float
    y: float
    tier: C.Tier
    speed: float = 720.0
    pierces_remaining: int = 1  # 5 for red laser, 8 for orange power-up, 1 for others
    is_powerup: bool = False    # True = temporary orange insta-kill beam

    def update(self, dt: float) -> None:
        self.y -= self.speed * dt

    def is_offscreen(self) -> bool:
        return self.y < -20


@dataclass
class Player:
    """The player ship.

    Tier system: `permanent_tier` is the highest unlocked; `selected_tier` is
    what's actually equipped for this run. Power-up overrides both temporarily.
    """

    x: float = C.BASE_WIDTH / 2
    y: float = C.BASE_HEIGHT - 60
    permanent_tier: C.Tier = C.Tier.SEASHELLS
    selected_tier: C.Tier = C.Tier.SEASHELLS
    points_lifetime: int = 0
    points_current_run: int = 0
    lives: int = field(default_factory=lambda: C.PLAYER_START_LIVES)
    powerup_active: bool = False
    powerup_time_remaining: float = 0.0
    powerup_shots_remaining: int = 0
    shot_cooldown: float = 0.0
    invuln_time: float = 0.0

    # Movement intent set per frame from input
    move_left: bool = False
    move_right: bool = False

    @property
    def effective_tier(self) -> C.Tier:
        """Tier used for the player SHIP sprite shape (power-up shows Satoshi form)."""
        if self.powerup_active:
            return C.Tier.SATOSHI_LASER
        return self.selected_tier

    @property
    def damage_per_shot(self) -> int:
        """Power-up = insta-kill; otherwise the equipped tier's damage."""
        if self.powerup_active:
            return C.POWERUP_DAMAGE
        damage, _unlock_cost, _color = C.TIER_CONFIG[self.selected_tier]
        return damage

    @property
    def is_invulnerable(self) -> bool:
        return self.invuln_time > 0

    def get_rect(self) -> pygame.Rect:
        sprite = sprites.player_sprite(self.effective_tier)
        return sprite.get_rect(center=(int(self.x), int(self.y)))

    def update(self, dt: float, screen_width: int) -> None:
        if self.move_left:
            self.x -= C.PLAYER_SPEED * dt
        if self.move_right:
            self.x += C.PLAYER_SPEED * dt
        # Clamp to playfield
        half = sprites.PLAYER_W // 2
        self.x = max(half, min(screen_width - half, self.x))

        # Cooldowns
        self.shot_cooldown = max(0.0, self.shot_cooldown - dt)
        self.invuln_time = max(0.0, self.invuln_time - dt)
        self.tick_powerup(dt)

    def can_shoot(self) -> bool:
        if self.powerup_active:
            return self.shot_cooldown <= 0 and self.powerup_shots_remaining > 0
        return self.shot_cooldown <= 0

    def shoot(self) -> list[Projectile]:
        """Try to fire. Returns list of projectiles spawned (empty if on cooldown)."""
        if not self.can_shoot():
            return []
        self.shot_cooldown = C.PLAYER_SHOOT_COOLDOWN
        if self.powerup_active:
            proj = Projectile(
                x=self.x, y=self.y - 20, tier=C.Tier.SATOSHI_LASER,
                pierces_remaining=C.POWERUP_PIERCE, is_powerup=True,
            )
            self.powerup_shots_remaining -= 1
        else:
            tier = self.selected_tier
            pierces = C.LASER_PIERCE_MAX if tier == C.Tier.SATOSHI_LASER else 1
            proj = Projectile(x=self.x, y=self.y - 20, tier=tier, pierces_remaining=pierces)
        return [proj]

    def take_hit(self) -> bool:
        """Process a hit. Returns True if player still has lives, False if game-over."""
        if self.is_invulnerable:
            return True
        self.lives -= 1
        self.invuln_time = C.PLAYER_INVULN_AFTER_HIT
        return self.lives > 0

    def add_run_score(self, amount: int) -> None:
        """Add points to the current run only.

        Does NOT bank to lifetime or check unlocks — that happens at level end
        via bank_run(). This is why tier unlocks occur between levels, never
        mid-level.
        """
        self.points_current_run += amount

    def bank_run(self, bonus: int = 0) -> list[C.Tier]:
        """Bank current-run points (+ bonus) into lifetime; return newly-unlocked tiers.

        Resets the current-run counter. Updates permanent_tier to the highest
        unlocked tier. Called at level completion (with bonus) or game over
        (bonus 0).
        """
        before = self.points_lifetime
        self.points_lifetime += self.points_current_run + bonus
        self.points_current_run = 0

        order = list(C.Tier)
        newly_unlocked: list[C.Tier] = []
        for tier, (_dmg, unlock_cost, _color) in C.TIER_CONFIG.items():
            if unlock_cost == 0:
                continue
            if self.points_lifetime >= unlock_cost > before:
                newly_unlocked.append(tier)
                if order.index(tier) > order.index(self.permanent_tier):
                    self.permanent_tier = tier
        return newly_unlocked

    def activate_powerup(self) -> None:
        self.powerup_active = True
        self.powerup_time_remaining = C.POWERUP_DURATION_SECONDS
        self.powerup_shots_remaining = C.POWERUP_MAX_SHOTS

    def tick_powerup(self, dt: float) -> None:
        if not self.powerup_active:
            return
        self.powerup_time_remaining -= dt
        if self.powerup_time_remaining <= 0 or self.powerup_shots_remaining <= 0:
            self.powerup_active = False
            self.powerup_time_remaining = 0.0
            self.powerup_shots_remaining = 0

    def draw(self, screen: pygame.Surface) -> None:
        """Render the player ship."""
        # Flicker during invulnerability
        if self.invuln_time > 0 and int(self.invuln_time * 10) % 2 == 0:
            return
        sprite = sprites.player_sprite(self.effective_tier, powerup=self.powerup_active)
        rect = sprite.get_rect(center=(int(self.x), int(self.y)))
        screen.blit(sprite, rect)
