"""Main game loop — stub.

Wire up player + enemies + bankers + level config. Currently empty; main.py
calls this once the menu/login flow is implemented in ui.py.
"""

from __future__ import annotations

from cantillon_crush import constants as C
from cantillon_crush.player import Player


class Game:
    """Main game state container."""

    def __init__(self, player: Player) -> None:
        self.player = player
        self.current_level: int = 1
        self.running: bool = True

    def update(self, dt: float) -> None:
        """Per-tick update. TODO: implement enemy spawn, collision, win-check."""
        self.player.tick_powerup(dt)

    def draw(self, screen) -> None:
        """Per-tick draw. TODO: implement sprites + HUD."""
        screen.fill(C.BLACK)
