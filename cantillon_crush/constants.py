"""All tunable values in one place.

Bake design decisions into constants so they're easy to find and tune.
"""

from enum import Enum

# ─────────────────────────────────────────────────────────────────────────────
# Display
# ─────────────────────────────────────────────────────────────────────────────

# Internal render resolution — ALL game logic, sprite sizes, UI layouts, and
# coordinate math run at this resolution. Don't change without touching every
# layout in game.py.
BASE_WIDTH = 1280
BASE_HEIGHT = 720

# Window-display scale factor — the actual OS window is BASE * WINDOW_SCALE.
# main.py renders the engine into a BASE-sized offscreen surface, then
# scales-and-blits it to the smaller window once per frame. So changing the
# scale changes only the displayed size; no game-logic coordinates move.
WINDOW_SCALE = 0.70   # 30% smaller window (was 1.0)

WINDOW_WIDTH = int(BASE_WIDTH * WINDOW_SCALE)    # 896 at 0.7
WINDOW_HEIGHT = int(BASE_HEIGHT * WINDOW_SCALE)  # 504 at 0.7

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

# Bonus coins for completing a level. Boosted 5 -> 25 in v0.13.67 to match
# the actual forfeit-on-death behavior.
LEVEL_COMPLETE_BONUS_COINS = 25

# Fraction of run earnings kept on death (the rest is forfeited).
# v0.13.70: 100% forfeit was unsustainable at the observed 84% death
# rate — Gus's playthrough couldn't accumulate enough Energy to afford
# Laser tier by L15. 50% partial-forfeit keeps the punishment meaningful
# (you still lose half) without making the tier ladder impossible.
DEATH_FORFEIT_FRACTION = 0.5  # 0.0 = lose everything, 1.0 = keep everything

# Tier ordering helpers.
TIER_ORDER = list(Tier)
TIER_RANK = {t: i for i, t in enumerate(TIER_ORDER)}


def next_tier(tier: "Tier") -> "Tier | None":
    """The tier one step above the given tier, or None at the top."""
    i = TIER_RANK[tier]
    return TIER_ORDER[i + 1] if i + 1 < len(TIER_ORDER) else None


# ─────────────────────────────────────────────────────────────────────────────
# Unified Energy economy
# ─────────────────────────────────────────────────────────────────────────────
# Energy is the single progression currency. Every kill earns Energy (banked at
# level end). Two meters:
#   - Current Energy   : a spendable wallet (spent on ammo tiers + skins)
#   - Lifetime Energy  : only ever increases (drives "Earned X" milestones)
#
# Spending Current Energy unlocks the next ammo/currency tier in sequence.
# Tier purchase grants a damage boost only; levels unlock SEQUENTIALLY by
# completion (beat L1 -> L2 appears), independent of tier ladder.

# Energy per kill scales geometrically with level: round(BASE * GROWTH^(L-1)).
# Higher-level enemies are worth meaningfully more so late-game runs grind
# faster. Base bumped 5 -> 7 in v0.13.67 (+40%) to compensate for the
# actual forfeit-on-death behavior — at a typical 20-25% death rate this
# keeps the expected income per attempt-cycle close to where the tier
# costs (45/600/3000/15000/70000) were calibrated.
ENERGY_PER_KILL_BASE = 7
ENERGY_PER_KILL_GROWTH = 1.25


def energy_per_kill(level_number: int) -> int:
    """Energy awarded for one kill at the given level. Always >= 1."""
    if level_number < 1:
        level_number = 1
    val = ENERGY_PER_KILL_BASE * (ENERGY_PER_KILL_GROWTH ** (level_number - 1))
    return max(1, round(val))

# Energy cost to unlock each successive tier (Seashells is the free starting tier).
# Rebalanced 2026-06-17 v0.13.1: doubled from v0.12.0 numbers to accommodate
# the 2x-length levels (50+8L enemies/run), keeping the same unlock pace
# but with each run carrying more weight.
TIER_ENERGY_COST = {
    Tier.SEASHELLS: 0,
    Tier.SILVER: 600,
    Tier.GOLD: 3_000,
    Tier.BITCOIN: 15_000,
    # v0.13.70: 70_000 -> 45_000. Gus's playthrough showed Laser tier was
    # unreachable for normal players (84% death rate forfeit consumed
    # too much Energy to ever afford 70K). 45K is achievable by L14-L15
    # on a typical progression and means players hit L16-L17 with the
    # tier the Laser block was tuned for, not stranded on Bitcoin.
    Tier.SATOSHI_LASER: 45_000,
}

# Which block of levels each tier USED to unlock (kept for reference only —
# level unlocking is now strictly sequential by completion, not tier-gated).
LEVEL_TIER_BLOCKS = {
    Tier.SEASHELLS: (1, 3),
    Tier.SILVER: (4, 7),
    Tier.GOLD: (8, 10),
    Tier.BITCOIN: (11, 14),
    Tier.SATOSHI_LASER: (15, 17),
}


# Secret bonus level — unlocked by the Triple Crown milestone (all skins, all
# levels, all ammo unlocked). Three caricatured Jekyll Island attendees shuffle
# across the screen at once; orange-laser + quantum-bomb specials appear much
# more often than usual to give the player a fighting chance.
SECRET_LEVEL_NUMBER = 99
SECRET_LEVEL_NAME = "The Creature from Jekyll Island"
SECRET_LEVEL_EMBLEM = "jekyll"
# SECRET_LEVEL_BANKERS is populated below, after BankerArchetype is defined.
SECRET_POWERUP_PROBABILITY_MULT = 4.0     # orange laser dollars appear ~4x as often
# Quantum bombs cleared the field too readily at 4x — at ~488 spawns
# (v0.13.14 secret-level count) that worked out to ~15 screen-clears per
# run. Pulled to 0.5x so they're a rarer treat than even a standard level.
SECRET_QUANTUM_PROBABILITY_MULT = 0.5
# Per-spawn HP multiplier applied inside the secret level. Bumped 2.0 -> 3.5
# in v0.13.17 — Laser ammo + Pirate Sword sparks were still trivializing the
# fight; needs another tier of toughness on the chaff to land.
# v0.13.83: 3.5 -> 3.465 (-1%) per user request — small L99-only ease.
SECRET_LEVEL_ENEMY_HP_MULT = 3.465

