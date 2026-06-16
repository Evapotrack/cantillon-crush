"""All tunable values in one place.

Bake design decisions into constants so they're easy to find and tune.
"""

from enum import Enum

# ─────────────────────────────────────────────────────────────────────────────
# Display
# ─────────────────────────────────────────────────────────────────────────────

# Window dimensions
WINDOW_WIDTH = 1280
WINDOW_HEIGHT = 720

# Gameplay coordinate space == window (so the play area fills the whole screen,
# not just the top-left quarter). Sprites are sized for this resolution.
BASE_WIDTH = WINDOW_WIDTH
BASE_HEIGHT = WINDOW_HEIGHT

WINDOW_TITLE = "Cantillon Crush"

# Target frame rate
FPS = 60

# ─────────────────────────────────────────────────────────────────────────────
# Colors (Bitcoin-orange highlights on cool palettes per banker)
# ─────────────────────────────────────────────────────────────────────────────

# Universal
BLACK = (0, 0, 0)
WHITE = (255, 255, 255)
BITCOIN_ORANGE = (247, 147, 26)  # The Bitcoin orange — temporary power-up laser
LASER_RED = (224, 44, 44)        # permanent laser-eye Satoshi tier laser

# Tier accent colors
SEASHELL_TAN = (210, 180, 140)
SILVER_GRAY = (192, 192, 192)
GOLD_YELLOW = (255, 215, 0)

# Banker theme colors (one per archetype)
FED_GREEN = (60, 120, 60)
HYPERINFLATION_RED = (180, 30, 30)
CBDC_BLUE = (40, 100, 200)
HELICOPTER_PURPLE = (120, 60, 180)
GLOBALIST_GOLD = (180, 150, 60)

# ─────────────────────────────────────────────────────────────────────────────
# Currency-tier progression (the central hook)
# ─────────────────────────────────────────────────────────────────────────────


class Tier(Enum):
    """Player currency tier. Damage + unlock cost defined in TIER_CONFIG."""

    SEASHELLS = "seashells"
    SILVER = "silver"
    GOLD = "gold"
    BITCOIN = "bitcoin"
    SATOSHI_LASER = "satoshi_laser"


# Tier -> (damage_per_shot, unlock_cost, accent_color)
# unlock_cost is denominated in the PREVIOUS tier's currency (see PREV_TIER):
#   Silver costs 45 cowrie shells, Gold costs 55 silver, Bitcoin costs 65 gold,
#   Laser Eyes costs 75 bitcoin. You earn 1 coin of your CURRENT (highest-unlocked)
#   currency per enemy killed, banked at level completion. Tunable here.
TIER_CONFIG = {
    Tier.SEASHELLS: (1, 0, SEASHELL_TAN),       # starting tier
    Tier.SILVER: (2, 45, SILVER_GRAY),          # 45 cowrie shells
    Tier.GOLD: (3, 55, GOLD_YELLOW),            # 55 silver
    Tier.BITCOIN: (5, 65, BITCOIN_ORANGE),      # 65 gold
    Tier.SATOSHI_LASER: (10, 75, LASER_RED),    # 75 bitcoin
}

# Which currency unlocks which (the tier you spend to unlock the next).
PREV_TIER = {
    Tier.SILVER: Tier.SEASHELLS,
    Tier.GOLD: Tier.SILVER,
    Tier.BITCOIN: Tier.GOLD,
    Tier.SATOSHI_LASER: Tier.BITCOIN,
}

# Short human names used in unlock prompts ("Unlock Silver with 45 cowrie shells").
CURRENCY_NAME = {
    Tier.SEASHELLS: "cowrie shells",
    Tier.SILVER: "silver",
    Tier.GOLD: "gold",
    Tier.BITCOIN: "bitcoin",
    Tier.SATOSHI_LASER: "laser eyes",
}

# Bonus coins for completing a level (small; main earning is per-kill).
LEVEL_COMPLETE_BONUS_COINS = 5

