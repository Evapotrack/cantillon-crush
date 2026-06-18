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
# Sprite dimensions. Drawing happens at the original 48x48 / 12x20 base,
# smoothscaled at the end of each sprite function. Player nudged +10%
# again on 2026-06-17 v0.13.11 (was 80, now 88) — projectile + enemy +
# banker dimensions unchanged this round.
PLAYER_W = 88
PLAYER_H = 88
ENEMY_W = 48
ENEMY_H = 48
BANKER_W = 96
BANKER_H = 72
PROJECTILE_W = 20
PROJECTILE_H = 32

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

    # Draw at the original 48x48 base, then smoothscale to PLAYER_W/H at the
    # end. Keeps every hardcoded literal (radii, offsets) sized correctly.
    _BASE_W, _BASE_H = 48, 48
    surf = _new_surface(_BASE_W, _BASE_H)
    _, _, color = C.TIER_CONFIG[tier]
    w, h = _BASE_W, _BASE_H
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
        surf = pygame.transform.smoothscale(surf, (PLAYER_W, PLAYER_H))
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
        surf = pygame.transform.smoothscale(surf, (PLAYER_W, PLAYER_H))
        _SPRITE_CACHE[key] = surf
        return surf

    # Gold tier: gold bar (user request 2026-06-17 — was a triangle ship).
    # A stubby rectangular ingot with bevelled top, "Au" stamp, soft hot
    # edge so it reads as metal not paper.
    if tier == C.Tier.GOLD:
        bar = pygame.Rect(4, 10, w - 8, h - 18)
        # Bevelled trapezoid top, then the body rect under it.
        pygame.draw.polygon(surf, (255, 220, 90), [
            (8, 12), (w - 8, 12), (w - 12, 16), (12, 16),
        ])
        pygame.draw.rect(surf, color, bar)
        # Darker bottom shade.
        pygame.draw.rect(surf, (170, 130, 20), (4, h - 14, w - 8, 6))
        # Hot specular highlight along the upper edge.
        pygame.draw.line(surf, (255, 250, 200), (8, 18), (w - 8, 18), 1)
        # Outline.
        pygame.draw.rect(surf, (100, 75, 10), bar, 2)
        # "Au" stamp centered.
        _draw_letter(surf, "Au", (60, 40, 8), (cx, h - 18), size=16)
        surf = pygame.transform.smoothscale(surf, (PLAYER_W, PLAYER_H))
        _SPRITE_CACHE[key] = surf
        return surf

    # Bitcoin tier: atomic-coin look — orange disc with crossed electron
    # orbits and a centered "B" (user request v0.13.14, was a triangle ship).
    if tier == C.Tier.BITCOIN:
        cy = h // 2
        body = C.BITCOIN_ORANGE
        body_dk = (185, 105, 18)
        rim_hot = (255, 200, 110)
        # Coin face
        pygame.draw.circle(surf, body, (cx, cy), 19)
        pygame.draw.circle(surf, rim_hot, (cx, cy), 19, 1)
        # Soft top-left specular highlight
        pygame.draw.circle(surf, (255, 220, 150), (cx - 6, cy - 7), 4)
        # Electron orbits — two ellipses crossed at right angles
        orbit = (255, 235, 200)
        pygame.draw.ellipse(surf, orbit, (cx - 22, cy - 7, 44, 14), 2)
        pygame.draw.ellipse(surf, orbit, (cx - 7, cy - 22, 14, 44), 2)
        # Electron dots at orbit poles
        for ex, ey in ((cx - 22, cy), (cx + 21, cy),
                        (cx, cy - 22), (cx, cy + 21)):
            pygame.draw.circle(surf, (255, 250, 220), (ex, ey), 2)
        # Coin outline
        pygame.draw.circle(surf, body_dk, (cx, cy), 19, 2)
        # Centered Bitcoin "B"
        _draw_letter(surf, "B", C.WHITE, (cx, cy), size=22)
        surf = pygame.transform.smoothscale(surf, (PLAYER_W, PLAYER_H))
        _SPRITE_CACHE[key] = surf
        return surf

    # Silver tier: silver bar mirroring the gold-bar anatomy (user request
    # v0.13.22). Same shape language as gold so the tier ladder reads
    # consistently — only the palette + stamp change.
    if tier == C.Tier.SILVER:
        bar = pygame.Rect(4, 10, w - 8, h - 18)
        # Bevelled trapezoid top.
        pygame.draw.polygon(surf, (240, 240, 245), [
            (8, 12), (w - 8, 12), (w - 12, 16), (12, 16),
        ])
        pygame.draw.rect(surf, color, bar)
        # Darker bottom shade.
        pygame.draw.rect(surf, (130, 130, 140), (4, h - 14, w - 8, 6))
        # Hot specular highlight along the upper edge.
        pygame.draw.line(surf, (255, 255, 255), (8, 18), (w - 8, 18), 1)
        # Outline.
        pygame.draw.rect(surf, (70, 70, 80), bar, 2)
        # "Ag" stamp centered.
        _draw_letter(surf, "Ag", (40, 40, 50), (cx, h - 18), size=16)
        surf = pygame.transform.smoothscale(surf, (PLAYER_W, PLAYER_H))
        _SPRITE_CACHE[key] = surf
        return surf

    # Fallback ship-shape (triangle) for any tier without a custom sprite.
    points = [(cx, 6), (6, h - 6), (w - 6, h - 6)]
    pygame.draw.polygon(surf, color, points)
    cockpit_color = tuple(max(0, c - 60) for c in color[:3])
    inner = [(cx, 14), (14, h - 12), (w - 14, h - 12)]
    pygame.draw.polygon(surf, cockpit_color, inner)

    surf = pygame.transform.smoothscale(surf, (PLAYER_W, PLAYER_H))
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

    # Orange power-up gets a TALLER base canvas (50px vs 20) and matching
    # output dimensions so each shot reads as a much longer pulse beam —
    # closer to a continuous straight-line beam visually, per user request.
    if powerup:
        _BASE_W, _BASE_H = 12, 50
    else:
        _BASE_W, _BASE_H = 12, 20
    surf = _new_surface(_BASE_W, _BASE_H)
    w, h = _BASE_W, _BASE_H
    cx = w // 2
    cy = h // 2

    if powerup:
        # Orange insta-kill beam — wide, white-hot core, much longer pulse.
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

    # Powerup output also taller — scale_y matches the longer base canvas
    # so the pulse stays visibly elongated on screen (~2.5x normal height).
    out_w = PROJECTILE_W
    out_h = int(PROJECTILE_H * 2.5) if powerup else PROJECTILE_H
    surf = pygame.transform.smoothscale(surf, (out_w, out_h))
    _SPRITE_CACHE[key] = surf
    return surf


def stinkn_projectile_sprite() -> pygame.Surface:
    """Round, swirled purple fireball — Stink'n Candle special ammo.

    v0.13.79: redrawn circular (was a vertical ellipse) with an off-center
    flame swirl so the spin the engine applies reads clearly on screen."""
    key = "proj_stinkn_purple"
    if key in _SPRITE_CACHE:
        return _SPRITE_CACHE[key]
    _D = 24
    surf = _new_surface(_D, _D)
    cx, cy = _D // 2, _D // 2
    r = _D // 2 - 1
    # Outer purple ball
    pygame.draw.circle(surf, (104, 78, 158), (cx, cy), r)
    pygame.draw.circle(surf, (151, 122, 205), (cx, cy), r - 2)
    # Off-center comet-style flame swirl so rotation is visible: a hot
    # yellow-white core pulled toward one side, with a tapering tail.
    pygame.draw.circle(surf, (242, 221, 96), (cx + 3, cy - 3), 5)
    pygame.draw.circle(surf, (255, 250, 220), (cx + 4, cy - 4), 2)
    # Tail streak curling off the core (asymmetric → spin reads).
    pygame.draw.polygon(surf, (210, 180, 240), [
        (cx + 3, cy - 3), (cx - 6, cy + 5), (cx - 2, cy + 7),
    ])
    out = int(round(PROJECTILE_W * C.STINKN_AMMO_PROJECTILE_SCALE))
    surf = pygame.transform.smoothscale(surf, (out, out))
    _SPRITE_CACHE[key] = surf
    return surf


# ─────────────────────────────────────────────────────────────────────────────
# Enemy sprites
# ─────────────────────────────────────────────────────────────────────────────


