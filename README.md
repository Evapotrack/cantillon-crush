# Cantillon Crush

A retro 16-bit pixel-art Galaga-style arcade game where the player progresses through currency tiers — **cowrie shells → silver coins → gold coins → bitcoin → laser-eye Satoshi** — crushing fiat dollars fired by caricature central bankers.

Named after the **[Cantillon Effect](https://en.wikipedia.org/wiki/Cantillon_effect)** (Richard Cantillon, 1680–1734): the principle that whoever receives newly-printed money first benefits most. The caricature central bankers are the Cantillon-Effect beneficiaries; you crush the fiat they spew.

**License**: MIT — free for anyone to fork, extend, or learn from.

## Install on macOS

Prerequisite: Python 3.10+ (`brew install python@3.12` or python.org installer).

### Option A — Desktop launcher (recommended during active development)

Always runs the latest code; auto-pulls on launch; no rebuild needed after updates.

```bash
cd btc-research/games/cantillon-crush
./scripts/install_launcher.sh
```

Then double-click **`Cantillon Crush.command`** on your Desktop. (It shows a
generic terminal icon, but it always launches the newest version.)

### Option B — Standalone .app with custom cowrie-shell icon

Builds a frozen double-click app. Re-run after code changes to refresh it.

```bash
cd btc-research/games/cantillon-crush
./scripts/build_and_install.sh
```

Copies **`Cantillon Crush.app`** (with the cowrie-shell icon) to your Desktop.
If macOS Gatekeeper blocks first launch, right-click the app → Open → confirm.

> Tip: during this rapid-iteration phase, use Option A — every `git pull` is
> instantly playable. Switch to Option B when you want the polished icon.

## Controls

| Action | Key |
|---|---|
| Move left | ← (Left arrow) |
| Move right | → (Right arrow) |
| Fire | Space bar |
| Menu navigation | Number keys (1–5) |
| Back / quit | Esc |
| Quit from menu | Q |

## Gameplay

- **Goal**: clear all enemies AND reach the target score to complete each level
- **Tiers**: start with cowrie shells (1 damage/shot); earn points to unlock silver (100), gold (500), bitcoin (1500), and laser-eye Satoshi (5000)
- **Power-up**: orange-glowing enemies grant temporary laser-eye Satoshi mode (7s or 15 shots)
- **Skill expression**: you can choose a *lower* tier than your max-unlocked for self-imposed harder play
- **Lives**: 3 per run; lose all = game over

## Currency history

Each tier shows a brief history when selected in the Character Select screen — when the currency began being used, key milestones, when it phased out, common uses, and structural limits. See [`cantillon_crush/tier_history.py`](./cantillon_crush/tier_history.py) for the full text.

## Development quick-start

```bash
# from games/cantillon-crush/
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"

# Run directly (no .app needed)
python -m cantillon_crush

# Run tests
pytest

# Generate icon assets only
python scripts/generate_icon.py
```

## Project structure

```
cantillon-crush/
├── cantillon_crush/        # The game package
│   ├── main.py             # Entry point
│   ├── constants.py        # All tunable values
│   ├── game.py             # State machine + main loop
│   ├── player.py           # Player + currency-tier + power-up
│   ├── enemies.py          # Dollar / hyperinflation / CBDC drone
│   ├── bankers.py          # Caricature boss bankers
│   ├── levels.py           # Level config + difficulty curve
│   ├── profile.py          # Local profile save/load + bcrypt
│   ├── ui.py               # UI helper stubs
│   ├── input.py            # Key bindings
│   ├── sprites.py          # Procedural pixel-art sprite generation
│   └── tier_history.py     # Historical descriptions per tier
├── scripts/
│   ├── generate_icon.py    # Create icon.png + icon.icns
│   └── build_and_install.sh # Full build + install to Desktop
├── assets/                 # Generated icon + future audio/fonts
├── tests/                  # Pytest smoke tests (22+)
├── pyproject.toml          # Python deps
├── README.md               # this file
└── LICENSE                 # MIT
```

## Hardware target

- 2018 MacBook Pro (Intel) — minimum supported
- 2025 MacBook Air (Apple Silicon) — current target
- Pygame CPU footprint: ~1–3% on either; no GPU stress

## Reporting issues

When you find a bug or unexpected behavior:
1. Note what you did and what happened
2. Note what you expected
3. If the game crashed, copy the terminal output (run `python -m cantillon_crush` from terminal to see it)
4. Walk through it issue-by-issue with the project maintainer

## Sibling project

[Sat Rocket](../../2026-06-07-sat-rocket-game-concept.md) — Lightning-earning sibling concept (parked). Same genre, different goals.

## Design reference

See [`2026-06-16-cantillon-crush-game-concept.md`](../../2026-06-16-cantillon-crush-game-concept.md) in the repo root for the full design brief.
