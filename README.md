# Cantillon Crush

A retro 16-bit pixel-art arcade game where the player progresses through currency tiers — **cowrie shells → silver → gold → bitcoin → laser-eye Satoshi** — crushing fiat dollars fired by caricature central bankers.

Named after the **[Cantillon Effect](https://en.wikipedia.org/wiki/Cantillon_effect)** (Richard Cantillon, 1680–1734): the principle that whoever receives newly-printed money first benefits most. The caricature central bankers are the Cantillon-Effect beneficiaries; you crush the fiat they spew.

**Mac-only. Free. MIT license.**

---

## Download

Pre-built `.app` bundles for both Mac architectures are attached to each [GitHub Release](../../releases/latest):

| Mac | Download |
|---|---|
| **Apple Silicon** (M1 / M2 / M3 / M4) | `Cantillon-Crush-vX.Y.Z-apple-silicon.app.zip` |
| **Intel** (pre-2020 MacBooks, Intel iMacs) | `Cantillon-Crush-vX.Y.Z-intel.app.zip` |

Unzip → drag `Cantillon Crush.app` to Applications (or anywhere) → double-click to play.

### First-launch Gatekeeper bypass

The app is **unsigned** (no Apple Developer ID — keeping the project genuinely free of App-Store-related costs and ceremony). macOS will block the first launch with *"Cantillon Crush can't be opened because Apple cannot check it for malicious software."*

To run it the first time: **right-click the app → Open → click Open in the dialog.** After this one-time approval, it launches normally from then on.

If you'd rather satisfy yourself the source is safe before running an unsigned binary, see [Build from source](#build-from-source) below.

---

## System requirements

- **macOS 12 Monterey or newer** (both Intel and Apple Silicon supported)
- ~200 MB free disk space for the bundled `.app`
- Pygame footprint: ~1–3% CPU at 60fps; no discrete GPU required

---

## Controls

| Action | Key |
|---|---|
| Move left | ← (Left arrow) |
| Move right | → (Right arrow) |
| Fire | Space bar |
| Menu navigation | Number keys (1–6) |
| Back | Esc |
| Mute / unmute music | M |
| Quit from menu | Q |

---

## Gameplay

- **Goal**: clear all enemies AND reach the target Energy for each of 17 standard levels (plus secret levels for completionists)
- **Currency tiers**: start with cowrie shells (1 damage / shot). Earn Energy from kills to unlock silver (600 E), gold (3,000 E), bitcoin (15,000 E), and the laser-eye Satoshi tier (45,000 E)
- **Attachments**: late-game cosmetic-and-functional upgrades — cannabis leaves, halo sword, pirate sword — each adds spark-damage AoE on hit
- **Lives**: start with **2 per run**; Coldcard mk5 pickups (rare, orange, heat-seeks) grant **+1 life up to a max of 5**
- **Specials**:
  - **Orange Laser** (rare, glowing dollar): 7-second insta-kill mode
  - **Quantum Bomb** (very rare, purple atom dollar): clears the screen + freezes the banker for 3 seconds
  - **Stink'n Purple ammo** (special unlock): 6th selectable Currency card after meeting a hidden condition
- **Skill expression**: you can voluntarily *downgrade* to a lower tier in the Currency menu for self-imposed harder play
- **Secret levels**: Triple Crown completion unlocks **Level 18 (Kardashev)** and **Level 99 (Jekyll Island)** — significantly harder bonus content

---

## Profiles

- Each player creates a username + password; saves are local-only (no network, no cloud, no telemetry)
- Storage: `~/Library/Application Support/Cantillon Crush/profiles/<username>.json`
- Profiles include Energy wallet, owned skins / attachments, milestone progress, per-level stats (kills, deaths, completions with loadout history)
- A device-shared **Guest** profile is available if you don't want to create an account

---

## Build from source

Two reasons to do this: you want to audit the code before running the unsigned binary, or you want to develop / contribute.

**Prerequisite**: Python 3.10 or newer ([python.org](https://www.python.org/downloads/) installer or `brew install python@3.12`).

```bash
git clone https://github.com/evapotrack/cantillon-crush.git
cd cantillon-crush

# Standalone .app (matches the Release download)
./scripts/build_and_install.sh
# → produces dist/Cantillon Crush.app and copies it to your Desktop

# OR run directly from source without building an .app
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
python -m cantillon_crush

# Run the test suite (56 smoke tests)
pytest
```

---

## Project structure

```
cantillon-crush/
├── cantillon_crush/        # game package
│   ├── main.py             # entry point
│   ├── game.py             # state machine + main loop
│   ├── player.py           # player + currency-tier + power-up state
│   ├── enemies.py          # dollar / hyperinflation / stablecoin / CBDC / alien
│   ├── bankers.py          # caricature boss bankers
│   ├── levels.py           # level config + difficulty curve
│   ├── profile.py          # local profile save/load + PBKDF2 hashing
│   ├── audio.py            # SFX + background music
│   ├── sprites.py          # procedural pixel-art sprite generation
│   ├── constants.py        # all tunable values
│   ├── milestones.py       # achievement definitions
│   ├── tier_history.py     # historical descriptions per tier
│   └── input.py            # key bindings
├── scripts/
│   ├── generate_icon.py    # cowrie-shell .icns generator
│   ├── build_and_install.sh # local-Mac build script
│   └── generate_sfx.py     # procedural sound generation
├── assets/                 # generated icon + audio assets
├── tests/                  # pytest smoke tests
├── docs/                   # design notes (iPhone port plan, etc.)
├── .github/workflows/      # dual-arch macOS CI for Releases
├── pyproject.toml
└── LICENSE                 # MIT
```

---

## Reporting issues

Found a bug or want to suggest a tweak? [Open a GitHub issue](../../issues/new) with:
1. What you did
2. What happened
3. What you expected
4. If the game crashed: launch from terminal (`python -m cantillon_crush` after the build-from-source setup above) and paste the traceback

---

## Upstream

Active development happens in the [`evapotrack/btc-research`](https://github.com/evapotrack/btc-research) repo under `games/cantillon-crush/`. This repo is a subtree mirror for public distribution — what you see here is auto-extracted from the dev upstream and tagged for Releases.

---

## License

MIT. See [LICENSE](./LICENSE). Free to fork, extend, share, learn from — commercial use included.
