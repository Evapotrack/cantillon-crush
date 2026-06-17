# Cantillon Crush — session handoff (2026-06-17)

Snapshot at session end so the next session can resume cold. Working tree
clean; remote in sync at v0.11.0 (`850135c`).

## How to resume on the user's Mac

```bash
cd ~/btc-research && git pull origin main && \
  cd games/cantillon-crush && \
  ./scripts/build_and_install.sh
```

End-of-script should print `Source version: 0.11.0` and
`Bundled version: 0.11.0`. Double-click `~/Desktop/Cantillon Crush.app` —
title screen bottom-right should read `v0.11.0`.

## Test gate before resuming

```bash
cd ~/btc-research/games/cantillon-crush && \
  SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy python -m pytest -q
```

Expected: `47 passed, 1 warning`.

## What's shipping in v0.11.0 (untested by user as of session end)

- Menu theme MP3 loops across every non-gameplay screen.
- 6 gameplay tracks routed per tier (cowrie / silver / gold / bitcoin /
  laser) plus a dedicated track for the secret level (#99). Mapping:
  - Cowrie L1–3 → Glug; Silver L4–7 → drip; Gold L8–10 → Business;
    Bitcoin L11–14 → Shield; Laser L15–17 → Bankrupt; Secret L99 → Slummin.
  - Two spares on disk: Tendons, Landing.
- 1.5 s land-gap between menu music stopping and gameplay music starting.
- Per-track `_TRACK_GAIN` loudness leveling (hand-tuned defaults).
- `scripts/measure_audio_levels.py` for rigorous EBU R128 recalibration.
- Real Stink'n logo at `assets/stinkn/logo.jpeg` (bundled into the .app).
- v0.9.4 fixed the .app crash on first-input via per-user profile dir.
- Build script now stamps + verifies version via Info.plist + PlistBuddy.

## OPEN: top-7 code-review findings (queued for next session)

Code review (10-agent recall sweep) surfaced 15 findings. The top 7 affect
imminent play-testing and should be fixed BEFORE the user finds them
manually. User has not yet picked a "fix" scope — they were going to choose
between "fix top 7" / "fix all 15" / specific numbers.

Ranked by severity:

1. **scripts/generate_icon.py:95** — `draw_icon()` docstring promises a
   per-pixel alpha mask to the disc but no mask is applied. Cloak +
   shadow shapes spill past the orange ring. Fix: blit a circle alpha
   mask over `disc` with `BLEND_RGBA_MIN` before returning.

2. **cantillon_crush/sprites.py:1228** — `stinkn_logo()` height grew
   ~85% (`width*0.42` → `width*0.78`) but `_draw_milestones` still
   centers it at y=52 — top edge clips to y≈-73. Fix: center at
   `y = logo.get_height()/2 + 12` (or shrink the canvas back).

3. **cantillon_crush/sprites.py:1186** — `_stinkn_logo_path()` doesn't
   check `sys._MEIPASS`, so the bundled `logo.jpeg` is invisible to the
   frozen .app. User just shipped the brand logo and it won't load in the
   build. Fix: extract a shared `_resolve_assets()` helper that mirrors
   `audio._assets_dir()` (checks pkg_dir.parent, pkg_dir, and _MEIPASS),
   use from both modules.

4. **cantillon_crush/game.py:624** — Character-select handler still
   reads `self.profile.get_unlocked_tiers()`, but the draw at line 1343
   was switched to `self.player.unlocked_tiers()`. The v0.9.2 fix is
   only half-applied — UI can lie (card shows UNLOCKED, key press says
   "Unlock X first"). Fix: change line 624 to player.unlocked_tiers().

5. **scripts/measure_audio_levels.py:130** — picks LOUDEST track as
   reference; gains are then clamped to 1.0, so output is always
   `{all: 1.000}` — a no-op. Should pick the QUIETEST track (use `min`
   not `max`). Otherwise the loudness-leveling tool the user just got
   is broken.

6. **cantillon_crush/profile.py:100** — legacy `Path('profiles')` probe
   is cwd-relative; an unrelated `profiles/` dir in cwd with .json
   (Firefox, Thunderbird, sync folders) hijacks the save location. Fix:
   gate the legacy detection on `sys.frozen` (only honor it for
   source-mode runs), or drop it entirely.

7. **scripts/build_and_install.sh:98** — PlistBuddy stamps Info.plist
   AFTER PyInstaller's ad-hoc codesign — invalidates the signature with
   no re-sign. Gatekeeper rejects on AirDrop / quarantine and future
   macOS local-launch checks will also reject. Fix: after the PlistBuddy
   block, run `codesign --force --deep --sign - "${APP_PATH}"`.

## OPEN: items 8–15 (lower-impact, queued)

8. audio.py:124 — `_MIXER_OK` poisoned permanently on first failure
9. audio.py:141 + 174 — `_LOADED_TRACK` set before `play()` succeeds
10. build_and_install.sh:40 — `pkill -f` matches editors / terminals
11. game.py:146 — toast queue unbounded (final-tier unlock locks UI ~20s)
12. sprites.py:930 + game.py:1193 — `binary_rain_layer` allocates per-frame
13. audio.py:122 — `pre_init` no-ops because `pygame.init` already ran
14. sprites.py:676 — leaf strain motif draws midrib then covers it
15. game.py:580 — WASD inconsistency between Skins and Attachments screens

Plus 8 dropped-from-top-15 nitpicks documented in the last review message.

## OPEN: queued features (not bugs, user-requested)

- **Verify real Stink'n logo actually displays** after fix #3 above —
  user copied `logo.jpeg` into `assets/stinkn/` and committed it
  (`06f647a`), but bug #3 means it currently won't load from the .app.
- **Play-test the entire game** end-to-end. User has v0.11.0 installed
  on Desktop and was about to test when the 5-hour limit approached.
  Watch for: art quality issues, gameplay balance, milestone unlock
  chain (esp. final tier cascading toasts — bug #11), secret level entry
  flow, audio levels across tiers.

## OPEN: deferred art-quality calls

User flagged "candle and shell icon look terrible" mid-session and chose:
- Icon: redesigned as native high-fidelity Laser-Eye Satoshi (v0.9.1)
  — current build looks OK in the rendered preview, but item #1 above
  may be why it still looks off when blown up.
- Strain candles: redesigned in v0.8.0 to match the real Stink'n
  product photo (black aluminum tin, yellow flame, strain initial on
  band, motif disambiguator). User hasn't seen this build yet.

## Context the next session must NOT forget

- **Repo discipline:** `/home/user/btc-research/CLAUDE.md` says commit
  straight to `main`, no feature branches, no force pushes, no
  `--no-verify`, no `git add -A`. The Bitcoin/AI/macro research corpus
  conventions still apply — falsification ledger, triangulate-before-canon,
  buy-signal / DCA / scarcity-walls docs are co-located in this same repo.
- **Stinkn repo access:** scoped tools can only see `evapotrack/btc-research`,
  not `evapotrack/stinkn`. User cloned stinkn to `~/stinkn` themselves and
  copied the logo across.
- **Profiles location on user's Mac:**
  `~/Library/Application Support/Cantillon Crush/profiles/` — they may
  already have an "alice" or "newbie" profile from v0.9.4 onward.
- **No `numpy` in the project's runtime deps** — the icon generator was
  rewritten in v0.9.3 to avoid `pygame.surfarray.pixels_alpha`. Keep
  any new code numpy-free unless added explicitly to `pyproject.toml`.

## Suggested first action next session

Ask the user: "Pick up where we left off?" — then either:
(a) **Fix top 7** code-review findings and ship v0.12.0, or
(b) **Wait for play-test feedback** if they ran the game and have new bug
    reports, or
(c) Both: fix top 7 first (so the user is testing against fixed art),
    then collect their play-test notes.

Most likely: (c).

## Version history this session

v0.6.0 — finished economy refactor + Stink'n milestones + Jekyll secret level
v0.7.0 — radiating ammo attachments (3 tiers)
v0.8.0 — art upgrades + secret 13th skin + 25M Energy buyout path
v0.9.0 — cowrie-shell icon back, real Stink'n logo path, secret-level visibility
v0.9.1 — native high-fidelity Laser-Eye Satoshi icon
v0.9.2 — harden build script (defeat stale-bundle launches) + QA fixes
v0.9.3 — drop numpy dep from icon generator
v0.9.4 — fix .app crash via writable per-user profile dir
v0.10.0 — menu theme music + audio module + profile-path test override
v0.11.0 — per-tier gameplay music + 1.5 s land-gap + loudness leveling

(plus ~6 inter-version patches for build script + logo + icon iterations)
