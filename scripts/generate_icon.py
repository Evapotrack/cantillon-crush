"""Generate the Cantillon Crush app icon.

Produces:
  - icon.png         (1024x1024 master)
  - icon.iconset/    (macOS iconset directory)
  - icon.icns        (macOS app icon — generated via `iconutil` if available)

Icon design: the starting-tier cowrie shell blown up as the centerpiece, on a
dark disc with a Bitcoin-orange ring and a small Bitcoin "B" accent — the
journey from shells to Bitcoin in one image. The cowrie is the EXACT in-game
player_sprite so the icon and the in-game character match perfectly.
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
DARK_BG = (15, 15, 30)


def draw_icon(size: int) -> pygame.Surface:
    """Draw the cowrie-shell icon at the given size (1024 for master).

    The EXACT in-game cowrie-shell player sprite, scaled up as the centerpiece
    on a dark disc with a Bitcoin-orange ring + a small Bitcoin "B" accent.
    Using the real game sprite keeps the icon and the in-game character
    perfectly consistent.
    """
    surf = pygame.Surface((size, size), pygame.SRCALPHA)
    cx, cy = size // 2, size // 2

    # Rounded dark background disc.
    pygame.draw.circle(surf, DARK_BG, (cx, cy), int(size * 0.48))
    # Bitcoin-orange ring.
    pygame.draw.circle(surf, BITCOIN_ORANGE, (cx, cy), int(size * 0.46),
                       max(4, size // 80))

    # Centerpiece: the actual in-game cowrie-shell player sprite, scaled up.
    cowrie = sprites.player_sprite(C.Tier.SEASHELLS)
    target = int(size * 0.66)
    cowrie = pygame.transform.smoothscale(cowrie, (target, target))
    surf.blit(cowrie, cowrie.get_rect(center=(cx, cy)))

    # Small Bitcoin-orange ₿ accent at lower-right (the destination tier).
    font_size = int(size * 0.15)
    try:
        font = pygame.font.SysFont("Helvetica", font_size, bold=True)
    except Exception:
        font = pygame.font.SysFont(None, font_size, bold=True)
    btext = font.render("B", True, BITCOIN_ORANGE)
    surf.blit(btext, btext.get_rect(
        center=(int(cx + size * 0.25), int(cy + size * 0.27))))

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
