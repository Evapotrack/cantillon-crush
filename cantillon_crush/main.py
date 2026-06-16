"""Entry point for Cantillon Crush.

Currently a minimal stub: opens a window, shows the title, waits for keypress to quit.

Next iterations: wire up profile login (ui.py), main menu, game loop (game.py).
"""

from __future__ import annotations

import sys

import pygame

from cantillon_crush import constants as C


def main() -> int:
    """Open the game window and run the (currently stub) main loop."""
    pygame.init()
    pygame.display.set_caption(C.WINDOW_TITLE)

    screen = pygame.display.set_mode((C.WINDOW_WIDTH, C.WINDOW_HEIGHT))
    clock = pygame.time.Clock()

    # Use the default pygame font for the stub; later replace with pixel font
    font_title = pygame.font.SysFont("Courier", 64, bold=True)
    font_sub = pygame.font.SysFont("Courier", 20)

    title_surface = font_title.render("Cantillon Crush", True, C.BITCOIN_ORANGE)
    subtitle_surface = font_sub.render("v0.0.1 — scaffold; press any key to quit", True, C.WHITE)

    running = True
    while running:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            elif event.type == pygame.KEYDOWN:
                running = False

        screen.fill(C.BLACK)

        # Center the title text
        title_rect = title_surface.get_rect(
            center=(C.WINDOW_WIDTH // 2, C.WINDOW_HEIGHT // 2 - 40),
        )
        subtitle_rect = subtitle_surface.get_rect(
            center=(C.WINDOW_WIDTH // 2, C.WINDOW_HEIGHT // 2 + 40),
        )
        screen.blit(title_surface, title_rect)
        screen.blit(subtitle_surface, subtitle_rect)

        pygame.display.flip()
        clock.tick(C.FPS)

    pygame.quit()
    return 0


if __name__ == "__main__":
    sys.exit(main())
