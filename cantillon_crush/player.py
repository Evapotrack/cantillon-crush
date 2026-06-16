"""Player ship + currency-ladder progression.

Economy:
  - You always EARN the currency of your highest-unlocked tier (permanent_tier),
    1 coin per enemy killed, banked at level completion.
  - Each tier is unlocked by spending the PREVIOUS currency: Silver costs cowrie
    shells, Gold costs silver, Bitcoin costs gold, Laser Eyes costs bitcoin.
  - You may EQUIP a lower tier (selected_tier) for a self-imposed challenge; it
    is less powerful, but you still earn the latest currency toward the next
    unlock.
  - The temporary orange power-up (rare glowing dollar) overrides damage with an
    insta-kill while active.
"""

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
    pierces_remaining: int = 1
    is_powerup: bool = False    # True = temporary orange insta-kill beam

    def update(self, dt: float) -> None:
        self.y -= self.speed * dt

    def is_offscreen(self) -> bool:
        return self.y < -20


_TIER_ORDER = list(C.Tier)


@dataclass
class Player:
    """The player ship + economy state."""

    x: float = C.BASE_WIDTH / 2
    y: float = C.BASE_HEIGHT - 60
    permanent_tier: C.Tier = C.Tier.SEASHELLS   # highest unlocked = currency you earn
    selected_tier: C.Tier = C.Tier.SEASHELLS    # currently equipped (may be lower)
    balance: int = 0                            # coins of permanent_tier toward next unlock
    run_coins: int = 0                          # coins earned this run (banked at level end)
    energy_total: int = 0                       # lifetime Energy points (for skins)
    skin: str = ""                              # equipped cosmetic skin key ("" = tier sprite)
    lives: int = field(default_factory=lambda: C.PLAYER_START_LIVES)
    powerup_active: bool = False
    powerup_time_remaining: float = 0.0
    powerup_shots_remaining: int = 0
    shot_cooldown: float = 0.0
    invuln_time: float = 0.0
    move_left: bool = False
    move_right: bool = False

    # ─── Tier / economy queries ──────────────────────────────────────────

    def next_unlock_tier(self) -> C.Tier | None:
        """The next tier to unlock (one above permanent_tier), or None if maxed."""
        idx = _TIER_ORDER.index(self.permanent_tier)
        if idx + 1 < len(_TIER_ORDER):
            return _TIER_ORDER[idx + 1]
        return None

    def next_unlock_cost(self) -> int | None:
        nxt = self.next_unlock_tier()
        if nxt is None:
            return None
        return C.TIER_CONFIG[nxt][1]

    def unlocked_tiers(self) -> list[C.Tier]:
        """All tiers from Seashells up to and including permanent_tier."""
        idx = _TIER_ORDER.index(self.permanent_tier)
        return _TIER_ORDER[: idx + 1]

    # ─── Combat queries ──────────────────────────────────────────────────

    @property
    def effective_tier(self) -> C.Tier:
        """Tier used for the SHIP sprite (power-up shows the laser-eyes form)."""
        if self.powerup_active:
            return C.Tier.SATOSHI_LASER
        return self.selected_tier

    @property
    def damage_per_shot(self) -> int:
        if self.powerup_active:
            return C.POWERUP_DAMAGE
        return C.TIER_CONFIG[self.selected_tier][0]

    @property
    def is_invulnerable(self) -> bool:
        return self.invuln_time > 0

    def get_rect(self) -> pygame.Rect:
        sprite = sprites.player_sprite(self.effective_tier)
        return sprite.get_rect(center=(int(self.x), int(self.y)))

    # ─── Per-frame update ────────────────────────────────────────────────

    def update(self, dt: float, screen_width: int) -> None:
        if self.move_left:
            self.x -= C.PLAYER_SPEED * dt
        if self.move_right:
            self.x += C.PLAYER_SPEED * dt
        half = sprites.PLAYER_W // 2
        self.x = max(half, min(screen_width - half, self.x))
        self.shot_cooldown = max(0.0, self.shot_cooldown - dt)
        self.invuln_time = max(0.0, self.invuln_time - dt)
        self.tick_powerup(dt)

    def can_shoot(self) -> bool:
        if self.powerup_active:
            return self.shot_cooldown <= 0 and self.powerup_shots_remaining > 0
        return self.shot_cooldown <= 0

    def shoot(self) -> list[Projectile]:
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
        if self.is_invulnerable:
            return True
        self.lives -= 1
        self.invuln_time = C.PLAYER_INVULN_AFTER_HIT
        return self.lives > 0

    # ─── Earning / banking ───────────────────────────────────────────────

    def add_run_coins(self, amount: int = 1) -> None:
        """Earn coins of the current currency this run (banked at level end)."""
        self.run_coins += amount

    def bank_run(self, bonus: int = 0) -> tuple[C.Tier | None, list[str]]:
        """Bank this run's coins (+bonus). Returns (unlocked_tier, newly_unlocked_skins).

        Coins feed two meters: the spendable tier-ladder balance (spent to unlock
        the next currency) and the monotonic Energy total (unlocks skins).
        """
        earned = self.run_coins + bonus
        self.run_coins = 0
        before_energy = self.energy_total
        self.energy_total += earned
        self.balance += earned

        unlocked_tier: C.Tier | None = None
        nxt = self.next_unlock_tier()
        cost = self.next_unlock_cost()
        if nxt is not None and cost is not None and self.balance >= cost:
            self.permanent_tier = nxt
            self.balance = 0
            unlocked_tier = nxt

        before_skins = set(C.unlocked_skins(before_energy))
        newly_skins = [k for k in C.unlocked_skins(self.energy_total) if k not in before_skins]
        return unlocked_tier, newly_skins

    # ─── Power-up ────────────────────────────────────────────────────────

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

    # ─── Draw ────────────────────────────────────────────────────────────

    def draw(self, screen: pygame.Surface) -> None:
        if self.invuln_time > 0 and int(self.invuln_time * 10) % 2 == 0:
            return
        if self.powerup_active:
            sprite = sprites.player_sprite(C.Tier.SATOSHI_LASER, powerup=True)
        elif self.skin:
            sprite = sprites.skin_sprite(self.skin)
        else:
            sprite = sprites.player_sprite(self.effective_tier)
        rect = sprite.get_rect(center=(int(self.x), int(self.y)))
        screen.blit(sprite, rect)