def enemy_sprite(enemy_type: C.EnemyType, denomination: str = "$",
                 orange_glow: bool = False, quantum_bomb: bool = False,
                 coldcard: bool = False) -> pygame.Surface:
    """Return enemy sprite. Orange-glow = power-up; quantum_bomb = screen-clear
    special; coldcard = +1-life hardware-wallet pickup."""
    key = f"enemy_{enemy_type.value}_{denomination}_{orange_glow}_{quantum_bomb}_{coldcard}"
    if key in _SPRITE_CACHE:
        return _SPRITE_CACHE[key]

    # Draw at original 36x36 base, then smoothscale to ENEMY_W/H at end.
    _BW, _BH = 36, 36
    surf = _new_surface(_BW, _BH)

    # Coldcard mk5 hardware-wallet pickup overrides the normal look: a small
    # calculator-shaped device (dark plastic body, amber LCD screen, button
    # grid, Bitcoin-orange power LED). Shooting or touching it grants +1 life.
    if coldcard:
        # Bitcoin-orange calculator body (v0.13.77 — was dark plastic).
        body = C.BITCOIN_ORANGE
        edge = (255, 200, 120)
        pygame.draw.rect(surf, body, (4, 2, _BW - 8, _BH - 4), border_radius=3)
        pygame.draw.rect(surf, edge, (4, 2, _BW - 8, _BH - 4), 1, border_radius=3)
        # LCD screen (dark amber on the orange shell)
        pygame.draw.rect(surf, (60, 38, 6), (7, 5, _BW - 14, 9))
        pygame.draw.rect(surf, (255, 224, 150), (8, 6, _BW - 16, 7))
        # Tiny "+1" hint on the LCD
        _draw_letter(surf, "+1", (90, 50, 0), (_BW // 2, 9), size=7)
        # Button grid (4x3 of small dark rectangles for contrast on orange)
        btn = (60, 42, 16)
        for row in range(3):
            for col in range(4):
                bx = 6 + col * 6
                by = 16 + row * 5
                pygame.draw.rect(surf, btn, (bx, by, 4, 3))
        # White power LED in the top-right corner
        pygame.draw.circle(surf, (255, 255, 255), (_BW - 8, 4), 2)
        surf = pygame.transform.smoothscale(surf, (ENEMY_W, ENEMY_H))
        _SPRITE_CACHE[key] = surf
        return surf

    # Quantum Bomb overrides the normal look: a glowing purple atom dollar
    if quantum_bomb:
        cx2, cy2 = _BW // 2, _BH // 2
        pygame.draw.circle(surf, (150, 70, 220), (cx2, cy2), _BW // 2 - 1)
        pygame.draw.circle(surf, (210, 160, 255), (cx2, cy2), _BW // 2 - 1, 2)
        # electron orbits
        pygame.draw.ellipse(surf, (230, 200, 255), (2, cy2 - 5, _BW - 4, 10), 1)
        pygame.draw.ellipse(surf, (230, 200, 255), (cx2 - 5, 2, 10, _BH - 4), 1)
        _draw_letter(surf, "$", C.WHITE, (cx2, cy2), size=12)
        surf = pygame.transform.smoothscale(surf, (ENEMY_W, ENEMY_H))
        _SPRITE_CACHE[key] = surf
        return surf

    if enemy_type == C.EnemyType.DOLLAR_BILL:
        body_color = C.BITCOIN_ORANGE if orange_glow else (22, 78, 36)
        pygame.draw.rect(surf, body_color, (1, 4, _BW - 2, _BH - 8))
        pygame.draw.rect(surf, (12, 48, 22), (1, 4, _BW - 2, _BH - 8), 2)
        _draw_letter(surf, "$", (210, 235, 210), (_BW // 2, _BH // 2), size=18)

    elif enemy_type == C.EnemyType.HYPERINFLATION_NOTE:
        body_color = C.BITCOIN_ORANGE if orange_glow else C.HYPERINFLATION_RED
        pygame.draw.rect(surf, body_color, (0, 2, _BW, _BH - 4))
        pygame.draw.rect(surf, (120, 20, 20), (0, 2, _BW, _BH - 4), 1)
        _draw_letter(surf, denomination[:3], C.WHITE, (_BW // 2, _BH // 2), size=8)

    elif enemy_type == C.EnemyType.STABLECOIN:
        body_color = C.BITCOIN_ORANGE if orange_glow else (38, 160, 148)
        pygame.draw.circle(surf, body_color, (_BW // 2, _BH // 2), _BW // 2 - 2)
        pygame.draw.circle(surf, (18, 110, 100), (_BW // 2, _BH // 2), _BW // 2 - 2, 2)
        _draw_letter(surf, "$1", C.WHITE, (_BW // 2, _BH // 2), size=12)

    elif enemy_type == C.EnemyType.CBDC_DRONE:
        body_color = C.BITCOIN_ORANGE if orange_glow else C.CBDC_BLUE
        points = [
            (_BW // 2, 2),
            (_BW - 2, _BH // 2),
            (_BW // 2, _BH - 2),
            (2, _BH // 2),
        ]
        pygame.draw.polygon(surf, body_color, points)
        pygame.draw.line(surf, C.WHITE, (_BW // 2, _BH // 2 - 4), (_BW // 2, _BH // 2 + 4), 1)
        pygame.draw.line(surf, C.WHITE, (_BW // 2 - 4, _BH // 2), (_BW // 2 + 4, _BH // 2), 1)

    elif enemy_type == C.EnemyType.KARDASHEV_ALIEN:
        # Bulbous-headed green humanoid: oversized cranium, big black almond
        # eyes, slim grey shoulders. Sized larger than other enemies — the
        # caller upscales to a bigger sprite via the alien-specific path.
        body_g = (60, 180, 90) if not orange_glow else C.BITCOIN_ORANGE
        body_d = (30, 130, 60)
        # Head (oversized teardrop)
        pygame.draw.ellipse(surf, body_g, (_BW // 2 - 11, 1, 22, 22))
        pygame.draw.ellipse(surf, body_d, (_BW // 2 - 11, 1, 22, 22), 1)
        # Almond eyes
        eye = (8, 12, 16)
        pygame.draw.polygon(surf, eye, [(_BW // 2 - 8, 11), (_BW // 2 - 2, 9),
                                          (_BW // 2 - 1, 13), (_BW // 2 - 7, 15)])
        pygame.draw.polygon(surf, eye, [(_BW // 2 + 2, 9), (_BW // 2 + 8, 11),
                                          (_BW // 2 + 7, 15), (_BW // 2 + 1, 13)])
        # Slim neck
        pygame.draw.rect(surf, body_g, (_BW // 2 - 3, 22, 6, 4))
        # Narrow shoulders + torso
        pygame.draw.polygon(surf, (110, 130, 130), [
            (_BW // 2 - 11, 26), (_BW // 2 + 11, 26),
            (_BW // 2 + 8, _BH - 2), (_BW // 2 - 8, _BH - 2),
        ])
        # Faint chest highlight
        pygame.draw.line(surf, (170, 200, 200),
                          (_BW // 2, 28), (_BW // 2, _BH - 4), 1)

    elif enemy_type == C.EnemyType.KARDASHEV_SCATTER:
        # Small radioactive-green orb with a brighter core.
        cx2, cy2 = _BW // 2, _BH // 2
        pygame.draw.circle(surf, (40, 80, 40), (cx2, cy2), _BW // 2 - 2)
        pygame.draw.circle(surf, (110, 230, 120), (cx2, cy2), _BW // 2 - 4)
        pygame.draw.circle(surf, (220, 255, 200), (cx2 - 2, cy2 - 2), 4)
        # Outer halo dots for motion read.
        for dx, dy in ((-_BW // 2, 0), (_BW // 2 - 1, 0),
                        (0, -_BH // 2), (0, _BH // 2 - 1)):
            pygame.draw.circle(surf, (140, 230, 140), (cx2 + dx, cy2 + dy), 1)

    surf = pygame.transform.smoothscale(surf, (ENEMY_W, ENEMY_H))
    _SPRITE_CACHE[key] = surf
    return surf


def kardashev_alien_glow(charge: float, size: int) -> pygame.Surface:
    """Translucent green halo that grows with the alien's charge meter.

    charge: 0..1 progress through the 2.5s charge state. The caller composites
    this surface centered on the alien sprite to telegraph the scatter blast.
    Not cached (per-frame pulse).
    """
    s = max(size + 4, int(size * (1.0 + 0.6 * charge)))
    surf = _new_surface(s, s)
    # Outer soft ring
    alpha = int(60 + 160 * charge)
    pygame.draw.circle(surf, (60, 230, 90, alpha), (s // 2, s // 2), s // 2)
    # Inner brighter ring
    pygame.draw.circle(surf, (200, 255, 200, min(255, alpha + 40)),
                        (s // 2, s // 2), max(2, s // 2 - 6), 3)
    return surf


def stinkn_fireball_sprite(powerup: bool = False) -> pygame.Surface:
    """Purple-fire fireball ammo for the Stink'n Candle skin.

    Cosmetic-only: damage is still controlled by the equipped currency
    tier. Render a tear-drop flame in Stink'n purple with a hot inner
    yellow core. Powerup mode (orange laser) overrides to orange instead.
    """
    cache_key = f"stinkn_fireball_{powerup}"
    if cache_key in _SPRITE_CACHE:
        return _SPRITE_CACHE[cache_key]

    w, h = PROJECTILE_W, int(PROJECTILE_H * (2.5 if powerup else 1.4))
    surf = _new_surface(w, h)
    cx = w // 2

    if powerup:
        outer = (250, 140, 30)
        mid = (255, 200, 60)
        hot = (255, 255, 200)
    else:
        outer = (140, 70, 200)   # Stink'n purple
        mid = (200, 130, 240)
        hot = (255, 230, 120)    # Stink'n yellow core

    # Outer teardrop (broad bottom, pointed top)
    pygame.draw.polygon(surf, outer, [
        (cx, 0),
        (w - 1, h * 0.55),
        (cx + w // 6, h - 1),
        (cx - w // 6, h - 1),
        (1, h * 0.55),
    ])
    # Inner brighter flame
    pygame.draw.polygon(surf, mid, [
        (cx, int(h * 0.15)),
        (w - 3, int(h * 0.62)),
        (cx + w // 8, h - 3),
        (cx - w // 8, h - 3),
        (3, int(h * 0.62)),
    ])
    # Hot yellow core
    pygame.draw.polygon(surf, hot, [
        (cx, int(h * 0.35)),
        (cx + w // 4, int(h * 0.70)),
        (cx, h - 4),
        (cx - w // 4, int(h * 0.70)),
    ])
    _SPRITE_CACHE[cache_key] = surf
    return surf


def asteroid_sprite(size: int) -> pygame.Surface:
    """Rocky asteroid — irregular gray-brown rock with crater pockmarks
    and a hot leading-edge glow. Sized to the requested width/height."""
    cache_key = f"asteroid_{size}"
    if cache_key in _SPRITE_CACHE:
        return _SPRITE_CACHE[cache_key]

    import math as _m
    s = size
    surf = _new_surface(s, s)
    cx = cy = s // 2

    rock = (110, 90, 76)
    rock_dk = (62, 52, 44)
    rock_hi = (160, 138, 110)
    crater_dk = (40, 30, 26)
    hot = (255, 160, 80)
    hot_glow = (255, 220, 150)

    # Irregular outer silhouette — polygon with jittered radii so it doesn't
    # read as a perfect circle.
    pts = []
    nverts = 16
    for i in range(nverts):
        a = (i / nverts) * _m.pi * 2
        # Deterministic jitter via trig so the same size renders identically.
        r = (s // 2 - 4) * (0.88 + 0.12 * _m.sin(a * 3 + 1.1))
        pts.append((cx + int(_m.cos(a) * r), cy + int(_m.sin(a) * r)))
    pygame.draw.polygon(surf, rock, pts)
    pygame.draw.polygon(surf, rock_dk, pts, 3)

    # Highlight along the upper-left rim
    for i in range(nverts // 2):
        a = (i / nverts) * _m.pi * 2 + _m.pi  # left half
        r = (s // 2 - 6)
        x = cx + int(_m.cos(a) * r)
        y = cy + int(_m.sin(a) * r)
        pygame.draw.circle(surf, rock_hi, (x, y), 3)

    # Craters — deterministic positions, sized relative to the rock.
    crater_specs = [
        (-0.18, -0.10, 0.14),
        (0.14, -0.20, 0.10),
        (0.06, 0.18, 0.13),
        (-0.22, 0.20, 0.08),
        (0.28, 0.04, 0.07),
    ]
    for fx, fy, fr in crater_specs:
        x = cx + int(fx * s)
        y = cy + int(fy * s)
        r = int(fr * s / 2)
        pygame.draw.circle(surf, crater_dk, (x, y), r)
        pygame.draw.circle(surf, rock_hi, (x - r // 3, y - r // 3), max(1, r // 3))

    # Hot leading-edge glow on the right side (presumed travel direction;
    # the caller mirrors if traveling left → right).
    glow = _new_surface(s, s)
    pygame.draw.circle(glow, (*hot_glow, 80), (s - 8, cy), s // 4)
    pygame.draw.circle(glow, (*hot, 140), (s - 6, cy), s // 5)
    surf.blit(glow, (0, 0))

    _SPRITE_CACHE[cache_key] = surf
    return surf


def ufo_sprite(width: int, height: int) -> pygame.Surface:
    """Classic flying saucer — silver dome on top of a flat oval body with
    blinking light bands. Static silhouette (the game-side animates by
    sliding the whole sprite)."""
    cache_key = f"ufo_{width}_{height}"
    if cache_key in _SPRITE_CACHE:
        return _SPRITE_CACHE[cache_key]

    surf = _new_surface(width, height)
    cx = width // 2
    cy = height // 2

    body = (190, 200, 220)
    body_dk = (110, 120, 140)
    body_hi = (240, 245, 255)
    dome = (140, 200, 240)
    dome_hi = (220, 240, 255)
    light_on = (255, 220, 100)
    light_off = (60, 50, 20)

    # Lower body — wide flat oval
    body_rect = (4, cy - height // 6, width - 8, height // 2)
    pygame.draw.ellipse(surf, body, body_rect)
    pygame.draw.ellipse(surf, body_dk, body_rect, 2)
    # Underside shadow
    under_rect = (12, cy + height // 12, width - 24, height // 4)
    pygame.draw.ellipse(surf, body_dk, under_rect)

    # Dome on top
    dome_rect = (cx - width // 4, 4, width // 2, height // 2)
    pygame.draw.ellipse(surf, dome, dome_rect)
    pygame.draw.ellipse(surf, body_dk, dome_rect, 2)
    # Dome highlight
    pygame.draw.ellipse(surf, dome_hi,
                         (cx - width // 8, 6, width // 6, height // 8))

    # Light strip across the bottom of the body — alternating yellow/dark
    light_y = cy + height // 6
    n_lights = 5
    spacing = (width - 32) // n_lights
    for i in range(n_lights):
        lx = 16 + i * spacing + spacing // 2
        col = light_on if i % 2 == 0 else (200, 160, 60)
        pygame.draw.circle(surf, col, (lx, light_y), 3)

    # Top body highlight strip
    pygame.draw.line(surf, body_hi,
                     (cx - width // 3, cy - height // 8),
                     (cx + width // 3, cy - height // 8), 2)

    _SPRITE_CACHE[cache_key] = surf
    return surf


# ─────────────────────────────────────────────────────────────────────────────
# Banker sprites (caricatures)
# ─────────────────────────────────────────────────────────────────────────────


def banker_sprite(archetype: C.BankerArchetype) -> pygame.Surface:
    """Return a 96x72 banker boss sprite — central-banker caricature.

    Fully redrawn 2026-06-17 from stick-figure rectangles to a proper
    head-and-shoulders portrait with collared suit, lapels, shirt + tie,
    distinct face geometry, and per-archetype accessories. Same 96x72
    canvas so no callers move.
    """
    key = f"banker_{archetype.value}"
    if key in _SPRITE_CACHE:
        return _SPRITE_CACHE[key]

    surf = _new_surface(BANKER_W, BANKER_H)
    _, _, theme_color, _ = C.BANKER_CONFIG[archetype]
    cx = BANKER_W // 2

    skin = (235, 195, 165)
    skin_shadow = (190, 150, 125)
    ink = (12, 10, 14)
    suit = theme_color
    suit_dark = tuple(max(0, c - 50) for c in theme_color[:3])
    suit_light = tuple(min(255, c + 35) for c in theme_color[:3])
    shirt = (240, 240, 245)

    # ─── Suit/body: trapezoid shoulders + collared shirt + tie ──────
    # Shoulders (wide trapezoid)
    pygame.draw.polygon(surf, suit, [
        (4, BANKER_H), (BANKER_W - 4, BANKER_H),
        (BANKER_W - 18, 32), (18, 32),
    ])
    # Suit shadow under collar
    pygame.draw.polygon(surf, suit_dark, [
        (18, 32), (BANKER_W - 18, 32),
        (BANKER_W - 22, 38), (22, 38),
    ])
    # Lapels (V-shape framing the shirt)
    pygame.draw.polygon(surf, suit_light, [
        (cx - 14, 32), (cx, 50), (cx - 6, 32),
    ])
    pygame.draw.polygon(surf, suit_light, [
        (cx + 14, 32), (cx, 50), (cx + 6, 32),
    ])
    # White shirt triangle in the lapel V
    pygame.draw.polygon(surf, shirt, [
        (cx - 6, 32), (cx + 6, 32), (cx, 48),
    ])
    # Tie (defaults to deep red; overridden per archetype below)
    tie_color = (165, 30, 35)
    pygame.draw.polygon(surf, tie_color, [
        (cx - 3, 36), (cx + 3, 36), (cx + 2, 50),
        (cx, 56), (cx - 2, 50),
    ])

    # ─── Head: skin-tone oval with neck, ears, jawline ──────────────
    # Neck
    pygame.draw.rect(surf, skin, (cx - 6, 26, 12, 8))
    pygame.draw.line(surf, skin_shadow, (cx - 5, 30), (cx + 5, 30), 1)
    # Head: an oval taller than wide for a more human shape
    pygame.draw.ellipse(surf, skin, (cx - 12, 4, 24, 28))
    # Jaw shading
    pygame.draw.ellipse(surf, skin_shadow, (cx - 11, 22, 22, 10))
    pygame.draw.ellipse(surf, skin, (cx - 11, 21, 22, 9))
    # Ears
    pygame.draw.ellipse(surf, skin, (cx - 14, 13, 4, 7))
    pygame.draw.ellipse(surf, skin, (cx + 10, 13, 4, 7))
    pygame.draw.ellipse(surf, skin_shadow, (cx - 13, 14, 2, 5))
    pygame.draw.ellipse(surf, skin_shadow, (cx + 11, 14, 2, 5))

    # ─── Default face: eyes + nose + mouth ──────────────────────────
    # Eye sockets (slight shadow above)
    pygame.draw.line(surf, skin_shadow, (cx - 7, 13), (cx - 3, 13), 1)
    pygame.draw.line(surf, skin_shadow, (cx + 3, 13), (cx + 7, 13), 1)
    # Pupils
    pygame.draw.circle(surf, ink, (cx - 5, 15), 1)
    pygame.draw.circle(surf, ink, (cx + 5, 15), 1)
    # Nose: short vertical with subtle nostril
    pygame.draw.line(surf, skin_shadow, (cx, 16), (cx, 20), 1)
    pygame.draw.line(surf, ink, (cx - 1, 21), (cx + 1, 21), 1)
    # Mouth: thin neutral line (overridden per archetype)
    pygame.draw.line(surf, ink, (cx - 3, 25), (cx + 3, 25), 1)

    # ─── Archetype-specific accessories ─────────────────────────────
    if archetype == C.BankerArchetype.OLD_FED:
        # Volcker-era: full white hair + receding hairline + bushy brows
        pygame.draw.ellipse(surf, C.WHITE, (cx - 13, 3, 26, 8))
        pygame.draw.ellipse(surf, (220, 220, 220), (cx - 11, 5, 22, 5))
        # Bushy white eyebrows
        pygame.draw.rect(surf, C.WHITE, (cx - 8, 12, 5, 2))
        pygame.draw.rect(surf, C.WHITE, (cx + 3, 12, 5, 2))
        # Reading glasses on the tip of the nose
        pygame.draw.circle(surf, ink, (cx - 5, 19), 2, 1)
        pygame.draw.circle(surf, ink, (cx + 5, 19), 2, 1)
        pygame.draw.line(surf, ink, (cx - 3, 19), (cx + 3, 19), 1)

    elif archetype == C.BankerArchetype.HYPERINFLATION_REGIME:
        # Frantic: messy hair, wide-open mouth, sweat drops
        pygame.draw.polygon(surf, (60, 40, 30), [
            (cx - 12, 8), (cx - 8, 2), (cx - 3, 6),
            (cx + 2, 2), (cx + 8, 5), (cx + 12, 9),
            (cx + 11, 12), (cx - 11, 12),
        ])
        # Wide panic eyes
        pygame.draw.circle(surf, C.WHITE, (cx - 5, 15), 2)
        pygame.draw.circle(surf, C.WHITE, (cx + 5, 15), 2)
        pygame.draw.circle(surf, ink, (cx - 5, 15), 1)
        pygame.draw.circle(surf, ink, (cx + 5, 15), 1)
        # Sweat drops
        pygame.draw.circle(surf, (100, 180, 240), (cx + 11, 17), 2)
        pygame.draw.circle(surf, (100, 180, 240), (cx - 11, 22), 2)
        # Gritted-teeth mouth
        pygame.draw.rect(surf, C.WHITE, (cx - 4, 24, 8, 3))
        for tx in (cx - 3, cx - 1, cx + 1, cx + 3):
            pygame.draw.line(surf, ink, (tx, 24), (tx, 27), 1)

    elif archetype == C.BankerArchetype.TECH_CBDC:
        # Sleek modern: side-parted dark hair, mirrored techno-visor, no mouth
        pygame.draw.polygon(surf, (30, 28, 35), [
            (cx - 12, 8), (cx - 12, 4), (cx + 12, 4),
            (cx + 12, 11), (cx - 5, 11),
        ])
        # Full-width cyan visor (covers eye area)
        pygame.draw.rect(surf, (20, 30, 50), (cx - 10, 13, 20, 5))
        pygame.draw.rect(surf, (60, 180, 240), (cx - 9, 14, 18, 3))
        # Visor highlight glint
        pygame.draw.line(surf, C.WHITE, (cx - 7, 14), (cx - 4, 14), 1)
        # Stoic flat mouth
        pygame.draw.line(surf, ink, (cx - 4, 25), (cx + 4, 25), 1)

    elif archetype == C.BankerArchetype.HELICOPTER:
        # Bernanke caricature: spinning rotor blades above + chinstrap beard
        # Rotor blades (motion-blur lines)
        for blade_y_off in (-2, 0, 2):
            pygame.draw.line(surf, ink,
                             (cx - 22, 2 + blade_y_off),
                             (cx + 22, 2 - blade_y_off), 1)
        pygame.draw.circle(surf, ink, (cx, 2), 2)   # hub
        # Bald top + side hair
        pygame.draw.ellipse(surf, skin, (cx - 12, 4, 24, 12))
        pygame.draw.rect(surf, (60, 50, 40), (cx - 13, 12, 4, 8))
        pygame.draw.rect(surf, (60, 50, 40), (cx + 9, 12, 4, 8))
        # Chinstrap beard along the jaw
        pygame.draw.rect(surf, (60, 50, 40), (cx - 11, 22, 22, 4))

    elif archetype == C.BankerArchetype.GLOBALIST:
        # Slick suit: combed-back graying hair, smug smirk, gold pin on lapel
        pygame.draw.polygon(surf, (80, 75, 80), [
            (cx - 12, 9), (cx - 11, 3), (cx + 11, 3),
            (cx + 12, 9), (cx - 12, 9),
        ])
        # Gray temple streak
        pygame.draw.line(surf, C.WHITE, (cx - 11, 8), (cx - 11, 12), 1)
        # Smug half-smile
        pygame.draw.arc(surf, ink, (cx - 4, 22, 8, 6),
                        math.radians(200), math.radians(340), 1)
        # Gold lapel pin
        pygame.draw.circle(surf, C.GOLD_YELLOW, (cx - 9, 38), 2)
        pygame.draw.circle(surf, (200, 165, 30), (cx - 9, 38), 2, 1)

    elif archetype == C.BankerArchetype.JEKYLL_WARBURG:
        # Paul Warburg: round wire-frame glasses, side-part dark hair, full
        # dark moustache (the German banker who drafted the Fed's structure).
        pygame.draw.polygon(surf, (40, 30, 25), [
            (cx - 12, 8), (cx - 11, 3), (cx + 11, 3),
            (cx + 12, 8), (cx - 5, 8), (cx - 7, 6),
        ])
        # Round wire glasses
        pygame.draw.circle(surf, ink, (cx - 5, 15), 3, 1)
        pygame.draw.circle(surf, ink, (cx + 5, 15), 3, 1)
        pygame.draw.line(surf, ink, (cx - 2, 15), (cx + 2, 15), 1)
        # Heavy dark moustache
        pygame.draw.rect(surf, (35, 25, 22), (cx - 7, 21, 14, 3))
        # Tie: blue (academic feel)
        pygame.draw.polygon(surf, (40, 60, 120), [
            (cx - 3, 36), (cx + 3, 36), (cx + 2, 50),
            (cx, 56), (cx - 2, 50),
        ])

    elif archetype == C.BankerArchetype.JEKYLL_ALDRICH:
        # Senator Aldrich: walrus white moustache, white hair, bowtie
        pygame.draw.ellipse(surf, C.WHITE, (cx - 13, 3, 26, 9))
        # Bushy white eyebrows
        pygame.draw.rect(surf, C.WHITE, (cx - 9, 12, 6, 2))
        pygame.draw.rect(surf, C.WHITE, (cx + 3, 12, 6, 2))
        # Walrus moustache (drooping past mouth)
        pygame.draw.ellipse(surf, C.WHITE, (cx - 9, 19, 18, 6))
        pygame.draw.ellipse(surf, (220, 220, 220), (cx - 8, 20, 16, 4))
        # No regular mouth — covered by moustache
        # Bowtie instead of regular tie
        pygame.draw.polygon(surf, (180, 30, 30), [
            (cx - 8, 34), (cx - 2, 38), (cx - 8, 42),
        ])
        pygame.draw.polygon(surf, (180, 30, 30), [
            (cx + 8, 34), (cx + 2, 38), (cx + 8, 42),
        ])
        pygame.draw.rect(surf, (180, 30, 30), (cx - 2, 36, 4, 4))

    elif archetype == C.BankerArchetype.JEKYLL_VANDERLIP:
        # Frank Vanderlip: slick black hair, pince-nez glasses, narrow face
        pygame.draw.polygon(surf, (25, 20, 18), [
            (cx - 12, 7), (cx - 12, 3), (cx + 12, 3),
            (cx + 12, 7), (cx + 6, 9), (cx - 6, 9),
        ])
        # Pince-nez glasses (lens-only, no temples) with thin connector
        pygame.draw.line(surf, ink, (cx - 6, 14), (cx + 6, 14), 1)
        pygame.draw.circle(surf, ink, (cx - 4, 15), 2, 1)
        pygame.draw.circle(surf, ink, (cx + 4, 15), 2, 1)
        pygame.draw.line(surf, ink, (cx - 2, 15), (cx + 2, 15), 1)
        # Thin neutral mouth
        pygame.draw.line(surf, ink, (cx - 3, 24), (cx + 3, 24), 1)
        # Banker's tie: green (National City Bank colors)
        pygame.draw.polygon(surf, (30, 90, 60), [
            (cx - 3, 36), (cx + 3, 36), (cx + 2, 50),
            (cx, 56), (cx - 2, 50),
        ])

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
    elif key == "kardashev":  # Kardashev I — green ringed planet + small alien head
        import math
        # Black starry void background
        pygame.draw.rect(surf, (10, 8, 18), (0, 0, s, s), border_radius=f(0.10))
        # A few stars
        for sx, sy in ((0.18, 0.18), (0.82, 0.22), (0.14, 0.78),
                        (0.86, 0.74), (0.50, 0.10)):
            pygame.draw.circle(surf, (220, 220, 240), (f(sx), f(sy)), 1)
        # Ringed green planet
        pygame.draw.circle(surf, (60, 200, 100), (cx, cy + f(0.04)), f(0.26))
        pygame.draw.circle(surf, (30, 130, 60),
                            (cx, cy + f(0.04)), f(0.26), 1)
        # Tilted ring
        pygame.draw.ellipse(surf, (200, 230, 200),
                             (cx - f(0.40), cy - f(0.04), f(0.80), f(0.18)), 1)
        # Tiny alien head silhouette top-left as a calling card
        pygame.draw.ellipse(surf, (60, 200, 100),
                             (f(0.10), f(0.18), f(0.16), f(0.20)))
        pygame.draw.polygon(surf, (10, 10, 16), [
            (f(0.12), f(0.26)), (f(0.16), f(0.24)),
            (f(0.16), f(0.30)), (f(0.13), f(0.30)),
        ])
        pygame.draw.polygon(surf, (10, 10, 16), [
            (f(0.20), f(0.24)), (f(0.24), f(0.26)),
            (f(0.23), f(0.30)), (f(0.20), f(0.30)),
        ])
    elif key == "jekyll":  # secret level — silhouettes of three plotters
        pygame.draw.rect(surf, (28, 24, 30), (0, 0, s, s), border_radius=f(0.12))
        for i, dx in enumerate((-0.30, 0.0, 0.30)):
            hx = cx + int(s * dx)
            pygame.draw.ellipse(surf, (15, 15, 18), (hx - f(0.10), cy - f(0.04), f(0.20), f(0.36)))
            pygame.draw.circle(surf, (15, 15, 18), (hx, cy - f(0.10)), f(0.10))
        pygame.draw.rect(surf, (200, 30, 30), (cx - f(0.20), f(0.10), f(0.40), f(0.06)))  # secret stamp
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
        # Hood silhouette in deep slate, sharper-cut so it reads as a hood,
        # not an oval. Pointed peak + draping shoulders.
        hood = (38, 42, 52)
        hood_dk = (22, 24, 34)
        pygame.draw.polygon(surf, hood, [
            (cx, cy - f(0.42)),
            (cx - f(0.34), cy - f(0.12)),
            (cx - f(0.30), cy + f(0.34)),
            (cx + f(0.30), cy + f(0.34)),
            (cx + f(0.34), cy - f(0.12)),
        ])
        # Inner face shadow (matrix-black under the hood)
        pygame.draw.polygon(surf, hood_dk, [
            (cx - f(0.20), cy - f(0.10)),
            (cx + f(0.20), cy - f(0.10)),
            (cx + f(0.18), cy + f(0.22)),
            (cx - f(0.18), cy + f(0.22)),
        ])
        # Heavy black wraparound shades
        pygame.draw.rect(surf, (8, 8, 10),
                          (cx - f(0.20), cy - f(0.02), f(0.40), f(0.10)))
        # Glowing green digital-rain eyes through the shades
        pygame.draw.rect(surf, (90, 240, 140),
                          (cx - f(0.15), cy + f(0.02), f(0.08), f(0.04)))
        pygame.draw.rect(surf, (90, 240, 140),
                          (cx + f(0.07), cy + f(0.02), f(0.08), f(0.04)))
        # Subtle "01" hex glyph on the hood
        try:
            tf = pygame.font.SysFont("Courier", max(6, int(s * 0.08)), bold=True)
        except Exception:
            tf = pygame.font.SysFont(None, max(7, int(s * 0.09)), bold=True)
        glyph = tf.render("01", True, (60, 180, 100))
        surf.blit(glyph, glyph.get_rect(center=(cx, cy + f(0.30))))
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
        # Red Spider-Man mask with iconic big white teardrop eye lenses
        # and a fine black web pattern radiating from the forehead.
        red = (210, 38, 38)
        red_dk = (150, 20, 20)
        webs = (16, 16, 20)
        # Mask
        pygame.draw.ellipse(surf, red,
                             (cx - f(0.32), cy - f(0.32), f(0.64), f(0.66)))
        pygame.draw.ellipse(surf, red_dk,
                             (cx - f(0.32), cy - f(0.32), f(0.64), f(0.66)), 2)
        # Radial web lines from the crown
        import math as _m
        crown = (cx, cy - f(0.30))
        for ang_deg in range(-70, 71, 14):
            r = _m.radians(ang_deg + 90)
            x2 = crown[0] + int(_m.cos(r) * f(0.40))
            y2 = crown[1] + int(_m.sin(r) * f(0.55))
            pygame.draw.line(surf, webs, crown, (x2, y2), 1)
        # Concentric arcs to make it read as a web
        for rad in (f(0.18), f(0.30)):
            pygame.draw.arc(surf, webs,
                             (cx - rad, cy - f(0.30), rad * 2, f(0.60)),
                             3.4, 6.0, 1)
        # Big white teardrop lenses (the iconic Steve Ditko design)
        pygame.draw.polygon(surf, C.WHITE, [
            (cx - f(0.20), cy - f(0.06)),
            (cx - f(0.05), cy - f(0.10)),
            (cx - f(0.02), cy + f(0.04)),
            (cx - f(0.18), cy + f(0.10)),
        ])
        pygame.draw.polygon(surf, C.WHITE, [
            (cx + f(0.20), cy - f(0.06)),
            (cx + f(0.05), cy - f(0.10)),
            (cx + f(0.02), cy + f(0.04)),
            (cx + f(0.18), cy + f(0.10)),
        ])
        # Lens outlines for sharpness
        pygame.draw.polygon(surf, webs, [
            (cx - f(0.20), cy - f(0.06)),
            (cx - f(0.05), cy - f(0.10)),
            (cx - f(0.02), cy + f(0.04)),
            (cx - f(0.18), cy + f(0.10)),
        ], 1)
        pygame.draw.polygon(surf, webs, [
            (cx + f(0.20), cy - f(0.06)),
            (cx + f(0.05), cy - f(0.10)),
            (cx + f(0.02), cy + f(0.04)),
            (cx + f(0.18), cy + f(0.10)),
        ], 1)
    elif key == "shrek":
        pygame.draw.circle(surf, (120, 170, 70), (cx, cy + f(0.02)), f(0.30))
        for ex in (cx - f(0.32), cx + f(0.32)):  # ear trumpets
            pygame.draw.ellipse(surf, (120, 170, 70), (ex - f(0.04), cy - f(0.16), f(0.10), f(0.18)))
        pygame.draw.circle(surf, C.WHITE, (cx - f(0.10), cy - f(0.04)), f(0.05))
        pygame.draw.circle(surf, C.WHITE, (cx + f(0.10), cy - f(0.04)), f(0.05))
        pygame.draw.circle(surf, (20, 20, 20), (cx - f(0.10), cy - f(0.04)), f(0.02))
        pygame.draw.circle(surf, (20, 20, 20), (cx + f(0.10), cy - f(0.04)), f(0.02))
    elif key == "chief":
        # Master Chief Mjolnir helmet — distinctive elongated dome with a
        # flat front, gold reflective visor, and a chin guard.
        armor = (40, 90, 50)
        armor_hi = (80, 140, 80)
        armor_dk = (20, 50, 28)
        visor_gold = (255, 200, 90)
        visor_hot = (255, 240, 180)
        # Helmet dome — taller-than-wide elongated ellipse
        pygame.draw.ellipse(surf, armor,
                             (cx - f(0.30), cy - f(0.34), f(0.60), f(0.70)))
        pygame.draw.ellipse(surf, armor_dk,
                             (cx - f(0.30), cy - f(0.34), f(0.60), f(0.70)), 2)
        # Top crest highlight
        pygame.draw.ellipse(surf, armor_hi,
                             (cx - f(0.18), cy - f(0.32), f(0.36), f(0.10)))
        # Visor — angular trapezoid across the eye line
        pygame.draw.polygon(surf, visor_gold, [
            (cx - f(0.22), cy - f(0.06)),
            (cx + f(0.22), cy - f(0.06)),
            (cx + f(0.18), cy + f(0.10)),
            (cx - f(0.18), cy + f(0.10)),
        ])
        # Visor sheen
        pygame.draw.polygon(surf, visor_hot, [
            (cx - f(0.16), cy - f(0.04)),
            (cx - f(0.06), cy - f(0.04)),
            (cx - f(0.10), cy + f(0.02)),
            (cx - f(0.18), cy + f(0.02)),
        ])
        # Visor frame
        pygame.draw.polygon(surf, armor_dk, [
            (cx - f(0.22), cy - f(0.06)),
            (cx + f(0.22), cy - f(0.06)),
            (cx + f(0.18), cy + f(0.10)),
            (cx - f(0.18), cy + f(0.10)),
        ], 2)
        # Chin guard
        pygame.draw.polygon(surf, armor_hi, [
            (cx - f(0.16), cy + f(0.14)),
            (cx + f(0.16), cy + f(0.14)),
            (cx + f(0.12), cy + f(0.28)),
            (cx - f(0.12), cy + f(0.28)),
        ])
    elif key == "zombie":
        pygame.draw.circle(surf, (130, 170, 110), (cx, cy), f(0.30))
        for ex in (cx - f(0.10), cx + f(0.10)):
            pygame.draw.circle(surf, (20, 30, 20), (ex, cy - f(0.02)), f(0.05))
        pygame.draw.line(surf, (60, 80, 50), (cx - f(0.20), cy - f(0.16)), (cx - f(0.10), cy - f(0.16)), 1)  # stitches
        for sx in range(int(cx - f(0.16)), int(cx + f(0.16)), max(1, f(0.06))):
            pygame.draw.line(surf, (60, 80, 50), (sx, cy + f(0.14)), (sx, cy + f(0.20)), 1)
    elif key == "astronaut":
        # White EVA helmet with a curved reflective gold/blue visor,
        # neck ring, and a small American-flag patch on the suit collar.
        shell = (240, 240, 245)
        shell_dk = (170, 170, 180)
        shell_hi = (255, 255, 255)
        visor_dk = (12, 18, 38)
        visor_blue = (60, 110, 200)
        visor_hot = (200, 230, 255)
        # Round helmet shell
        pygame.draw.circle(surf, shell, (cx, cy - f(0.04)), f(0.34))
        pygame.draw.circle(surf, shell_hi,
                            (cx - f(0.10), cy - f(0.18)), f(0.05))
        pygame.draw.circle(surf, shell_dk, (cx, cy - f(0.04)), f(0.34), 2)
        # Visor — wide bubble across the upper face
        pygame.draw.ellipse(surf, visor_dk,
                             (cx - f(0.26), cy - f(0.18), f(0.52), f(0.32)))
        pygame.draw.ellipse(surf, visor_blue,
                             (cx - f(0.24), cy - f(0.16), f(0.48), f(0.28)))
        # Earth/curve reflection on the visor
        pygame.draw.ellipse(surf, (40, 90, 160),
                             (cx - f(0.22), cy - f(0.04), f(0.36), f(0.18)))
        pygame.draw.ellipse(surf, visor_hot,
                             (cx - f(0.18), cy - f(0.14), f(0.18), f(0.08)))
        # Helmet rim around the visor
        pygame.draw.ellipse(surf, shell_dk,
                             (cx - f(0.26), cy - f(0.18), f(0.52), f(0.32)), 2)
        # Neck ring / chest strip
        pygame.draw.rect(surf, shell_dk,
                          (cx - f(0.20), cy + f(0.24), f(0.40), f(0.06)))
        pygame.draw.rect(surf, shell_hi,
                          (cx - f(0.20), cy + f(0.30), f(0.40), f(0.04)))
        # Suit collar
        pygame.draw.rect(surf, shell,
                          (cx - f(0.26), cy + f(0.32), f(0.52), f(0.10)))
    elif key == "ash":
        pygame.draw.circle(surf, skin, (cx, cy + f(0.04)), f(0.26))
        pygame.draw.ellipse(surf, (200, 40, 40), (cx - f(0.30), cy - f(0.30), f(0.60), f(0.24)))  # cap top
        pygame.draw.rect(surf, C.WHITE, (cx - f(0.30), cy - f(0.14), f(0.60), f(0.08)))             # cap band
        pygame.draw.ellipse(surf, (60, 160, 90), (cx - f(0.10), cy - f(0.13), f(0.20), f(0.07)))  # logo
        for ex in (cx - f(0.09), cx + f(0.09)):
            pygame.draw.circle(surf, (30, 30, 30), (ex, cy + f(0.02)), f(0.03))
    elif key == "mewtwo":
        # Mewtwo (Pokemon) — distinct silhouette: pear-shaped head with two
        # backswept ears, large purple-rim eyes, neck tube curving back to
        # the skull, and a hint of the iconic purple body below.
        body_purple = (210, 180, 220)
        body_pink = (245, 200, 215)
        body_dk = (140, 110, 160)
        eye_purple = (110, 60, 160)
        eye_hot = (220, 180, 250)
        # Head — pear shape, narrow at the top, wide at the cheeks
        pygame.draw.polygon(surf, body_purple, [
            (cx, cy - f(0.40)),                 # top of skull
            (cx + f(0.22), cy - f(0.20)),       # right temple
            (cx + f(0.26), cy + f(0.04)),       # right cheek
            (cx + f(0.16), cy + f(0.22)),       # right jaw
            (cx - f(0.16), cy + f(0.22)),       # left jaw
            (cx - f(0.26), cy + f(0.04)),       # left cheek
            (cx - f(0.22), cy - f(0.20)),       # left temple
        ])
        # Forehead highlight
        pygame.draw.polygon(surf, body_pink, [
            (cx, cy - f(0.36)),
            (cx + f(0.10), cy - f(0.20)),
            (cx - f(0.10), cy - f(0.20)),
        ])
        # Head outline
        pygame.draw.polygon(surf, body_dk, [
            (cx, cy - f(0.40)),
            (cx + f(0.22), cy - f(0.20)),
            (cx + f(0.26), cy + f(0.04)),
            (cx + f(0.16), cy + f(0.22)),
            (cx - f(0.16), cy + f(0.22)),
            (cx - f(0.26), cy + f(0.04)),
            (cx - f(0.22), cy - f(0.20)),
        ], 2)
        # Two ears swept back from the top of the skull
        pygame.draw.polygon(surf, body_purple, [
            (cx - f(0.10), cy - f(0.38)),
            (cx - f(0.30), cy - f(0.46)),
            (cx - f(0.16), cy - f(0.24)),
        ])
        pygame.draw.polygon(surf, body_purple, [
            (cx + f(0.10), cy - f(0.38)),
            (cx + f(0.30), cy - f(0.46)),
            (cx + f(0.16), cy - f(0.24)),
        ])
        pygame.draw.polygon(surf, body_dk, [
            (cx - f(0.10), cy - f(0.38)),
            (cx - f(0.30), cy - f(0.46)),
            (cx - f(0.16), cy - f(0.24)),
        ], 1)
        pygame.draw.polygon(surf, body_dk, [
            (cx + f(0.10), cy - f(0.38)),
            (cx + f(0.30), cy - f(0.46)),
            (cx + f(0.16), cy - f(0.24)),
        ], 1)
        # Eyes — large almond-shaped, deep purple
        for ex in (cx - f(0.11), cx + f(0.11)):
            pygame.draw.ellipse(surf, eye_purple,
                                 (ex - f(0.05), cy - f(0.06), f(0.10), f(0.10)))
            pygame.draw.ellipse(surf, eye_hot,
                                 (ex - f(0.04), cy - f(0.05), f(0.04), f(0.04)))
        # Small mouth — short line
        pygame.draw.line(surf, body_dk,
                          (cx - f(0.04), cy + f(0.12)),
                          (cx + f(0.04), cy + f(0.12)), 2)
        # Iconic neck tube — thick curve from base of skull around to back
        pygame.draw.arc(surf, body_dk,
                         (cx + f(0.06), cy + f(0.10), f(0.32), f(0.34)),
                         -1.4, 1.2, 5)
        pygame.draw.arc(surf, body_purple,
                         (cx + f(0.08), cy + f(0.12), f(0.28), f(0.30)),
                         -1.4, 1.2, 3)
        # Suggested shoulders peeking under the head
        pygame.draw.ellipse(surf, body_purple,
                             (cx - f(0.22), cy + f(0.22), f(0.44), f(0.18)))
    elif key == "stinkn_candle":
        # Secret 13th skin from the Stink'n artwork: tall green wax candle
        # with a melt-drip down the left side, topped by an oversized curling
        # yellow flame arcing back to the left (the brand silhouette).
        wax = (180, 220, 80)
        wax_dk = (130, 170, 50)
        flame_orange = (240, 170, 40)
        flame_yellow = C.STINKN_YELLOW
        ink = C.STINKN_INK
        # Candle body — vertical, lower-center.
        pygame.draw.rect(surf, wax,
                         (cx - f(0.10), cy + f(0.02), f(0.20), f(0.40)))
        # Melt drip on the left
        pygame.draw.polygon(surf, wax, [
            (cx - f(0.10), cy + f(0.08)), (cx - f(0.18), cy + f(0.28)),
            (cx - f(0.14), cy + f(0.44)), (cx - f(0.10), cy + f(0.30))])
        # Right-side wax shading
        pygame.draw.rect(surf, wax_dk,
                         (cx + f(0.04), cy + f(0.02), f(0.06), f(0.40)))
        # Candle outline
        pygame.draw.rect(surf, ink,
                         (cx - f(0.10), cy + f(0.02), f(0.20), f(0.40)), 1)
        # Wick poking out the top
        pygame.draw.line(surf, ink, (cx, cy + f(0.02)), (cx, cy - f(0.05)), 1)
        # Big curling yellow flame, biased left and back.
        pygame.draw.ellipse(surf, flame_yellow,
                            (cx - f(0.32), cy - f(0.40), f(0.44), f(0.34)))
        pygame.draw.polygon(surf, flame_yellow, [
            (cx - f(0.30), cy - f(0.18)),
            (cx - f(0.46), cy - f(0.06)),
            (cx - f(0.36), cy - f(0.30))])
        # Inner orange hot core
        pygame.draw.ellipse(surf, flame_orange,
                            (cx - f(0.20), cy - f(0.30), f(0.26), f(0.24)))
        # Thick ink outline on the flame (per the artwork style)
        pygame.draw.ellipse(surf, ink,
                            (cx - f(0.32), cy - f(0.40), f(0.44), f(0.34)), 2)
    else:
        pygame.draw.circle(surf, (150, 150, 150), (cx, cy), f(0.3), 2)

    _SPRITE_CACHE[cache_key] = surf
    return surf


def _draw_strain_motif(surf, motif, cx, cy, r, color, ink):
    """Draw a small per-strain emblem (radius r) on the candle label."""
    if motif == "cake":
        for i, w in enumerate((r * 1.6, r * 1.1, r * 0.6)):
            yy = cy + r - i * r * 0.7
            pygame.draw.rect(surf, color, (cx - w / 2, yy - r * 0.5, w, r * 0.55))
    elif motif == "leaf":
        pygame.draw.line(surf, ink, (cx, cy + r), (cx, cy - r), 2)
        pygame.draw.ellipse(surf, color, (cx - r, cy - r, r, r * 1.4))
        pygame.draw.ellipse(surf, color, (cx, cy - r, r, r * 1.4))
    elif motif == "cloud":
        for dx, dy, rr in ((-r * 0.5, 0, r * 0.7), (r * 0.5, 0, r * 0.7), (0, -r * 0.4, r * 0.8)):
            pygame.draw.circle(surf, color, (int(cx + dx), int(cy + dy)), int(rr))
    elif motif == "star":
        pts = []
        for i in range(10):
            ang = -math.pi / 2 + i * math.pi / 5
            rad = r if i % 2 == 0 else r * 0.45
            pts.append((cx + rad * math.cos(ang), cy + rad * math.sin(ang)))
        pygame.draw.polygon(surf, color, pts)
    elif motif == "candy":
        pygame.draw.circle(surf, color, (cx, cy), int(r * 0.7))
        for sgn in (-1, 1):
            pygame.draw.polygon(surf, color, [
                (cx + sgn * r * 0.6, cy - r * 0.5), (cx + sgn * r * 1.1, cy),
                (cx + sgn * r * 0.6, cy + r * 0.5)])
    elif motif == "glue":
        pygame.draw.circle(surf, color, (cx, cy), int(r * 0.8))
        pygame.draw.circle(surf, color, (int(cx - r * 0.5), int(cy + r * 0.4)), int(r * 0.4))
        pygame.draw.circle(surf, color, (int(cx + r * 0.5), int(cy + r * 0.5)), int(r * 0.3))
    elif motif == "cherry":
        pygame.draw.circle(surf, color, (int(cx - r * 0.45), int(cy + r * 0.4)), int(r * 0.5))
        pygame.draw.circle(surf, color, (int(cx + r * 0.45), int(cy + r * 0.4)), int(r * 0.5))
        pygame.draw.line(surf, ink, (int(cx - r * 0.45), int(cy + r * 0.4)), (cx, int(cy - r)), 2)
        pygame.draw.line(surf, ink, (int(cx + r * 0.45), int(cy + r * 0.4)), (cx, int(cy - r)), 2)
    elif motif == "splash":
        pygame.draw.circle(surf, color, (cx, cy), int(r * 0.7))
        for ang in range(0, 360, 60):
            a = math.radians(ang)
            pygame.draw.circle(surf, color, (int(cx + r * 1.1 * math.cos(a)), int(cy + r * 1.1 * math.sin(a))), max(1, int(r * 0.18)))
    elif motif == "apple":
        pygame.draw.circle(surf, color, (cx, cy + int(r * 0.1)), int(r * 0.8))
        pygame.draw.line(surf, ink, (cx, int(cy - r * 0.6)), (cx, int(cy - r)), 2)
        pygame.draw.ellipse(surf, (90, 160, 60), (cx, int(cy - r), int(r * 0.6), int(r * 0.4)))
    elif motif == "lemon":
        pygame.draw.ellipse(surf, color, (cx - r, cy - int(r * 0.6), 2 * r, int(r * 1.2)))
    elif motif == "orange":
        pygame.draw.circle(surf, color, (cx, cy), int(r * 0.85))
        for ang in range(0, 360, 45):
            a = math.radians(ang)
            pygame.draw.line(surf, ink, (cx, cy), (int(cx + r * 0.85 * math.cos(a)), int(cy + r * 0.85 * math.sin(a))), 1)
    else:
        pygame.draw.circle(surf, color, (cx, cy), int(r * 0.7))


def _orange_lambo_sprite(size: int) -> pygame.Surface:
    """Tiny pixel Lambo in Bitcoin orange — the Jekyll Survivor reward icon."""
    cache_key = f"orange_lambo_{size}"
    if cache_key in _SPRITE_CACHE:
        return _SPRITE_CACHE[cache_key]
    s = size
    surf = _new_surface(s, s)

    def f(v: float) -> int:
        return int(v * s)

    body = C.BITCOIN_ORANGE
    body_dk = (200, 110, 10)
    ink = C.STINKN_INK
    gold = C.GOLD_YELLOW
    gold_dk = (190, 150, 20)
    # Ground shadow
    pygame.draw.ellipse(surf, (0, 0, 0, 90), (f(0.04), f(0.82), f(0.92), f(0.08)))
    # Classic Countach wedge — extra-long nose (rear-mid-engine proportions push
    # the cabin back toward the rear axle), very low slung, sharp angles.
    # Nose at the right; rear at the left.
    body_pts = [
        (f(0.04), f(0.72)),  # rear bumper
        (f(0.06), f(0.62)),  # rear deck
        (f(0.20), f(0.58)),  # roof rear
        (f(0.30), f(0.50)),  # roof peak (cabin pushed back)
        (f(0.50), f(0.50)),  # roof front
        (f(0.58), f(0.60)),  # cowl
        (f(0.96), f(0.68)),  # long sloping nose
        (f(0.98), f(0.76)),  # nose tip
        (f(0.04), f(0.76)),  # back along the bottom
    ]
    pygame.draw.polygon(surf, body, body_pts)
    # Lower rocker panel shading
    pygame.draw.polygon(surf, body_dk, [
        (f(0.04), f(0.72)), (f(0.98), f(0.72)),
        (f(0.98), f(0.76)), (f(0.04), f(0.76))])
    # Trapezoidal windshield (single sharp wedge).
    pygame.draw.polygon(surf, C.WHITE, [
        (f(0.31), f(0.52)), (f(0.49), f(0.52)),
        (f(0.55), f(0.60)), (f(0.36), f(0.60))])
    pygame.draw.polygon(surf, (180, 220, 240), [
        (f(0.33), f(0.54)), (f(0.48), f(0.54)),
        (f(0.53), f(0.60)), (f(0.37), f(0.60))])
    # Side window — long, slim.
    pygame.draw.polygon(surf, (60, 140, 180), [
        (f(0.21), f(0.58)), (f(0.31), f(0.52)),
        (f(0.36), f(0.60)), (f(0.21), f(0.62))])
    # Scissor-door cut line (the iconic detail).
    pygame.draw.line(surf, ink, (f(0.32), f(0.60)), (f(0.20), f(0.76)), 1)
    pygame.draw.line(surf, ink, (f(0.32), f(0.60)), (f(0.32), f(0.72)), 1)
    # Side intake just ahead of the rear wheel (Countach signature).
    pygame.draw.polygon(surf, ink, [
        (f(0.10), f(0.66)), (f(0.20), f(0.64)),
        (f(0.20), f(0.70)), (f(0.10), f(0.70))])
    # Rear engine-cover louvers
    for lx in (f(0.08), f(0.11), f(0.14), f(0.17)):
        pygame.draw.line(surf, ink, (lx, f(0.60)), (lx, f(0.66)), 1)
    # White pop-up headlights at the front, two stacked rectangles.
    pygame.draw.rect(surf, C.WHITE, (f(0.88), f(0.64), f(0.07), f(0.025)))
    pygame.draw.rect(surf, C.WHITE, (f(0.88), f(0.67), f(0.07), f(0.025)))
    pygame.draw.rect(surf, (255, 255, 220), (f(0.93), f(0.64), f(0.02), f(0.055)))  # hot edge
    # Slim red tail light
    pygame.draw.rect(surf, (220, 40, 40), (f(0.05), f(0.62), f(0.05), f(0.03)))
    # Wide low wheels with GOLD rims.
    for wx in (f(0.20), f(0.80)):
        pygame.draw.circle(surf, ink, (wx, f(0.78)), f(0.10))
        pygame.draw.circle(surf, gold_dk, (wx, f(0.78)), f(0.075))
        pygame.draw.circle(surf, gold, (wx, f(0.78)), f(0.06))
        # Five-spoke rim detail
        import math as _m
        for spoke in range(5):
            a = _m.radians(spoke * 72)
            ex = int(wx + f(0.055) * _m.cos(a))
            ey = int(f(0.78) + f(0.055) * _m.sin(a))
            pygame.draw.line(surf, gold_dk, (wx, f(0.78)), (ex, ey), 1)
        pygame.draw.circle(surf, ink, (wx, f(0.78)), f(0.018))
    # Outline last so the wedge silhouette stays sharp.
    pygame.draw.polygon(surf, ink, body_pts, 2)

    _SPRITE_CACHE[cache_key] = surf
    return surf


def secret_locked_sprite(size: int = 64) -> pygame.Surface:
    """Gold '?' card shown while the Jekyll Survivor milestone is still locked."""
    cache_key = f"secret_locked_{size}"
    if cache_key in _SPRITE_CACHE:
        return _SPRITE_CACHE[cache_key]
    s = size
    surf = _new_surface(s, s)

    def f(v: float) -> int:
        return int(v * s)

    # Dark card with gold border.
    pygame.draw.rect(surf, (28, 22, 34), (f(0.05), f(0.05), f(0.90), f(0.90)),
                     border_radius=f(0.10))
    pygame.draw.rect(surf, C.GOLD_YELLOW, (f(0.05), f(0.05), f(0.90), f(0.90)),
                     max(2, f(0.025)), border_radius=f(0.10))
    # Big gold '?'.
    try:
        font = pygame.font.SysFont("Arial Black,Impact,Arial", int(s * 0.65), bold=True)
    except Exception:
        font = pygame.font.SysFont(None, int(s * 0.7), bold=True)
    q = font.render("?", True, C.GOLD_YELLOW)
    surf.blit(q, q.get_rect(center=(s // 2, s // 2 + int(s * 0.04))))

    _SPRITE_CACHE[cache_key] = surf
    return surf


def candle_sprite(strain_key: str, size: int = 64,
                   unlocked: bool = True) -> pygame.Surface:
    """Return a Stink'n strain candle sprite for the milestones screen.

    Drawn as an actual candle (wax body + wick + base), not the product tin.
    The flame above the wick lights only when ``unlocked`` is True — that's
    the user-facing tell for whether a milestone has been earned. Locked
    candles render dimmer wax and show only the unlit wick.

    Special-cased: 'orange_lambo' renders the Orange Lambo reward instead
    (used for the Jekyll Survivor milestone once unlocked).
    """
    if strain_key == "orange_lambo":
        return _orange_lambo_sprite(size)

    cache_key = f"candle_{strain_key}_{size}_{unlocked}"
    if cache_key in _SPRITE_CACHE:
        return _SPRITE_CACHE[cache_key]

    name, wax, accent, _motif = C.STINKN_STRAIN.get(
        strain_key, ("?", (200, 200, 200), (240, 240, 240), "dot"))
    s = size
    surf = _new_surface(s, s)
    cx = s // 2

    def f(v: float) -> int:
        return int(v * s)

    # Dim the palette when the milestone is still locked so the candle
    # reads as cold/unlit at a glance.
    def dim(c: tuple[int, int, int], k: float = 0.45) -> tuple[int, int, int]:
        return (int(c[0] * k), int(c[1] * k), int(c[2] * k))

    wax_lit = wax
    wax_dim = dim(wax)
    wax_color = wax_lit if unlocked else wax_dim
    wax_shadow = tuple(max(0, c - 50) for c in wax_color[:3])
    wax_hi = tuple(min(255, c + 60) for c in wax_color[:3])

    # ── Saucer base ──────────────────────────────────────────────────
    base_y = f(0.82)
    base_w = f(0.66)
    base_x = cx - base_w // 2
    pygame.draw.ellipse(surf, (60, 60, 70),
                         (base_x, base_y, base_w, f(0.10)))
    pygame.draw.ellipse(surf, (95, 95, 110),
                         (base_x, base_y - 2, base_w, f(0.06)))

    # ── Wax body ─────────────────────────────────────────────────────
    body_x = cx - f(0.22)
    body_y = f(0.26)
    body_w = f(0.44)
    body_h = f(0.56)
    pygame.draw.rect(surf, wax_color,
                      (body_x, body_y, body_w, body_h),
                      border_radius=f(0.04))
    # Side shadow + highlight to imply cylindrical wax
    pygame.draw.line(surf, wax_shadow,
                      (body_x + body_w - 2, body_y + 4),
                      (body_x + body_w - 2, body_y + body_h - 4), 2)
    pygame.draw.line(surf, wax_hi,
                      (body_x + 3, body_y + 4),
                      (body_x + 3, body_y + body_h - 6), 1)
    # Pooled wax dip at the top (subtle ellipse)
    pygame.draw.ellipse(surf, wax_shadow,
                         (body_x + 2, body_y - 2, body_w - 4, f(0.08)))
    pygame.draw.ellipse(surf, wax_color,
                         (body_x + 4, body_y, body_w - 8, f(0.06)))

    # ── Strain label band across the candle ──────────────────────────
    # Black band with the strain name in yellow — full word so each
    # candle is identifiable without needing to focus it.
    label_y = body_y + f(0.30)
    label_h = f(0.18)
    pygame.draw.rect(surf, (18, 14, 22),
                      (body_x + 2, label_y, body_w - 4, label_h))
    pygame.draw.rect(surf, (50, 40, 60),
                      (body_x + 2, label_y, body_w - 4, label_h), 1)

    yellow = C.STINKN_YELLOW if unlocked else dim(C.STINKN_YELLOW, 0.55)
    try:
        lfont = pygame.font.SysFont(
            "Arial Black,Impact,Arial", max(8, int(s * 0.16)), bold=True)
    except Exception:
        lfont = pygame.font.SysFont(None, max(9, int(s * 0.18)), bold=True)
    label_text = lfont.render(name.upper(), True, yellow)
    # Scale-to-fit so even long strain names stay readable.
    max_w = body_w - 8
    if label_text.get_width() > max_w:
        scale = max_w / label_text.get_width()
        label_text = pygame.transform.smoothscale(
            label_text,
            (int(label_text.get_width() * scale),
             int(label_text.get_height() * scale)))
    surf.blit(label_text, label_text.get_rect(
        center=(cx, label_y + label_h // 2)))

    # ── Wick ─────────────────────────────────────────────────────────
    wick_x = cx
    wick_top = f(0.16)
    wick_bottom = body_y + 1
    pygame.draw.line(surf, (30, 22, 16),
                      (wick_x, wick_top), (wick_x, wick_bottom), 2)

    # ── Flame — only when the milestone is unlocked ──────────────────
    if unlocked:
        # Outer glow halo
        halo = pygame.Surface((s, s), pygame.SRCALPHA)
        pygame.draw.circle(halo, (255, 200, 80, 70),
                            (wick_x, wick_top - f(0.04)), f(0.16))
        surf.blit(halo, (0, 0))
        # Outer flame (orange teardrop)
        pygame.draw.polygon(surf, (250, 140, 30), [
            (wick_x, wick_top - f(0.18)),
            (wick_x - f(0.06), wick_top - f(0.03)),
            (wick_x, wick_top + f(0.02)),
            (wick_x + f(0.06), wick_top - f(0.03)),
        ])
        # Inner flame (bright yellow)
        pygame.draw.polygon(surf, C.STINKN_YELLOW, [
            (wick_x, wick_top - f(0.13)),
            (wick_x - f(0.035), wick_top - f(0.02)),
            (wick_x, wick_top + f(0.01)),
            (wick_x + f(0.035), wick_top - f(0.02)),
        ])
        # Hot core (white)
        pygame.draw.polygon(surf, (255, 255, 230), [
            (wick_x, wick_top - f(0.08)),
            (wick_x - f(0.015), wick_top - f(0.01)),
            (wick_x + f(0.015), wick_top - f(0.01)),
        ])

    _SPRITE_CACHE[cache_key] = surf
    return surf


def binary_rain_layer(width: int, height: int, elapsed: float,
                      unlocked: bool = False) -> pygame.Surface:
    """A Matrix-style blinking-binary background for the secret-level card.

    Drawn per-frame (no caching) so the blink reads as live animation. Dim
    green while the milestone is locked (scrambled / encrypted feel); bright
    green once unlocked (decrypted). Stable per-column glyph stream seeded by
    column index so adjacent frames stay coherent.
    """
    import random as _r

    surf = _new_surface(width, height)
    # Dark panel background.
    pygame.draw.rect(surf, (6, 10, 6), (0, 0, width, height))

    try:
        font = pygame.font.SysFont("Courier,Menlo,Monaco,Consolas", 14, bold=True)
    except Exception:
        font = pygame.font.SysFont(None, 16, bold=True)
    glyph_w, glyph_h = 10, 14

    dim = (0, 110, 40) if unlocked else (0, 70, 30)
    bright = (110, 255, 130) if unlocked else (70, 200, 90)
    head = (220, 255, 220) if unlocked else (180, 230, 180)

    n_cols = max(1, width // glyph_w)
    for c in range(n_cols):
        # Deterministic per-column stream so the rain looks consistent across
        # frames, but each column has its own phase + drop speed.
        col_seed = c * 9973
        rng = _r.Random(col_seed)
        speed = 35 + rng.random() * 70             # px/sec downward
        phase = rng.random() * 4.0                  # column phase offset (s)
        head_y = ((elapsed + phase) * speed) % (height + 80) - 40
        trail = 8 + rng.randint(0, 6)
        # Blink: every column flickers slightly out of phase.
        blink_on = ((elapsed * 6 + phase * 3) % 1.0) > 0.18

        x = c * glyph_w
        for k in range(trail):
            y = int(head_y - k * glyph_h)
            if y < -glyph_h or y > height:
                continue
            # Glyph per (col, row) cycles every ~0.4s.
            tick = int((elapsed + phase + k * 0.05) * 2.5)
            bit = "1" if ((col_seed ^ (y * 31) ^ tick) & 1) else "0"
            if k == 0 and blink_on:
                color = head
            elif k < 3:
                color = bright
            else:
                # Fade tail
                t = 1.0 - (k / trail)
                color = (
                    int(dim[0] + (bright[0] - dim[0]) * t),
                    int(dim[1] + (bright[1] - dim[1]) * t),
                    int(dim[2] + (bright[2] - dim[2]) * t),
                )
            g = font.render(bit, True, color)
            surf.blit(g, (x, y))

    return surf


def attachment_spark_sprite(attachment_key: str, size: int = 18,
                            angle_deg: float = 0.0) -> pygame.Surface:
    """Return a small rotating spark sprite for the given attachment.

    Cannabis leaf, energy sword, or flaming pirate sword. Rotated at angle_deg
    so a fan of sparks reads as different orientations.
    """
    base_key = f"spark_base_{attachment_key}_{size}"
    if base_key not in _SPRITE_CACHE:
        s = size
        surf = _new_surface(s, s)
        cx = cy = s // 2

        def f(v: float) -> int:
            return int(v * s)

        if attachment_key == "cannabis_leaves":
            # Recognizable seven-leaflet marijuana fan leaf. Each leaflet is a
            # lanceolate (lance-shaped) blade with a darker midrib and serrated
            # edges, radiating from a central node. The middle leaflet is the
            # longest; outer leaflets get progressively shorter.
            # v0.13.58: punchier palette so the leaf pops against the black
            # gameplay background instead of reading as a green smear.
            leaf_lt = (170, 240, 110)
            leaf = (110, 210, 80)
            leaf_dk = (55, 140, 55)
            ink = (10, 60, 25)
            node_x, node_y = cx, cy + f(0.18)
            # Thin stem (petiole) from the base of the leaf to the node.
            pygame.draw.line(surf, leaf_dk,
                             (node_x, cy + f(0.46)), (node_x, node_y), 2)

            # Lanceolate leaflet drawer — base near the node, tip out along
            # angle `a` (radians, 0 = up). Length and width scale with `scale`.
            def draw_leaflet(a: float, length: int, width: int) -> None:
                sin_a, cos_a = math.sin(a), math.cos(a)
                # Tip + base coords
                tx = node_x + int(length * sin_a)
                ty = node_y - int(length * cos_a)
                # Two "shoulder" points partway up the leaflet, perpendicular
                # to the leaflet axis, give the lance shape (widest in the
                # lower third, tapering to the tip).
                px, py = -cos_a, -sin_a   # perpendicular (left-of-axis)
                sh_t = 0.32               # shoulder along axis (0 = base)
                sx = node_x + int(length * sin_a * sh_t)
                sy = node_y - int(length * cos_a * sh_t)
                lx, ly = sx + int(width * px), sy + int(width * py)
                rx, ry = sx - int(width * px), sy - int(width * py)
                # Tail point — a small notch at the base sides for the
                # "shoulder dip" cannabis leaflets have.
                tail_t = 0.10
                ttx = node_x + int(length * sin_a * tail_t)
                tty = node_y - int(length * cos_a * tail_t)
                ltx, lty = ttx + int(width * 0.45 * px), tty + int(width * 0.45 * py)
                rtx, rty = ttx - int(width * 0.45 * px), tty - int(width * 0.45 * py)
                # Fill (left half darker, right half brighter — implies light)
                pygame.draw.polygon(surf, leaf,
                                    [(node_x, node_y), (ltx, lty), (lx, ly),
                                     (tx, ty), (rx, ry), (rtx, rty)])
                # Highlight along the right (light-facing) edge.
                pygame.draw.polygon(surf, leaf_lt,
                                    [(node_x, node_y), (rtx, rty),
                                     (rx, ry), (tx, ty)])
                # Darker midrib straight down the leaflet's spine.
                pygame.draw.line(surf, leaf_dk,
                                 (node_x, node_y), (tx, ty), 1)
                # Serrated edge: a few small notch ticks along the left side.
                for t in (0.45, 0.62, 0.78):
                    ex = node_x + int(length * sin_a * t)
                    ey = node_y - int(length * cos_a * t)
                    # offset slightly into the leaf and a tick outward
                    pygame.draw.line(surf, leaf_dk,
                                     (ex + int(width * 0.18 * px),
                                      ey + int(width * 0.18 * py)),
                                     (ex + int(width * 0.45 * px),
                                      ey + int(width * 0.45 * py)), 1)
                # Outline silhouette
                pygame.draw.polygon(surf, ink,
                                    [(node_x, node_y), (ltx, lty), (lx, ly),
                                     (tx, ty), (rx, ry), (rtx, rty)], 1)

            # Nine leaflets fanning across ~240° (was 7 across ~172°) so
            # the silhouette reads as a fuller, rounder traditional fan
            # leaf instead of a vertical sliver (v0.13.59 user request).
            # Leaflets overlap slightly at the base to look dense.
            spec = [
                (0.0,    f(0.50), f(0.12)),   # central (taller + wider)
                (-0.45,  f(0.46), f(0.11)),   # inner pair
                ( 0.45,  f(0.46), f(0.11)),
                (-0.90,  f(0.40), f(0.10)),   # mid pair
                ( 0.90,  f(0.40), f(0.10)),
                (-1.35,  f(0.32), f(0.09)),   # outer pair
                ( 1.35,  f(0.32), f(0.09)),
                (-1.75,  f(0.24), f(0.08)),   # tip pair (pointing below
                ( 1.75,  f(0.24), f(0.08)),   #   horizontal — completes
            ]                                  #   the round shape)
            # Draw outer-first so the central leaflet sits on top.
            for a, length, width in sorted(spec, key=lambda t: -abs(t[0])):
                draw_leaflet(a, length, width)

            # Central node bead
            pygame.draw.circle(surf, ink, (node_x, node_y), max(1, f(0.04)))
        elif attachment_key == "halo_sword":
            # Halo Covenant energy sword: bronze hilt at the TOP with two
            # parallel curved blades arcing downward to sharp tips. Cyan-white
            # core with a thin blue glow OUTLINING the silhouette (no diffuse
            # halo).
            # v0.13.52: softened from near-white core toward a cooler
            # blue palette — the bright cyan strobed at 9/sec was
            # uncomfortable to look at.
            blade_core = (180, 220, 240)
            blade_mid = (90, 160, 210)
            blade_dk = (30, 80, 150)
            glow_blue = (70, 130, 200)
            bronze = (180, 110, 70)
            bronze_dk = (110, 60, 30)

            # Bronze hilt at the top — curved mandible shape.
            pygame.draw.ellipse(surf, bronze,
                                (cx - f(0.30), f(0.10), f(0.60), f(0.20)))
            pygame.draw.ellipse(surf, bronze_dk,
                                (cx - f(0.30), f(0.10), f(0.60), f(0.20)), 1)
            # Central V-notch of the hilt pointing down between the blades.
            pygame.draw.polygon(surf, bronze_dk, [
                (cx - f(0.05), f(0.20)), (cx + f(0.05), f(0.20)),
                (cx, f(0.32))])

            # Two parallel curved blades.
            left_blade = [
                (cx - f(0.06), f(0.22)),
                (cx - f(0.22), f(0.26)),
                (cx - f(0.14), f(0.55)),
                (cx - f(0.10), f(0.92)),
                (cx - f(0.04), f(0.92)),
                (cx - f(0.03), f(0.40)),
            ]
            right_blade = [
                (cx + f(0.06), f(0.22)),
                (cx + f(0.22), f(0.26)),
                (cx + f(0.14), f(0.55)),
                (cx + f(0.10), f(0.92)),
                (cx + f(0.04), f(0.92)),
                (cx + f(0.03), f(0.40)),
            ]
            for blade in (left_blade, right_blade):
                pygame.draw.polygon(surf, blade_mid, blade)
                pygame.draw.polygon(surf, blade_dk, blade, 1)
                # Thin glow OUTLINE only — traces the blade edges, no halo.
                pygame.draw.polygon(surf, glow_blue, blade, 2)
            # Hot white core line down the inside of each blade.
            pygame.draw.line(surf, blade_core,
                             (cx - f(0.05), f(0.30)), (cx - f(0.07), f(0.90)), 1)
            pygame.draw.line(surf, blade_core,
                             (cx + f(0.05), f(0.30)), (cx + f(0.07), f(0.90)), 1)
        elif attachment_key == "pirate_sword":
            # Curved cutlass blade with flame licks along the back.
            blade = (220, 220, 230)
            blade_dk = (140, 140, 155)
            hilt = (90, 50, 20)
            gold = C.GOLD_YELLOW
            flame_out = (230, 80, 30)
            flame_in = (255, 200, 60)
            # Slight curve approximated with two arcs.
            pygame.draw.polygon(surf, blade, [
                (cx - f(0.04), f(0.10)),
                (cx + f(0.06), f(0.10)),
                (cx + f(0.10), f(0.70)),
                (cx - f(0.04), f(0.70))])
            pygame.draw.line(surf, blade_dk, (cx - f(0.04), f(0.10)),
                             (cx - f(0.04), f(0.70)), 1)
            # Crossguard + grip + pommel.
            pygame.draw.rect(surf, gold, (cx - f(0.14), f(0.70), f(0.28), f(0.06)))
            pygame.draw.rect(surf, hilt, (cx - f(0.05), f(0.76), f(0.10), f(0.14)))
            pygame.draw.circle(surf, gold, (cx, f(0.92)), f(0.05))
            # Flames licking along the blade's back edge (left side).
            for i, y_frac in enumerate((0.20, 0.35, 0.50)):
                fy = int(y_frac * size)
                pygame.draw.polygon(surf, flame_out, [
                    (cx - f(0.04), fy + f(0.06)),
                    (cx - f(0.20), fy - f(0.02)),
                    (cx - f(0.04), fy - f(0.08))])
                pygame.draw.polygon(surf, flame_in, [
                    (cx - f(0.04), fy + f(0.03)),
                    (cx - f(0.13), fy),
                    (cx - f(0.04), fy - f(0.05))])
        else:
            pygame.draw.circle(surf, (200, 200, 200), (cx, cy), max(2, f(0.30)))
        _SPRITE_CACHE[base_key] = surf

    base = _SPRITE_CACHE[base_key]
    if angle_deg == 0:
        return base
    # Rotation cache so the spinning sparks stay cheap to draw.
    rot_key = f"{base_key}_rot_{int(angle_deg) % 360}"
    if rot_key in _SPRITE_CACHE:
        return _SPRITE_CACHE[rot_key]
    rot = pygame.transform.rotate(base, angle_deg)
    _SPRITE_CACHE[rot_key] = rot
    return rot


def _stinkn_logo_path():
    """Return a Path to a user-supplied Stink'n logo if present, else None.

    Searches both the source-tree layout AND the PyInstaller frozen-bundle
    _MEIPASS layout, so the real logo loads correctly inside a packaged
    .app (closes code-review #3 — previously the bundled logo.jpeg was
    invisible to the frozen .app because this loader didn't check _MEIPASS).
    """
    import sys
    from pathlib import Path
    pkg_dir = Path(__file__).resolve().parent
    candidates_dirs = [
        pkg_dir.parent / "assets" / "stinkn",                    # source layout
        pkg_dir / "assets" / "stinkn",                            # alt
    ]
    meipass = getattr(sys, "_MEIPASS", None)
    if meipass:
        candidates_dirs.append(Path(meipass) / "assets" / "stinkn")
    for assets in candidates_dirs:
        if not assets.is_dir():
            continue
        candidates = [
            C.STINKN_LOGO_FILENAME + ext for ext in (".png", ".jpg", ".jpeg", "")
        ] + ["logo.png", "logo.jpg", "logo.jpeg"]
        for name in candidates:
            p = assets / name
            if p.is_file():
                return p
        # Any image in the folder as a last resort.
        for p in sorted(assets.iterdir()):
            if p.suffix.lower() in (".png", ".jpg", ".jpeg"):
                return p
    return None


def _strip_white_background(img: pygame.Surface,
                            threshold: int = 235) -> pygame.Surface:
    """Make near-white pixels transparent so a JPEG logo can sit on any bg.

    Walks every pixel once; any (R, G, B) where all three channels are >=
    threshold gets alpha = 0. Slightly faster than per-channel checks while
    still cleaning up the typical white-cardstock backgrounds in scanned
    brand assets. Cheap because logos are small (~200-400 px wide) and the
    result is cached by the caller.
    """
    out = img.copy().convert_alpha()
    w, h = out.get_size()
    for x in range(w):
        for y in range(h):
            r, g, b, _ = out.get_at((x, y))
            if r >= threshold and g >= threshold and b >= threshold:
                out.set_at((x, y), (r, g, b, 0))
    return out


def stinkn_logo(width: int = 360) -> pygame.Surface:
    """Return the Stink'n logo: the real image if supplied, else a drawn fallback.

    Drop the brand logo into assets/stinkn/ (any image, or named per
    constants.STINKN_LOGO_FILENAME) to use the official art.
    """
    cache_key = f"stinkn_logo_{width}"
    if cache_key in _SPRITE_CACHE:
        return _SPRITE_CACHE[cache_key]

    path = _stinkn_logo_path()
    if path is not None:
        try:
            img = pygame.image.load(str(path)).convert_alpha()
            # JPEGs don't carry alpha — color-key any near-white pixels to
            # transparent so the brand art sits on the screen background
            # without a white box around it (fix per user request 2026-06-17).
            if path.suffix.lower() in (".jpg", ".jpeg"):
                img = _strip_white_background(img)
            scale = width / img.get_width()
            img = pygame.transform.smoothscale(
                img, (width, int(img.get_height() * scale)))
            _SPRITE_CACHE[cache_key] = img
            return img
        except (pygame.error, FileNotFoundError):
            pass

    # Procedural fallback designed to closely echo the official Stink'n brand
    # art: bold cartoon purple "STINK'N" with a thick black outline, the "I"
    # replaced by a drippy purple candle, and a big curling yellow flame
    # rising up and to the left from above the candle.
    #
    # This is a stand-in until the real PNG is dropped into assets/stinkn/.
    h = int(width * 0.78)   # tall enough to fit the big curling flame above
    surf = _new_surface(width, h)

    purple = C.STINKN_PURPLE
    purple_lt = C.STINKN_PURPLE_LT
    purple_dk = C.STINKN_PURPLE_DK
    yellow = C.STINKN_YELLOW
    yellow_dk = (210, 180, 60)
    ink = C.STINKN_INK

    # Word baseline area lives in the lower 55% of the canvas.
    word_h = int(h * 0.55)
    word_y = int(h * 0.42)

    # Render the word in two passes (S T _ N K ' N — middle slot reserved
    # for the candle) so we can substitute the candle for the "I" cleanly.
    # Auto-size the font down until the whole thing fits inside `width`.
    max_w = int(width * 0.94)
    font_size = int(word_h * 0.9)
    while font_size > 8:
        try:
            font = pygame.font.SysFont(
                "Arial Black,Impact,Arial Bold,Arial", font_size, bold=True)
        except Exception:
            font = pygame.font.SysFont(None, font_size, bold=True)
        left = font.render("ST", True, purple)
        right = font.render("NK'N", True, purple)
        candle_w = int(font_size * 0.32)
        total_w = left.get_width() + candle_w + right.get_width() + int(font_size * 0.05)
        if total_w <= max_w:
            break
        font_size -= 4
    left_ink = font.render("ST", True, ink)
    right_ink = font.render("NK'N", True, ink)
    candle_h = int(font_size * 0.85)
    start_x = (width - total_w) // 2

    # Thick black outline by stamping the ink renderings at small offsets.
    for dx, dy in ((-3, 0), (3, 0), (0, -3), (0, 3),
                   (-2, -2), (2, -2), (-2, 2), (2, 2)):
        surf.blit(left_ink, (start_x + dx, word_y + dy))
        surf.blit(right_ink,
                  (start_x + left.get_width() + candle_w + int(font_size * 0.05) + dx,
                   word_y + dy))
    surf.blit(left, (start_x, word_y))
    surf.blit(right,
              (start_x + left.get_width() + candle_w + int(font_size * 0.05),
               word_y))

    # Candle replacing the "I": purple body with a heavier purple drip down
    # the front and a tiny purple wick stub at the top.
    cd_x = start_x + left.get_width() + int(font_size * 0.025)
    cd_y = word_y + int(font_size * 0.12)
    cd_w = candle_w
    cd_h = candle_h
    pygame.draw.rect(surf, purple, (cd_x, cd_y, cd_w, cd_h))
    # Lighter highlight strip on the left side of the candle (curvature).
    pygame.draw.rect(surf, purple_lt,
                     (cd_x + int(cd_w * 0.10), cd_y, int(cd_w * 0.18), cd_h))
    # Heavy melt-drip down the front, hanging below the candle base.
    drip_top = cd_y + int(cd_h * 0.45)
    drip_pts = [
        (cd_x, drip_top),
        (cd_x + int(cd_w * 0.55), drip_top - int(cd_h * 0.06)),
        (cd_x + cd_w, drip_top + int(cd_h * 0.05)),
        (cd_x + cd_w, cd_y + cd_h + int(cd_h * 0.18)),
        (cd_x + int(cd_w * 0.60), cd_y + cd_h + int(cd_h * 0.32)),
        (cd_x + int(cd_w * 0.20), cd_y + cd_h + int(cd_h * 0.12)),
        (cd_x, cd_y + cd_h),
    ]
    pygame.draw.polygon(surf, purple_lt, drip_pts)
    pygame.draw.polygon(surf, ink, drip_pts, 3)
    # Wick stub at the top (the candle's "I" cap)
    pygame.draw.rect(surf, purple_dk,
                     (cd_x + int(cd_w * 0.30), cd_y - int(cd_h * 0.10),
                      int(cd_w * 0.40), int(cd_h * 0.10)))
    # Candle outline
    pygame.draw.rect(surf, ink, (cd_x, cd_y, cd_w, cd_h), 3)

    # Big curling yellow flame above the candle, arcing up and back to the
    # LEFT — the signature element of the brand art.
    flame_cx = cd_x + cd_w // 2
    flame_cy = cd_y - int(cd_h * 0.30)
    # Main yellow blob
    flame_w = int(font_size * 0.85)
    flame_h = int(font_size * 0.75)
    pygame.draw.ellipse(surf, yellow,
                        (flame_cx - flame_w // 2, flame_cy - flame_h // 2,
                         flame_w, flame_h))
    # The curling tail flicking left, made of two stacked shapes for a curve.
    curl_pts = [
        (flame_cx - int(flame_w * 0.18), flame_cy + int(flame_h * 0.05)),
        (flame_cx - int(flame_w * 0.62), flame_cy + int(flame_h * 0.18)),
        (flame_cx - int(flame_w * 0.78), flame_cy - int(flame_h * 0.05)),
        (flame_cx - int(flame_w * 0.58), flame_cy - int(flame_h * 0.18)),
        (flame_cx - int(flame_w * 0.32), flame_cy - int(flame_h * 0.30)),
        (flame_cx - int(flame_w * 0.05), flame_cy - int(flame_h * 0.10)),
    ]
    pygame.draw.polygon(surf, yellow, curl_pts)
    # Top licks pointing up + slightly left.
    lick_pts = [
        (flame_cx - int(flame_w * 0.10), flame_cy - int(flame_h * 0.30)),
        (flame_cx - int(flame_w * 0.28), flame_cy - int(flame_h * 0.62)),
        (flame_cx - int(flame_w * 0.02), flame_cy - int(flame_h * 0.42)),
        (flame_cx + int(flame_w * 0.18), flame_cy - int(flame_h * 0.55)),
        (flame_cx + int(flame_w * 0.22), flame_cy - int(flame_h * 0.25)),
    ]
    pygame.draw.polygon(surf, yellow, lick_pts)
    # Subtle darker yellow shading along the bottom of the blob.
    pygame.draw.ellipse(surf, yellow_dk,
                        (flame_cx - flame_w // 3, flame_cy + int(flame_h * 0.05),
                         int(flame_w * 0.7), int(flame_h * 0.25)))
    # Thick black outline on the flame silhouette (per brand style).
    pygame.draw.ellipse(surf, ink,
                        (flame_cx - flame_w // 2, flame_cy - flame_h // 2,
                         flame_w, flame_h), 3)
    pygame.draw.polygon(surf, ink, curl_pts, 3)
    pygame.draw.polygon(surf, ink, lick_pts, 3)
    # Two tiny dot-eyes on the flame (the brand art has them).
    pygame.draw.circle(surf, ink,
                       (flame_cx + int(flame_w * 0.10),
                        flame_cy - int(flame_h * 0.05)),
                       max(2, int(flame_w * 0.025)))
    pygame.draw.circle(surf, ink,
                       (flame_cx + int(flame_w * 0.22),
                        flame_cy + int(flame_h * 0.05)),
                       max(2, int(flame_w * 0.020)))

    _SPRITE_CACHE[cache_key] = surf
    return surf


def clear_cache() -> None:
    """Useful for hot-reload / testing."""
    _SPRITE_CACHE.clear()
