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


def draw_icon(size: int) -> pygame.Surface:
    """Draw the icon at the given size (1024 for master)."""
    surf = pygame.Surface((size, size), pygame.SRCALPHA)
    surf.fill(DARK_BG)

    cx, cy = size // 2, size // 2

    # Outer cowrie-shell ring (callback to starting tier)
    for angle_deg in range(0, 360, 30):
        import math
        rad = math.radians(angle_deg)
        ring_r = size * 0.42
        x = cx + int(math.cos(rad) * ring_r)
        y = cy + int(math.sin(rad) * ring_r)
        shell_r = max(8, size // 32)
        pygame.draw.ellipse(
            surf, COWRIE_CREAM,
            (x - shell_r, y - shell_r // 2, shell_r * 2, shell_r),
        )

    # Inner orange disc
    pygame.draw.circle(surf, BITCOIN_ORANGE, (cx, cy), int(size * 0.32))

    # ₿ symbol in white
    font_size = int(size * 0.5)
    try:
        font = pygame.font.SysFont("Helvetica", font_size, bold=True)
    except Exception:
        font = pygame.font.SysFont(None, font_size, bold=True)
    text = font.render("₿", True, (255, 255, 255))
    # Some fonts may not have ₿; fall back to B
    if text.get_width() < 5:
        text = font.render("B", True, (255, 255, 255))
    rect = text.get_rect(center=(cx, cy))
    surf.blit(text, rect)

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