# Kardashev (L18) bonus-level HP multiplier. Standard enemies aren't built
# to absorb Laser-tier + max-attachment damage and the alien itself was a
# single-shot kill at pierce-5. Multiplied onto base hp at spawn (alien
# included), so even the chaff requires multiple hits.
# v0.13.78: 2.5 -> 2.2 after Gus's data showed L18 was beatable but only
# 1 completion in ~19 attempts (18 deaths) on Laser+Pirate — "slightly
# too hard." Aliens (8 HP base) dominate the spawn at ~30% share, so a
# 12% HP cut speeds alien clears and indirectly throttles the fast
# scatter-orb pressure (1109 passed vs 355 killed in the run).
# v0.13.83: 2.2 -> 2.178 (-1%) per user request — small L18-only ease.
KARDASHEV_LEVEL_ENEMY_HP_MULT = 2.178

# Standard-level per-level enemy HP curve. Each ammo tier ~doubles damage
# (1→2→3→5→10), so without an HP curve the level right after unlocking a
# new tier feels trivial — the user reported exactly this on L11 with the
# fresh Bitcoin ammo. Curve starts flat through L5 so early levels keep
# their existing balance, then grows linearly so new ammo tiers always
# face enemies tuned to take 2+ hits on the typical chaff target.
#   L1-L5: 1.00x   L11: ~1.48x   L17: ~1.96x
# v0.13.62: slope 0.11 -> 0.13 after L10 still slightly soft on Silver +
# Cannabis. L10 hyperinflation 7 HP -> 8 HP (4 Silver shots).
STANDARD_HP_GROWTH_START_LEVEL = 4
STANDARD_HP_GROWTH_PER_LEVEL = 0.13

# v0.13.30: Laser block (L15-L17) is the standard-game endgame; it should
# feel like a real final-stretch fight, not a coast. Two compounding knobs:
#   * an extra HP multiplier on top of the standard curve (1.25x → L17
#     hyperinflation goes from 8 HP to 10 HP, requiring multiple Bitcoin
#     shots even with Pirate Sword sparks)
#   * a tighter spawn-interval floor (0.28s vs the 0.40s used elsewhere)
#     since the standard formula was capping out at 0.40s by L14 and the
#     screen never got dense enough to overwhelm Bitcoin+Pirate
# v0.13.36: still too easy on Laser+Pirate after v0.13.33. Going big —
# HP bonus jumped to 3.0x (L17 hyperinflation 25 HP / 3 Laser shots even
# at pierce-1), pierce dropped to 1 (Laser can no longer multi-hit at
# all in the block), and a 1.4x enemy speed multiplier so the player
# has to track and dodge instead of camp-and-spray. Spark damage in the
# Laser block also half-strength.
LASER_BLOCK_LEVELS = range(15, 18)  # L15, L16, L17
LASER_BLOCK_SPARK_DAMAGE_MULT = 0.5  # attachments deal half damage across the block

# v0.13.70: per-level enemy-count multipliers for problem-spike levels
# identified in the playthrough data. Applied on top of the standard
# 80+13L formula.
#   L4  (Silver tier intro): 13 deaths in Gus's run, hyperinflation note
#                            volume up sharply over L3. -25%.
#   L11 (CBDC drone intro):  10 deaths, homing pressure too punishing
#                            for the first level it appears. -15%.
LEVEL_COUNT_OVERRIDES = {
    4:  0.75,
    11: 0.85,
}

# v0.13.56 structural review: Laser block previously applied uniform
# endgame bonuses (3x HP, 1.4x count, 1.4x banker, 1.4x speed, 1 life,
# 0.6s invuln, pierce 1, 0.14s spawn floor) at L15 entry — calibrated
# for a player with Laser + Pirate Sword. Most players reach L15 still
# on Bitcoin, so the first level of the block was a brick wall instead
# of an arc. Gradient across the three levels so L15 is a meaningful
# step up from L14, L17 is the final-boss difficulty:
LASER_BLOCK_TUNING = {
    15: {  # entry point — just step harder than L14
        "hp_mult": 1.6, "count_mult": 1.05, "banker_mult": 1.10,
        "spawn_floor": 0.30, "lives": 2, "invuln": 1.0,
        "pierce": 3, "speed_mult": 1.15,
    },
    16: {  # middle — bridge to final
        # v0.13.72: softened further after Gus's data showed 91 deaths on
        # L16 even after v0.13.70's first pass — Bitcoin+Halo still couldn't
        # clear, only Laser+Pirate eventually broke through. hp 1.9 -> 1.6,
        # count 1.05 -> 0.95, invuln 0.9 -> 1.0.
        "hp_mult": 1.6, "count_mult": 0.95, "banker_mult": 1.20,
        "spawn_floor": 0.26, "lives": 2, "invuln": 1.0,
        "pierce": 2, "speed_mult": 1.20,
    },
    17: {  # final standard level — the real fight
        # v0.13.76: 12 more L17 deaths on v0.13.75 (28 total now), 0
        # completions. Kill efficiency rose 30%->53% with the pierce
        # restoration so DPS isn't the wall anymore — screen density is.
        # Cutting count further and pushing spawn floor up so the player
        # gets sustained breathing room. hp 2.0 -> 1.8, count 1.05 -> 0.90,
        # spawn_floor 0.20 -> 0.25, banker 1.40 -> 1.30.
        "hp_mult": 1.8, "count_mult": 0.90, "banker_mult": 1.30,
        "spawn_floor": 0.25, "lives": 2, "invuln": 0.8,
        "pierce": 2, "speed_mult": 1.20,
    },
}


def laser_block_setting(level_number: int, key: str, default):
    """Look up a Laser-block per-level tuning value; falls back to default
    if the level isn't in the block."""
    return LASER_BLOCK_TUNING.get(level_number, {}).get(key, default)


