"""Generate the Cantillon Crush app icon.

Produces:
  - icon.png         (1024x1024 master)
  - icon.iconset/    (macOS iconset directory)
  - icon.icns        (macOS app icon — generated via `iconutil` if available)

Icon design: the endgame Laser-Eye Satoshi — a black hooded figure with glowing
laser eyes — on a dark disc with a Bitcoin-orange ring. The most striking,
memetic art in the game, drawn at high fidelity for crisp Dock rendering.
"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

# Make the cantillon_crush package importable when run as a script.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pygame

from cantillon_crush import constants as C, sprites


BITCOIN_ORANGE = C.BITCOIN_ORANGE
LASER_RED = getattr(C, "LASER_RED", (224, 44, 44))
DARK_BG = (15, 15, 30)
DARK_BG_TOP = (28, 26, 48)
HOOD = (24, 24, 30)
HOOD_LIGHT = (44, 44, 54)
HOOD_SHADOW = (10, 10, 14)
FACE_SHADOW = (6, 6, 9)


def _glow(surf: pygame.Surface, center, radius: int, color, layers: int = 6) -> None:
    """Draw a soft additive radial glow at center."""
    cx, cy = center
    glow = pygame.Surface((radius * 2, radius * 2), pygame.SRCALPHA)
    for i in range(layers, 0, -1):
        r = int(radius * i / layers)
        alpha = int(60 * (1 - (i - 1) / layers))
        pygame.draw.circle(glow, (*color, alpha), (radius, radius), r)
    surf.blit(glow, (cx - radius, cy - radius), special_flags=pygame.BLEND_RGBA_ADD)


def draw_icon(size: int) -> pygame.Surface:
    """Draw the Laser-Eye Satoshi icon at the given size (1024 for master).

    A black hooded figure with glowing laser eyes and outward beams, on a dark
    disc ringed in Bitcoin orange — the game's endgame character.
    """
    surf = pygame.Surface((size, size), pygame.SRCALPHA)
    cx = size // 2

    def f(frac: float) -> int:
        return int(size * frac)

    R = f(0.48)

    # Everything inside the disc is drawn on `content`, then masked to the
    # circle so nothing (cloak, beams, glow) spills past the rim.
    content = pygame.Surface((size, size), pygame.SRCALPHA)

    # Dark background with a subtle vertical gradient (top lighter).
    for y in range(size):
        t = y / size
        col = tuple(int(DARK_BG_TOP[i] * (1 - t) + DARK_BG[i] * t) for i in range(3))
        pygame.draw.line(content, col, (0, y), (size, y))

    # Ambient red glow behind the figure's head.
    _glow(content, (cx, f(0.46)), f(0.20), LASER_RED, layers=7)

    # Cloak / shoulders.
    pygame.draw.ellipse(content, HOOD, (f(0.16), f(0.62), f(0.68), f(0.42)))
    pygame.draw.ellipse(content, HOOD_LIGHT, (f(0.16), f(0.62), f(0.68), f(0.42)), max(2, f(0.006)))

    # Hooded head — outer hood, then a darker face cavity.
    pygame.draw.ellipse(content, HOOD, (cx - f(0.21), f(0.20), f(0.42), f(0.50)))
    pygame.draw.ellipse(content, HOOD_LIGHT, (cx - f(0.21), f(0.20), f(0.42), f(0.50)), max(2, f(0.006)))
    # Hood peak.
    pygame.draw.polygon(content, HOOD, [
        (cx, f(0.16)), (cx - f(0.14), f(0.30)), (cx + f(0.14), f(0.30)),
    ])
    # Face cavity (deep shadow inside the hood).
    pygame.draw.ellipse(content, FACE_SHADOW, (cx - f(0.135), f(0.31), f(0.27), f(0.34)))

    # Two glowing laser eyes with horizontal beams (Twitter-style).
    eye_y = f(0.45)
    for sgn, ex in ((-1, cx - f(0.06)), (1, cx + f(0.06))):
        # Beam shooting outward to the disc edge.
        beam_end = cx + sgn * f(0.42)
        beam = pygame.Surface((size, size), pygame.SRCALPHA)
        pygame.draw.line(beam, (*LASER_RED, 230), (ex, eye_y), (beam_end, eye_y), max(3, f(0.012)))
        pygame.draw.line(beam, (255, 230, 210, 255), (ex, eye_y), (beam_end, eye_y), max(1, f(0.004)))
        content.blit(beam, (0, 0), special_flags=pygame.BLEND_RGBA_ADD)
        # Eye glow + hot core.
        _glow(content, (ex, eye_y), f(0.05), LASER_RED, layers=5)
        pygame.draw.circle(content, LASER_RED, (ex, eye_y), f(0.022))
        pygame.draw.circle(content, (255, 245, 235), (ex, eye_y), f(0.010))

    # Mask the whole interior to the disc.
    mask = pygame.Surface((size, size), pygame.SRCALPHA)
    pygame.draw.circle(mask, (255, 255, 255, 255), (cx, cx), R)
    content.blit(mask, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
    surf.blit(content, (0, 0))

    # Bitcoin-orange ring border (on top of the clean disc edge).
    pygame.draw.circle(surf, BITCOIN_ORANGE, (cx, cx), R, max(4, size // 80))

    return surf


def save_png(surf: pygame.Surface, path: Path) -> None:
    pygame.image.save(surf, str(path))


def main() -> int:
    pygame.init()
    pygame.font.init()

    project_root = Path(__file__).resolve().parent.parent
    assets_dir = project_root / "assets"
    assets_dir.mkdir(exist_ok=True)

    # Master icon
    master = draw_icon(1024)
    master_png = assets_dir / "icon.png"
    save_png(master, master_png)
    print(f"Wrote {master_png}")

    # macOS iconset
    iconset_dir = assets_dir / "icon.iconset"
    iconset_dir.mkdir(exist_ok=True)

    sizes_specs = [
        (16, "icon_16x16.png"),
        (32, "icon_16x16@2x.png"),
        (32, "icon_32x32.png"),
        (64, "icon_32x32@2x.png"),
        (128, "icon_128x128.png"),
        (256, "icon_128x128@2x.png"),
        (256, "icon_256x256.png"),
        (512, "icon_256x256@2x.png"),
        (512, "icon_512x512.png"),
        (1024, "icon_512x512@2x.png"),
    ]
    for size, name in sizes_specs:
        scaled = pygame.transform.smoothscale(master, (size, size))
        save_png(scaled, iconset_dir / name)
    print(f"Wrote iconset to {iconset_dir}")

    # Convert to .icns via macOS iconutil (only works on macOS)
    icns_path = assets_dir / "icon.icns"
    if sys.platform == "darwin":
        try:
            subprocess.run(
                ["iconutil", "-c", "icns", str(iconset_dir), "-o", str(icns_path)],
                check=True,
            )
            print(f"Wrote {icns_path}")
        except (subprocess.CalledProcessError, FileNotFoundError) as e:
            print(f"iconutil failed: {e}; .icns not generated", file=sys.stderr)
            print("On macOS, you can still build .app — PyInstaller will use icon.png", file=sys.stderr)
    else:
        print(f"Not on macOS; skipping iconutil. icon.png is ready for non-macOS use.")

    pygame.quit()
    return 0


if __name__ == "__main__":
    sys.exit(main())
