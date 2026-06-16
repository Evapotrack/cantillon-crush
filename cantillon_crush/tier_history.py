"""Historical descriptions for each currency tier.

Shown in the character-select screen when player clicks on a currency tier.
Each entry provides comparable depth: when it began, the trajectory through
history (key milestones), when (and why) it phased out (or current status),
common uses, and structural limits.

Dates are approximate; "around" / "circa" framing preserved for honesty.
"""

from __future__ import annotations

from dataclasses import dataclass

from cantillon_crush.constants import Tier


@dataclass(frozen=True)
class TierHistory:
    """Historical description for a currency tier."""

    display_name: str
    began: str            # when it began being used + key trajectory milestones
    ended: str            # when it phased out (or "still in use") + how
    uses: tuple[str, ...]      # what it was/is used for
    limits: tuple[str, ...]    # structural limits / failure modes


TIER_HISTORY: dict[Tier, TierHistory] = {
    Tier.SEASHELLS: TierHistory(
        display_name="Cowrie Shells",
        began=(
            "Cowrie shells served as money for over 3,000 years across multiple "
            "civilizations. Archeological evidence places organized cowrie-money "
            "use in Shang Dynasty China around 1200 BCE. Earlier informal use "
            "is documented across coastal Africa, India, and the Pacific. The "
            "Maldives became a major export hub, shipping cowries to West "
            "Africa, where they remained currency for centuries."
        ),
        ended=(
            "European colonial powers gradually displaced cowries with metal "
            "and paper currency from the 1600s onward. Last broad-use region "
            "(West Africa) phased out cowries by the late 1800s. They retain "
            "ceremonial and decorative use today but no longer function as "
            "money anywhere."
        ),
        uses=(
            "Small daily transactions and market exchange",
            "Dowries, bride-price, and ceremonial gifts",
            "Religious offerings and burial goods",
            "Weight-of-account in long-distance trade",
        ),
        limits=(
            "Not scarce on coasts — regional supply could cause local inflation",
            "Bulky for high-value transactions (large jars needed)",
            "Perishable in damp conditions",
            "No central authority for cross-region standards",
        ),
    ),
    Tier.SILVER: TierHistory(
        display_name="Silver Coins",
        began=(
            "Silver served as a monetary standard among the Sumerians around "
            "3000–2700 BCE, valued by weight in shekels and minas long before "
            "coinage existed. Standardized-weight silver coinage emerged around "
            "600 BCE in Lydia (Anatolia, modern Turkey). The Roman denarius "
            "(circa 211 BCE) became the dominant silver coin across the "
            "Mediterranean for centuries. Spanish silver from the Americas "
            "(1500s–1700s) made silver the global trade currency. The US "
            "Coinage Act of 1792 defined the dollar in silver weight."
        ),
        ended=(
            "1965 US Coinage Act removed silver from circulating dimes and "
            "quarters; silver certificates ended 1968. UK silver content was "
            "reduced 1920 and eliminated 1947. Silver still trades as bullion "
            "and investment but no longer functions as daily-spending currency "
            "anywhere."
        ),
        uses=(
            "Standardized trade across regions and empires",
            "Store of value over centuries",
            "Divisible into small denominations (good for daily use)",
            "Backed early paper currencies via silver certificates",
        ),
        limits=(
            "Heavy and bulky for large transactions",
            "Prone to debasement — clipping, sweating, alloy dilution",
            "Supply tied to mining (Spanish silver flood of 1500s caused the "
            "Price Revolution across Europe)",
            "Counterfeiting risk for unverified pieces",
        ),
    ),
    Tier.GOLD: TierHistory(
        display_name="Gold Coins",
        began=(
            "Egyptians produced gold-bearing shekels around 1500 BCE as a "
            "store of value and high-value medium of exchange. Standardized "
            "pure-gold coinage emerged under King Croesus of Lydia around "
            "550 BCE. The Roman aureus, Byzantine solidus, and Islamic dinar "
            "carried gold-coinage through the medieval era. The Bretton Woods "
            "system (1944) made the US dollar gold-convertible at $35/oz, "
            "anchoring international trade in gold for a generation."
        ),
        ended=(
            "1933 US Executive Order 6102 prohibited private gold ownership "
            "(reversed for bullion in 1974). 1971 Nixon Shock ended dollar-"
            "gold convertibility, terminating the gold standard for "
            "international settlement. Gold remains a sovereign-reserve asset "
            "(central banks net-buying since 2010) and a private store of "
            "value, but no longer functions as circulating currency."
        ),
        uses=(
            "High-value trade and sovereign settlement",
            "Central-bank reserves across all major economies",
            "Store of value across millennia (preserves purchasing power "
            "across regime changes)",
            "International settlement when trust between parties is low",
        ),
        limits=(
            "Government confiscation possible (1933 US precedent)",
            "Heavy for everyday transactions at scale",
            "Supply growth tied to mining costs and discovery",
            "Divisibility limits at the physical-coin level",
            "Verification cost (assay, weight) for trustless transactions",
        ),
    ),
    Tier.BITCOIN: TierHistory(
        display_name="Bitcoin",
        began=(
            "Bitcoin launched 3 January 2009 with the Genesis Block, mined by "
            "the pseudonymous Satoshi Nakamoto. The first transaction (Hal "
            "Finney, 12 January 2009) and the famous 'Bitcoin pizza' (10,000 "
            "BTC for two pizzas, May 2010) marked early adoption. The Mt. Gox "
            "exchange opened 2010 (collapsed 2014). The 2017 cycle introduced "
            "Bitcoin to mainstream awareness. El Salvador adopted Bitcoin as "
            "legal tender 2021. US spot Bitcoin ETFs launched January 2024, "
            "bringing institutional capital at scale."
        ),
        ended=(
            "Still in use — currently the most market-recognized digital "
            "scarcity asset. Protocol changes (SegWit 2017, Taproot 2021) "
            "have refined the base layer; Lightning Network provides high-"
            "frequency settlement above it."
        ),
        uses=(
            "Digital scarcity asset (21M supply cap, hard-coded in protocol)",
            "Censorship-resistant value transfer across borders",
            "Self-custody — no counterparty risk when held in your own keys",
            "Programmable settlement via Lightning and second layers",
            "Sovereign-reserve asset (El Salvador, corporate treasuries)",
        ),
        limits=(
            "Volatile short-term in fiat-denominated terms",
            "Learning curve for self-custody, keys, and security",
            "Self-custody discipline required — lose keys, lose funds",
            "Base-layer throughput limits (mitigated by Lightning + L2s)",
            "Energy-use debate (though increasingly powered by stranded / "
            "renewable sources)",
            "Regulatory uncertainty in some jurisdictions",
        ),
    ),
    Tier.SATOSHI_LASER: TierHistory(
        display_name="Laser-Eye Satoshi",
        began=(
            "The laser-eye meme emerged on Bitcoin Twitter in February 2021, "
            "during the run-up to a $100,000 BTC price target. Adopted as a "
            "profile-picture overlay by holders signaling long-term conviction "
            "('not selling until $100K'). Spread rapidly across the community "
            "in early 2021. While the price target wasn't hit on that cycle, "
            "the laser eyes persisted as a cultural identifier. By 2025–2026, "
            "the meme had become a recognized shorthand for Bitcoin maximalism "
            "across crypto media, conferences, and political circles."
        ),
        ended=(
            "Still in use — community cultural identifier, especially during "
            "high-conviction market moments. Has been adopted by some US "
            "politicians and CEOs as a public signal of Bitcoin alignment."
        ),
        uses=(
            "Meme expression of long-term conviction",
            "Community signaling — 'I'm not selling'",
            "Social-identity marker among Bitcoiners",
            "Recognition shorthand across Bitcoin Twitter, conferences, podcasts",
            "Cultural anchor across cycles — survives drawdowns",
        ),
        limits=(
            "Just a meme — does not change underlying asset properties",
            "Sometimes conflated with maximalist aesthetic vs. nuanced position",
            "Aesthetic only — confers no economic property on the holder",
            "Can be misread as price-prediction commitment (was originally "
            "$100K target; persisted as conviction signal even when target "
            "wasn't hit on schedule)",
        ),
    ),
}


def get_history(tier: Tier) -> TierHistory:
    """Return the TierHistory for a tier."""
    return TIER_HISTORY[tier]