def standard_level_hp_mult(level_number: int) -> float:
    """HP multiplier for standard-level enemies. 1.0 below the growth-start
    level; grows linearly above it. Stops at the bonus/secret levels which
    use their own dedicated mults. The Laser block's per-level HP bonus is
    no longer stacked here — game.py applies it via LASER_BLOCK_TUNING so
    L15/L16/L17 each get their own scaling."""
    delta = level_number - STANDARD_HP_GROWTH_START_LEVEL
    return 1.0 + max(0.0, STANDARD_HP_GROWTH_PER_LEVEL * delta)


def tier_for_level(level_number: int) -> "Tier":
    """Which tier's block a given level belongs to. Secret level uses the top."""
    if level_number == SECRET_LEVEL_NUMBER:
        return Tier.SATOSHI_LASER
    for tier, (lo, hi) in LEVEL_TIER_BLOCKS.items():
        if lo <= level_number <= hi:
            return tier
    return Tier.SATOSHI_LASER


def highest_unlocked_level(highest_completed: int, *,
                            all_skins_owned: bool = False) -> int:
    """Highest level number available given how many levels have been completed.

    Sequential model: clearing Ln reveals L(n+1) up to STANDARD_FINAL_LEVEL.
    The Kardashev bonus level (BONUS_LEVEL_NUMBER) is gated behind owning
    every main skin AND beating the standard final level — once both are
    true, L18 appears on the level-select screen.
    """
    if highest_completed >= BONUS_LEVEL_NUMBER:
        return BONUS_LEVEL_NUMBER
    if highest_completed >= STANDARD_FINAL_LEVEL and all_skins_owned:
        return BONUS_LEVEL_NUMBER
    return min(STANDARD_FINAL_LEVEL, max(1, highest_completed + 1))


def unlocked_levels(highest_completed: int, *,
                     all_skins_owned: bool = False) -> list[int]:
    """All level numbers available given how many levels have been completed."""
    max_n = highest_unlocked_level(highest_completed,
                                    all_skins_owned=all_skins_owned)
    return list(range(1, max_n + 1))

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
# Skin costs rebalanced 2026-06-17 (v0.13.4) upward so unlocks feel earned.
# Old 25-3000 was trivial in the new economy (L1 gives ~150 Energy/run).
# New curve: 200 -> 50000 across 12 skins. Cheapest = ~1-2 L1 runs;
# Mewtwo at 50k sits between the top attachment (50k) and Laser tier (70k).
SKINS = [
    ("pirate", "Pirate", 200),
    ("miner", "Gold Miner", 500),
    ("cypherpunk", "Cypherpunk", 1200),
    ("satoshi", "Laser Satoshi", 2500),
    ("spiderman", "Web Slinger", 4000),
    ("shrek", "Swamp Ogre", 6000),
    ("chief", "Spartan", 9000),
    ("zombie", "Zombie", 13000),
    ("astronaut", "Astronaut", 18000),
    ("jesus", "Laser Messiah", 25000),
    ("ash", "Ash Ketchup", 35000),
    ("mewtwo", "MewToo", 50000),
]

MEWTWO_KEY = "mewtwo"
SKIN_KEYS = [k for k, _n, _c in SKINS]
SKIN_NAME = {k: n for k, n, _c in SKINS}
SKIN_COST = {k: c for k, _n, c in SKINS}

# Secret 13th skin — auto-unlocked when Jekyll Survivor milestone fires.
# Lives outside the regular wardrobe (Triple Crown / Full Wardrobe count only
# the 12 main skins above) so it doesn't break the bootstrap order.
SECRET_SKIN_KEY = "stinkn_candle"
SECRET_SKIN_NAME = "Stink'n Candle"
SECRET_SKIN_DESC = "The reward for surviving Jekyll Island. Auto-unlocked."

# v0.13.75: when the Stink'n Candle skin is unlocked, the player gains
# access to a special ammo — large purple Stink'n fireballs — that
# appears as a 6th option on the Currency screen. Damage sits between
# Bitcoin (5) and Laser (10) so Laser is still a meaningful endgame
# unlock for damage-per-shot. Projectile is rendered ~1.3x normal size.
STINKN_AMMO_KEY = "stinkn_purple"
STINKN_AMMO_NAME = "Stink'n Purple"
STINKN_AMMO_TAGLINE = "Oversized purple fireball. Bestowed by the Candle."
STINKN_AMMO_DAMAGE = 8
STINKN_AMMO_PROJECTILE_SCALE = 1.30
# Spin speed (deg/sec) for the round purple fireball. Consecutive shots
# alternate sign so the stream counter-rotates (v0.13.79).
STINKN_AMMO_SPIN_SPEED = 360.0
# "Ridiculous-but-fair" buyout: ~25M Energy — well above the minimum grind
# floor for the legit unlock path. Anyone willing to pay this much has played
# enough that handing over the cosmetic is fine. Tunable. Applied to every
# secret item that isn't otherwise unreachable.
# Rebalanced 2026-06-17 v0.13.1: doubled with the rest of the economy.
# Still well above the legit Laser-ladder cost (~70k) so paying signals
# commitment, but reachable for end-game grinders.
SECRET_BUYOUT_ENERGY = 300_000
SECRET_SKIN_BUYOUT_ENERGY = SECRET_BUYOUT_ENERGY
ALL_SKIN_KEYS = SKIN_KEYS + [SECRET_SKIN_KEY]
ALL_SKIN_NAME = {**SKIN_NAME, SECRET_SKIN_KEY: SECRET_SKIN_NAME}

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
    "stinkn_candle": "Green wax, yellow flame. Bestowed for surviving Jekyll Island.",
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


# ─────────────────────────────────────────────────────────────────────────────
# Milestones / Achievements — themed in honor of Stink'n (terpene candles)
# ─────────────────────────────────────────────────────────────────────────────
#
# Each milestone is a Stink'n strain candle. The screen is branded with the
# Stink'n logo and the header "In Honor of Stink'n".

