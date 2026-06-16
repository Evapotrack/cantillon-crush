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
    DOLLAR_BILL = "dollar_bill"          # plain $ - basic
    HYPERINFLATION_NOTE = "hyperinflation"  # red, 2hp, faster
    CBDC_DRONE = "cbdc_drone"            # blue, tracks player, 2-3hp


# EnemyType -> (hp, speed_modifier, points_when_killed)
ENEMY_CONFIG = {
    EnemyType.DOLLAR_BILL: (1, 1.0, 10),
    EnemyType.HYPERINFLATION_NOTE: (2, 1.4, 25),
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
