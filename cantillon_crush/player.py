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
    # Stink'n Candle special-ammo flag (v0.13.75): when True, the projectile
    # is drawn as an oversized purple fireball instead of the tier sprite
    # and uses STINKN_AMMO_DAMAGE for its impact calc.
    stinkn: bool = False
    # Spin state for the Stink'n purple fireball (v0.13.79). `spin` is in
    # degrees/sec; alternating shots get opposite signs so the stream of
    # fireballs visibly counter-rotates. `angle` is ticked each frame.
    spin: float = 0.0
    angle: float = 0.0
    # Attachment radiator state — the projectile periodically emits sparks
    # (cannabis leaves, energy swords, etc.) while in flight.
    attachment: str = ""        # attachment key ("" = none)
    emit_timer: float = 0.0     # accumulator used by the game engine

    def update(self, dt: float) -> None:
        self.y -= self.speed * dt
        if self.spin:
            self.angle = (self.angle + self.spin * dt) % 360.0

    def is_offscreen(self) -> bool:
        return self.y < -20


@dataclass
class AttachmentSpark:
    """A single radiating spark spawned off a projectile in flight."""

    x: float
    y: float
    vx: float
    vy: float
    attachment: str
    damage: int                 # 0.5 / 0.75 / 1.0 * player.damage_per_shot at spawn
    lifetime: float
    angle: float = 0.0          # rotation in degrees, ticked each frame
    spin: float = 0.0           # degrees per second

    def update(self, dt: float) -> None:
        self.x += self.vx * dt
        self.y += self.vy * dt
        self.lifetime -= dt
        self.angle = (self.angle + self.spin * dt) % 360.0

    def is_expired(self, screen_w: int, screen_h: int) -> bool:
        return (self.lifetime <= 0 or
                self.x < -40 or self.x > screen_w + 40 or
                self.y < -40 or self.y > screen_h + 40)


_TIER_ORDER = list(C.Tier)