# Stink'n brand palette (from the logo: purple lettering + yellow flame)
STINKN_PURPLE = (151, 122, 205)
STINKN_PURPLE_DK = (104, 78, 158)
STINKN_PURPLE_LT = (193, 170, 230)
STINKN_YELLOW = (242, 221, 96)
STINKN_INK = (28, 22, 34)

# Filename of the user-supplied logo, dropped into assets/stinkn/. The loader
# also accepts logo.png / logo.jpg as a fallback name.
STINKN_LOGO_FILENAME = "647CA7A1-9BCC-4722-8F72-68C0000F530E_1_105_c"

# Strain candles: (key, display_name, wax_rgb, accent_rgb, motif)
# motif drives a small per-strain illustration on the candle label.
STINKN_STRAINS = [
    ("wedding_cake",    "Wedding Cake",    (244, 238, 226), (240, 178, 200), "cake"),
    ("jack_herer",      "Jack Herer",      (96, 162, 74),   (210, 232, 150), "leaf"),
    ("blue_dream",      "Blue Dream",      (92, 124, 212),  (200, 222, 255), "cloud"),
    ("super_boof",      "Super Boof",      (132, 92, 182),  (250, 220, 120), "star"),
    ("pink_runtz",      "Pink Runtz",      (234, 130, 182), (255, 255, 255), "candy"),
    ("gg4",             "GG4",             (104, 92, 80),   (206, 206, 206), "glue"),
    ("cherry_zlushie",  "Cherry Zlushie",  (202, 44, 72),   (255, 142, 160), "cherry"),
    ("juicy_banger",    "Juicy Banger",    (230, 92, 50),   (255, 200, 120), "splash"),
    ("sour_apple",      "Sour Apple",      (142, 200, 70),  (240, 255, 182), "apple"),
    ("lemon_kush",      "Lemon Kush",      (234, 214, 72),  (255, 250, 200), "lemon"),
    ("mandarin_orange", "Mandarin Orange", (244, 150, 50),  (255, 210, 150), "orange"),
]
STINKN_STRAIN_KEYS = [k for k, *_ in STINKN_STRAINS]
STINKN_STRAIN = {k: (n, wax, acc, m) for k, n, wax, acc, m in STINKN_STRAINS}

# Milestone definitions: (key, title, description, strain_key, kind, threshold)
#   kind: "all_skins" | "all_ammo" | "all_levels" | "triple_crown" |
#         "lifetime_energy" | "secret_completed" | "all_milestones"
#   threshold: only used for "lifetime_energy" (Energy earned over the profile's
#   whole lifetime, never reduced by spending).
MILESTONES = [
    ("ammo_master",     "Sound Money",         "Unlock every ammo tier — cowrie shells to laser eyes.", "mandarin_orange", "all_ammo",         0),
    ("level_master",    "End of History",      "Unlock every standard level, up to the Bitcoin Singularity.", "jack_herer",  "all_levels",       0),
    ("skin_master",     "Full Wardrobe",       "Unlock every skin.",                                    "pink_runtz",      "all_skins",        0),
    ("triple_crown",    "Triple Crown",        "Unlock every skin, every level, and every ammo tier — opens the secret level.", "super_boof", "triple_crown", 0),
    ("jekyll_survivor", "Jekyll Island Survivor", "Beat the secret level: the Creature from Jekyll Island.", "orange_lambo", "secret_completed", 0),
    ("energy_1k",       "Spark",               "Earn 1,000 Energy in total.",                            "blue_dream",      "lifetime_energy",  1_000),
    ("energy_5k",       "Kindling",            "Earn 5,000 Energy in total.",                            "sour_apple",      "lifetime_energy",  5_000),
    ("energy_25k",      "Slow Burn",           "Earn 25,000 Energy in total.",                           "lemon_kush",      "lifetime_energy",  25_000),
    ("energy_100k",     "Bonfire",             "Earn 100,000 Energy in total.",                          "cherry_zlushie",  "lifetime_energy",  100_000),
    ("energy_500k",     "Inferno",             "Earn 500,000 Energy in total.",                          "juicy_banger",    "lifetime_energy",  500_000),
    ("energy_1m",       "Eternal Flame",       "Earn 1,000,000 Energy in total.",                        "mandarin_orange", "lifetime_energy",  1_000_000),
    ("all_done",        "In Honor of Stink'n", "Unlock every other milestone.",                          "wedding_cake",    "all_milestones",   0),
]
MILESTONE_KEYS = [k for k, *_ in MILESTONES]

# ─────────────────────────────────────────────────────────────────────────────
# Ammo attachments — radiating sprites that fly off your shots in flight
# ─────────────────────────────────────────────────────────────────────────────
# An attachment doesn't replace your ammo; it ADDS a fan of small sprite
# "sparks" that radiate off each projectile as it travels. Sparks deal
#     damage_mult * player.damage_per_shot
# on contact with enemies, then despawn. Bought with Energy (one-time
# purchase per attachment). Only one can be equipped at a time.
#
# (key, display_name, energy_cost, damage_mult, spark_emit_per_sec,
#  spark_lifetime_sec, spark_speed, spark_color, description)
# Attachment costs doubled 2026-06-17 (v0.13.1) to match the longer levels —
# unlock pace stays similar (~10-20 runs each) while runs carry more weight.
ATTACHMENTS = [
    # v0.13.64: emit rates cut ~20-25% across the board after player
    # playthrough showed levels were too easy with attachments equipped.
    # Per-spark damage mults unchanged — the issue was raw spark DPS,
    # which is mult * tier_damage * emit_rate. Cutting emit reduces
    # combined DPS without making the integer-rounded spark damage
    # collapse to 1 at Silver tier.
    ("cannabis_leaves",
     "Stink'n Buds",
     3_000, 0.50, 9.0, 0.55, 220, (110, 200, 90),
     "Radiate Stink'n bud-leaf sparks. Half-damage attachment, entry tier."),
    ("halo_sword",
     "Halo Energy Sword",
     15_000, 0.75, 7.0, 0.65, 260, (80, 150, 210),
     "Radiate cool-blue energy-sword shards. Three-quarter-damage mid tier."),
    ("pirate_sword",
     "Pirate Sword",
     50_000, 1.00, 5.5, 0.75, 300, (255, 170, 60),
     "Radiate flaming cutlass sparks. Full-damage top tier."),
]
ATTACHMENT_KEYS = [k for k, *_ in ATTACHMENTS]
ATTACHMENT_NAME = {k: n for k, n, *_ in ATTACHMENTS}
ATTACHMENT_COST = {k: c for k, _n, c, *_ in ATTACHMENTS}
ATTACHMENT_DAMAGE_MULT = {k: m for k, _n, _c, m, *_ in ATTACHMENTS}
ATTACHMENT_EMIT_PER_SEC = {k: r for k, _n, _c, _m, r, *_ in ATTACHMENTS}
ATTACHMENT_LIFETIME = {k: t for k, _n, _c, _m, _r, t, *_ in ATTACHMENTS}
ATTACHMENT_SPEED = {k: s for k, _n, _c, _m, _r, _t, s, *_ in ATTACHMENTS}
ATTACHMENT_COLOR = {k: col for k, _n, _c, _m, _r, _t, _s, col, _d in ATTACHMENTS}
ATTACHMENT_DESC = {k: d for k, _n, _c, _m, _r, _t, _s, _col, d in ATTACHMENTS}