# ─────────────────────────────────────────────────────────────────────────────
# Skins (cosmetic) — unlocked with lifetime "Energy points" (total coins earned)
# ─────────────────────────────────────────────────────────────────────────────
# Energy points = the running total of coins you have ever earned. Skins unlock
# when your Energy reaches the cost (cumulative; they unlock in cost order).
# A skin changes ONLY the player's appearance — the equipped currency still
# determines your ammo + damage.
#
# (key, display_name, energy_cost). Pixel caricatures.
# MewTwo is special: only unlocks after every other skin is unlocked.
SKINS = [
    ("pirate", "Pirate", 25),
    ("miner", "Gold Miner", 60),
    ("cypherpunk", "Cypherpunk", 120),
    ("satoshi", "Laser-Eye Satoshi", 200),
    ("spiderman", "Web Slinger", 300),
    ("shrek", "Swamp Ogre", 450),
    ("chief", "Spartan", 650),
    ("zombie", "Zombie", 900),
    ("astronaut", "Astronaut", 1200),
    ("jesus", "Laser-Eye Messiah", 1600),
    ("ash", "Ash Ketchup", 2100),
    ("mewtwo", "MewToo", 3000),
]

MEWTWO_KEY = "mewtwo"
SKIN_KEYS = [k for k, _n, _c in SKINS]
SKIN_NAME = {k: n for k, n, _c in SKINS}
SKIN_COST = {k: c for k, _n, c in SKINS}

SKIN_DESC = {
    "pirate": "Yarr. Plunders fiat on the high seas.",
    "miner": "Digs for sound money one block at a time.",
    "cypherpunk": "Writes code, guards privacy, fears no debanking.",
    "satoshi": "The hooded founder. Laser eyes since the genesis block.",
    "spiderman": "Slings webs straight at the money printer.",
    "shrek": "Ogres are like onions - so is the fiat system.",
    "chief": "Finish the fight against inflation.",
    "zombie": "Brainless fiat spending, reanimated.",
    "astronaut": "Stacking sats from orbit.",
    "jesus": "'Unjust weights are an abomination in the eyes of the Lord.' - Proverbs",
    "ash": "Gotta crush 'em all.",
    "mewtwo": "The ultimate clone. Unlocked only after every other skin.",
}


def unlocked_skins(energy: int) -> list[str]:
    """Skins unlocked at the given lifetime Energy total.

    All skins unlock by Energy threshold, EXCEPT MewTwo, which additionally
    requires every other skin to be unlocked first.
    """
    others = [k for k in SKIN_KEYS if k != MEWTWO_KEY]
    unlocked = [k for k in others if energy >= SKIN_COST[k]]
    if energy >= SKIN_COST[MEWTWO_KEY] and all(o in unlocked for o in others):
        unlocked.append(MEWTWO_KEY)
    return unlocked

# Laser-eye Satoshi (final tier) — finite-pierce, not infinite
LASER_PIERCE_MAX = 5  # max enemies penetrated per beam-shot

# ─────────────────────────────────────────────────────────────────────────────
# Orange-glow power-up
# ─────────────────────────────────────────────────────────────────────────────

POWERUP_DURATION_SECONDS = 7.0   # how long the orange-laser mode lasts
POWERUP_MAX_SHOTS = 15           # OR cap on shots, whichever expires first
POWERUP_MIN_LEVEL = 2            # orange-glow power-up dollars first appear at level 2
POWERUP_GLOW_PROBABILITY = 0.018 # ~1.8% chance per spawn — infrequent rare treat
POWERUP_DAMAGE = 999             # orange laser = insta-kill (most powerful, but brief)
POWERUP_PIERCE = 8               # orange laser pierces more than the permanent red laser

# Quantum Bomb — a second, even rarer special dollar. Shooting it clears every
# enemy on screen and pauses the banker's firing for a few seconds.
QUANTUM_MIN_LEVEL = 3            # appears from level 3
QUANTUM_PROBABILITY = 0.008      # ~0.8% chance per spawn — very rare
QUANTUM_PAUSE_SECONDS = 3.0      # banker stops firing this long

# ─────────────────────────────────────────────────────────────────────────────
# Player
# ─────────────────────────────────────────────────────────────────────────────

PLAYER_SPEED = 480               # pixels/sec
PLAYER_SHOOT_COOLDOWN = 0.2      # seconds between shots (non-laser tiers)
PLAYER_START_LIVES = 3
PLAYER_INVULN_AFTER_HIT = 1.5    # seconds of invincibility after hit

# ─────────────────────────────────────────────────────────────────────────────
# Enemies (3 types per design spec)
# ─────────────────────────────────────────────────────────────────────────────


