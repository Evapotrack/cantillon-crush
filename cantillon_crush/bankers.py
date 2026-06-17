"""Caricature central-banker bosses."""

from __future__ import annotations

import random
from dataclasses import dataclass

import pygame

from cantillon_crush import constants as C
from cantillon_crush import sprites


@dataclass
class Banker:
    """Boss at top of screen. Moves left/right, fires evil dollars, sometimes says satirical things."""

    archetype: C.BankerArchetype
    x: float = 0.0
    y: float = 30.0
    direction: int = 1
    speed: float = 0.0
    fire_rate: float = 0.0
    theme_color: tuple = (255, 255, 255)
    primary_enemy: C.EnemyType = C.EnemyType.DOLLAR_BILL
    time_since_last_shot: float = 0.0
    level_difficulty_multiplier: float = 1.0
    firing_pause_timer: float = 0.0   # Quantum Bomb freezes the banker's fire
    # Speech bubble state
    current_speech: str = ""
    speech_time_remaining: float = 0.0
    speech_cooldown: float = 0.0
    # Brief white-flash timer triggered by player projectile hits. Bankers
    # award Energy per hit but never die (added 2026-06-17 v0.13.1).
    hit_flash: float = 0.0

    def __post_init__(self) -> None:
        speed, fire_rate, color, primary = C.BANKER_CONFIG[self.archetype]
        self.speed = speed
        self.fire_rate = fire_rate
        self.theme_color = color
        self.primary_enemy = primary

    def update(self, dt: float, screen_width: int) -> None:
        self.x += self.direction * self.speed * dt * self.level_difficulty_multiplier
        if self.x <= sprites.BANKER_W // 2:
            self.direction = 1
            self.x = sprites.BANKER_W // 2
        elif self.x >= screen_width - sprites.BANKER_W // 2:
            self.direction = -1
            self.x = screen_width - sprites.BANKER_W // 2
        self.time_since_last_shot += dt
        if self.firing_pause_timer > 0:
            self.firing_pause_timer -= dt
        # Tick speech bubble down
        if self.speech_time_remaining > 0:
            self.speech_time_remaining -= dt
            if self.speech_time_remaining <= 0:
                self.current_speech = ""
        if self.speech_cooldown > 0:
            self.speech_cooldown -= dt
        if self.hit_flash > 0:
            self.hit_flash = max(0.0, self.hit_flash - dt)

    def get_rect(self) -> pygame.Rect:
        """Collision rect — slightly narrower than the sprite to feel fair."""
        return pygame.Rect(
            int(self.x) - sprites.BANKER_W // 2 + 6,
            int(self.y) - sprites.BANKER_H // 2 + 4,
            sprites.BANKER_W - 12,
            sprites.BANKER_H - 8,
        )

    def on_hit(self) -> None:
        """Player projectile hit registered — flash white briefly. Bankers
        never die; they just keep getting struck for Energy rewards."""
        self.hit_flash = 0.15

    def try_fire(self) -> bool:
        if self.firing_pause_timer > 0:  # frozen by a Quantum Bomb
            return False
        cooldown = 1.0 / (self.fire_rate * self.level_difficulty_multiplier) if self.fire_rate > 0 else float("inf")
        if self.time_since_last_shot >= cooldown:
            self.time_since_last_shot = 0
            # While firing, sometimes say a phrase
            self.maybe_say_phrase()
            return True
        return False

    def maybe_say_phrase(self) -> None:
        """When firing, occasionally trigger a brief speech bubble."""
        if self.speech_cooldown > 0 or self.current_speech:
            return
        if random.random() >= C.BANKER_SPEECH_PROBABILITY:
            return
        phrases = C.BANKER_PHRASES.get(self.archetype, ())
        if not phrases:
            return
        self.current_speech = random.choice(phrases)
        self.speech_time_remaining = C.BANKER_SPEECH_DURATION
        self.speech_cooldown = C.BANKER_SPEECH_COOLDOWN

    def pick_enemy_type(self) -> C.EnemyType:
        """Choose what to fire. Globalist banker spawns mixed types."""
        if self.archetype == C.BankerArchetype.GLOBALIST:
            return random.choice(list(C.EnemyType))
        # 80% primary, 20% other
        if random.random() < 0.8:
            return self.primary_enemy
        return random.choice(list(C.EnemyType))

    def draw(self, screen: pygame.Surface) -> None:
        sprite = sprites.banker_sprite(self.archetype)
        rect = sprite.get_rect(center=(int(self.x), int(self.y)))
        screen.blit(sprite, rect)
        # White flash overlay when recently hit by a player projectile.
        if self.hit_flash > 0:
            alpha = int(180 * (self.hit_flash / 0.15))
            flash = pygame.Surface(sprite.get_size(), pygame.SRCALPHA)
            flash.fill((255, 255, 255, alpha))
            screen.blit(flash, rect, special_flags=pygame.BLEND_RGBA_ADD)
