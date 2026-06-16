"""Historical descriptions for each currency tier.

Shown in the character-select screen when player clicks on a currency tier.
Each entry: when it began being used, when (and why) it phased out, common
uses, and structural limits.

Kept concise (4–6 lines per field) so it fits on a Pygame modal without
overwhelming the screen. Dates are approximate; "around" / "circa" framing
preserved for honesty.
"""

from __future__ import annotations

from dataclasses import dataclass

from cantillon_crush.constants import Tier


@dataclass(frozen=True)
class TierHistory:
    """Historical description for a currency tier."""

    display_name: str
    began: str            # when it began being used
    ended: str            # when it phased out (or "still in use")
    uses: tuple[str, ...]      # what it was/is used for
    limits: tuple[str, ...]    # structural limits / failure modes


TIER_HISTORY: dict[Tier, TierHistory] = {
    Tier.SEASHELLS: TierHistory(
        display_name="Seashells (Cowrie)",
        began=(
            "Around 1200 BCE in Shang-Dynasty China; earlier informal use "
            "across coastal Africa, India, and the Pacific."
        ),
        ended=(
            "Phased out by the late 1800s in West Africa (the last broad-use "
            "region) under European colonial currency displacement."
        ),
        uses=(
            "Small daily transactions",
            "Dowries and ceremonial gifts",
            "Religious offerings",
            "Weight-of-account in regional trade",
        ),
        limits=(
            "Not scarce on coasts — regional supply could cause local inflation",
            "Bulky for large-value transactions",
            "Perishable in damp conditions",
            "No central authority for standards across regions",
        ),
    ),
    Tier.SILVER: TierHistory(
        display_name="Silver Coins",
        began=(
            "Around 600 BCE in Lydia (Anatolia, modern Turkey) — the first "
            "standardized-weight coinage."
        ),
        ended=(
            "1965 US Coinage Act removed silver from circulating dimes and "
            "quarters; silver certificates ended 1968. Still used today as "
            "bullion and investment, not as daily currency."
        ),
        uses=(
            "Standardized trade across regions and empires",
            "Store of value over centuries",
            "Divisible into small denominations",
            "Backed early paper currencies via certificates",
        ),
        limits=(
            "Heavy and bulky for large amounts",
            "Prone to debasement — clipping, sweating, alloy dilution",
            "Supply tied to mining (Spanish silver flood of 1500s caused the "
            "Price Revolution)",
            "Counterfeiting risk for unverified pieces",
        ),
    ),
    Tier.GOLD: TierHistory(
        display_name="Gold Coins",
        began=(
            "Around 550 BCE in Lydia under King Croesus — the first pure-gold "
            "coinage."
        ),
        ended=(
            "1933 US Executive Order 6102 prohibited private gold ownership; "
            "the international gold standard ended 1971 (Nixon Shock). Still "
            "held as sovereign reserves and private store of value."
        ),
        uses=(
            "High-value trade and sovereign settlement",
            "Central-bank reserves across all major economies",
            "Store of value across millennia (preserves purchasing power across regimes)",
            "International settlement when trust between parties is low",
        ),
        limits=(
            "Government confiscation possible (1933 precedent)",
            "Heavy for everyday transactions at scale",
            "Supply growth tied to mining costs and discovery",
            "Divisibility limits at the physical-coin level",
        ),
    ),
    Tier.BITCOIN: TierHistory(
        display_name="Bitcoin",
        began=(
            "3 January 2009 — the Genesis Block, mined by Satoshi Nakamoto."
        ),
        ended=(
            "Still in use — currently the most market-recognized digital "
            "scarcity asset."
        ),
        uses=(
            "Digital scarcity asset (21M supply cap, hard-coded)",
            "Censorship-resistant transfer across borders",
            "Self-custody — no counterparty risk when held in your own keys",
            "Programmable settlement via Lightning and second layers",
        ),
        limits=(
            "Volatile short-term in fiat-denominated terms",
            "Learning curve for self-custody, keys, and security",
            "Self-custody discipline required — lose keys, lose funds",
            "Base-layer throughput limits (mitigated by Lightning + L2s)",
            "Energy-use debate — though increasingly powered by stranded / renewable sources",
        ),
    ),
    Tier.SATOSHI_LASER: TierHistory(
        display_name="Laser-Eye Satoshi",
        began=(
            "Around February 2021 — Twitter avatar meme during the run-up to "
            "$100K conviction-signaling among holders."
        ),
        ended=(
            "Still in use — community cultural identifier."
        ),
        uses=(
            "Meme expression of long-term conviction",
            "Community signaling — 'I'm not selling'",
            "Social-identity marker among Bitcoiners",
            "Recognition shorthand across Bitcoin Twitter and conferences",
        ),
        limits=(
            "Just a meme — does not change underlying asset properties",
            "Sometimes conflated with maximalist aesthetic vs. nuanced position",
            "Aesthetic only — confers no economic property on the holder",
        ),
    ),
}


def get_history(tier: Tier) -> TierHistory:
    """Return the TierHistory for a tier."""
    return TIER_HISTORY[tier]
