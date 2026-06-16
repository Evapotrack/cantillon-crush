"""Procedural pixel-art sprite generation.

No external PNG files needed at runtime — all sprites are drawn on-the-fly
from Pygame primitives. This keeps the repo lightweight and avoids binary
asset management. Sprites are cached after first generation.

Style: 16-bit-ish pixel-art aesthetic. Simple shapes, limited palettes,
recognizable iconography. Functional, not beautiful.
"""

from __future__ import annotations

import math

import pygame

from cantillon_crush import constants as C

# Sprite dimensions
PLAYER_W = 32
PLAYER_H = 32
ENEMY_W = 24
ENEMY_H = 24
BANKER_W = 64
BANKER_H = 48
PROJECTILE_W = 8
PROJECTILE_H = 12

# Cache so we don't regenerate sprites every frame
_SPRITE_CACHE: dict[str, pygame.Surface] = {}


# ─────────────────────────────────────────────────────────────────────────────
# Helpers
# ─────────────────────────────────────────────────────────────────────────────


def _new_surface(w: int, h: int) -> pygame.Surface:
    """Return a new transparent surface."""
    surf = pygame.Surface((w, h), pygame.SRCALPHA)
    surf.fill((0, 0, 0, 0))
    return surf


def _draw_filled_circle(surf: pygame.Surface, color, center, radius: int) -> None:
    pygame.draw.circle(surf, color, center, radius)


def _draw_letter(
    surf: pygame.Surface,
    letter: str,
    color,
    center: tuple[int, int],
    size: int = 14,
) -> None:
    """Render a single letter centered at given point."""
    font = pygame.font.SysFont("Courier", size, bold=True)
    text = font.render(letter, True, color)
    rect = text.get_rect(center=center)
    surf.blit(text, rect)


# ─────────────────────────────────────────────────────────────────────────────
# Player sprites (one per tier)
# ─────────────────────────────────────────────────────────────────────────────


