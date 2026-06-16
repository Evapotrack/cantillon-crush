"""Centralized input handling.

Bindings (per design spec):
  Space         = fire
  Left arrow    = move left
  Right arrow   = move right
  Mouse click   = menu buttons
  Escape        = back / menu
"""

from __future__ import annotations

import pygame


# Game keys
KEY_FIRE = pygame.K_SPACE
KEY_LEFT = pygame.K_LEFT
KEY_RIGHT = pygame.K_RIGHT
KEY_ESCAPE = pygame.K_ESCAPE
