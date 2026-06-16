"""Generate the Cantillon Crush app icon.

Produces:
  - icon.png         (1024x1024 master)
  - icon.iconset/    (macOS iconset directory)
  - icon.icns        (macOS app icon — generated via `iconutil` if available)

Icon design: orange ₿ symbol on dark background, with a cowrie-shell ring around
it as a callback to the seashells starting tier. Pixel-art style.
"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pygame


BITCOIN_ORANGE = (247, 147, 26)
DARK_BG = (15, 15, 30)
COWRIE_CREAM = (245, 222, 179)


def draw_cowrie(surf: pygame.Surface, cx: int, cy: int, w: int, h: int) -> None:
    """Draw a large, recognizable cowrie shell centered at (cx, cy)."""
    cream = (248, 236, 205)
    cream_dark = (212, 188, 150)
    spot = (190, 160, 120)
    slit = (90, 70, 55)

    body = pygame.Rect(cx - w // 2, cy - h // 2, w, h)
    # Body egg shape
    pygame.draw.ellipse(surf, cream, body)
    # Dome shading on the top half
    pygame.draw.ellipse(surf, cream_dark, (cx - w // 2 + w // 12, cy - h // 2 + h // 16, w - w // 6, h // 2))
    pygame.draw.ellipse(surf, cream, (cx - w // 2 + w // 12, cy - h // 2 + h // 16, w - w // 6, h // 2 - h // 20))
    # Speckles
    for fx, fy in ((-0.25, -0.2), (0.2, -0.1), (-0.15, 0.25), (0.28, 0.2), (0.05, -0.3)):
        pygame.draw.circle(surf, spot, (int(cx + fx * w), int(cy + fy * h)), max(3, w // 40))
    # Long toothed central slit
    slit_w = max(3, w // 30)
    pygame.draw.line(surf, slit, (cx, cy - h // 2 + h // 8), (cx, cy + h // 2 - h // 8), slit_w)
    tooth_len = max(4, w // 18)
    step = max(6, h // 18)
    for ty in range(cy - h // 2 + h // 6, cy + h // 2 - h // 8, step):
        pygame.draw.line(surf, slit, (cx - tooth_len, ty), (cx - slit_w, ty), max(2, w // 60))
        pygame.draw.line(surf, slit, (cx + slit_w, ty), (cx + tooth_len, ty), max(2, w // 60))
    # Outline
    pygame.draw.ellipse(surf, cream_dark, body, max(2, w // 64))


def draw_icon(size: int) -> pygame.Surface:
    """Draw the icon at the given size (1024 for master).

    Design: a big cowrie shell (the game's starting currency + ammo) as the
    centerpiece, on a dark disc with a Bitcoin-orange ring — the journey from
    shells to Bitcoin in one image.
    """
    import math

    surf = pygame.Surface((size, size), pygame.SRCALPHA)

    cx, cy = size // 2, size // 2

    # Rounded dark background disc
    pygame.draw.circle(surf, DARK_BG, (cx, cy), int(size * 0.48))
    # Bitcoin-orange ring
    pygame.draw.circle(surf, BITCOIN_ORANGE, (cx, cy), int(size * 0.46), max(4, size // 80))

    # Centerpiece cowrie shell (the main art)
    draw_cowrie(surf, cx, cy, int(size * 0.62), int(size * 0.74))

    # Small Bitcoin-orange ₿ accent at lower-right (the destination tier)
    font_size = int(size * 0.18)
    try:
        font = pygame.font.SysFont("Helvetica", font_size, bold=True)
    except Exception:
        font = pygame.font.SysFont(None, font_size, bold=True)
    btext = font.render("B", True, BITCOIN_ORANGE)
    surf.blit(btext, btext.get_rect(center=(int(cx + size * 0.30), int(cy + size * 0.30))))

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
