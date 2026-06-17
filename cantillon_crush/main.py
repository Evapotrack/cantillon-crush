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
    """Open the game window and run the main loop.

    Architecture: the engine renders into a fixed BASE_WIDTH x BASE_HEIGHT
    offscreen surface (so all UI coordinates stay stable), then we
    scale-and-blit that surface to the actual window once per frame. This
    lets the window be any size (controlled by C.WINDOW_SCALE) without
    moving any layout code.

    Mouse events arriving from pygame are in WINDOW coordinates; we
    translate them to BASE coordinates before forwarding to the engine
    so click handlers see consistent positions regardless of scale.
    """
    pygame.init()
    pygame.display.set_caption(C.WINDOW_TITLE)

    window = pygame.display.set_mode((C.WINDOW_WIDTH, C.WINDOW_HEIGHT))
    render_target = pygame.Surface((C.BASE_WIDTH, C.BASE_HEIGHT))
    engine = GameEngine(render_target)

    scale_x = C.BASE_WIDTH / C.WINDOW_WIDTH
    scale_y = C.BASE_HEIGHT / C.WINDOW_HEIGHT
    needs_scaling = (C.WINDOW_SCALE != 1.0)

    def translate_mouse(ev: pygame.event.Event) -> pygame.event.Event:
        """Rewrite a mouse-event's pos from window coords to base coords."""
        if not needs_scaling:
            return ev
        if ev.type not in (pygame.MOUSEBUTTONDOWN, pygame.MOUSEBUTTONUP,
                           pygame.MOUSEMOTION):
            return ev
        x, y = ev.pos
        new_pos = (int(x * scale_x), int(y * scale_y))
        # Cheapest reliable translation: synthesize a fresh event with the
        # rewritten pos but every other field copied through.
        attrs = {k: v for k, v in ev.__dict__.items() if k != "pos"}
        attrs["pos"] = new_pos
        return pygame.event.Event(ev.type, attrs)

    running = True
    while running:
        dt = engine.clock.tick(C.FPS) / 1000.0

        for event in pygame.event.get():
            event = translate_mouse(event)
            if not engine.handle_event(event):
                running = False
                break

        if not running:
            break

        engine.process_continuous_input()
        engine.update(dt)
        engine.draw()

        # Composite to the window: scale-blit if WINDOW_SCALE != 1.0,
        # otherwise direct blit.
        if needs_scaling:
            pygame.transform.scale(render_target,
                                   (C.WINDOW_WIDTH, C.WINDOW_HEIGHT),
                                   window)
        else:
            window.blit(render_target, (0, 0))
        pygame.display.flip()

    pygame.quit()
    return 0


if __name__ == "__main__":
    sys.exit(main())
