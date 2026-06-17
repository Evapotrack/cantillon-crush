"""Milestones / achievements — themed in honor of Stink'n (terpene candles).

Each milestone is defined in constants.MILESTONES as a Stink'n strain candle.
This module evaluates which milestones a player's state currently satisfies, so
the game can fire a "Milestone Unlocked" toast the first time each is met.
"""

from __future__ import annotations

from dataclasses import dataclass

from cantillon_crush import constants as C


@dataclass(frozen=True)
class MilestoneState:
    """The slice of player state milestones are evaluated against."""

    permanent_tier: C.Tier
    owned_skins: frozenset
    energy_lifetime: int
    highest_level_completed: int
    secret_completed: bool = False
    # All-attachments ownership added 2026-06-17 v0.13.12: Triple Crown now
    # requires every purchasable item (tiers + skins + attachments), not
    # just the tier+skin+level trifecta.
    owned_attachments: frozenset = frozenset()


def _all_ammo(st: MilestoneState) -> bool:
    return st.permanent_tier == C.Tier.SATOSHI_LASER


def _all_levels(st: MilestoneState) -> bool:
    return st.highest_level_completed >= C.FINAL_LEVEL


def _all_skins(st: MilestoneState) -> bool:
    return set(st.owned_skins) >= set(C.SKIN_KEYS)


def _all_attachments(st: MilestoneState) -> bool:
    return set(st.owned_attachments) >= set(C.ATTACHMENT_KEYS)


def _is_met(kind: str, threshold: int, st: MilestoneState, met_so_far: set[str]) -> bool:
    if kind == "all_ammo":
        return _all_ammo(st)
    if kind == "all_levels":
        return _all_levels(st)
    if kind == "all_skins":
        return _all_skins(st)
    if kind == "triple_crown":
        return (_all_ammo(st) and _all_levels(st) and _all_skins(st)
                and _all_attachments(st))
    if kind == "lifetime_energy":
        return st.energy_lifetime >= threshold
    if kind == "secret_completed":
        return st.secret_completed
    if kind == "all_milestones":
        # every non-capstone milestone must already be met
        return all(k in met_so_far for k in MILESTONE_NON_CAPSTONE_KEYS)
    return False


def triple_crown_met(st: MilestoneState) -> bool:
    """True when ALL purchasable content + every level is owned/cleared.

    Renamed-in-spirit gate (kept the original function name for callers):
    requires all skins, all levels, all ammo tiers, AND all attachments.
    The secret level becomes available once this is true.
    """
    return (_all_ammo(st) and _all_levels(st) and _all_skins(st)
            and _all_attachments(st))


# Keys of every milestone that is not the "all_milestones" capstone.
MILESTONE_NON_CAPSTONE_KEYS = [
    k for (k, _title, _desc, _strain, kind, _thr) in C.MILESTONES
    if kind != "all_milestones"
]


def met_milestones(st: MilestoneState) -> set[str]:
    """Return the set of milestone keys currently satisfied by this state."""
    met: set[str] = set()
    # Evaluate non-capstone milestones first, then capstones that depend on them.
    for k, _title, _desc, _strain, kind, thr in C.MILESTONES:
        if kind == "all_milestones":
            continue
        if _is_met(kind, thr, st, met):
            met.add(k)
    for k, _title, _desc, _strain, kind, thr in C.MILESTONES:
        if kind == "all_milestones" and _is_met(kind, thr, st, met):
            met.add(k)
    return met


def newly_met(st: MilestoneState, already: set[str]) -> list[str]:
    """Milestone keys newly satisfied vs `already`, in MILESTONES display order."""
    met = met_milestones(st)
    new = met - set(already)
    return [k for k, *_ in C.MILESTONES if k in new]


def milestone_info(key: str):
    """Return (title, description, strain_key) for a milestone key."""
    for k, title, desc, strain, _kind, _thr in C.MILESTONES:
        if k == key:
            return title, desc, strain
    return key, "", ""