class EnemyType(Enum):
    DOLLAR_BILL = "dollar_bill"             # plain $ - basic fiat
    HYPERINFLATION_NOTE = "hyperinflation"  # red, 2hp, faster
    STABLECOIN = "stablecoin"               # teal pegged token - Bitcoin-era foe
    CBDC_DRONE = "cbdc_drone"               # blue, tracks player - laser-eyes-era foe


# EnemyType -> (hp, speed_modifier, points_when_killed)
ENEMY_CONFIG = {
    EnemyType.DOLLAR_BILL: (1, 1.0, 10),
    EnemyType.HYPERINFLATION_NOTE: (2, 1.4, 25),
    EnemyType.STABLECOIN: (2, 1.0, 30),
    EnemyType.CBDC_DRONE: (3, 0.8, 50),
}

# ─────────────────────────────────────────────────────────────────────────────
# Bankers (caricature bosses; no real names)
# ─────────────────────────────────────────────────────────────────────────────


class BankerArchetype(Enum):
    OLD_FED = "old_fed"                  # tweed jacket; dollar bills
    HYPERINFLATION_REGIME = "hyper"      # frantic; hyperinflation notes
    TECH_CBDC = "tech_cbdc"              # sleek suit; CBDC drones
    HELICOPTER = "helicopter"            # rotor on head; AOE
    GLOBALIST = "globalist"              # flags + gold watch; mixed enemies


# BankerArchetype -> (speed, fire_rate, theme_color, primary_enemy)
BANKER_CONFIG = {
    BankerArchetype.OLD_FED: (80, 1.0, FED_GREEN, EnemyType.DOLLAR_BILL),
    BankerArchetype.HYPERINFLATION_REGIME: (100, 1.2, HYPERINFLATION_RED, EnemyType.HYPERINFLATION_NOTE),
    BankerArchetype.TECH_CBDC: (60, 0.8, CBDC_BLUE, EnemyType.CBDC_DRONE),
    BankerArchetype.HELICOPTER: (120, 0.6, HELICOPTER_PURPLE, EnemyType.HYPERINFLATION_NOTE),
    BankerArchetype.GLOBALIST: (90, 1.0, GLOBALIST_GOLD, EnemyType.DOLLAR_BILL),  # mixed
}

# ─────────────────────────────────────────────────────────────────────────────
# Banker speech bubbles (satire — appears briefly while firing)
# ─────────────────────────────────────────────────────────────────────────────

BANKER_PHRASES: dict[BankerArchetype, tuple[str, ...]] = {
    BankerArchetype.OLD_FED: (
        "Inflation is transitory",
        "Soft landing",
        "Data-dependent",
        "Some pain ahead",
        "Higher for longer",
        "Anchored expectations",
    ),
    BankerArchetype.HYPERINFLATION_REGIME: (
        "Print more!",
        "Trillions incoming",
        "What inflation?",
        "Just one more zero",
        "New currency soon",
        "Foreign sanctions cause this",
    ),
    BankerArchetype.TECH_CBDC: (
        "Programmable money",
        "For your safety",
        "Trackable convenience",
        "Pilot program",
        "Tax compliance simplified",
        "Wallet limits help",
    ),
    BankerArchetype.HELICOPTER: (
        "Stimulate the economy!",
        "Helicopter money",
        "QE Infinity",
        "Bazooka time",
        "Whatever it takes",
        "Liquidity injection",
    ),
    BankerArchetype.GLOBALIST: (
        "Synchronized stimulus",
        "Trust the institutions",
        "Bretton Woods 3",
        "Global coordination",
        "Reset is necessary",
        "Public-private partnership",
    ),
}

BANKER_SPEECH_DURATION = 2.0          # seconds the bubble stays visible
BANKER_SPEECH_COOLDOWN = 5.0          # seconds before banker may speak again
BANKER_SPEECH_PROBABILITY = 0.30      # 30% chance per fire-event to trigger

# ─────────────────────────────────────────────────────────────────────────────
# Levels
# ─────────────────────────────────────────────────────────────────────────────

