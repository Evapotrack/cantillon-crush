# Cantillon Crush — session handoff (2026-06-17, end of session #2)

Snapshot at session end so the next session can resume cold. Working tree
clean; remote in sync at v0.13.0 (`25532f4`).

## How to resume on the user's Mac

```bash
cd ~/btc-research && git pull origin main && \
  cd games/cantillon-crush && \
  ./scripts/build_and_install.sh
```

End-of-script should print `Source version: 0.13.0` and
`Bundled version: 0.13.0`. Double-click `~/Desktop/Cantillon Crush.app` —
title screen bottom-right reads `v0.13.0`.

**User has TWO Macs in play:**
- Apple Silicon MacBook Air (original session) — Homebrew at `/opt/homebrew`
- 2018 Intel MacBook Pro (current session) — Homebrew at `/usr/local`,
  Python 3.12 installed via brew, venv at `games/cantillon-crush/.venv`.
  Profiles stored at `~/Library/Application Support/Cantillon Crush/profiles/`
  but profiles from the other Mac don't sync.

## Test gate before resuming

```bash
cd ~/btc-research/games/cantillon-crush && \
  SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy python -m pytest -q
```

Expected: `48 passed, 1 warning`.

## What's in v0.13.0 (PENDING USER PLAYTEST)

Session #2 pushed v0.12.0 through v0.13.0 across 4 phases. **User has NOT
yet played v0.13.0** — they ended the session before testing. Resume by
asking how the playthrough went.

**Phase 1 (v0.12.0): Economy + sequential level unlocks**
- Sequential level unlocks: clear L1 → L2 appears, clear L2 → L3, etc.
  Tier purchases no longer auto-unlock level blocks (damage boost only).
- Energy economy rebalanced ~95% cheaper:
  - Silver 10k→300, Gold 50k→1,500, Bitcoin 250k→7,500, Laser 1M→35,000
  - Attachments: Cannabis 30k→1.5k, Halo 150k→7.5k, Pirate 500k→25k
  - Secret-skin buyout: 25M → 150k
- ENERGY_PER_KILL_BASE: 1 → 5 (geometric ×1.25 unchanged).
- enemies_to_spawn: `15 + 2L` → `25 + 4L` (longer levels).
- Verified curve: beat each level once → 68k Energy total, enough for
  Laser + most upgrades.

**Phase 2 (v0.12.1): UX + visual polish**
- Bigger fonts (16/24/48 → 22/32/56).
- Main menu left-aligned (was centered).
- **Currency: COWRIE SHELLS** in big gold text directly under the title.
- Guest profile: `[G]` on Profile Select creates ephemeral in-memory
  Profile; `is_guest=True`; `_save_profile` syncs to memory but
  `Profile.save()` no-ops; wipes on quit/close/log-out.
- Level Select redesigned: top preview panel shows 130px emblem + "Level N"
  + theme name + historical one-liner for cursor-focused level. Compact
  list of completed-levels+1 below, newest at top.
- New `LEVEL_DESCRIPTION` table in constants.py (one line per level).
- Starry background scrolls during gameplay via `_level_elapsed * 30`
  parallax offset.
- Skin cards: 150×120 → 200×180.

**Phase 2.5 (v0.12.2): 30% smaller window**
- Window: 1280×720 → 896×504 (WINDOW_SCALE = 0.70).
- BASE_WIDTH/HEIGHT stay at 1280×720 (all game logic unchanged).
- main.py renders to an offscreen Surface at BASE size, then
  `pygame.transform.scale`-blits to the smaller window each frame.
- Mouse events translated from window coords back to base coords.

**Phase 3 (v0.13.0): Audio + 7 code-review fixes**
- **L1 audio starts at 10s offset** (new `_LEVEL_AUDIO_OFFSET` table in
  audio.py; future tracks can be tuned the same way).
- `audio.init()`: retries silently on failure instead of poisoning
  `_MIXER_OK=False` forever (fixes Bluetooth-headphones-connect-late
  silencing the game).
- `audio.play_*`: `_LOADED_TRACK` + `_CURRENT_TRACK` only set after
  `play()` succeeds — no more lying cache after mid-call errors.
- `sprites._stinkn_logo_path()`: now checks `sys._MEIPASS` so the
  bundled `logo.jpeg` actually loads from a frozen .app.
- Stink'n logo on Milestones screen no longer clips off the top
  (centers using actual height, not hardcoded y=52).
- Character-select handler reads `self.player.unlocked_tiers()`
  (closes the half-applied v0.9.2 fix).
- `profile._profiles_dir()`: legacy cwd-relative probe gated on
  `not sys.frozen` — frozen .app no longer hijacks unrelated
  profiles/ dirs in the launch cwd.
- `pkill -x` instead of `pkill -f` in build script (was killing
  editors/terminals with project path in argv).
- After PlistBuddy stamps Info.plist, re-codesign with
  `--force --deep --sign -` so Gatekeeper accepts the bundle.
- generate_icon.py: mask disc to circle silhouette before
  compositing — cloak/shadow shapes no longer spill past the rim.
  Regenerated icon.png + iconset.
- measure_audio_levels.py: pick QUIETEST track as reference (was
  max, which produced all-1.0 gains that needed amplification).
- queue_message: dedupe consecutive identical toasts AND cap queue
  at 4 (no 20s UI lockup on cascading milestone unlock).

