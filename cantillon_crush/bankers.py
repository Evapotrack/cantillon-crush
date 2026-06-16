"""Caricature central-banker bosses.

No real names; archetype only. Each banker moves left/right at top of screen,
firing evil dollars in patterns that scale with level difficulty.
"""

from __future__ import annotations

from dataclasses import dataclass

from cantillon_crush import constants as C


@dataclass
class Banker:
    """Boss enemy at top of screen.

    Attributes:
        archetype: which caricature
        x: horizontal position
        direction: 1 for right, -1 for left
        speed: movement speed (pixels/sec)
        fire_rate: shots-per-second of evil dollars
        theme_color: accent color for this banker
        primary_enemy: which enemy type they primarily spawn
        time_since_last_shot: cooldown tracker
    """

    archetype: C.BankerArchetype
    x: float = 0.0
    direction: int = 1
    speed: float = 0.0
    fire_rate: float = 0.0
    theme_color: tuple[int, int, int] = (255, 255, 255)
    primary_enemy: C.EnemyType = C.EnemyType.DOLLAR_BILL
    time_since_last_shot: float = 0.0

    def __post_init__(self) -> None:
        speed, fire_rate, color, primary = C.BANKER_CONFIG[self.archetype]
        self.speed = speed
        self.fire_rate = fire_rate
        self.theme_color = color
        self.primary_enemy = primary

    def update(self, dt: float, screen_width: int) -> None:
        """Move banker left/right; bounce off edges."""
        self.x += self.direction * self.speed * dt
        if self.x <= 0:
            self.direction = 1
            self.x = 0
        elif self.x >= screen_width:
            self.direction = -1
            self.x = screen_width
        self.time_since_last_shot += dt

    def try_fire(self) -> bool:
        """Return True if banker should fire on this tick."""
        cooldown = 1.0 / self.fire_rate if self.fire_rate > 0 else float("inf")
        if self.time_since_last_shot >= cooldown:
            self.time_since_last_shot = 0
            return True
        return False
