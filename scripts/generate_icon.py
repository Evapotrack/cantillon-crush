"""Generate the Cantillon Crush app icon.

Produces:
  - icon.png         (1024x1024 master)
  - icon.iconset/    (macOS iconset directory)
  - icon.icns        (macOS app icon — generated via `iconutil` if available)

Icon design: hooded Laser-Eye Satoshi — a black hooded figure with glowing
red laser eyes shooting outward beams, on a deep blue-purple gradient disc
with a Bitcoin-orange ring. Drawn natively at icon resolution (no upscaled
pixel-art sprite) so it stays crisp at every Dock size.
"""

from __future__ import annotations

import math
import subprocess
import sys
from pathlib import Path

# Make the cantillon_crush package importable when run as a script.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pygame

from cantillon_crush import constants as C


BITCOIN_ORANGE = C.BITCOIN_ORANGE
LASER_RED = (235, 50, 50)
LASER_HOT = (255, 235, 220)
DARK_BG_BOT = (12, 10, 26)
DARK_BG_TOP = (32, 24, 56)
HOOD = (18, 16, 24)
HOOD_LT = (44, 38, 56)
HOOD_HL = (78, 66, 96)
FACE_SHADOW = (4, 4, 8)


def _vgrad(target: pygame.Surface, top, bot) -> None:
    """Vertical gradient fill on `target`, top -> bot."""
    h = target.get_height()
    w = target.get_width()
    for y in range(h):
        t = y / max(1, h - 1)
        col = tuple(int(top[i] * (1 - t) + bot[i] * t) for i in range(3))
        pygame.draw.line(target, col, (0, y), (w, y))


def _radial_glow(target: pygame.Surface, center, radius: int, color,
                 layers: int = 14, max_alpha: int = 90) -> None:
    """Soft additive radial glow centered at `center`."""
    cx, cy = center
    r = int(radius)
    glow = pygame.Surface((r * 2, r * 2), pygame.SRCALPHA)
    for i in range(layers, 0, -1):
        rr = int(r * i / layers)
        alpha = int(max_alpha * (1 - (i - 1) / layers) ** 1.6)
        pygame.draw.circle(glow, (*color, alpha), (r, r), rr)
    target.blit(glow, (cx - r, cy - r), special_flags=pygame.BLEND_RGBA_ADD)


def _build_disc(size: int) -> pygame.Surface:
    """Return a fully opaque circular disc with a blue-purple vertical gradient.

    Drawn without numpy: build a horizontal line for each y, but clip the
    line to the disc's chord-width at that y via Pythagoras. Pure pygame —
    no surfarray, no dependency on numpy.
    """
    import math as _m

    cx = size // 2
    cy = size // 2
    R = int(size * 0.475)

    disc = pygame.Surface((size, size), pygame.SRCALPHA)

    for y in range(size):
        dy = y - cy
        if abs(dy) > R:
            continue
        # Horizontal chord at this y intersects the disc between [cx-dx, cx+dx].
        dx = int(_m.sqrt(R * R - dy * dy))
        # Color = vertical gradient between top and bottom.
        t = y / max(1, size - 1)
        col = (
            int(DARK_BG_TOP[0] * (1 - t) + DARK_BG_BOT[0] * t),
            int(DARK_BG_TOP[1] * (1 - t) + DARK_BG_BOT[1] * t),
            int(DARK_BG_TOP[2] * (1 - t) + DARK_BG_BOT[2] * t),
            255,
        )
        pygame.draw.line(disc, col, (cx - dx, y), (cx + dx, y))
    return disc


