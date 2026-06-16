"""Main screen, login, character-select, settings UI — stubs.

Player flow:
  Launch → MainMenu → Login/CreateProfile → MainMenu (logged in)
                                              ↓
                          [Play] [Character Select] [Stats] [Settings] [Quit]
                                              ↓
  Character Select: click an unlocked tier to see its history; click "Select"
  to choose for next run. Locked tiers show "Need X points to unlock."

  Player CAN choose a lower tier than highest-unlocked for self-imposed
  challenge (e.g., Silver on Bitcoin-tier levels). The game uses
  Profile.selected_tier (not permanent_tier) for damage during play.

Currently stub implementations only — main.py shows title-only stub. Wire
the UI screens up when ready for v0.2.
"""

from __future__ import annotations

import pygame

from cantillon_crush import constants as C
from cantillon_crush.profile import Profile
from cantillon_crush.tier_history import TIER_HISTORY, TierHistory


class MainMenu:
    """Main screen: profile selector, create profile, settings, quit."""

    def __init__(self, screen: pygame.Surface) -> None:
        self.screen = screen

    def run(self) -> Profile | None:
        """Run the main menu loop. Returns logged-in Profile or None to quit."""
        # TODO: implement profile list, login/create flow, settings
        return None


class CharacterSelectScreen:
    """Character / currency tier selector.

    Shows all 5 tiers as cards/buttons. Click an unlocked tier to highlight it
    and show its history in a side panel. Locked tiers show silhouette + cost.
    'Select for next run' button commits the choice to profile.selected_tier.
    """

    def __init__(self, screen: pygame.Surface, profile: Profile) -> None:
        self.screen = screen
        self.profile = profile
        self.focused_tier: C.Tier | None = self._tier_from_value(profile.selected_tier)

    @staticmethod
    def _tier_from_value(value: str) -> C.Tier:
        for tier in C.Tier:
            if tier.value == value:
                return tier
        return C.Tier.SEASHELLS

    @property
    def unlocked_tiers(self) -> list[C.Tier]:
        """Tiers available for the player to choose from."""
        return self.profile.get_unlocked_tiers()

    def history_for(self, tier: C.Tier) -> TierHistory:
        """Get the historical description for a tier (always available — even for locked tiers)."""
        return TIER_HISTORY[tier]

    def can_select(self, tier: C.Tier) -> bool:
        """Whether the player can pick this tier (unlocked yes; locked no)."""
        return tier in self.unlocked_tiers

    def select(self, tier: C.Tier) -> bool:
        """Try to commit a tier choice; return True on success."""
        if not self.can_select(tier):
            return False
        self.profile.select_tier(tier)
        self.profile.save()
        return True

    def run(self) -> None:
        """Run the character-select loop. TODO: implement Pygame rendering."""
        # TODO: render tier cards (5 columns)
        # TODO: render side panel with history when tier focused
        # TODO: handle mouse clicks on tier cards + Select button
        return None


class UnlockNotification:
    """Brief on-screen toast when a tier is newly unlocked.

    Not a forced modal — just a small notification ("Silver Coins unlocked!
    Visit Character Select to read about it") that fades after a few seconds.
    """

    def __init__(self, screen: pygame.Surface, tier: C.Tier) -> None:
        self.screen = screen
        self.tier = tier
        self.elapsed: float = 0.0

    def tick(self, dt: float) -> bool:
        """Return True while notification should remain visible."""
        self.elapsed += dt
        return self.elapsed < 3.0  # 3-second toast

    def draw(self) -> None:
        """TODO: render toast at top-right of screen."""
        return None