def player_sprite(tier: C.Tier) -> pygame.Surface:
    """Return a 32x32 player ship sprite for the given tier.

    Seashells tier is rendered as a cowrie shell (historically accurate — the
    cowrie was the canonical shell money in China, Africa, India for millennia).
    Higher tiers are ship-shaped with the tier's accent color.
    """
    key = f"player_{tier.value}"
    if key in _SPRITE_CACHE:
        return _SPRITE_CACHE[key]

    surf = _new_surface(PLAYER_W, PLAYER_H)
    _, _, color = C.TIER_CONFIG[tier]

    if tier == C.Tier.SEASHELLS:
        # Cowrie shell: oval body with central slit on the underside
        cowrie_cream = (245, 222, 179)        # cream/ivory
        cowrie_dark = (180, 140, 90)          # darker accent
        cowrie_slit = (110, 80, 50)           # underside slit (dark)
        # Oval body (egg shape)
        pygame.draw.ellipse(surf, cowrie_cream, (3, 5, PLAYER_W - 6, PLAYER_H - 10))
        # Top arc shading (gives 3D dome feel)
        pygame.draw.arc(surf, cowrie_dark, (3, 5, PLAYER_W - 6, PLAYER_H - 10),
                       0.4, 2.7, 2)
        # Central slit (the cowrie's distinctive feature)
        pygame.draw.line(surf, cowrie_slit,
                       (PLAYER_W // 2 - 6, PLAYER_H // 2 + 2),
                       (PLAYER_W // 2 + 6, PLAYER_H // 2 + 2), 2)
        # Tiny teeth-pattern dots on either side of slit (cowries have a serrated lip)
        for dx in (-5, -2, 2, 5):
            surf.set_at((PLAYER_W // 2 + dx, PLAYER_H // 2 + 4), cowrie_slit)
        _SPRITE_CACHE[key] = surf
        return surf

    # Higher tiers: ship-shape (triangle) with tier color
    points = [(PLAYER_W // 2, 4), (4, PLAYER_H - 4), (PLAYER_W - 4, PLAYER_H - 4)]
    pygame.draw.polygon(surf, color, points)
    cockpit_color = tuple(max(0, c - 60) for c in color[:3])
    inner = [
        (PLAYER_W // 2, 10),
        (10, PLAYER_H - 10),
        (PLAYER_W - 10, PLAYER_H - 10),
    ]
    pygame.draw.polygon(surf, cockpit_color, inner)

    label = {
        C.Tier.SILVER: "Ag",
        C.Tier.GOLD: "Au",
        C.Tier.BITCOIN: "₿",
        C.Tier.SATOSHI_LASER: "★",
    }[tier]
    _draw_letter(surf, label, C.WHITE, (PLAYER_W // 2, PLAYER_H - 14), size=12)

    # Laser-eye Satoshi: orange glow halo
    if tier == C.Tier.SATOSHI_LASER:
        for r in (PLAYER_W // 2 + 2, PLAYER_W // 2 + 4):
            pygame.draw.circle(
                surf, (*C.BITCOIN_ORANGE, 50), (PLAYER_W // 2, PLAYER_H // 2), r, 1
            )

    _SPRITE_CACHE[key] = surf
    return surf


def projectile_sprite(tier: C.Tier) -> pygame.Surface:
    """Return projectile sprite for tier (small upward streak)."""
    key = f"proj_{tier.value}"
    if key in _SPRITE_CACHE:
        return _SPRITE_CACHE[key]

    surf = _new_surface(PROJECTILE_W, PROJECTILE_H)
    _, _, color = C.TIER_CONFIG[tier]

    if tier == C.Tier.SATOSHI_LASER:
        # Wide orange laser beam
        pygame.draw.rect(surf, C.BITCOIN_ORANGE, (1, 0, PROJECTILE_W - 2, PROJECTILE_H))
        pygame.draw.rect(surf, (255, 255, 200), (3, 2, 2, PROJECTILE_H - 4))
    else:
        # Vertical streak with bright core
        pygame.draw.rect(surf, color, (2, 0, PROJECTILE_W - 4, PROJECTILE_H))
        pygame.draw.rect(surf, C.WHITE, (3, 2, 2, PROJECTILE_H - 4))

    _SPRITE_CACHE[key] = surf
    return surf


# ─────────────────────────────────────────────────────────────────────────────
# Enemy sprites
# ─────────────────────────────────────────────────────────────────────────────


def enemy_sprite(enemy_type: C.EnemyType, denomination: str = "$", orange_glow: bool = False) -> pygame.Surface:
    """Return enemy sprite. Orange-glow variant for power-up triggers."""
    key = f"enemy_{enemy_type.value}_{denomination}_{orange_glow}"
    if key in _SPRITE_CACHE:
        return _SPRITE_CACHE[key]

    surf = _new_surface(ENEMY_W, ENEMY_H)

    if enemy_type == C.EnemyType.DOLLAR_BILL:
        # Green rectangle with $
        body_color = C.BITCOIN_ORANGE if orange_glow else (60, 140, 60)
        pygame.draw.rect(surf, body_color, (1, 4, ENEMY_W - 2, ENEMY_H - 8))
        pygame.draw.rect(surf, (40, 100, 40), (1, 4, ENEMY_W - 2, ENEMY_H - 8), 1)
        _draw_letter(surf, "$", C.WHITE, (ENEMY_W // 2, ENEMY_H // 2), size=14)

    elif enemy_type == C.EnemyType.HYPERINFLATION_NOTE:
        # Red rectangle, larger appearance, denomination text
        body_color = C.BITCOIN_ORANGE if orange_glow else C.HYPERINFLATION_RED
        pygame.draw.rect(surf, body_color, (0, 2, ENEMY_W, ENEMY_H - 4))
        pygame.draw.rect(surf, (120, 20, 20), (0, 2, ENEMY_W, ENEMY_H - 4), 1)
        _draw_letter(surf, denomination[:3], C.WHITE, (ENEMY_W // 2, ENEMY_H // 2), size=8)

    elif enemy_type == C.EnemyType.CBDC_DRONE:
        # Blue diamond shape with circuit-pattern accent
        body_color = C.BITCOIN_ORANGE if orange_glow else C.CBDC_BLUE
        points = [
            (ENEMY_W // 2, 2),
            (ENEMY_W - 2, ENEMY_H // 2),
            (ENEMY_W // 2, ENEMY_H - 2),
            (2, ENEMY_H // 2),
        ]
        pygame.draw.polygon(surf, body_color, points)
        # Small circuit accent
        pygame.draw.line(surf, C.WHITE, (ENEMY_W // 2, ENEMY_H // 2 - 4), (ENEMY_W // 2, ENEMY_H // 2 + 4), 1)
        pygame.draw.line(surf, C.WHITE, (ENEMY_W // 2 - 4, ENEMY_H // 2), (ENEMY_W // 2 + 4, ENEMY_H // 2), 1)

    _SPRITE_CACHE[key] = surf
    return surf


# ─────────────────────────────────────────────────────────────────────────────
# Banker sprites (caricatures)
# ─────────────────────────────────────────────────────────────────────────────


def banker_sprite(archetype: C.BankerArchetype) -> pygame.Surface:
    """Return a 64x48 banker boss sprite."""
    key = f"banker_{archetype.value}"
    if key in _SPRITE_CACHE:
        return _SPRITE_CACHE[key]

    surf = _new_surface(BANKER_W, BANKER_H)
    _, _, theme_color, _ = C.BANKER_CONFIG[archetype]

    # Body: rectangular "suit"
    pygame.draw.rect(surf, theme_color, (8, 16, BANKER_W - 16, BANKER_H - 16))
    # Head: skin-tone circle
    _draw_filled_circle(surf, (240, 200, 170), (BANKER_W // 2, 14), 10)
    # Eyes
    pygame.draw.circle(surf, C.BLACK, (BANKER_W // 2 - 4, 13), 1)
    pygame.draw.circle(surf, C.BLACK, (BANKER_W // 2 + 4, 13), 1)

    # Money printer in hands (small rectangle below body)
    printer_color = (60, 60, 60)
    pygame.draw.rect(surf, printer_color, (BANKER_W // 2 - 8, BANKER_H - 8, 16, 6))

    # Archetype-specific accents
    if archetype == C.BankerArchetype.HELICOPTER:
        # Rotor on head
        pygame.draw.line(surf, C.BLACK, (BANKER_W // 2 - 14, 2), (BANKER_W // 2 + 14, 2), 2)
        pygame.draw.line(surf, C.BLACK, (BANKER_W // 2, 2), (BANKER_W // 2, 5), 2)
    elif archetype == C.BankerArchetype.TECH_CBDC:
        # Visor / glasses
        pygame.draw.rect(surf, (40, 100, 200), (BANKER_W // 2 - 7, 11, 14, 4))
    elif archetype == C.BankerArchetype.HYPERINFLATION_REGIME:
        # Sweat drop
        pygame.draw.circle(surf, (100, 150, 255), (BANKER_W // 2 + 8, 18), 2)
    elif archetype == C.BankerArchetype.OLD_FED:
        # White hair fringe
        pygame.draw.rect(surf, C.WHITE, (BANKER_W // 2 - 9, 7, 18, 3))
    elif archetype == C.BankerArchetype.GLOBALIST:
        # Gold watch / chain
        pygame.draw.rect(surf, C.GOLD_YELLOW, (BANKER_W // 2 - 4, 22, 8, 2))

    _SPRITE_CACHE[key] = surf
    return surf


def banker_projectile_sprite(enemy_type: C.EnemyType) -> pygame.Surface:
    """Banker's fired projectiles look the same as the enemy they spawn."""
    return enemy_sprite(enemy_type)


# ─────────────────────────────────────────────────────────────────────────────
# HUD elements
# ─────────────────────────────────────────────────────────────────────────────


def heart_sprite() -> pygame.Surface:
    """Lives indicator."""
    key = "heart"
    if key in _SPRITE_CACHE:
        return _SPRITE_CACHE[key]

    surf = _new_surface(16, 16)
    pygame.draw.circle(surf, (220, 50, 50), (5, 6), 4)
    pygame.draw.circle(surf, (220, 50, 50), (11, 6), 4)
    pygame.draw.polygon(surf, (220, 50, 50), [(2, 8), (14, 8), (8, 14)])

    _SPRITE_CACHE[key] = surf
    return surf


def background_surface(width: int, height: int, parallax_offset: float = 0.0) -> pygame.Surface:
    """Starfield background. Parallax can be added in future."""
    surf = pygame.Surface((width, height))
    surf.fill(C.BLACK)

    # Deterministic star positions (seed by pattern, not random)
    for i in range(80):
        x = (i * 37 + int(parallax_offset)) % width
        y = (i * 53) % height
        brightness = 100 + (i * 11) % 155
        surf.set_at((x, y), (brightness, brightness, brightness))

    return surf


def title_logo() -> pygame.Surface:
    """Splash-screen logo: 'Cantillon Crush' text.

    The surface is sized to fit the text exactly (plus a small margin) so the
    text is never clipped. The caller scales it to fit the screen.
    """
    key = "title_logo"
    if key in _SPRITE_CACHE:
        return _SPRITE_CACHE[key]

    font_big = pygame.font.SysFont("Courier", 56, bold=True)
    text = font_big.render("Cantillon Crush", True, C.BITCOIN_ORANGE)
    margin = 12
    surf = _new_surface(text.get_width() + margin * 2, text.get_height() + margin * 2)
    surf.blit(text, (margin, margin))

    _SPRITE_CACHE[key] = surf
    return surf


def speech_bubble(text: str, font: pygame.font.Font) -> pygame.Surface:
    """Render a cartoon-style speech bubble containing the given text.

    Bubble draws downward-pointing tail at lower-left so it sits ABOVE the banker.
    Not cached because text varies; small enough to redraw each frame.
    """
    text_surf = font.render(text, True, C.BLACK)
    padding = 8
    tail_height = 8
    bubble_w = text_surf.get_width() + padding * 2
    bubble_h = text_surf.get_height() + padding * 2 + tail_height

    surf = _new_surface(bubble_w, bubble_h)
    # Bubble body
    body_rect = pygame.Rect(0, 0, bubble_w, bubble_h - tail_height)
    pygame.draw.rect(surf, C.WHITE, body_rect, border_radius=8)
    pygame.draw.rect(surf, C.BLACK, body_rect, 2, border_radius=8)
    # Tail (small triangle pointing down)
    tail_x = bubble_w // 3
    tail_top_y = bubble_h - tail_height
    tail_points = [
        (tail_x, tail_top_y),
        (tail_x + 10, tail_top_y),
        (tail_x - 4, bubble_h),
    ]
    pygame.draw.polygon(surf, C.WHITE, tail_points)
    pygame.draw.line(surf, C.BLACK, tail_points[0], tail_points[2], 2)
    pygame.draw.line(surf, C.BLACK, tail_points[1], tail_points[2], 2)

    # Text
    surf.blit(text_surf, (padding, padding))
    return surf


def clear_cache() -> None:
    """Useful for hot-reload / testing."""
    _SPRITE_CACHE.clear()