def draw_icon(size: int) -> pygame.Surface:
    """Native high-fidelity Laser-Eye Satoshi at the given size.

    Every shape is rendered directly to the icon surface (no upscaled pixel-art
    sprite), and the whole interior is masked to a disc via per-pixel alpha so
    nothing spills past the orange rim.
    """
    cx = size // 2
    cy = size // 2

    def f(v: float) -> int:
        return int(size * v)

    R = f(0.475)
    surf = pygame.Surface((size, size), pygame.SRCALPHA)

    # Build the disc background first.
    disc = _build_disc(size)

    # ─── Hooded figure ──────────────────────────────────────────────
    # Single unified silhouette: a wide rounded dome with cloak draping
    # down to the disc rim. No "highlight" cruft — just black-on-dark.
    #
    # Draw the cloak first, then a slightly wider hood that overlaps the
    # cloak so they read as one continuous shape.
    pygame.draw.ellipse(disc, HOOD,
                        (f(0.06), f(0.62), f(0.88), f(0.50)))
    # Hood: a tall vertical egg, gently pointed at the top. Width is ~52%
    # of the disc so it dominates the icon without crowding the rim.
    pygame.draw.ellipse(disc, HOOD,
                        (cx - f(0.26), f(0.15), f(0.52), f(0.62)))
    # A small triangular peak ROUNDED at the apex (not a sharp KKK point)
    # — done by drawing a slim ellipse over the top quarter.
    pygame.draw.ellipse(disc, HOOD,
                        (cx - f(0.15), f(0.10), f(0.30), f(0.30)))
    # A very subtle rim line on the bottom of the hood meeting the cloak,
    # to give one continuous silhouette some shape — done with the same
    # HOOD color but slightly thicker, so it just thickens the join.
    pygame.draw.ellipse(disc, HOOD,
                        (cx - f(0.30), f(0.55), f(0.60), f(0.25)))

    # Face cavity — pure black oval inside the hood.
    pygame.draw.ellipse(disc, FACE_SHADOW,
                        (cx - f(0.18), f(0.32), f(0.36), f(0.36)))
    pygame.draw.ellipse(disc, (0, 0, 0),
                        (cx - f(0.15), f(0.34), f(0.30), f(0.32)))

    # Tight red bloom inside the face cavity only — masked to the cavity
    # via BLEND_RGBA_MIN (no numpy needed, no holes punched).
    bloom = pygame.Surface((f(0.36), f(0.36)), pygame.SRCALPHA)
    _radial_glow(bloom, (f(0.18), f(0.18)), f(0.14), LASER_RED,
                 layers=12, max_alpha=110)
    bloom_mask = pygame.Surface((f(0.36), f(0.36)), pygame.SRCALPHA)
    pygame.draw.ellipse(bloom_mask, (255, 255, 255, 255),
                        (f(0.02), f(0.03), f(0.32), f(0.28)))
    # BLEND_RGBA_MIN takes per-channel min of source vs dest. With dest = the
    # bloom and source = the elliptical mask (255 inside / 0 outside), the
    # bloom's alpha is preserved inside the ellipse and zeroed outside.
    bloom.blit(bloom_mask, (0, 0), special_flags=pygame.BLEND_RGBA_MIN)
    disc.blit(bloom, (cx - f(0.18), f(0.32)))

    # ─── Laser eyes + outward beams ─────────────────────────────────
    eye_y = f(0.48)
    for sgn, ex in ((-1, cx - f(0.075)), (1, cx + f(0.075))):
        beam_end_x = cx + sgn * f(0.44)

        # Beam: tight stack — narrow hot core sandwiched between two reds.
        beam_layer = pygame.Surface((size, size), pygame.SRCALPHA)
        for w_frac, color, alpha in (
            (0.020, LASER_RED, 160),
            (0.012, (255, 100, 100), 230),
            (0.006, LASER_HOT, 255),
            (0.003, (255, 255, 255), 255),
        ):
            pygame.draw.line(beam_layer, (*color[:3], alpha),
                             (ex, eye_y), (beam_end_x, eye_y),
                             max(2, f(w_frac)))
        disc.blit(beam_layer, (0, 0))

        # Eye socket glow + hot core.
        _radial_glow(disc, (ex, eye_y), f(0.05), LASER_RED,
                     layers=10, max_alpha=200)
        pygame.draw.circle(disc, LASER_RED, (ex, eye_y), f(0.026))
        pygame.draw.circle(disc, (255, 120, 120), (ex, eye_y), f(0.016))
        pygame.draw.circle(disc, LASER_HOT, (ex, eye_y), f(0.007))

    # Mask `disc` to the circular silhouette before compositing — otherwise
    # the cloak ellipse + drop-shadow circle paint opaque pixels past the
    # disc rim where the gradient never reached (closes code-review #1).
    # BLEND_RGBA_MIN takes per-channel min, so an alpha-only circular mask
    # zeros the alpha outside the circle and leaves the interior untouched.
    mask = pygame.Surface((size, size), pygame.SRCALPHA)
    pygame.draw.circle(mask, (255, 255, 255, 255), (cx, cy), R)
    disc.blit(mask, (0, 0), special_flags=pygame.BLEND_RGBA_MIN)

    # Composite the finished disc onto the transparent icon surface.
    surf.blit(disc, (0, 0))

    # ─── Bitcoin-orange ring border ─────────────────────────────────
    # Soft outer ring shadow for depth.
    shadow = pygame.Surface((size, size), pygame.SRCALPHA)
    pygame.draw.circle(shadow, (0, 0, 0, 110), (cx, cy + f(0.012)), R + f(0.014))
    surf.blit(shadow, (0, 0))
    # Re-blit the disc to keep the figure crisp over the shadow.
    surf.blit(disc, (0, 0))
    # Orange ring.
    pygame.draw.circle(surf, BITCOIN_ORANGE, (cx, cy), R, max(4, f(0.012)))
    # Inner hot-orange inset.
    pygame.draw.circle(surf, (255, 200, 80), (cx, cy),
                       R - max(3, f(0.010)), max(1, f(0.003)))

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
