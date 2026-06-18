# Future plan: iPhone version (no App Store)

Status: **planned, not started.** Captured 2026-06-18 from a design discussion.

## Goal

Play Cantillon Crush on an iPhone, for free, without the App Store, a paid
Apple developer account, or sideloading hassle.

## Chosen approach: pygbag (pygame → WebAssembly) → mobile Safari

`pygbag` compiles a pygame app to WebAssembly so it runs in a browser. On iOS,
Safari's **Add to Home Screen** turns the page into a fullscreen, icon-launched
PWA that feels like a native app. Hosting is free on **GitHub Pages** (this repo
is already on GitHub).

### End-to-end flow
1. `pip install pygbag`
2. `pygbag cantillon_crush` → produces `build/web/` (HTML + WASM + bundled assets).
3. Publish `build/web/` to GitHub Pages.
4. iPhone: open the Pages URL in Safari → Share → **Add to Home Screen**.

## Required code changes (assessed against current code)

1. **Async entry point** — `main.py` currently runs a blocking
   `while running:` loop (`main.py:57`). pygbag requires an `async def main()`
   with `await asyncio.sleep(0)` once per frame. Do this *without* breaking the
   desktop build (keep the sync path for PyInstaller, add an async path for web,
   or have the sync `main()` call into a shared frame-step function).
   Effort: ~15 min, mechanical.

2. **Touch controls (the real work)** — gameplay is keyboard-only:
   `process_continuous_input()` reads left/right/fire via
   `pygame.key.get_pressed()` (`game.py:984`). iPhone has no keyboard, so we need
   on-screen buttons (◀ ▶ 🔥) and to map finger taps/holds to
   `player.move_left` / `player.move_right` / `player.shoot()`.
   - Menus already work on touch — they use `MOUSEBUTTONDOWN` (`game.py:439`),
     which iOS delivers as taps. Only in-level controls need building.
   - Consider: left half / right half of screen to move + a fire button, or
     three fixed buttons along the bottom. Keep them out of the playfield.
   Effort: ~2 hours.

3. **iOS Safari gotchas**
   - **Audio** is blocked until the first user tap (autoplay policy). Gate
     `pygame.mixer` startup / first sound behind the initial touch.
   - **Profile persistence**: `profile.py` uses `Path.home()`; under pygbag this
     is an in-browser virtual FS (IndexedDB-backed). Saves persist per-browser
     but **must be verified to survive a reload** (and note they're per-device,
     not synced).
   - **Performance**: the game renders to a fixed BASE surface then scales
     (`main.py:34`), which is WASM-friendly. Watch frame rate on older iPhones;
     the per-frame surface allocations flagged in the code review (binary-rain
     layers) would be worth trimming before shipping to web.
   - **Asset loading**: the JPEG logo + audio files must be included in the
     pygbag bundle and loaded with web-compatible paths.

## Effort estimate

Roughly **half a day**: async loop (small) + touch controls (most of it) +
build/host wiring + on-device testing. Recommend doing it on a branch so the
desktop `scripts/build_and_install.sh` flow stays untouched.

## Alternatives considered (and why not)

- **Remote-desktop streaming** (run the real Mac/PC build, stream to phone):
  zero porting, but needs the computer on, adds input lag, and *still* needs
  touch→key mapping. Fine for a quick demo, not for real play.
- **a-Shell / Python-on-iOS apps**: pygame/SDL doesn't realistically run there.
- **True iOS app via kivy-ios + AltStore/SideStore sideloading**: heavy
  toolchain, must re-sign every 7 days — effectively the App Store nonsense we
  set out to avoid.

## When picking this up
- Start from the async-loop refactor (shared frame-step), verify desktop still
  builds, then layer touch controls, then build with pygbag and test in Safari.
- Trim per-frame allocations (see code-review notes) before publishing for
  smoother mobile frame rates.
