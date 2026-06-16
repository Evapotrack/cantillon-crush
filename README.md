# Cantillon Crush

A retro 16-bit pixel-art Galaga-style arcade game where the player progresses through currency tiers — **seashells → silver coins → gold coins → bitcoin → laser-eye Satoshi** — crushing fiat dollars fired by caricature central bankers.

Named after the **[Cantillon Effect](https://en.wikipedia.org/wiki/Cantillon_effect)** (Richard Cantillon, 1680–1734): the principle that whoever receives newly-printed money first benefits most. The caricature central bankers are the Cantillon-Effect beneficiaries; you crush the fiat they spew.

**License**: MIT — free for anyone to fork, extend, or learn from.

## Status

**Early scaffold.** Not yet playable. This is the cold-start-survivable starting point committed alongside the [concept brief](../../2026-06-16-cantillon-crush-game-concept.md).

## Quick start (development)

Requires Python 3.10 or later.

```bash
# from games/cantillon-crush/

# Create venv and install dependencies
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"

# Run the scaffold (currently just opens a window saying "Cantillon Crush")
python -m cantillon_crush

# Run tests
pytest
```

## Build a macOS .app for double-click launch

```bash
pyinstaller --windowed --name "Cantillon Crush" --onefile cantillon_crush/main.py
# Output: dist/Cantillon Crush.app
```

## Project structure

```
cantillon-crush/
├── cantillon_crush/        # The game package
│   ├── main.py             # Entry point; opens window
│   ├── constants.py        # All tunable values (tier costs, damage, screen dims)
│   ├── game.py             # Main game loop
│   ├── player.py           # Player + currency-tier system
│   ├── enemies.py          # Dollar / hyperinflation note / CBDC drone
│   ├── bankers.py          # Caricature central-banker bosses
│   ├── levels.py           # Level config + difficulty curve
│   ├── profile.py          # Local profile save/load + bcrypt password
│   └── ui.py               # Main screen, login, settings
├── assets/
│   ├── sprites/            # PNG sprites (placeholder for now)
│   ├── audio/              # User-provided music + SFX
│   └── fonts/              # Retro pixel fonts
├── tests/                  # Pytest smoke tests
├── pyproject.toml          # Python deps + entry point
├── README.md               # this file
└── LICENSE                 # MIT
```

## Design reference

See [`2026-06-16-cantillon-crush-game-concept.md`](../../2026-06-16-cantillon-crush-game-concept.md) in the repo root for the full design brief — currency-tier progression, enemy types, banker archetypes, power-up mechanics, all design decisions.

## Hardware target

- 2018 MacBook Pro (Intel) — minimum supported
- 2025 MacBook Air (Apple Silicon) — current target
- Pygame CPU footprint: ~1–3% on either; no GPU stress

## Roadmap (rough)

- **v0.1 (current)**: Scaffold; window opens; basic structure
- **v0.2**: Player movement + single enemy type + first level playable
- **v0.3**: Currency-tier progression system + tier unlocks
- **v0.4**: 3 enemy types + first banker caricature
- **v0.5**: Power-up + multiple bankers + level scaling
- **v1.0**: Polish + sound integration + `.app` build + open-source release

See concept brief §11 for full 5–7 day build effort estimate.

## Sibling project

[Sat Rocket](../../2026-06-07-sat-rocket-game-concept.md) — Lightning-earning sibling concept (parked). Same genre, different goals (Lightning sat economy vs. free arcade fun).
