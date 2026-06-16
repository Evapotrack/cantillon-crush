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

# Sprite dimensions (sized for the 1280x720 play area)
PLAYER_W = 48
PLAYER_H = 48
ENEMY_W = 36
ENEMY_H = 36
BANKER_W = 96
BANKER_H = 72
PROJECTILE_W = 12
PROJECTILE_H = 20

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


def player_sprite(tier: C.Tier, powerup: bool = False) -> pygame.Surface:
    """Return the player ship sprite for the given tier.

    Seashells tier is a recognizable cowrie shell. Higher tiers are ship-shaped.
    Laser-eye Satoshi tier glows RED (permanent). When `powerup` is True (the
    temporary orange-laser treat), it glows ORANGE instead.
    """
    key = f"player_{tier.value}_{powerup}"
    if key in _SPRITE_CACHE:
        return _SPRITE_CACHE[key]

    surf = _new_surface(PLAYER_W, PLAYER_H)
    _, _, color = C.TIER_CONFIG[tier]
    w, h = PLAYER_W, PLAYER_H
    cx = w // 2

    if tier == C.Tier.SEASHELLS:
        # Cowrie shell — recognizable: a pale egg-shaped dome with a long
        # toothed central slit (the cowrie's defining feature).
        cream = (248, 236, 205)
        cream_dark = (210, 188, 150)
        spot = (190, 160, 120)
        slit = (90, 70, 55)
        # Body — vertical egg shape, wider at the bottom
        body = pygame.Rect(6, 4, w - 12, h - 8)
        pygame.draw.ellipse(surf, cream, body)
        # Dome shading along the top half
        pygame.draw.ellipse(surf, cream_dark, (8, 5, w - 16, (h - 8) // 2), 0)
        pygame.draw.ellipse(surf, cream, (8, 5, w - 16, (h - 8) // 2 - 2), 0)
        # Speckle spots (cowries are mottled)
        for sx, sy in ((cx - 8, 14), (cx + 7, 18), (cx - 5, 28), (cx + 9, 30)):
            pygame.draw.circle(surf, spot, (sx, sy), 2)
        # Long central slit running down the shell
        slit_top = 10
        slit_bottom = h - 10
        pygame.draw.line(surf, slit, (cx, slit_top), (cx, slit_bottom), 3)
        # Teeth along both sides of the slit (the serrated lip)
        for ty in range(slit_top + 3, slit_bottom - 2, 4):
            pygame.draw.line(surf, slit, (cx - 4, ty), (cx - 1, ty), 2)
            pygame.draw.line(surf, slit, (cx + 1, ty), (cx + 4, ty), 2)
        # Outline
        pygame.draw.ellipse(surf, cream_dark, body, 2)
        _SPRITE_CACHE[key] = surf
        return surf

    # Laser-eye Satoshi: a black hooded figure with Twitter-style laser eyes.
    # Eyes/beams glow RED (permanent tier) or ORANGE (temporary power-up).
    if tier == C.Tier.SATOSHI_LASER:
        laser = C.BITCOIN_ORANGE if powerup else C.LASER_RED
        hood = (26, 26, 32)
        hood_shadow = (12, 12, 16)
        # Shoulders / cloak
        pygame.draw.ellipse(surf, hood, (3, h - 24, w - 6, 22))
        # Hooded head
        pygame.draw.ellipse(surf, hood, (cx - 16, 5, 32, 34))
        # Face shadow inside the hood
        pygame.draw.ellipse(surf, hood_shadow, (cx - 9, 15, 18, 21))
        # Two glowing laser eyes + upward beams (firing direction)
        for ex in (cx - 5, cx + 5):
            pygame.draw.line(surf, laser, (ex, 23), (ex, 0), 2)          # beam up
            pygame.draw.circle(surf, laser, (ex, 23), 3)                 # eye glow
            pygame.draw.circle(surf, (255, 255, 255), (ex, 23), 1)       # hot core
        _SPRITE_CACHE[key] = surf
        return surf

    # Silver / Gold / Bitcoin: ship-shape (triangle) with tier color
    points = [(cx, 6), (6, h - 6), (w - 6, h - 6)]
    pygame.draw.polygon(surf, color, points)
    cockpit_color = tuple(max(0, c - 60) for c in color[:3])
    inner = [(cx, 14), (14, h - 12), (w - 14, h - 12)]
    pygame.draw.polygon(surf, cockpit_color, inner)

    label = {
        C.Tier.SILVER: "Ag",
        C.Tier.GOLD: "Au",
        C.Tier.BITCOIN: "B",
    }[tier]
    _draw_letter(surf, label, C.WHITE, (cx, h - 18), size=16)

    _SPRITE_CACHE[key] = surf
    return surf


def projectile_sprite(tier: C.Tier, powerup: bool = False) -> pygame.Surface:
    """Return the ammo sprite for a tier.

    Each currency fires distinct ammo:
      - Seashells     : a small cowrie shell
      - Silver        : a silver coin
      - Gold          : a gold coin
      - Bitcoin       : an orange Bitcoin coin
      - Satoshi (red) : a thin RED straight beam (permanent tier, normal damage)
      - power-up      : a wide ORANGE beam (temporary insta-kill treat)
    """
    key = f"proj_{tier.value}_{powerup}"
    if key in _SPRITE_CACHE:
        return _SPRITE_CACHE[key]

    surf = _new_surface(PROJECTILE_W, PROJECTILE_H)
    w, h = PROJECTILE_W, PROJECTILE_H
    cx = w // 2
    cy = h // 2

    if powerup:
        # Orange insta-kill beam — wide, white-hot core
        pygame.draw.rect(surf, C.BITCOIN_ORANGE, (0, 0, w, h))
        pygame.draw.rect(surf, (255, 240, 180), (cx - 2, 0, 4, h))
    elif tier == C.Tier.SATOSHI_LASER:
        # Permanent red straight beam — thinner than the orange power-up
        pygame.draw.rect(surf, C.LASER_RED, (cx - 3, 0, 6, h))
        pygame.draw.rect(surf, (255, 190, 190), (cx - 1, 0, 2, h))
    elif tier == C.Tier.SEASHELLS:
        # Mini cowrie shell
        cream = (248, 236, 205)
        slit = (120, 95, 70)
        pygame.draw.ellipse(surf, cream, (1, 2, w - 2, h - 4))
        pygame.draw.line(surf, slit, (cx, 5), (cx, h - 5), 1)
    elif tier == C.Tier.SILVER:
        pygame.draw.circle(surf, C.SILVER_GRAY, (cx, cy), 5)
        pygame.draw.circle(surf, (240, 240, 240), (cx - 1, cy - 1), 2)
    elif tier == C.Tier.GOLD:
        pygame.draw.circle(surf, C.GOLD_YELLOW, (cx, cy), 5)
        pygame.draw.circle(surf, (255, 250, 205), (cx - 1, cy - 1), 2)
    elif tier == C.Tier.BITCOIN:
        pygame.draw.circle(surf, C.BITCOIN_ORANGE, (cx, cy), 6)
        _draw_letter(surf, "B", C.WHITE, (cx, cy), size=11)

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
        # Dark green rectangle with $
        body_color = C.BITCOIN_ORANGE if orange_glow else (22, 78, 36)
        pygame.draw.rect(surf, body_color, (1, 4, ENEMY_W - 2, ENEMY_H - 8))
        pygame.draw.rect(surf, (12, 48, 22), (1, 4, ENEMY_W - 2, ENEMY_H - 8), 2)
        _draw_letter(surf, "$", (210, 235, 210), (ENEMY_W // 2, ENEMY_H // 2), size=18)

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
