"""Main screen, login, settings UI — stub.

Profile selector at app launch: log in or create.

Currently empty; main.py shows the title-only stub. Implement when ready to
wire profile.py into the launch flow.
"""

from __future__ import annotations

import pygame

from cantillon_crush import constants as C
from cantillon_crush.profile import Profile


class MainMenu:
    """Main screen: profile selector, create profile, settings, quit."""

    def __init__(self, screen: pygame.Surface) -> None:
        self.screen = screen

    def run(self) -> Profile | None:
        """Run the main menu loop. Returns logged-in Profile or None to quit."""
        # TODO: implement profile list, login/create flow, settings
        return None