**Phase 4 (v0.13.0): Banker sprite redesign**
- All 8 BankerArchetype sprites redrawn from stick-figure rectangles
  to head-and-shoulders portraits with trapezoid suit + V-lapels +
  white shirt + tie + oval head + ears + jawline.
- Per-archetype distinguishing features: Volcker hair + reading
  glasses, panic eyes + sweat drops, CBDC visor + combover,
  helicopter rotor + bald top, gold lapel pin + smug smirk, Warburg
  round glasses + heavy moustache, Aldrich walrus moustache + bowtie,
  Vanderlip slick hair + pince-nez.
- Same 96×72 canvas — no callers move.

## Confirmed working (verified during session)

- Music plays (user confirmed in v0.11.0+).
- `.app` launches without crashing (v0.9.4 fixed the profile-dir
  permission crash).
- Build script verifies version via Info.plist + PlistBuddy correctly
  (v0.9.3+).
- 2018 Intel MacBook Pro: Homebrew + Python 3.12 + venv all set up;
  build_and_install.sh produced a working v0.11.0 → v0.13.0 binary.

## STILL OPEN (not in v0.13.0 — for next session)

### From code review, NOT yet fixed
8 lower-priority findings remain (top 7 were fixed in Phase 3):
- audio.py: `pre_init` no-ops because pygame.init already ran (low)
- sprites.py:676 — leaf strain motif draws midrib then covers it
- game.py: WASD inconsistency between Skins and Attachments screens
- audio.py: `_gameplay_track_for` unnecessary lazy import + misleading comment
- game.py: `__init__` + `_to()` both call `play_menu_music` redundantly
- game.py: duplicate `secret_open` predicate at two sites
- profile.py: hand-rolled per-OS path logic (advisory — could use platformdirs)
- attachment_spark_sprite rotation cache unbounded (~360 entries cap)

### Skin sprite art improvements (user request #10, deferred)
Phase 4 covered bankers but NOT skins. User asked for "skin sprites need
design improvement". Current 12 skins are functional but rough pixel art:
pirate, miner, cypherpunk, satoshi, spiderman→"Web Slinger",
shrek→"Swamp Ogre", chief→"Spartan", zombie, astronaut,
jesus→"Laser-Eye Messiah", ash→"Ash Ketchup", mewtwo→"MewToo",
plus the secret 13th `stinkn_candle`. Each needs the same
head-and-shoulders polish that bankers just got.

### Real Stink'n logo
- File at `assets/stinkn/logo.jpeg` (`06f647a`).
- The v0.13.0 loader fix (Phase 3) makes it load from frozen .app now.
- User needs to confirm on next playthrough that the Milestones screen
  shows the real logo instead of the procedural fallback.

### Playtest feedback queue (empty as of session end)
User has not yet played v0.13.0. Resume by asking how it felt, then
batch their bug reports into v0.13.1.

## Context the next session must NOT forget

- **Repo discipline:** `/home/user/btc-research/CLAUDE.md` says commit
  straight to `main`, no feature branches, no force pushes,
  no `--no-verify`, no `git add -A`.
- **Stinkn repo access:** scoped tools only see `evapotrack/btc-research`,
  not `evapotrack/stinkn`. User has stinkn cloned to `~/stinkn` on the
  Apple Silicon Mac (`gh repo clone Evapotrack/stinkn`).
- **Profile location:**
  `~/Library/Application Support/Cantillon Crush/profiles/`.
  Per-Mac, not synced.
- **No numpy in runtime deps** — icon generator was numpy-free since
  v0.9.3. Keep it that way unless added explicitly to pyproject.toml.
- **Window scale:** changing `C.WINDOW_SCALE` (currently 0.70) resizes
  the OS window without touching any layout code — the scale-blit
  pipeline in main.py handles everything.
- **L1 audio offset is 10s** (`audio._LEVEL_AUDIO_OFFSET[1] = 10.0`).
  Add more entries to this dict to tune other tracks' intro skips.

## Suggested first action next session

Ask: **"How did v0.13.0 feel? Anything broken, ugly, or wrong?"**

Most likely paths from there:
- (a) Specific bug reports → fix surgically, ship as v0.13.1
- (b) "Levels too short/long" → tune `enemies_to_spawn` formula or
  `ENERGY_PER_KILL_BASE`
- (c) "Skins look bad" → do the Phase-4-style redesign pass on
  `skin_sprite()` (12+1 skins)
- (d) "Audio levels are off" → run `scripts/measure_audio_levels.py`
  on the user's Mac, paste the dict into audio.py's `_TRACK_GAIN`

## Version history (session #2)

v0.12.0 — Phase 1: economy rebalance + sequential level unlocks
v0.12.1 — Phase 2: bigger fonts, left-aligned menu, currency under
  title, Guest profile, Level Select preview panel, scrolling
  starfield, bigger skin cards
v0.12.2 — Phase 2.5: 30% smaller window via scale-blit pipeline
v0.13.0 — Phase 3+4: L1 audio 10s offset, 7 code-review fixes,
  banker sprite redesign

## Where to find the previous handoff

Session #1's full handoff is committed at `792f8e0`, file:
`games/cantillon-crush/HANDOFF.md` (overwritten by this update).
Original content covers v0.6.0 through v0.11.0 and the 15-finding
code-review sweep that produced Phase 3's fix list.