# Money-history timeline: each level has a theme + a simple emblem sprite.
# Levels beyond the list keep the final "Bitcoin Singularity" theme.
# (name, emblem_key)
LEVEL_THEMES = [
    ("Barter & Cattle", "barter"),
    ("Cowrie Shells", "shells"),
    ("First Coins - Lydia", "coins"),
    ("Roman Denarius", "rome"),
    ("Paper Money", "paper"),
    ("The Gold Standard", "goldbar"),
    ("Goldsmith Banknotes", "banknote"),
    ("The Federal Reserve", "fed"),
    ("Bretton Woods", "globe"),
    ("The Nixon Shock", "brokenlink"),
    ("Digital Banking", "monitor"),
    ("The 2008 Crisis", "crash"),
    ("Bitcoin Genesis", "bitcoin"),
    ("The ETF Era", "chartup"),
    ("Fiat Endgame", "hyperinflation"),
    ("CBDC Control Grid", "eye"),
    ("The Bitcoin Singularity", "singularity"),
]

FINAL_LEVEL = len(LEVEL_THEMES)  # the Bitcoin Singularity level number


def level_theme(level_number: int) -> tuple[str, str]:
    """Return (name, emblem_key) for a level; clamps to the final theme."""
    idx = min(level_number, len(LEVEL_THEMES)) - 1
    idx = max(0, idx)
    return LEVEL_THEMES[idx]


# Which enemies each era fights. Bitcoin-era levels battle STABLECOINS; the
# CBDC / Bitcoin-Singularity levels battle CBDC drones. Other eras = fiat.
DEFAULT_ENEMY_POOL = (
    EnemyType.DOLLAR_BILL, EnemyType.DOLLAR_BILL, EnemyType.HYPERINFLATION_NOTE,
)
ENEMY_POOL_BY_KEY = {
    "crash": (EnemyType.DOLLAR_BILL,),
    "bitcoin": (EnemyType.STABLECOIN,),
    "chartup": (EnemyType.STABLECOIN,),
    "hyperinflation": (EnemyType.HYPERINFLATION_NOTE, EnemyType.DOLLAR_BILL),
    "eye": (EnemyType.CBDC_DRONE,),
    "singularity": (EnemyType.CBDC_DRONE,),
}

# Levels whose banker becomes the sleek modern (CBDC/stablecoin) issuer.
MODERN_BANKER_KEYS = {"bitcoin", "chartup", "eye", "singularity"}


def level_enemy_pool(level_number: int):
    """Return the tuple of enemy types this level spawns from."""
    _, key = level_theme(level_number)
    return ENEMY_POOL_BY_KEY.get(key, DEFAULT_ENEMY_POOL)


# Level number -> (banker_archetype, target_sat_balance, enemy_count_multiplier)
# Banker introduced at level X.
# Level structure: 5 levels per banker block; banker rotation in BANKER_BLOCKS

BANKER_BLOCKS = [
    BankerArchetype.OLD_FED,                # levels 1-5
    BankerArchetype.HYPERINFLATION_REGIME,  # levels 6-10
    BankerArchetype.TECH_CBDC,              # levels 11-15
    BankerArchetype.HELICOPTER,             # levels 16-20
    BankerArchetype.GLOBALIST,              # levels 21-25
    # repeats from globalist with escalating difficulty after that
]

LEVELS_PER_BANKER_BLOCK = 5

# Level 1 target score; scales per level
LEVEL_BASE_TARGET = 50         # points needed to complete level 1
LEVEL_TARGET_SCALE = 1.3       # multiplier per level

# Replay reward multiplier (proportionally less than completing latest level)
REPLAY_REWARD_MULTIPLIER = 0.4  # 40% of original level reward

# ─────────────────────────────────────────────────────────────────────────────
# Profile / save
# ─────────────────────────────────────────────────────────────────────────────

PROFILES_DIR = "profiles"        # local dir for profile JSON files
MAX_USERNAME_LENGTH = 16
MIN_PASSWORD_LENGTH = 4          # personal app; keep simple
# Password hashing uses stdlib hashlib.pbkdf2_hmac (see profile.py) — no
# external dependency, no packaging fragility.

# ─────────────────────────────────────────────────────────────────────────────
# Controls (per design spec)
# ─────────────────────────────────────────────────────────────────────────────
# In-game: keyboard only
#   Space bar       = fire
#   Left arrow      = move left
#   Right arrow     = move right
# Menus / UI:       = mouse click on buttons
#
# pygame.K_* constants imported lazily where used (avoids importing pygame here).
# Bind these in game.py / ui.py:
#   import pygame
#   KEY_FIRE  = pygame.K_SPACE
#   KEY_LEFT  = pygame.K_LEFT
#   KEY_RIGHT = pygame.K_RIGHT
