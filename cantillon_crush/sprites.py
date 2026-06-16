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


def enemy_sprite(enemy_type: C.EnemyType, denomination: str = "$",
                 orange_glow: bool = False, quantum_bomb: bool = False) -> pygame.Surface:
    """Return enemy sprite. Orange-glow = power-up; quantum_bomb = screen-clear special."""
    key = f"enemy_{enemy_type.value}_{denomination}_{orange_glow}_{quantum_bomb}"
    if key in _SPRITE_CACHE:
        return _SPRITE_CACHE[key]

    surf = _new_surface(ENEMY_W, ENEMY_H)

    # Quantum Bomb overrides the normal look: a glowing purple atom dollar
    if quantum_bomb:
        cx2, cy2 = ENEMY_W // 2, ENEMY_H // 2
        pygame.draw.circle(surf, (150, 70, 220), (cx2, cy2), ENEMY_W // 2 - 1)
        pygame.draw.circle(surf, (210, 160, 255), (cx2, cy2), ENEMY_W // 2 - 1, 2)
        # electron orbits
        pygame.draw.ellipse(surf, (230, 200, 255), (2, cy2 - 5, ENEMY_W - 4, 10), 1)
        pygame.draw.ellipse(surf, (230, 200, 255), (cx2 - 5, 2, 10, ENEMY_H - 4), 1)
        _draw_letter(surf, "$", C.WHITE, (cx2, cy2), size=12)
        _SPRITE_CACHE[key] = surf
        return surf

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

    elif enemy_type == C.EnemyType.STABLECOIN:
        # Teal pegged token with $1 (USDT-style)
        body_color = C.BITCOIN_ORANGE if orange_glow else (38, 160, 148)
        pygame.draw.circle(surf, body_color, (ENEMY_W // 2, ENEMY_H // 2), ENEMY_W // 2 - 2)
        pygame.draw.circle(surf, (18, 110, 100), (ENEMY_W // 2, ENEMY_H // 2), ENEMY_W // 2 - 2, 2)
        _draw_letter(surf, "$1", C.WHITE, (ENEMY_W // 2, ENEMY_H // 2), size=12)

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


def level_emblem(key: str, size: int = 40) -> pygame.Surface:
    """Return a simple illustrative emblem for a money-history era."""
    cache_key = f"emblem_{key}_{size}"
    if cache_key in _SPRITE_CACHE:
        return _SPRITE_CACHE[cache_key]

    s = size
    surf = _new_surface(s, s)
    cx = cy = s // 2

    def f(v):  # fraction of size -> int
        return int(v * s)

    if key == "barter":  # cow head
        pygame.draw.circle(surf, (150, 110, 75), (cx, cy + f(0.05)), f(0.30))
        pygame.draw.polygon(surf, (235, 220, 200), [(cx - f(0.30), cy - f(0.18)), (cx - f(0.10), cy - f(0.05)), (cx - f(0.34), cy - f(0.34))])
        pygame.draw.polygon(surf, (235, 220, 200), [(cx + f(0.30), cy - f(0.18)), (cx + f(0.10), cy - f(0.05)), (cx + f(0.34), cy - f(0.34))])
        pygame.draw.circle(surf, (20, 20, 20), (cx - f(0.10), cy), f(0.04))
        pygame.draw.circle(surf, (20, 20, 20), (cx + f(0.10), cy), f(0.04))
    elif key == "shells":  # cowrie
        pygame.draw.ellipse(surf, (248, 236, 205), (f(0.22), f(0.12), f(0.56), f(0.76)))
        pygame.draw.line(surf, (110, 85, 60), (cx, f(0.22)), (cx, f(0.78)), 2)
    elif key == "coins":  # stacked coin
        pygame.draw.circle(surf, C.GOLD_YELLOW, (cx, cy), f(0.32))
        pygame.draw.circle(surf, (200, 160, 30), (cx, cy), f(0.32), 2)
        _draw_letter(surf, "*", (120, 90, 10), (cx, cy), size=f(0.4))
    elif key == "rome":  # column
        pygame.draw.rect(surf, (210, 205, 190), (cx - f(0.10), f(0.20), f(0.20), f(0.56)))
        pygame.draw.rect(surf, (230, 225, 210), (cx - f(0.20), f(0.14), f(0.40), f(0.08)))
        pygame.draw.rect(surf, (230, 225, 210), (cx - f(0.20), f(0.74), f(0.40), f(0.08)))
    elif key == "paper":  # banknote with lines
        pygame.draw.rect(surf, (70, 130, 80), (f(0.16), f(0.30), f(0.68), f(0.40)))
        pygame.draw.rect(surf, (40, 90, 50), (f(0.16), f(0.30), f(0.68), f(0.40)), 2)
        for i in range(3):
            pygame.draw.line(surf, (200, 230, 200), (f(0.24), f(0.40) + i * f(0.08)), (f(0.76), f(0.40) + i * f(0.08)), 1)
    elif key == "goldbar":  # gold ingot trapezoid
        pygame.draw.polygon(surf, C.GOLD_YELLOW, [(f(0.22), f(0.62)), (f(0.78), f(0.62)), (f(0.70), f(0.40)), (f(0.30), f(0.40))])
        pygame.draw.polygon(surf, (200, 160, 30), [(f(0.22), f(0.62)), (f(0.78), f(0.62)), (f(0.70), f(0.40)), (f(0.30), f(0.40))], 2)
    elif key == "banknote":  # bill with $
        pygame.draw.rect(surf, (60, 120, 70), (f(0.14), f(0.28), f(0.72), f(0.44)))
        pygame.draw.rect(surf, (30, 80, 40), (f(0.14), f(0.28), f(0.72), f(0.44)), 2)
        _draw_letter(surf, "$", C.WHITE, (cx, cy), size=f(0.34))
    elif key == "fed":  # bank building
        pygame.draw.polygon(surf, (220, 220, 210), [(cx, f(0.16)), (f(0.16), f(0.36)), (f(0.84), f(0.36))])
        pygame.draw.rect(surf, (200, 200, 190), (f(0.16), f(0.36), f(0.68), f(0.10)))
        for i in range(4):
            x = f(0.22) + i * f(0.18)
            pygame.draw.rect(surf, (210, 210, 200), (x, f(0.46), f(0.06), f(0.28)))
        pygame.draw.rect(surf, (200, 200, 190), (f(0.16), f(0.74), f(0.68), f(0.08)))
    elif key == "globe":  # bretton woods - globe + $
        pygame.draw.circle(surf, (50, 100, 180), (cx, cy), f(0.32))
        pygame.draw.ellipse(surf, (180, 210, 240), (cx - f(0.32), cy - f(0.12), f(0.64), f(0.24)), 1)
        pygame.draw.line(surf, (180, 210, 240), (cx, cy - f(0.32)), (cx, cy + f(0.32)), 1)
        _draw_letter(surf, "$", C.WHITE, (cx, cy), size=f(0.28))
    elif key == "brokenlink":  # nixon shock - broken chain
        pygame.draw.arc(surf, C.GOLD_YELLOW, (f(0.18), f(0.30), f(0.34), f(0.40)), -1.2, 2.0, 4)
        pygame.draw.arc(surf, C.GOLD_YELLOW, (f(0.48), f(0.30), f(0.34), f(0.40)), 2.0, 5.4, 4)
        pygame.draw.line(surf, (220, 60, 60), (cx, f(0.22)), (cx, f(0.78)), 2)
    elif key == "monitor":  # digital banking
        pygame.draw.rect(surf, (40, 40, 50), (f(0.16), f(0.22), f(0.68), f(0.46)))
        pygame.draw.rect(surf, (60, 200, 120), (f(0.20), f(0.26), f(0.60), f(0.38)), 1)
        _draw_letter(surf, "10", (60, 200, 120), (cx, f(0.45)), size=f(0.22))
        pygame.draw.rect(surf, (90, 90, 100), (cx - f(0.10), f(0.68), f(0.20), f(0.10)))
    elif key == "crash":  # 2008 - red down arrow
        pygame.draw.line(surf, (220, 60, 60), (f(0.24), f(0.24)), (cx, f(0.72)), 4)
        pygame.draw.polygon(surf, (220, 60, 60), [(cx, f(0.80)), (cx - f(0.12), f(0.60)), (cx + f(0.12), f(0.60))])
        pygame.draw.line(surf, (180, 40, 40), (cx, f(0.30)), (f(0.78), f(0.50)), 4)
    elif key == "bitcoin":  # genesis - orange B coin
        pygame.draw.circle(surf, C.BITCOIN_ORANGE, (cx, cy), f(0.32))
        _draw_letter(surf, "B", C.WHITE, (cx, cy), size=f(0.4))
    elif key == "chartup":  # ETF era - green up chart
        pts = [(f(0.18), f(0.70)), (f(0.38), f(0.52)), (f(0.54), f(0.60)), (f(0.82), f(0.28))]
        pygame.draw.lines(surf, (60, 200, 120), False, pts, 3)
        pygame.draw.polygon(surf, (60, 200, 120), [(f(0.82), f(0.28)), (f(0.70), f(0.30)), (f(0.78), f(0.40))])
    elif key == "hyperinflation":  # fiat endgame - bill + many zeros
        pygame.draw.rect(surf, (90, 60, 60), (f(0.12), f(0.30), f(0.76), f(0.40)))
        pygame.draw.rect(surf, (200, 60, 60), (f(0.12), f(0.30), f(0.76), f(0.40)), 2)
        _draw_letter(surf, "1B", (230, 180, 180), (cx, cy), size=f(0.26))
    elif key == "eye":  # CBDC - surveillance eye
        pygame.draw.ellipse(surf, (230, 230, 235), (f(0.14), f(0.34), f(0.72), f(0.32)))
        pygame.draw.circle(surf, (40, 100, 180), (cx, cy), f(0.13))
        pygame.draw.circle(surf, (10, 10, 10), (cx, cy), f(0.06))
    elif key == "singularity":  # the Bitcoin Singularity - radiant burst + B
        import math
        for a in range(0, 360, 30):
            rad = math.radians(a)
            x2 = cx + int(math.cos(rad) * f(0.46))
            y2 = cy + int(math.sin(rad) * f(0.46))
            pygame.draw.line(surf, C.BITCOIN_ORANGE, (cx, cy), (x2, y2), 2)
        pygame.draw.circle(surf, C.BITCOIN_ORANGE, (cx, cy), f(0.28))
        pygame.draw.circle(surf, (255, 230, 180), (cx, cy), f(0.28), 2)
        _draw_letter(surf, "B", C.WHITE, (cx, cy), size=f(0.36))
    else:
        pygame.draw.circle(surf, (120, 120, 120), (cx, cy), f(0.3), 2)

    _SPRITE_CACHE[cache_key] = surf
    return surf


def skin_sprite(key: str, size: int | None = None) -> pygame.Surface:
    """Return a player skin sprite (cosmetic). Simple pixel caricatures."""
    if size is None:
        size = PLAYER_W
    cache_key = f"skin_{key}_{size}"
    if cache_key in _SPRITE_CACHE:
        return _SPRITE_CACHE[cache_key]

    s = size
    surf = _new_surface(s, s)
    cx = cy = s // 2
    skin = (240, 200, 160)

    def f(v):
        return int(v * s)

    if key == "pirate":
        pygame.draw.circle(surf, skin, (cx, cy + f(0.05)), f(0.30))
        pygame.draw.rect(surf, (190, 40, 40), (cx - f(0.32), cy - f(0.22), f(0.64), f(0.16)))  # bandana
        pygame.draw.polygon(surf, (190, 40, 40), [(cx + f(0.28), cy - f(0.14)), (cx + f(0.40), cy - f(0.04)), (cx + f(0.40), cy - f(0.24))])
        pygame.draw.circle(surf, (20, 20, 20), (cx - f(0.10), cy), f(0.05))   # eye patch
        pygame.draw.line(surf, (20, 20, 20), (cx - f(0.16), cy - f(0.06)), (cx + f(0.30), cy - f(0.10)), 1)
        pygame.draw.circle(surf, (40, 40, 40), (cx + f(0.10), cy), f(0.03))
    elif key == "miner":
        pygame.draw.circle(surf, skin, (cx, cy), f(0.28))
        pygame.draw.rect(surf, (110, 75, 45), (cx - f(0.24), cy + f(0.04), f(0.48), f(0.22)))  # beard
        pygame.draw.ellipse(surf, (230, 200, 40), (cx - f(0.32), cy - f(0.30), f(0.64), f(0.26)))  # helmet
        pygame.draw.rect(surf, (230, 200, 40), (cx - f(0.34), cy - f(0.10), f(0.68), f(0.06)))
        for ex in (cx - f(0.08), cx + f(0.08)):
            pygame.draw.circle(surf, (20, 20, 20), (ex, cy - f(0.02)), f(0.03))
    elif key == "cypherpunk":
        pygame.draw.ellipse(surf, (40, 42, 50), (cx - f(0.30), cy - f(0.30), f(0.60), f(0.66)))  # hood
        pygame.draw.ellipse(surf, (20, 20, 26), (cx - f(0.18), cy - f(0.10), f(0.36), f(0.34)))  # face shadow
        pygame.draw.rect(surf, (10, 10, 10), (cx - f(0.16), cy - f(0.02), f(0.32), f(0.07)))     # shades
        pygame.draw.rect(surf, (60, 200, 120), (cx - f(0.13), cy, f(0.06), f(0.03)))
        pygame.draw.rect(surf, (60, 200, 120), (cx + f(0.07), cy, f(0.06), f(0.03)))
    elif key in ("satoshi", "jesus", "messiah"):
        laser = C.LASER_RED
        if key in ("satoshi",):
            pygame.draw.ellipse(surf, (26, 26, 32), (cx - f(0.33), cy - f(0.30), f(0.66), f(0.70)))  # hood
            pygame.draw.ellipse(surf, (12, 12, 16), (cx - f(0.18), cy - f(0.08), f(0.36), f(0.42)))
        else:  # messiah - hair, beard, halo
            pygame.draw.ellipse(surf, (255, 230, 120), (cx - f(0.22), cy - f(0.40), f(0.44), f(0.16)), 2)  # halo
            pygame.draw.ellipse(surf, (110, 80, 50), (cx - f(0.30), cy - f(0.24), f(0.60), f(0.72)))        # hair
            pygame.draw.circle(surf, skin, (cx, cy + f(0.02)), f(0.24))
            pygame.draw.rect(surf, (110, 80, 50), (cx - f(0.20), cy + f(0.12), f(0.40), f(0.18)))           # beard
        for ex in (cx - f(0.10), cx + f(0.10)):
            pygame.draw.line(surf, laser, (ex, cy), (ex, 0), 2)
            pygame.draw.circle(surf, laser, (ex, cy), f(0.05))
            pygame.draw.circle(surf, (255, 255, 255), (ex, cy), f(0.02))
    elif key == "spiderman":
        pygame.draw.circle(surf, (200, 40, 40), (cx, cy), f(0.30))
        for a in (-0.3, 0.0, 0.3):
            pygame.draw.line(surf, (20, 20, 20), (cx, cy - f(0.30)), (cx + int(a * s), cy + f(0.30)), 1)
        pygame.draw.arc(surf, (20, 20, 20), (cx - f(0.28), cy - f(0.10), f(0.56), f(0.40)), 3.3, 6.1, 1)
        pygame.draw.polygon(surf, C.WHITE, [(cx - f(0.16), cy), (cx - f(0.02), cy - f(0.04)), (cx - f(0.04), cy + f(0.10))])
        pygame.draw.polygon(surf, C.WHITE, [(cx + f(0.16), cy), (cx + f(0.02), cy - f(0.04)), (cx + f(0.04), cy + f(0.10))])
    elif key == "shrek":
        pygame.draw.circle(surf, (120, 170, 70), (cx, cy + f(0.02)), f(0.30))
        for ex in (cx - f(0.32), cx + f(0.32)):  # ear trumpets
            pygame.draw.ellipse(surf, (120, 170, 70), (ex - f(0.04), cy - f(0.16), f(0.10), f(0.18)))
        pygame.draw.circle(surf, C.WHITE, (cx - f(0.10), cy - f(0.04)), f(0.05))
        pygame.draw.circle(surf, C.WHITE, (cx + f(0.10), cy - f(0.04)), f(0.05))
        pygame.draw.circle(surf, (20, 20, 20), (cx - f(0.10), cy - f(0.04)), f(0.02))
        pygame.draw.circle(surf, (20, 20, 20), (cx + f(0.10), cy - f(0.04)), f(0.02))
    elif key == "chief":
        pygame.draw.ellipse(surf, (50, 110, 60), (cx - f(0.30), cy - f(0.28), f(0.60), f(0.64)))  # helmet
        pygame.draw.polygon(surf, (180, 200, 120), [(cx - f(0.18), cy - f(0.02)), (cx + f(0.18), cy - f(0.02)), (cx + f(0.12), cy + f(0.12)), (cx - f(0.12), cy + f(0.12))])  # visor
    elif key == "zombie":
        pygame.draw.circle(surf, (130, 170, 110), (cx, cy), f(0.30))
        for ex in (cx - f(0.10), cx + f(0.10)):
            pygame.draw.circle(surf, (20, 30, 20), (ex, cy - f(0.02)), f(0.05))
        pygame.draw.line(surf, (60, 80, 50), (cx - f(0.20), cy - f(0.16)), (cx - f(0.10), cy - f(0.16)), 1)  # stitches
        for sx in range(int(cx - f(0.16)), int(cx + f(0.16)), max(1, f(0.06))):
            pygame.draw.line(surf, (60, 80, 50), (sx, cy + f(0.14)), (sx, cy + f(0.20)), 1)
    elif key == "astronaut":
        pygame.draw.circle(surf, (235, 235, 240), (cx, cy), f(0.32))      # helmet
        pygame.draw.ellipse(surf, (40, 60, 110), (cx - f(0.20), cy - f(0.16), f(0.40), f(0.32)))  # visor
        pygame.draw.line(surf, (180, 200, 240), (cx - f(0.12), cy - f(0.08)), (cx - f(0.02), cy - f(0.10)), 2)  # glint
    elif key == "ash":
        pygame.draw.circle(surf, skin, (cx, cy + f(0.04)), f(0.26))
        pygame.draw.ellipse(surf, (200, 40, 40), (cx - f(0.30), cy - f(0.30), f(0.60), f(0.24)))  # cap top
        pygame.draw.rect(surf, C.WHITE, (cx - f(0.30), cy - f(0.14), f(0.60), f(0.08)))             # cap band
        pygame.draw.ellipse(surf, (60, 160, 90), (cx - f(0.10), cy - f(0.13), f(0.20), f(0.07)))  # logo
        for ex in (cx - f(0.09), cx + f(0.09)):
            pygame.draw.circle(surf, (30, 30, 30), (ex, cy + f(0.02)), f(0.03))
    elif key == "mewtwo":
        pygame.draw.ellipse(surf, (200, 180, 220), (cx - f(0.26), cy - f(0.30), f(0.52), f(0.66)))  # head
        pygame.draw.polygon(surf, (200, 180, 220), [(cx - f(0.20), cy - f(0.24), ), (cx - f(0.30), cy - f(0.44)), (cx - f(0.08), cy - f(0.30))])  # ear
        pygame.draw.polygon(surf, (200, 180, 220), [(cx + f(0.20), cy - f(0.24)), (cx + f(0.30), cy - f(0.44)), (cx + f(0.08), cy - f(0.30))])
        pygame.draw.line(surf, (150, 120, 180), (cx + f(0.18), cy + f(0.10)), (cx + f(0.34), cy + f(0.30)), 3)  # tube
        for ex in (cx - f(0.09), cx + f(0.09)):
            pygame.draw.circle(surf, (110, 80, 160), (ex, cy), f(0.04))
    else:
        pygame.draw.circle(surf, (150, 150, 150), (cx, cy), f(0.3), 2)

    _SPRITE_CACHE[cache_key] = surf
    return surf


def clear_cache() -> None:
    """Useful for hot-reload / testing."""
    _SPRITE_CACHE.clear()
