"""Main game loop + state machine.

States:
  TITLE → LOGIN → MAIN_MENU
  MAIN_MENU → CHARACTER_SELECT → MAIN_MENU
  MAIN_MENU → PLAY → LEVEL_PLAYING → LEVEL_COMPLETE | GAME_OVER → MAIN_MENU
  MAIN_MENU → QUIT (exits)
"""

from __future__ import annotations

import math
import random
from dataclasses import dataclass, field
from enum import Enum

import pygame

from cantillon_crush import constants as C
from cantillon_crush import sprites
from cantillon_crush.bankers import Banker
from cantillon_crush.enemies import Enemy, spawn_enemy
from cantillon_crush.input import KEY_ESCAPE, KEY_FIRE, KEY_LEFT, KEY_RIGHT
from cantillon_crush.levels import get_level, replay_reward
from cantillon_crush.player import Player, Projectile
from cantillon_crush.profile import Profile


class GameState(Enum):
    TITLE = "title"
    MAIN_MENU = "main_menu"
    CHARACTER_SELECT = "character_select"
    LEVEL_PLAYING = "level_playing"
    LEVEL_COMPLETE = "level_complete"
    GAME_OVER = "game_over"


# Level-playing tunables
ENEMY_SPAWN_INTERVAL_BASE = 1.4   # seconds between spawns at level 1
ORANGE_GLOW_PROBABILITY = 0.05    # 5% chance any enemy spawn is glowing


@dataclass
class Level:
    """Live state of an in-progress level."""

    level_number: int
    banker: Banker
    target_score: int
    enemies: list = field(default_factory=list)
    banker_projectiles: list = field(default_factory=list)
    player_projectiles: list = field(default_factory=list)
    score: int = 0
    spawn_timer: float = 0.0
    spawn_interval: float = ENEMY_SPAWN_INTERVAL_BASE
    powerup_timer: float = 0.0
    enemies_remaining_to_spawn: int = 20
    completed: bool = False