@dataclass
class Player:
    """The player ship + Energy economy state.

    Energy is the single progression currency. `energy_current` is a spendable
    wallet (spent to unlock ammo tiers + buy skins); `energy_lifetime` only ever
    increases and drives milestones. Unlocking a tier also unlocks its block of
    levels (see constants.LEVEL_TIER_BLOCKS).
    """

    x: float = C.BASE_WIDTH / 2
    y: float = C.BASE_HEIGHT - 60
    permanent_tier: C.Tier = C.Tier.SEASHELLS   # highest unlocked tier (gates ammo + levels)
    selected_tier: C.Tier = C.Tier.SEASHELLS    # currently equipped (may be lower)
    energy_current: int = 0                     # spendable Energy wallet
    energy_lifetime: int = 0                     # lifetime Energy earned (milestones)
    run_energy: int = 0                          # Energy earned this run (banked at level end)
    owned_skins: list = field(default_factory=list)  # purchased skin keys
    skin: str = ""                              # equipped cosmetic skin key ("" = tier sprite)
    owned_attachments: list = field(default_factory=list)  # purchased attachment keys
    attachment: str = ""                        # equipped attachment ("" = none)
    lives: int = field(default_factory=lambda: C.PLAYER_START_LIVES)
    powerup_active: bool = False
    powerup_time_remaining: float = 0.0
    powerup_shots_remaining: int = 0
    shot_cooldown: float = 0.0
    invuln_time: float = 0.0
    move_left: bool = False
    move_right: bool = False
    # Per-level overrides set by start_level so the Laser block (L15-L17)
    # can clamp pierce + invuln below their defaults.
    max_laser_pierce: int = field(default_factory=lambda: C.LASER_PIERCE_MAX)
    invuln_after_hit: float = field(default_factory=lambda: C.PLAYER_INVULN_AFTER_HIT)
    # v0.13.75: Stink'n Candle special-ammo toggle. Only meaningful once
    # the SECRET_SKIN_KEY is in owned_skins; otherwise stays False.
    stinkn_ammo_selected: bool = False
    # v0.13.79: flips each Stink'n purple shot so consecutive fireballs
    # counter-rotate.
    _stinkn_spin_sign: int = 1

    # ─── Tier / economy queries ──────────────────────────────────────────

    def next_unlock_tier(self) -> C.Tier | None:
        """The next tier to unlock (one above permanent_tier), or None if maxed."""
        return C.next_tier(self.permanent_tier)

    def next_unlock_cost(self) -> int | None:
        """Energy cost to unlock the next tier, or None if maxed."""
        nxt = self.next_unlock_tier()
        if nxt is None:
            return None
        return C.TIER_ENERGY_COST[nxt]

    def can_unlock_next_tier(self) -> bool:
        cost = self.next_unlock_cost()
        return cost is not None and self.energy_current >= cost

    def unlock_next_tier(self) -> C.Tier | None:
        """Spend Energy to unlock the next tier (and its level block). Returns it."""
        if not self.can_unlock_next_tier():
            return None
        nxt = self.next_unlock_tier()
        self.energy_current -= C.TIER_ENERGY_COST[nxt]
        self.permanent_tier = nxt
        return nxt

    def unlocked_tiers(self) -> list[C.Tier]:
        """All tiers from Seashells up to and including permanent_tier."""
        idx = _TIER_ORDER.index(self.permanent_tier)
        return _TIER_ORDER[: idx + 1]

    # ─── Skins (bought with Energy) ──────────────────────────────────────

    def can_buy_skin(self, skin_key: str) -> bool:
        if skin_key in self.owned_skins:
            return False
        if self.energy_current < C.SKIN_COST.get(skin_key, 1 << 60):
            return False
        if skin_key == C.MEWTWO_KEY:
            return all(k in self.owned_skins for k in C.SKIN_KEYS if k != C.MEWTWO_KEY)
        return True

    def buy_skin(self, skin_key: str) -> bool:
        """Spend Energy to buy a skin. Returns True on success."""
        if not self.can_buy_skin(skin_key):
            return False
        self.energy_current -= C.SKIN_COST[skin_key]
        self.owned_skins.append(skin_key)
        return True

    # ─── Attachments (radiating sparks bought with Energy) ──────────────

    def can_buy_attachment(self, key: str) -> bool:
        if key in self.owned_attachments:
            return False
        cost = C.ATTACHMENT_COST.get(key)
        if cost is None:
            return False
        return self.energy_current >= cost

    def buy_attachment(self, key: str) -> bool:
        if not self.can_buy_attachment(key):
            return False
        self.energy_current -= C.ATTACHMENT_COST[key]
        self.owned_attachments.append(key)
        return True

    def equip_attachment(self, key: str) -> bool:
        """Equip an owned attachment, or '' to remove. Returns True on success."""
        if key and key not in self.owned_attachments:
            return False
        self.attachment = key
        return True

    def attachment_spark_damage(self) -> int:
        """Damage a single radiated spark deals. 0 when no attachment equipped."""
        if not self.attachment:
            return 0
        mult = C.ATTACHMENT_DAMAGE_MULT.get(self.attachment, 0.0)
        return max(1, int(round(mult * self.damage_per_shot)))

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
        if self.stinkn_ammo_selected:
            return C.STINKN_AMMO_DAMAGE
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
                attachment=self.attachment,
            )
            self.powerup_shots_remaining -= 1
        else:
            tier = self.selected_tier
            pierces = self.max_laser_pierce if tier == C.Tier.SATOSHI_LASER else 1
            spin = 0.0
            if self.stinkn_ammo_selected:
                # Alternate spin direction each shot (v0.13.79).
                spin = self._stinkn_spin_sign * C.STINKN_AMMO_SPIN_SPEED
                self._stinkn_spin_sign *= -1
            proj = Projectile(x=self.x, y=self.y - 20, tier=tier,
                              pierces_remaining=pierces,
                              stinkn=self.stinkn_ammo_selected, spin=spin,
                              attachment=self.attachment)
        return [proj]

    def gain_life(self) -> bool:
        """Grant +1 life (Coldcard hardware-wallet pickup, v0.13.74), capped
        at C.PLAYER_MAX_LIVES total (v0.13.77). Returns True if a life was
        actually added, False if already at the cap."""
        if self.lives >= C.PLAYER_MAX_LIVES:
            return False
        self.lives += 1
        return True

    def take_hit(self) -> bool:
        if self.is_invulnerable:
            return True
        self.lives -= 1
        self.invuln_time = self.invuln_after_hit
        # Damage cancels the orange-laser power-up immediately (user request
        # 2026-06-17 v0.13.4) — the power-up is a treat, not a damage shield.
        if self.powerup_active:
            self.powerup_active = False
            self.powerup_time_remaining = 0.0
            self.powerup_shots_remaining = 0
        return self.lives > 0

    # ─── Earning / banking ───────────────────────────────────────────────

    def add_run_energy(self, amount: int = 1) -> None:
        """Earn Energy this run (banked at level end). Caller passes scaled amount."""
        self.run_energy += amount

    def bank_run(self, bonus: int = 0) -> int:
        """Bank this run's Energy (+bonus) into both meters. Returns Energy earned.

        Earned Energy feeds the spendable wallet (energy_current) and the
        monotonic lifetime total (energy_lifetime, for milestones). Unlocking
        tiers / buying skins are now explicit spends, not automatic.
        """
        earned = self.run_energy + bonus
        self.run_energy = 0
        self.energy_current += earned
        self.energy_lifetime += earned
        return earned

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
