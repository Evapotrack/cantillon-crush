"""Level config + difficulty curve.

Levels are numbered 1, 2, 3, ... (no story, per design). Banker assigned by
LEVELS_PER_BANKER_BLOCK config in constants. Target score scales geometrically.
"""

from __future__ import annotations

from dataclasses import dataclass

from cantillon_crush import constants as C


@dataclass
class LevelConfig:
    """Configuration for a single level."""

    level_number: int
    banker_archetype: C.BankerArchetype
    target_score: int
    enemy_count_multiplier: float


def get_level(level_number: int) -> LevelConfig:
    """Return the config for level N.

    Level number determines which banker (via BANKER_BLOCKS rotation) and how
    many enemies / what target score. After all BANKER_BLOCKS used, rotation
    repeats with escalating difficulty.
    """
    if level_number < 1:
        raise ValueError(f"Level number must be >= 1, got {level_number}")

    block_idx = (level_number - 1) // C.LEVELS_PER_BANKER_BLOCK
    banker_idx = block_idx % len(C.BANKER_BLOCKS)
    banker = C.BANKER_BLOCKS[banker_idx]

    target = int(C.LEVEL_BASE_TARGET * (C.LEVEL_TARGET_SCALE ** (level_number - 1)))
    enemy_multiplier = 1.0 + (level_number - 1) * 0.15

    return LevelConfig(
        level_number=level_number,
        banker_archetype=banker,
        target_score=target,
        enemy_count_multiplier=enemy_multiplier,
    )


def replay_reward(latest_level: int, replayed_level: int, original_reward: int) -> int:
    """Replay reward = original * REPLAY_REWARD_MULTIPLIER if replayed level is below latest unlocked.

    Player redoing earlier levels earns proportionally less than completing latest.
    """
    if replayed_level >= latest_level:
        return original_reward
    return int(original_reward * C.REPLAY_REWARD_MULTIPLIER)