# Laser-eye Satoshi (final tier) — finite-pierce, not infinite
LASER_PIERCE_MAX = 5  # max enemies penetrated per beam-shot

# ─────────────────────────────────────────────────────────────────────────────
# Orange-glow power-up
# ─────────────────────────────────────────────────────────────────────────────

POWERUP_DURATION_SECONDS = 10.0  # how long the orange-laser mode lasts (was 7s)
POWERUP_MAX_SHOTS = 22           # OR cap on shots, whichever expires first (was 15)
POWERUP_MIN_LEVEL = 2            # orange-glow power-up dollars first appear at level 2
# v0.13.21: 1.8% → 0.6%. Early-level playtest showed multiple orange-laser
# dollars per run, which trivialized L2-L5. At ~60-100 spawns/run, 0.6%
# averages well under one per level — back to being a treat.
POWERUP_GLOW_PROBABILITY = 0.006
POWERUP_DAMAGE = 999             # orange laser = insta-kill (most powerful, but brief)
POWERUP_PIERCE = 8               # orange laser pierces more than the permanent red laser

# ─────────────────────────────────────────────────────────────────────────────
# World events — sporadic "act of god" interruptions that punctuate any level
# ─────────────────────────────────────────────────────────────────────────────
# Two independent rolls per second. Each event has its own 30s cooldown after
# firing so a level can't get spammed by either type. No events fire in the
# first ~10s of a level so the player can settle in.
WORLD_EVENT_ASTEROID_PROB_PER_SEC = 0.015
WORLD_EVENT_UFO_PROB_PER_SEC = 0.015
WORLD_EVENT_COOLDOWN_SEC = 30.0
WORLD_EVENT_NO_FIRE_START_SEC = 10.0
# Secret Jekyll level is supposed to feel like reality is breaking — events
# trigger ~3x as often there (combined with shorter cooldowns).
SECRET_LEVEL_WORLD_EVENT_MULT = 3.0
SECRET_LEVEL_WORLD_EVENT_COOLDOWN_SEC = 15.0

# Asteroid: a ~3x-player-size hunk of rock that streaks horizontally across
# the screen, vaporizing any enemy in its path. It will 1-shot KO the player
# on contact (bypasses invuln) — telegraphed by a 1s warning trail from the
# edge it's about to enter so a death is recoverable on read.
ASTEROID_SIZE = 240           # px (player is 88, so ~2.7x)
ASTEROID_SPEED = 720          # px/sec
ASTEROID_TELEGRAPH_SEC = 1.0

# UFO: slides in horizontally from a side, hovers in the middle of the
# screen, drops 5 alien scatter orbs (mid-field, fanning down), then slides
# off the opposite side. The orbs use the existing Kardashev scatter type
# so they're 1-HP fast threats regardless of level.
UFO_SLIDE_SPEED = 240
UFO_PAUSE_SEC = 1.6
UFO_ALIEN_RELEASE_COUNT = 5
UFO_HOVER_Y_FRAC = 0.30        # y position as fraction of screen height
# UFO-dropped aliens spawn at reduced HP so they're killable on every tier
# (a default 8-HP Kardashev alien is unkillable on Seashells/Silver).
UFO_ALIEN_HP = 2

# Quantum Bomb — a second, even rarer special dollar. Shooting it clears every
# enemy on screen and pauses the banker's firing for a few seconds.
QUANTUM_MIN_LEVEL = 3            # appears from level 3
# v0.13.73: 0.002 -> 0.003. The v0.13.70 half-cut overshot — quantum bombs
# became too rare to feel like a power-up at all. 0.003 keeps them well
# below their old 6-8%-of-kills crutch share while restoring the
# "occasional treat" feel.
QUANTUM_PROBABILITY = 0.003
QUANTUM_PAUSE_SECONDS = 3.0      # banker stops firing this long

# Coldcard hardware-wallet pickup — a Coldcard mk5 (calculator-shaped)
# target that grants the player +1 life when shot or touched. Same rarity
# as the quantum bomb so it's a real treat. v0.13.74.
COLDCARD_MIN_LEVEL = 2
COLDCARD_PROBABILITY = 0.003

# ─────────────────────────────────────────────────────────────────────────────
# Player
# ─────────────────────────────────────────────────────────────────────────────

PLAYER_SPEED = 480               # pixels/sec
PLAYER_SHOOT_COOLDOWN = 0.2      # seconds between shots (non-laser tiers)
# v0.13.45: lives 3 -> 2 and invuln 1.5s -> 1.0s. The "tankiness" was
# carrying players through enemy buffs — mistakes now actually punish.
PLAYER_START_LIVES = 2
PLAYER_INVULN_AFTER_HIT = 1.0
# v0.13.77: hard cap on accumulated lives. Coldcard pickups grant +1 life
# but can never push the player above this total.
PLAYER_MAX_LIVES = 5

