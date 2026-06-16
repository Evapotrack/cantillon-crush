"""Entry point for Cantillon Crush.

Run with: python -m cantillon_crush
Or after install: cantillon-crush
"""

from __future__ import annotations

import sys

import pygame

from cantillon_crush import constants as C
from cantillon_crush.game import GameEngine


def main() -> int:
    """Open the game window and run the main loop."""
    pygame.init()
    pygame.display.set_caption(C.WINDOW_TITLE)

    screen = pygame.display.set_mode((C.WINDOW_WIDTH, C.WINDOW_HEIGHT))
    engine = GameEngine(screen)

    running = True
    while running:
        dt = engine.clock.tick(C.FPS) / 1000.0  # seconds elapsed since last frame

        for event in pygame.event.get():
            if not engine.handle_event(event):
                running = False
                break

        if not running:
            break

        engine.process_continuous_input()
        engine.update(dt)
        engine.draw()
        pygame.display.flip()

    pygame.quit()
    return 0


if __name__ == "__main__":
    sys.exit(main())