class GameEngine:
    """Top-level game state + main loop driver."""

    def __init__(self, screen: pygame.Surface) -> None:
        self.screen = screen
        self.clock = pygame.time.Clock()
        self.state = GameState.TITLE
        self.profile: Profile | None = None
        self.player: Player | None = None
        self.current_level: Level | None = None
        self.pending_unlocks: list = []  # tiers unlocked at last level end (for display)
        self.title_elapsed: float = 0.0
        self.message: str = ""
        self.message_timer: float = 0.0
        self.font_small = pygame.font.SysFont("Courier", 16)
        self.font_med = pygame.font.SysFont("Courier", 24, bold=True)
        self.font_big = pygame.font.SysFont("Courier", 48, bold=True)

    # ─── State transitions ───────────────────────────────────────────────

    def _to(self, new_state: GameState) -> None:
        self.state = new_state

    def show_message(self, text: str, duration: float = 2.5) -> None:
        self.message = text
        self.message_timer = duration

    # ─── Profile flow ────────────────────────────────────────────────────

    def login_or_create(self) -> None:
        """Minimal stub login: auto-create/load default profile.

        Full login UI is a v0.3 feature. For now, the game uses a single
        local profile 'default' so players can start playing immediately.
        """
        from cantillon_crush.profile import profile_exists, create_profile, login as do_login

        if profile_exists("default"):
            self.profile = do_login("default", "demo")
        else:
            self.profile = create_profile("default", "demo")
        self._init_player_from_profile()
        self._to(GameState.MAIN_MENU)

    def _init_player_from_profile(self) -> None:
        assert self.profile is not None
        self.player = Player()
        self.player.points_lifetime = self.profile.points_lifetime
        # Map enum value back to Tier
        for tier in C.Tier:
            if tier.value == self.profile.permanent_tier:
                self.player.permanent_tier = tier
            if tier.value == self.profile.selected_tier:
                self.player.selected_tier = tier

    def _save_profile(self) -> None:
        if self.profile is None or self.player is None:
            return
        self.profile.points_lifetime = self.player.points_lifetime
        self.profile.permanent_tier = self.player.permanent_tier.value
        self.profile.save()

    # ─── Level flow ──────────────────────────────────────────────────────

    def start_level(self, level_number: int) -> None:
        assert self.player is not None
        lc = get_level(level_number)
        banker = Banker(archetype=lc.banker_archetype, x=C.BASE_WIDTH / 2)
        banker.level_difficulty_multiplier = 1.0 + 0.05 * (level_number - 1)

        # Scale enemy count + spawn rate per level
        spawn_interval = max(0.4, ENEMY_SPAWN_INTERVAL_BASE - (level_number - 1) * 0.05)
        enemies_to_spawn = int(15 + level_number * 2)

        self.current_level = Level(
            level_number=level_number,
            banker=banker,
            target_score=lc.target_score,
            spawn_interval=spawn_interval,
            enemies_remaining_to_spawn=enemies_to_spawn,
        )

        # Reset player
        self.player.x = C.BASE_WIDTH / 2
        self.player.y = C.BASE_HEIGHT - 60
        self.player.points_current_run = 0
        self.player.move_left = False
        self.player.move_right = False
        self.player.lives = C.PLAYER_START_LIVES
        self.player.powerup_active = False
        self.pending_unlocks = []
        self._to(GameState.LEVEL_PLAYING)

    # ─── Event handling ─────────────────────────────────────────────────

    def handle_event(self, event: pygame.event.Event) -> bool:
        """Return True to keep running, False to quit."""
        if event.type == pygame.QUIT:
            self._save_profile()
            return False

        if event.type == pygame.KEYDOWN:
            if event.key == KEY_ESCAPE:
                if self.state in (GameState.LEVEL_PLAYING, GameState.CHARACTER_SELECT):
                    self._to(GameState.MAIN_MENU)
                elif self.state == GameState.MAIN_MENU:
                    self._save_profile()
                    return False
                elif self.state in (GameState.LEVEL_COMPLETE, GameState.GAME_OVER):
                    self._to(GameState.MAIN_MENU)

            if self.state == GameState.LEVEL_PLAYING and self.player is not None:
                if event.key == KEY_LEFT:
                    self.player.move_left = True
                elif event.key == KEY_RIGHT:
                    self.player.move_right = True

            if self.state in (GameState.TITLE,):
                # Any key dismisses title
                self.login_or_create()

            if self.state == GameState.MAIN_MENU:
                if event.key == pygame.K_1:
                    assert self.profile is not None
                    self.start_level(self.profile.highest_level_completed + 1)
                elif event.key == pygame.K_2:
                    self._to(GameState.CHARACTER_SELECT)
                elif event.key == pygame.K_q:
                    self._save_profile()
                    return False

            if self.state == GameState.CHARACTER_SELECT and self.profile is not None:
                self._handle_character_select_key(event.key)

            if self.state == GameState.LEVEL_COMPLETE and event.key == KEY_FIRE:
                assert self.profile is not None
                self.start_level(self.profile.highest_level_completed + 1)

            if self.state == GameState.GAME_OVER and event.key == KEY_FIRE:
                self._to(GameState.MAIN_MENU)

        if event.type == pygame.KEYUP:
            if self.state == GameState.LEVEL_PLAYING and self.player is not None:
                if event.key == KEY_LEFT:
                    self.player.move_left = False
                elif event.key == KEY_RIGHT:
                    self.player.move_right = False

        return True

    def _handle_character_select_key(self, key: int) -> None:
        """Number keys 1-5 select tier; B = back."""
        tier_keys = {
            pygame.K_1: C.Tier.SEASHELLS,
            pygame.K_2: C.Tier.SILVER,
            pygame.K_3: C.Tier.GOLD,
            pygame.K_4: C.Tier.BITCOIN,
            pygame.K_5: C.Tier.SATOSHI_LASER,
        }
        if key in tier_keys:
            tier = tier_keys[key]
            assert self.profile is not None and self.player is not None
            unlocked = self.profile.get_unlocked_tiers()
            if tier in unlocked:
                self.profile.select_tier(tier)
                self.player.selected_tier = tier
                self.show_message(f"Selected {tier.value}")
            else:
                cost = C.TIER_CONFIG[tier][1]
                self.show_message(f"Need {cost} pts to unlock", 2.0)

    # ─── Continuous (per-tick) input ────────────────────────────────────

    def process_continuous_input(self) -> None:
        if self.state != GameState.LEVEL_PLAYING or self.player is None:
            return
        keys = pygame.key.get_pressed()
        # Movement intent
        self.player.move_left = keys[KEY_LEFT]
        self.player.move_right = keys[KEY_RIGHT]
        # Shooting (auto-repeat while held)
        if keys[KEY_FIRE]:
            new_shots = self.player.shoot()
            assert self.current_level is not None
            self.current_level.player_projectiles.extend(new_shots)

    # ─── Update ─────────────────────────────────────────────────────────

    def update(self, dt: float) -> None:
        if self.message_timer > 0:
            self.message_timer -= dt
            if self.message_timer <= 0:
                self.message = ""

        if self.state == GameState.TITLE:
            self.title_elapsed += dt
            # Auto-advance after 2 seconds even without keypress
            if self.title_elapsed > 4.0:
                self.login_or_create()
            return

        if self.state == GameState.LEVEL_PLAYING:
            self._update_level(dt)

    def _update_level(self, dt: float) -> None:
        assert self.current_level is not None and self.player is not None
        lvl = self.current_level

        self.player.update(dt, C.BASE_WIDTH)
        lvl.banker.update(dt, C.BASE_WIDTH)

        # Banker fires
        if lvl.banker.try_fire():
            etype = lvl.banker.pick_enemy_type()
            denom = self._denomination_for(lvl.level_number, etype)
            e = spawn_enemy(etype, x=lvl.banker.x, y=lvl.banker.y + 30,
                          orange_glow=self._roll_glow(lvl.level_number), denomination=denom)
            lvl.enemies.append(e)
            lvl.enemies_remaining_to_spawn = max(0, lvl.enemies_remaining_to_spawn - 1)

        # Periodic spawn (in addition to banker fire)
        lvl.spawn_timer += dt
        if (
            lvl.spawn_timer >= lvl.spawn_interval
            and lvl.enemies_remaining_to_spawn > 0
        ):
            lvl.spawn_timer = 0
            etype = lvl.banker.pick_enemy_type()
            denom = self._denomination_for(lvl.level_number, etype)
            spawn_x = random.uniform(40, C.BASE_WIDTH - 40)
            e = spawn_enemy(etype, x=spawn_x, y=10,
                          orange_glow=self._roll_glow(lvl.level_number), denomination=denom)
            lvl.enemies.append(e)
            lvl.enemies_remaining_to_spawn = max(0, lvl.enemies_remaining_to_spawn - 1)

        # Update player projectiles
        for proj in lvl.player_projectiles[:]:
            proj.update(dt)
            if proj.is_offscreen():
                lvl.player_projectiles.remove(proj)

        # Update enemies
        for enemy in lvl.enemies[:]:
            enemy.update(dt, self.player.x)
            if enemy.is_offscreen(C.BASE_HEIGHT):
                lvl.enemies.remove(enemy)

        # Collision: player projectiles vs enemies
        self._handle_projectile_collisions()
        # Collision: enemies vs player
        self._handle_player_enemy_collisions()

        # Win condition: enemies all spawned, all killed, score reached
        if (
            lvl.enemies_remaining_to_spawn == 0
            and not lvl.enemies
            and lvl.score >= lvl.target_score
        ):
            self._complete_level()

        # Lose condition: out of lives
        if self.player.lives <= 0:
            self._game_over()

    def _roll_glow(self, level: int) -> bool:
        """Orange-glow power-up dollars only appear from level 2, and rarely."""
        if level < C.POWERUP_MIN_LEVEL:
            return False
        return random.random() < C.POWERUP_GLOW_PROBABILITY

    def _denomination_for(self, level: int, etype: C.EnemyType) -> str:
        if etype != C.EnemyType.HYPERINFLATION_NOTE:
            return "$"
        scales = ["100", "1K", "1M", "1Q"]
        idx = min(len(scales) - 1, (level - 1) // 5)
        return scales[idx]

    def _handle_projectile_collisions(self) -> None:
        assert self.current_level is not None and self.player is not None
        lvl = self.current_level
        for proj in lvl.player_projectiles[:]:
            proj_rect = pygame.Rect(int(proj.x) - 4, int(proj.y) - 6,
                                     sprites.PROJECTILE_W, sprites.PROJECTILE_H)
            for enemy in lvl.enemies[:]:
                if enemy.get_rect().colliderect(proj_rect):
                    killed = enemy.take_damage(self.player.damage_per_shot)
                    if enemy.orange_glow and killed:
                        self.player.activate_powerup()
                        self.show_message("ORANGE LASER!", 1.5)
                    if killed:
                        lvl.score += enemy.points_when_killed
                        # Banked to lifetime at level end, not mid-level
                        self.player.add_run_score(enemy.points_when_killed)
                        if enemy in lvl.enemies:
                            lvl.enemies.remove(enemy)
                    proj.pierces_remaining -= 1
                    if proj.pierces_remaining <= 0:
                        if proj in lvl.player_projectiles:
                            lvl.player_projectiles.remove(proj)
                        break

    def _handle_player_enemy_collisions(self) -> None:
        assert self.current_level is not None and self.player is not None
        lvl = self.current_level
        player_rect = self.player.get_rect()
        for enemy in lvl.enemies[:]:
            if enemy.get_rect().colliderect(player_rect):
                still_alive = self.player.take_hit()
                if enemy in lvl.enemies:
                    lvl.enemies.remove(enemy)
                if not still_alive:
                    return

    def _complete_level(self) -> None:
        assert self.current_level is not None and self.profile is not None
        # Bank run points + completion bonus; this is when tier unlocks happen
        bonus = C.LEVEL_COMPLETE_BONUS_PER_LEVEL * self.current_level.level_number
        self.pending_unlocks = self.player.bank_run(bonus)
        if self.current_level.level_number > self.profile.highest_level_completed:
            self.profile.highest_level_completed = self.current_level.level_number
        self._save_profile()
        self.current_level.completed = True
        self._to(GameState.LEVEL_COMPLETE)

    def _game_over(self) -> None:
        # Bank run points (no completion bonus) so kills still count toward unlocks
        self.pending_unlocks = self.player.bank_run(0)
        self._save_profile()
        self._to(GameState.GAME_OVER)

    # ─── Drawing ────────────────────────────────────────────────────────

    def draw(self) -> None:
        self.screen.fill(C.BLACK)

        if self.state == GameState.TITLE:
            self._draw_title()
        elif self.state == GameState.MAIN_MENU:
            self._draw_main_menu()
        elif self.state == GameState.CHARACTER_SELECT:
            self._draw_character_select()
        elif self.state == GameState.LEVEL_PLAYING:
            self._draw_level()
        elif self.state == GameState.LEVEL_COMPLETE:
            self._draw_level_complete()
        elif self.state == GameState.GAME_OVER:
            self._draw_game_over()

        # Toast message overlay
        if self.message:
            text = self.font_med.render(self.message, True, C.BITCOIN_ORANGE)
            rect = text.get_rect(center=(self.screen.get_width() // 2, 60))
            bg = pygame.Surface((rect.width + 20, rect.height + 10), pygame.SRCALPHA)
            bg.fill((0, 0, 0, 180))
            self.screen.blit(bg, (rect.x - 10, rect.y - 5))
            self.screen.blit(text, rect)

    def _draw_title(self) -> None:
        sw, sh = self.screen.get_size()
        # Background starfield
        bg = sprites.background_surface(sw, sh, parallax_offset=self.title_elapsed * 10)
        self.screen.blit(bg, (0, 0))
        logo = sprites.title_logo()
        # Scale to fit within 90% of screen width, never upscale beyond native
        max_w = sw * 0.9
        scale = min(1.0, max_w / logo.get_width())
        scaled_logo = pygame.transform.scale(
            logo, (int(logo.get_width() * scale), int(logo.get_height() * scale))
        )
        rect = scaled_logo.get_rect(center=(sw // 2, sh // 2 - 30))
        self.screen.blit(scaled_logo, rect)

        # Pulsing prompt
        if int(self.title_elapsed * 2) % 2 == 0:
            prompt = self.font_med.render("Press any key", True, C.WHITE)
            self.screen.blit(prompt, prompt.get_rect(center=(sw // 2, sh // 2 + 60)))

        sub = self.font_small.render(
            "Crush the fiat. Stack the sound.", True, (180, 180, 180)
        )
        self.screen.blit(sub, sub.get_rect(center=(sw // 2, sh - 60)))

    def _draw_main_menu(self) -> None:
        sw, sh = self.screen.get_size()
        title = self.font_big.render("Cantillon Crush", True, C.BITCOIN_ORANGE)
        # Scale down if wider than 90% of screen
        if title.get_width() > sw * 0.9:
            s = (sw * 0.9) / title.get_width()
            title = pygame.transform.scale(
                title, (int(title.get_width() * s), int(title.get_height() * s))
            )
        self.screen.blit(title, title.get_rect(center=(sw // 2, sh // 4)))

        assert self.profile is not None
        info = f"Player: {self.profile.username}   Lifetime pts: {self.profile.points_lifetime}   Next level: {self.profile.highest_level_completed + 1}"
        info_surf = self.font_small.render(info, True, C.WHITE)
        self.screen.blit(info_surf, info_surf.get_rect(center=(sw // 2, sh // 4 + 60)))

        menu_items = [
            ("[1] Play", C.WHITE),
            ("[2] Character Select", C.WHITE),
            ("[Q] Quit", C.WHITE),
        ]
        y = sh // 2
        for text, color in menu_items:
            surf = self.font_med.render(text, True, color)
            self.screen.blit(surf, surf.get_rect(center=(sw // 2, y)))
            y += 50

        # Show currently selected tier
        if self.player is not None:
            tier_text = f"Equipped: {self.player.selected_tier.value}"
            t_surf = self.font_small.render(tier_text, True, (200, 200, 100))
            self.screen.blit(t_surf, t_surf.get_rect(center=(sw // 2, sh - 60)))

    def _draw_character_select(self) -> None:
        from cantillon_crush.tier_history import TIER_HISTORY

        sw, sh = self.screen.get_size()
        title = self.font_med.render("Character Select", True, C.BITCOIN_ORANGE)
        self.screen.blit(title, title.get_rect(center=(sw // 2, 40)))

        assert self.profile is not None and self.player is not None
        unlocked = self.profile.get_unlocked_tiers()

        # Draw 5 tier cards horizontally
        tiers = list(C.Tier)
        card_w = (sw - 80) // len(tiers)
        for i, tier in enumerate(tiers):
            x = 40 + i * card_w
            y = 100
            is_unlocked = tier in unlocked
            is_selected = tier == self.player.selected_tier

            # Card border
            border_color = C.BITCOIN_ORANGE if is_selected else (
                C.WHITE if is_unlocked else (80, 80, 80)
            )
            pygame.draw.rect(self.screen, border_color, (x, y, card_w - 10, 100), 2)

            # Player sprite preview
            preview = sprites.player_sprite(tier)
            preview_scaled = pygame.transform.scale(preview, (48, 48))
            if not is_unlocked:
                # Darken locked sprites
                dark = preview_scaled.copy()
                dark.fill((40, 40, 40), special_flags=pygame.BLEND_RGBA_MULT)
                preview_scaled = dark
            self.screen.blit(preview_scaled, preview_scaled.get_rect(center=(x + (card_w - 10) // 2, y + 30)))

            # Label
            label_color = C.WHITE if is_unlocked else (120, 120, 120)
            key_label = self.font_small.render(f"[{i+1}] {tier.value}", True, label_color)
            self.screen.blit(key_label, key_label.get_rect(center=(x + (card_w - 10) // 2, y + 75)))

            # Unlock cost for locked
            if not is_unlocked:
                cost = C.TIER_CONFIG[tier][1]
                cost_surf = self.font_small.render(f"Need {cost}", True, (180, 80, 80))
                self.screen.blit(cost_surf, cost_surf.get_rect(center=(x + (card_w - 10) // 2, y + 95)))

        # Show history for currently-selected tier
        history = TIER_HISTORY[self.player.selected_tier]
        y = 240
        h_title = self.font_med.render(history.display_name, True, C.BITCOIN_ORANGE)
        self.screen.blit(h_title, (40, y))
        y += 36
        self._wrap_text(f"Began: {history.began}", 40, y, sw - 80, C.WHITE)
        y += 40
        self._wrap_text(f"Status: {history.ended}", 40, y, sw - 80, C.WHITE)
        y += 40
        uses_text = "Uses: " + "; ".join(history.uses[:3])
        self._wrap_text(uses_text, 40, y, sw - 80, (200, 220, 200))
        y += 50
        limits_text = "Limits: " + "; ".join(history.limits[:3])
        self._wrap_text(limits_text, 40, y, sw - 80, (220, 200, 200))

        hint = self.font_small.render("Press number to select, ESC to return", True, (180, 180, 180))
        self.screen.blit(hint, hint.get_rect(center=(sw // 2, sh - 30)))

    def _wrap_text(self, text: str, x: int, y: int, max_width: int, color) -> None:
        """Render text with simple word-wrapping."""
        words = text.split()
        line = ""
        line_y = y
        for w in words:
            test = line + " " + w if line else w
            test_surf = self.font_small.render(test, True, color)
            if test_surf.get_width() > max_width:
                if line:
                    surf = self.font_small.render(line, True, color)
                    self.screen.blit(surf, (x, line_y))
                    line_y += 22
                line = w
            else:
                line = test
        if line:
            surf = self.font_small.render(line, True, color)
            self.screen.blit(surf, (x, line_y))

    def _draw_level(self) -> None:
        assert self.current_level is not None and self.player is not None
        sw, sh = self.screen.get_size()

        # Background
        bg = sprites.background_surface(sw, sh)
        self.screen.blit(bg, (0, 0))

        lvl = self.current_level
        # Banker
        lvl.banker.draw(self.screen)
        # Banker speech bubble (above banker, only when current_speech is set)
        if lvl.banker.current_speech:
            bubble = sprites.speech_bubble(lvl.banker.current_speech, self.font_small)
            # Position bubble above banker, clamped within screen
            bx = int(lvl.banker.x) - bubble.get_width() // 4
            by = int(lvl.banker.y) - sprites.BANKER_H // 2 - bubble.get_height() - 4
            bx = max(4, min(sw - bubble.get_width() - 4, bx))
            by = max(4, by)
            self.screen.blit(bubble, (bx, by))
        # Enemies
        for e in lvl.enemies:
            e.draw(self.screen)
        # Player projectiles (each currency has its own ammo sprite)
        for p in lvl.player_projectiles:
            sprite = sprites.projectile_sprite(p.tier, p.is_powerup)
            self.screen.blit(sprite, sprite.get_rect(center=(int(p.x), int(p.y))))
        # Player
        self.player.draw(self.screen)

        # HUD
        self._draw_hud()

    def _draw_hud(self) -> None:
        assert self.current_level is not None and self.player is not None
        lvl = self.current_level
        sw, _ = self.screen.get_size()

        # Lives
        heart = sprites.heart_sprite()
        for i in range(self.player.lives):
            self.screen.blit(heart, (10 + i * 22, 10))

        # Score + target
        score_text = f"Score: {lvl.score} / {lvl.target_score}"
        score_surf = self.font_small.render(score_text, True, C.WHITE)
        self.screen.blit(score_surf, (sw // 2 - score_surf.get_width() // 2, 10))

        # Points (banked lifetime + this-run, so the player sees it climb)
        lp_text = f"Pts: {self.player.points_lifetime + self.player.points_current_run}"
        lp_surf = self.font_small.render(lp_text, True, C.BITCOIN_ORANGE)
        self.screen.blit(lp_surf, (sw - lp_surf.get_width() - 10, 10))

        # Level number
        lvl_text = f"Level {lvl.level_number}"
        lvl_surf = self.font_small.render(lvl_text, True, (180, 180, 180))
        self.screen.blit(lvl_surf, (10, 35))

        # Power-up timer
        if self.player.powerup_active:
            pu_text = f"LASER: {self.player.powerup_time_remaining:.1f}s"
            pu_surf = self.font_small.render(pu_text, True, C.BITCOIN_ORANGE)
            self.screen.blit(pu_surf, (sw // 2 - pu_surf.get_width() // 2, 35))

    def _draw_level_complete(self) -> None:
        sw, sh = self.screen.get_size()
        title = self.font_big.render("LEVEL COMPLETE", True, C.BITCOIN_ORANGE)
        self.screen.blit(title, title.get_rect(center=(sw // 2, sh // 2 - 80)))
        assert self.current_level is not None and self.profile is not None
        info = f"Level {self.current_level.level_number} cleared! Score: {self.current_level.score}"
        info_surf = self.font_med.render(info, True, C.WHITE)
        self.screen.blit(info_surf, info_surf.get_rect(center=(sw // 2, sh // 2 - 30)))

        # Show any tiers unlocked by completing this level
        y = sh // 2 + 10
        for tier in self.pending_unlocks:
            from cantillon_crush.tier_history import TIER_HISTORY
            name = TIER_HISTORY[tier].display_name
            unlock_surf = self.font_med.render(f"UNLOCKED: {name}!", True, C.GOLD_YELLOW)
            self.screen.blit(unlock_surf, unlock_surf.get_rect(center=(sw // 2, y)))
            y += 34

        hint = self.font_small.render("[SPACE] next level   [ESC] menu", True, (180, 180, 180))
        self.screen.blit(hint, hint.get_rect(center=(sw // 2, sh // 2 + 90)))

    def _draw_game_over(self) -> None:
        sw, sh = self.screen.get_size()
        title = self.font_big.render("GAME OVER", True, (220, 60, 60))
        self.screen.blit(title, title.get_rect(center=(sw // 2, sh // 2 - 40)))
        hint = self.font_small.render("[SPACE] back to menu", True, (180, 180, 180))
        self.screen.blit(hint, hint.get_rect(center=(sw // 2, sh // 2 + 40)))