# Global difficulty multiplier applied across the board (banker speed +
# fire rate, enemy spawn rate). Tuned 2026-06-17:
#   v0.13.5: +5% per user feedback that gameplay felt slightly too easy.
#   v0.13.7: +5% more (cumulative 1.10) per same feedback.
#   v0.13.11: +5% more (cumulative 1.15) per same feedback.
#   v0.13.12: +5% more (cumulative 1.20) — user can maintain a clear
#             field on L17 with Bitcoin+Pirate Sword, so endgame still soft.
#   v0.13.43: +4% more (cumulative 1.25) — new-profile L1/L2 testing
#             still felt too soft per user playthrough on player3.
#   v0.13.45: +12% more (cumulative 1.40) — L4/L5 still soft on Cowrie.
#   v0.13.51: +5% more (cumulative 1.47) — L11 user playthrough request.
#   v0.13.53: +5% more (cumulative 1.55) — L14 still slightly too easy.
#   v0.13.79: -10% (1.55 -> 1.40) — user request to make every level less
#             difficult across the board. Pulls banker speed/fire-rate and
#             enemy spawn density down proportionally everywhere.
#   v0.13.80: -5% more (1.40 -> 1.33) — another slight ease so every level
#             is a touch more achievable.
#   v0.13.81: -3% more (1.33 -> 1.29) — small further ease per user request.
#   v0.13.82: -4% more (1.29 -> 1.24) — levels still slightly too hard per
#             playtest; another small across-the-board ease.
# Knob it down for easier, up for harder; affects every level proportionally.
GLOBAL_DIFFICULTY_MULT = 1.24

# ─────────────────────────────────────────────────────────────────────────────
# Enemies (3 types per design spec)
# ─────────────────────────────────────────────────────────────────────────────


class EnemyType(Enum):
    DOLLAR_BILL = "dollar_bill"             # plain $ - basic fiat
    HYPERINFLATION_NOTE = "hyperinflation"  # red, 2hp, faster
    STABLECOIN = "stablecoin"               # teal pegged token - Bitcoin-era foe
    CBDC_DRONE = "cbdc_drone"               # blue, tracks player - laser-eyes-era foe
    # v0.13.13 — Kardashev level enemies
    KARDASHEV_ALIEN = "kardashev_alien"     # green humanoid; charges + scatters
    KARDASHEV_SCATTER = "kardashev_scatter" # small green orbs from the alien's scatter


# EnemyType -> (hp, speed_modifier, points_when_killed)
# Hyperinflation note bumped HP 2 -> 4 on 2026-06-17 v0.13.8 (was a 1-hit
# kill at Gold tier damage=3; now takes 2 hits at Gold, 1 hit at Bitcoin+).
ENEMY_CONFIG = {
    EnemyType.DOLLAR_BILL: (1, 1.0, 10),
    EnemyType.HYPERINFLATION_NOTE: (4, 1.4, 25),
    EnemyType.STABLECOIN: (2, 1.3, 30),   # v0.13.8: speed bumped above dollar
    EnemyType.CBDC_DRONE: (3, 0.8, 50),
    # Kardashev alien — tanky mid-level boss-like enemy. 8 HP = 1 hit at
    # Laser tier, 2 hits at Bitcoin. Slow horizontal sweep + charged scatter.
    EnemyType.KARDASHEV_ALIEN: (8, 0.5, 200),
    # Scatter orb spawned by the alien's charged blast. 1 HP, fast.
    EnemyType.KARDASHEV_SCATTER: (1, 1.6, 15),
}

# Quantum-bomb falling-speed multiplier, applied on top of the spawning
# enemy's base speed. v0.13.8: bumped 1.0 -> 1.6 per user request that
# quantum bombs need to be faster so they're a tougher catch.
QUANTUM_BOMB_SPEED_MULT = 1.6

# ─────────────────────────────────────────────────────────────────────────────
# Bankers (caricature bosses; no real names)
# ─────────────────────────────────────────────────────────────────────────────


class BankerArchetype(Enum):
    OLD_FED = "old_fed"                  # tweed jacket; dollar bills
    HYPERINFLATION_REGIME = "hyper"      # frantic; hyperinflation notes
    TECH_CBDC = "tech_cbdc"              # sleek suit; CBDC drones
    HELICOPTER = "helicopter"            # rotor on head; AOE
    GLOBALIST = "globalist"              # flags + gold watch; mixed enemies
    # Secret-level "Creature from Jekyll Island" caricatures — the three most
    # cited attendees of the 1910 secret meeting that drafted the Fed.
    JEKYLL_WARBURG = "jekyll_warburg"        # Paul Warburg (Kuhn Loeb; architect)
    JEKYLL_ALDRICH = "jekyll_aldrich"        # Nelson Aldrich (Senator; political force)
    JEKYLL_VANDERLIP = "jekyll_vanderlip"    # Frank Vanderlip (National City Bank)


# BankerArchetype -> (speed, fire_rate, theme_color, primary_enemy)
BANKER_CONFIG = {
    BankerArchetype.OLD_FED: (80, 1.0, FED_GREEN, EnemyType.DOLLAR_BILL),
    BankerArchetype.HYPERINFLATION_REGIME: (100, 1.2, HYPERINFLATION_RED, EnemyType.HYPERINFLATION_NOTE),
    BankerArchetype.TECH_CBDC: (60, 0.8, CBDC_BLUE, EnemyType.CBDC_DRONE),
    BankerArchetype.HELICOPTER: (120, 0.6, HELICOPTER_PURPLE, EnemyType.HYPERINFLATION_NOTE),
    BankerArchetype.GLOBALIST: (90, 1.0, GLOBALIST_GOLD, EnemyType.DOLLAR_BILL),  # mixed
    BankerArchetype.JEKYLL_WARBURG: (110, 1.1, (90, 60, 130), EnemyType.DOLLAR_BILL),
    BankerArchetype.JEKYLL_ALDRICH: (90, 1.0, (140, 110, 60), EnemyType.HYPERINFLATION_NOTE),
    BankerArchetype.JEKYLL_VANDERLIP: (100, 1.2, (60, 110, 140), EnemyType.STABLECOIN),
}

SECRET_LEVEL_BANKERS = (
    BankerArchetype.JEKYLL_WARBURG,
    BankerArchetype.JEKYLL_ALDRICH,
    BankerArchetype.JEKYLL_VANDERLIP,
)

# ─────────────────────────────────────────────────────────────────────────────
# Banker speech bubbles (satire — appears briefly while firing)
# ─────────────────────────────────────────────────────────────────────────────

BANKER_PHRASES: dict[BankerArchetype, tuple[str, ...]] = {
    BankerArchetype.OLD_FED: (
        "Inflation is transitory",
        "Soft landing",
        "Data-dependent",
        "Yield Curve Control",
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
        "Quantitative Easing",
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
    BankerArchetype.JEKYLL_WARBURG: (
        "An elastic currency",
        "A central reserve",
        "Bank of bankers",
        "Discount the panic",
        "Stabilize the system",
    ),
    BankerArchetype.JEKYLL_ALDRICH: (
        "Just a duck hunt",
        "No press, gentlemen",
        "First names only",
        "For the public good",
        "Pass the bill quietly",
    ),
    BankerArchetype.JEKYLL_VANDERLIP: (
        "Confidential, of course",
        "We are conspirators",
        "Stealth of a thief",
        "A monetary plot",
        "Private cars, private island",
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
    ("Kardashev I", "kardashev"),
]

FINAL_LEVEL = len(LEVEL_THEMES)  # last level number in the game (Kardashev I = 18)

# v0.13.13: split "last sequential" vs "last overall" so we can introduce a
# bonus level gated on owning every main skin without breaking the sequential
# unlock model.
#   STANDARD_FINAL_LEVEL = the Bitcoin Singularity (L17). Beating L17 + owning
#     every main (non-secret) skin reveals L18.
#   BONUS_LEVEL_NUMBER   = Kardashev I (L18). Cleared only when both gates pass.
STANDARD_FINAL_LEVEL = FINAL_LEVEL - 1
BONUS_LEVEL_NUMBER = FINAL_LEVEL


# One-line description per level — used by the Level Select preview panel
# to give players historical context for the era they're about to fight.
LEVEL_DESCRIPTION = {
    1:  "Before money: direct barter and cattle as a unit of account.",
    2:  "~1200 BCE — cowrie shells, the first widespread non-state currency.",
    3:  "~600 BCE Lydia mints the first standardized electrum coins.",
    4:  "Roman silver denarius — debased steadily from 95% to 4% silver.",
    5:  "Song-dynasty China invents paper money to bypass copper-coin weight.",
    6:  "19th-century classical gold standard: money convertible to gold.",
    7:  "London goldsmiths issue receipts that circulate as banknotes.",
    8:  "1913: the Federal Reserve Act creates the US central bank.",
    9:  "1944 Bretton Woods: USD pegged to gold, world pegged to USD.",
    10: "1971: Nixon ends gold convertibility — pure fiat begins.",
    11: "1990s-on: digital banking + electronic settlement scale globally.",
    12: "2008: subprime collapse + bailouts — sound-money seeds are planted.",
    13: "Jan 3 2009: Satoshi mines Block 0, the Genesis Block of Bitcoin.",
    14: "2024-on: spot ETFs bring Bitcoin into traditional brokerage rails.",
    15: "Fiat endgame: hyperinflation, capital controls, and a flight to BTC.",
    16: "CBDC control grid: programmable money + surveillance compliance.",
    17: "The Bitcoin Singularity: the world unit of account becomes BTC.",
    18: "Kardashev I: civilization meets cosmic-scale energy. Alien plotters arrive.",
}


def level_description(level_number: int) -> str:
    """Return the one-line description for a level (clamps to the final)."""
    return LEVEL_DESCRIPTION.get(min(level_number, FINAL_LEVEL),
                                 LEVEL_DESCRIPTION[FINAL_LEVEL])


def level_theme(level_number: int) -> tuple[str, str]:
    """Return (name, emblem_key) for a level; clamps to the final theme."""
    idx = min(level_number, len(LEVEL_THEMES)) - 1
    idx = max(0, idx)
    return LEVEL_THEMES[idx]


# Which enemies each era fights. Bitcoin-era levels battle STABLECOINS; the
# CBDC / Bitcoin-Singularity levels battle CBDC drones. Other eras = fiat.
# Tier-based enemy introduction (added 2026-06-17 v0.13.8 per user
# request: new targets only appear from their tier and up, never lower).
# Each enemy is keyed to the LEVEL it first appears at; higher levels can
# always see lower-level enemies but never the reverse.
ENEMY_INTRODUCED_AT_LEVEL = {
    EnemyType.DOLLAR_BILL: 1,        # base — always present
    # v0.13.44: pulled forward 8 -> 3 so L3 introduces a perceptually new
    # threat (red zigzag note) instead of feeling like L1/L2 with bigger
    # numbers.
    EnemyType.HYPERINFLATION_NOTE: 3,
    # v0.13.63: pulled forward 13 -> 9 so L9+ adds the teal stablecoin
    # mix as a new perceptual layer.
    EnemyType.STABLECOIN: 9,
    # v0.13.63: pulled forward 16 -> 11. CBDC drones home in on the
    # player, so adding them at L11 puts real positioning pressure on
    # the mid-game (Silver + Stink'n Buds was coasting on stationary
    # patterns).
    EnemyType.CBDC_DRONE: 11,
    EnemyType.KARDASHEV_ALIEN: 18,
    EnemyType.KARDASHEV_SCATTER: 18,
}


def _filter_pool_by_level(pool, level_number: int) -> tuple:
    """Drop any enemy from the pool that hasn't been introduced yet."""
    filtered = tuple(
        e for e in pool
        if ENEMY_INTRODUCED_AT_LEVEL.get(e, 1) <= level_number
    )
    return filtered or (EnemyType.DOLLAR_BILL,)


DEFAULT_ENEMY_POOL = (
    # v0.13.63: pool now lists every standard enemy so the
    # ENEMY_INTRODUCED_AT_LEVEL filter actually surfaces stablecoin
    # (L9+) and CBDC drone (L11+) on themes that don't have a custom
    # pool (Bretton Woods / Nixon Shock / Digital Banking). Without
    # these entries, the intro change had no effect.
    EnemyType.DOLLAR_BILL, EnemyType.DOLLAR_BILL,
    EnemyType.HYPERINFLATION_NOTE,
    EnemyType.STABLECOIN,
    EnemyType.CBDC_DRONE,
)
# Themed enemy pools per level key. Every pool keeps a thematic primary
# (3x weight for the main type) but mixes in supporting enemies so the
# screen always has visual variety — including red Hyperinflation Notes
# in late levels where the user noticed monoculture (v0.13.7 tuning).
ENEMY_POOL_BY_KEY = {
    # 2008 Crisis (L12): dollars + red notes thematic, with CBDC drones
    # and stablecoins also in the mix per their intro levels (filter
    # passes both at L12).
    "crash": (EnemyType.DOLLAR_BILL, EnemyType.DOLLAR_BILL,
              EnemyType.DOLLAR_BILL, EnemyType.HYPERINFLATION_NOTE,
              EnemyType.STABLECOIN, EnemyType.CBDC_DRONE),
    # Bitcoin Genesis / ETF Era: stablecoins dominate, with the
    # underlying dollar still spawning + a rare hyperinflation note.
    "bitcoin": (EnemyType.STABLECOIN, EnemyType.STABLECOIN,
                EnemyType.STABLECOIN, EnemyType.DOLLAR_BILL,
                EnemyType.HYPERINFLATION_NOTE),
    "chartup": (EnemyType.STABLECOIN, EnemyType.STABLECOIN,
                EnemyType.STABLECOIN, EnemyType.DOLLAR_BILL,
                EnemyType.HYPERINFLATION_NOTE),
    # Fiat Endgame: red notes dominate with green dollars filling in.
    "hyperinflation": (EnemyType.HYPERINFLATION_NOTE,
                       EnemyType.HYPERINFLATION_NOTE,
                       EnemyType.HYPERINFLATION_NOTE,
                       EnemyType.DOLLAR_BILL),
    # CBDC Era / Singularity: drones primary. v0.13.72 inverted the
    # hyper/stable share (was hyper×2, stable×1) — after doubling the
    # hyperinflation player-lean from 30 to 60 px/sec, two-thirds-red
    # screens at L16/L17 became unwinnable below Laser+Pirate. New ratio
    # ~50% drone / 33% stable / 17% red puts the diagonal pressure back
    # on stables, which don't zig-lean toward the player.
    "eye": (EnemyType.CBDC_DRONE, EnemyType.CBDC_DRONE,
            EnemyType.CBDC_DRONE, EnemyType.STABLECOIN,
            EnemyType.STABLECOIN, EnemyType.HYPERINFLATION_NOTE),
    "singularity": (EnemyType.CBDC_DRONE, EnemyType.CBDC_DRONE,
                    EnemyType.CBDC_DRONE, EnemyType.STABLECOIN,
                    EnemyType.STABLECOIN,
                    EnemyType.HYPERINFLATION_NOTE),
    # Kardashev I (bonus L18): red-and-blue heavy + an alien share so
    # the charged-scatter telegraph happens often enough to punish a
    # player coasting on Laser+Pirate Sword. Hyperinflation/CBDC/alien
    # carry most of the weight; dollars + stables are background filler.
    # v0.13.81: alien share trimmed 3 -> 2 (~30% -> ~22% of the pool)
    # after playtest feedback that the aliens were the dominant cause of
    # L18 deaths.
    "kardashev": (EnemyType.HYPERINFLATION_NOTE, EnemyType.HYPERINFLATION_NOTE,
                  EnemyType.HYPERINFLATION_NOTE,
                  EnemyType.CBDC_DRONE, EnemyType.CBDC_DRONE,
                  EnemyType.KARDASHEV_ALIEN, EnemyType.KARDASHEV_ALIEN,
                  EnemyType.STABLECOIN, EnemyType.DOLLAR_BILL),
    # Secret Jekyll Island level: red-and-blue heavy, no aliens. Hyperinflation
    # notes carry the screen (50%), CBDC drones add tanky chaff (25%), with
    # stables + dollars filling the rest. Combined with SECRET_LEVEL_ENEMY_HP_MULT
    # this forces multi-hit kills even with Laser ammo.
    "jekyll": (EnemyType.HYPERINFLATION_NOTE, EnemyType.HYPERINFLATION_NOTE,
                EnemyType.HYPERINFLATION_NOTE, EnemyType.HYPERINFLATION_NOTE,
                EnemyType.CBDC_DRONE, EnemyType.CBDC_DRONE,
                EnemyType.STABLECOIN, EnemyType.DOLLAR_BILL),
}

# Levels whose banker becomes the sleek modern (CBDC/stablecoin) issuer.
MODERN_BANKER_KEYS = {"bitcoin", "chartup", "eye", "singularity"}


def level_enemy_pool(level_number: int, theme_key: str | None = None):
    """Return the tuple of enemy types this level spawns from.

    Applies the tier-introduction filter (v0.13.8) so enemies that haven't
    been introduced yet never appear at lower levels. Lower-tier enemies
    can always appear in higher-tier levels.

    The optional `theme_key` override lets the secret Jekyll level (whose
    level number 99 would otherwise resolve to the Kardashev theme via the
    clamp in `level_theme`) pull from its own dedicated pool.
    """
    if theme_key is None:
        _, theme_key = level_theme(level_number)
    pool = ENEMY_POOL_BY_KEY.get(theme_key, DEFAULT_ENEMY_POOL)
    return _filter_pool_by_level(pool, level_number)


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
