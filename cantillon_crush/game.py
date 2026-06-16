"""Main game loop + state machine.

Flow:
  TITLE -> PROFILE_SELECT -> (LOGIN_PASSWORD | CREATE_USERNAME -> CREATE_PASSWORD)
        -> MAIN_MENU
  MAIN_MENU -> CHARACTER_SELECT -> MAIN_MENU
  MAIN_MENU -> LEVEL_PLAYING -> (LEVEL_COMPLETE | GAME_OVER) -> MAIN_MENU
  MAIN_MENU -> quit
"""

from __future__ import annotations

import random
from dataclasses import dataclass, field
from enum import Enum

import pygame

from cantillon_crush import constants as C
from cantillon_crush import sprites
from cantillon_crush.bankers import Banker
from cantillon_crush.enemies import spawn_enemy
from cantillon_crush.input import KEY_ESCAPE, KEY_FIRE, KEY_LEFT, KEY_RIGHT
from cantillon_crush.levels import get_level
from cantillon_crush.player import Player
from cantillon_crush.profile import (
    Profile, create_profile, list_profiles, login as do_login, profile_exists,
)
from cantillon_crush.tier_history import TIER_HISTORY


class GameState(Enum):
    TITLE = "title"
    PROFILE_SELECT = "profile_select"
    LOGIN_PASSWORD = "login_password"
    CREATE_USERNAME = "create_username"
    CREATE_PASSWORD = "create_password"
    MAIN_MENU = "main_menu"
    CHARACTER_SELECT = "character_select"
    LEVEL_SELECT = "level_select"
    LEVEL_PLAYING = "level_playing"
    LEVEL_COMPLETE = "level_complete"
    GAME_OVER = "game_over"


ENEMY_SPAWN_INTERVAL_BASE = 1.4


@dataclass
class Level:
    level_number: int
    banker: Banker
    enemies: list = field(default_factory=list)
    player_projectiles: list = field(default_factory=list)
    coins_earned: int = 0
    spawn_timer: float = 0.0
    spawn_interval: float = ENEMY_SPAWN_INTERVAL_BASE
    enemies_remaining_to_spawn: int = 20


class GameEngine:
    def __init__(self, screen: pygame.Surface) -> None:
        self.screen = screen
        self.clock = pygame.time.Clock()
        self.state = GameState.TITLE
        self.profile: Profile | None = None
        self.player: Player | None = None
        self.current_level: Level | None = None
        self.pending_unlock: C.Tier | None = None
        self.title_elapsed: float = 0.0
        self.message: str = ""
        self.message_timer: float = 0.0
        # Login flow state
        self.profiles_list: list[str] = []
        self.entry_username: str = ""
        self.input_buffer: str = ""
        self.login_error: str = ""
        self.level_cursor: int = 1
        # Fonts
        self.font_small = pygame.font.SysFont("Courier", 16)
        self.font_med = pygame.font.SysFont("Courier", 24, bold=True)
        self.font_big = pygame.font.SysFont("Courier", 48, bold=True)

    # ─── helpers ─────────────────────────────────────────────────────────

    def _to(self, s: GameState) -> None:
        self.state = s

    def show_message(self, text: str, duration: float = 2.0) -> None:
        self.message = text
        self.message_timer = duration

    def _init_player_from_profile(self) -> None:
        assert self.profile is not None
        self.player = Player()
        self.player.balance = self.profile.balance
        for tier in C.Tier:
            if tier.value == self.profile.permanent_tier:
                self.player.permanent_tier = tier
            if tier.value == self.profile.selected_tier:
                self.player.selected_tier = tier

    def _save_profile(self) -> None:
        if self.profile is None or self.player is None:
            return
        self.profile.balance = self.player.balance
        self.profile.permanent_tier = self.player.permanent_tier.value
        self.profile.selected_tier = self.player.selected_tier.value
        self.profile.save()

    def _finish_login(self, profile: Profile) -> None:
        self.profile = profile
        self._init_player_from_profile()
        self.input_buffer = ""
        self.login_error = ""
        self._to(GameState.MAIN_MENU)

    # ─── level setup ─────────────────────────────────────────────────────

    def start_level(self, level_number: int) -> None:
        assert self.player is not None
        lc = get_level(level_number)
        banker = Banker(archetype=lc.banker_archetype, x=C.BASE_WIDTH / 2)
        banker.level_difficulty_multiplier = 1.0 + 0.05 * (level_number - 1)
        spawn_interval = max(0.4, ENEMY_SPAWN_INTERVAL_BASE - (level_number - 1) * 0.05)
        enemies_to_spawn = int(15 + level_number * 2)
        self.current_level = Level(
            level_number=level_number, banker=banker,
            spawn_interval=spawn_interval, enemies_remaining_to_spawn=enemies_to_spawn,
        )
        self.player.x = C.BASE_WIDTH / 2
        self.player.y = C.BASE_HEIGHT - 60
        self.player.run_coins = 0
        self.player.move_left = self.player.move_right = False
        self.player.lives = C.PLAYER_START_LIVES
        self.player.powerup_active = False
        self.pending_unlock = None
        self._save_profile()  # auto-save when a level is selected/started
        self._to(GameState.LEVEL_PLAYING)

    # ─── events ──────────────────────────────────────────────────────────

    def handle_event(self, event: pygame.event.Event) -> bool:
        if event.type == pygame.QUIT:
            self._save_profile()
            return False
        if event.type == pygame.MOUSEBUTTONDOWN:
            # Click to proceed past the title screen
            if self.state == GameState.TITLE:
                self.profiles_list = list_profiles()
                self._to(GameState.PROFILE_SELECT)
            return True
        if event.type == pygame.KEYDOWN:
            return self._handle_keydown(event)
        if event.type == pygame.KEYUP:
            if self.state == GameState.LEVEL_PLAYING and self.player is not None:
                if event.key == KEY_LEFT:
                    self.player.move_left = False
                elif event.key == KEY_RIGHT:
                    self.player.move_right = False
        return True

    def _handle_keydown(self, event: pygame.event.Event) -> bool:
        key = event.key
        s = self.state

        if s == GameState.TITLE:
            self.profiles_list = list_profiles()
            self._to(GameState.PROFILE_SELECT)
            return True

        if s == GameState.PROFILE_SELECT:
            if key in (KEY_ESCAPE, pygame.K_q):
                return False
            if key == pygame.K_n:
                self.input_buffer = ""
                self.login_error = ""
                self._to(GameState.CREATE_USERNAME)
                return True
            # number keys select an existing profile
            idx = key - pygame.K_1
            if 0 <= idx < len(self.profiles_list):
                self.entry_username = self.profiles_list[idx]
                self.input_buffer = ""
                self.login_error = ""
                self._to(GameState.LOGIN_PASSWORD)
            return True

        if s == GameState.LOGIN_PASSWORD:
            return self._text_input(event, on_submit=self._submit_login,
                                    on_back=GameState.PROFILE_SELECT)

        if s == GameState.CREATE_USERNAME:
            return self._text_input(event, on_submit=self._submit_username,
                                    on_back=GameState.PROFILE_SELECT)

        if s == GameState.CREATE_PASSWORD:
            return self._text_input(event, on_submit=self._submit_create,
                                    on_back=GameState.CREATE_USERNAME)

        if s == GameState.MAIN_MENU:
            if key in (KEY_ESCAPE, pygame.K_q):
                self._save_profile()
                return False
            if key == pygame.K_1:
                assert self.profile is not None
                self.level_cursor = self.profile.highest_level_completed + 1
                self._to(GameState.LEVEL_SELECT)
            elif key == pygame.K_2:
                self._to(GameState.CHARACTER_SELECT)
            elif key == pygame.K_l:
                # log out
                self._save_profile()
                self.profile = None
                self.player = None
                self.profiles_list = list_profiles()
                self._to(GameState.PROFILE_SELECT)
            return True

        if s == GameState.LEVEL_SELECT:
            assert self.profile is not None
            max_level = self.profile.highest_level_completed + 1
            if key == KEY_ESCAPE:
                self._to(GameState.MAIN_MENU)
            elif key in (pygame.K_UP, KEY_RIGHT, pygame.K_w, pygame.K_d):
                self.level_cursor = min(max_level, self.level_cursor + 1)  # toward newer (top)
            elif key in (pygame.K_DOWN, KEY_LEFT, pygame.K_s, pygame.K_a):
                self.level_cursor = max(1, self.level_cursor - 1)          # toward older (bottom)
            elif key in (KEY_FIRE, pygame.K_RETURN):
                self.start_level(self.level_cursor)
            return True

        if s == GameState.CHARACTER_SELECT:
            if key == KEY_ESCAPE:
                self._to(GameState.MAIN_MENU)
                return True
            self._handle_character_select_key(key)
            return True

        if s == GameState.LEVEL_PLAYING:
            if key == KEY_ESCAPE:
                self._to(GameState.MAIN_MENU)
            elif key == KEY_LEFT and self.player:
                self.player.move_left = True
            elif key == KEY_RIGHT and self.player:
                self.player.move_right = True
            return True

        if s == GameState.LEVEL_COMPLETE:
            if key == KEY_FIRE:
                assert self.profile is not None
                self.start_level(self.profile.highest_level_completed + 1)
            elif key == KEY_ESCAPE:
                self._to(GameState.MAIN_MENU)
            return True

        if s == GameState.GAME_OVER:
            if key in (KEY_FIRE, KEY_ESCAPE):
                self._to(GameState.MAIN_MENU)
            return True

        return True

    def _text_input(self, event, on_submit, on_back) -> bool:
        key = event.key
        if key == pygame.K_RETURN:
            on_submit()
        elif key == pygame.K_BACKSPACE:
            self.input_buffer = self.input_buffer[:-1]
        elif key == KEY_ESCAPE:
            self.input_buffer = ""
            self.login_error = ""
            self._to(on_back)
        elif event.unicode and event.unicode.isprintable() and len(self.input_buffer) < 24:
            self.input_buffer += event.unicode
        return True

    def _submit_login(self) -> None:
        try:
            profile = do_login(self.entry_username, self.input_buffer)
            self._finish_login(profile)
        except ValueError as e:
            self.login_error = str(e)
            self.input_buffer = ""

    def _submit_username(self) -> None:
        name = self.input_buffer.strip()
        if not name:
            self.login_error = "Username cannot be empty"
            return
        if profile_exists(name):
            self.login_error = "That username already exists"
            return
        self.entry_username = name
        self.input_buffer = ""
        self.login_error = ""
        self._to(GameState.CREATE_PASSWORD)

    def _submit_create(self) -> None:
        try:
            profile = create_profile(self.entry_username, self.input_buffer)
            self._finish_login(profile)
        except ValueError as e:
            self.login_error = str(e)
            self.input_buffer = ""

    def _handle_character_select_key(self, key: int) -> None:
        tier_keys = {
            pygame.K_1: C.Tier.SEASHELLS, pygame.K_2: C.Tier.SILVER,
            pygame.K_3: C.Tier.GOLD, pygame.K_4: C.Tier.BITCOIN,
            pygame.K_5: C.Tier.SATOSHI_LASER,
        }
        if key not in tier_keys:
            return
        tier = tier_keys[key]
        assert self.profile is not None and self.player is not None
        if tier in self.profile.get_unlocked_tiers():
            self.profile.select_tier(tier)
            self.player.selected_tier = tier
            self._save_profile()  # auto-save on currency selection
            self.show_message("Currency Saved", 1.5)
        else:
            cost = C.TIER_CONFIG[tier][1]
            prev = C.CURRENCY_NAME[C.PREV_TIER[tier]]
            self.show_message(f"Locked - unlock with {cost} {prev}", 2.0)

    # ─── continuous input ────────────────────────────────────────────────

    def process_continuous_input(self) -> None:
        if self.state != GameState.LEVEL_PLAYING or self.player is None:
            return
        keys = pygame.key.get_pressed()
        self.player.move_left = keys[KEY_LEFT]
        self.player.move_right = keys[KEY_RIGHT]
        if keys[KEY_FIRE]:
            shots = self.player.shoot()
            assert self.current_level is not None
            self.current_level.player_projectiles.extend(shots)

    # ─── update ──────────────────────────────────────────────────────────

    def update(self, dt: float) -> None:
        if self.message_timer > 0:
            self.message_timer -= dt
            if self.message_timer <= 0:
                self.message = ""
        if self.state == GameState.TITLE:
            self.title_elapsed += dt
        elif self.state == GameState.LEVEL_PLAYING:
            self._update_level(dt)

    def _roll_glow(self, level: int) -> bool:
        if level < C.POWERUP_MIN_LEVEL:
            return False
        return random.random() < C.POWERUP_GLOW_PROBABILITY

    def _denomination_for(self, level: int, etype: C.EnemyType) -> str:
        if etype != C.EnemyType.HYPERINFLATION_NOTE:
            return "$"
        scales = ["100", "1K", "1M", "1Q"]
        return scales[min(len(scales) - 1, (level - 1) // 5)]

    def _update_level(self, dt: float) -> None:
        assert self.current_level is not None and self.player is not None
        lvl = self.current_level
        self.player.update(dt, C.BASE_WIDTH)
        lvl.banker.update(dt, C.BASE_WIDTH)

        if lvl.banker.try_fire():
            etype = lvl.banker.pick_enemy_type()
            e = spawn_enemy(etype, x=lvl.banker.x, y=lvl.banker.y + 30,
                          orange_glow=self._roll_glow(lvl.level_number),
                          denomination=self._denomination_for(lvl.level_number, etype))
            lvl.enemies.append(e)
            lvl.enemies_remaining_to_spawn = max(0, lvl.enemies_remaining_to_spawn - 1)

        lvl.spawn_timer += dt
        if lvl.spawn_timer >= lvl.spawn_interval and lvl.enemies_remaining_to_spawn > 0:
            lvl.spawn_timer = 0
            etype = lvl.banker.pick_enemy_type()
            e = spawn_enemy(etype, x=random.uniform(40, C.BASE_WIDTH - 40), y=10,
                          orange_glow=self._roll_glow(lvl.level_number),
                          denomination=self._denomination_for(lvl.level_number, etype))
            lvl.enemies.append(e)
            lvl.enemies_remaining_to_spawn = max(0, lvl.enemies_remaining_to_spawn - 1)

        for proj in lvl.player_projectiles[:]:
            proj.update(dt)
            if proj.is_offscreen():
                lvl.player_projectiles.remove(proj)
        for enemy in lvl.enemies[:]:
            enemy.update(dt, self.player.x)
            if enemy.is_offscreen(C.BASE_HEIGHT):
                lvl.enemies.remove(enemy)

        self._handle_projectile_collisions()
        self._handle_player_enemy_collisions()

        if lvl.enemies_remaining_to_spawn == 0 and not lvl.enemies:
            self._complete_level()
        if self.player.lives <= 0:
            self._game_over()

    def _handle_projectile_collisions(self) -> None:
        assert self.current_level is not None and self.player is not None
        lvl = self.current_level
        for proj in lvl.player_projectiles[:]:
            proj_rect = pygame.Rect(int(proj.x) - 5, int(proj.y) - 8,
                                     sprites.PROJECTILE_W, sprites.PROJECTILE_H)
            for enemy in lvl.enemies[:]:
                if enemy.get_rect().colliderect(proj_rect):
                    killed = enemy.take_damage(self.player.damage_per_shot)
                    if enemy.orange_glow and killed:
                        self.player.activate_powerup()
                        self.show_message("ORANGE LASER!", 1.5)
                    if killed:
                        lvl.coins_earned += 1
                        self.player.add_run_coins(1)  # banked at level end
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
                alive = self.player.take_hit()
                if enemy in lvl.enemies:
                    lvl.enemies.remove(enemy)
                if not alive:
                    return

    def _complete_level(self) -> None:
        assert self.current_level is not None and self.profile is not None
        self.pending_unlock = self.player.bank_run(C.LEVEL_COMPLETE_BONUS_COINS)
        if self.pending_unlock is not None:
            self.show_message("Currency Unlocked", 1.8)
        if self.current_level.level_number > self.profile.highest_level_completed:
            self.profile.highest_level_completed = self.current_level.level_number
        self._save_profile()
        self._to(GameState.LEVEL_COMPLETE)

    def _game_over(self) -> None:
        self.pending_unlock = self.player.bank_run(0)
        self._save_profile()
        self._to(GameState.GAME_OVER)

    # ─── drawing ─────────────────────────────────────────────────────────

    def draw(self) -> None:
        self.screen.fill(C.BLACK)
        draw_fn = {
            GameState.TITLE: self._draw_title,
            GameState.PROFILE_SELECT: self._draw_profile_select,
            GameState.LOGIN_PASSWORD: self._draw_login_password,
            GameState.CREATE_USERNAME: self._draw_create_username,
            GameState.CREATE_PASSWORD: self._draw_create_password,
            GameState.MAIN_MENU: self._draw_main_menu,
            GameState.CHARACTER_SELECT: self._draw_character_select,
            GameState.LEVEL_SELECT: self._draw_level_select,
            GameState.LEVEL_PLAYING: self._draw_level,
            GameState.LEVEL_COMPLETE: self._draw_level_complete,
            GameState.GAME_OVER: self._draw_game_over,
        }.get(self.state)
        if draw_fn:
            draw_fn()
        if self.message:
            self._draw_toast(self.message)

    def _draw_toast(self, text: str) -> None:
        surf = self.font_med.render(text, True, C.BITCOIN_ORANGE)
        rect = surf.get_rect(center=(self.screen.get_width() // 2, 70))
        bg = pygame.Surface((rect.width + 24, rect.height + 12), pygame.SRCALPHA)
        bg.fill((0, 0, 0, 190))
        self.screen.blit(bg, (rect.x - 12, rect.y - 6))
        self.screen.blit(surf, rect)

    def _center(self, surf, y) -> None:
        self.screen.blit(surf, surf.get_rect(center=(self.screen.get_width() // 2, y)))

    def _draw_title(self) -> None:
        sw, sh = self.screen.get_size()
        self.screen.blit(sprites.background_surface(sw, sh, self.title_elapsed * 10), (0, 0))
        logo = sprites.title_logo()
        scale = min(1.0, (sw * 0.9) / logo.get_width())
        logo = pygame.transform.scale(logo, (int(logo.get_width() * scale), int(logo.get_height() * scale)))
        self.screen.blit(logo, logo.get_rect(center=(sw // 2, sh // 2 - 30)))
        if int(self.title_elapsed * 2) % 2 == 0:
            self._center(self.font_med.render("Press any key", True, C.WHITE), sh // 2 + 60)
        self._center(self.font_small.render("Crush the fiat. Stack the sound.", True, (180, 180, 180)), sh - 60)

    def _draw_profile_select(self) -> None:
        sw, sh = self.screen.get_size()
        self._center(self.font_big.render("Choose Player", True, C.BITCOIN_ORANGE), sh // 5)
        y = sh // 5 + 80
        if not self.profiles_list:
            self._center(self.font_small.render("No players yet.", True, (180, 180, 180)), y)
            y += 36
        for i, name in enumerate(self.profiles_list[:8]):
            self._center(self.font_med.render(f"[{i+1}] {name}", True, C.WHITE), y)
            y += 40
        y += 20
        self._center(self.font_med.render("[N] New player", True, C.GOLD_YELLOW), y)
        self._center(self.font_small.render("[Q] Quit", True, (160, 160, 160)), y + 40)

    def _draw_login_password(self) -> None:
        sw, sh = self.screen.get_size()
        self._center(self.font_big.render("Log In", True, C.BITCOIN_ORANGE), sh // 4)
        self._center(self.font_med.render(f"Player: {self.entry_username}", True, C.WHITE), sh // 2 - 50)
        masked = "*" * len(self.input_buffer)
        self._center(self.font_med.render(f"Password: {masked}_", True, C.WHITE), sh // 2)
        if self.login_error:
            self._center(self.font_small.render(self.login_error, True, (230, 90, 90)), sh // 2 + 40)
        self._center(self.font_small.render("Type password, [Enter] to log in, [Esc] back", True, (160, 160, 160)), sh - 60)

    def _draw_create_username(self) -> None:
        sw, sh = self.screen.get_size()
        self._center(self.font_big.render("New Player", True, C.BITCOIN_ORANGE), sh // 4)
        self._center(self.font_med.render(f"Username: {self.input_buffer}_", True, C.WHITE), sh // 2)
        if self.login_error:
            self._center(self.font_small.render(self.login_error, True, (230, 90, 90)), sh // 2 + 40)
        self._center(self.font_small.render("Type a username, [Enter] to continue, [Esc] back", True, (160, 160, 160)), sh - 60)

    def _draw_create_password(self) -> None:
        sw, sh = self.screen.get_size()
        self._center(self.font_big.render("New Player", True, C.BITCOIN_ORANGE), sh // 4)
        self._center(self.font_med.render(f"User: {self.entry_username}", True, C.WHITE), sh // 2 - 50)
        masked = "*" * len(self.input_buffer)
        self._center(self.font_med.render(f"Set password: {masked}_", True, C.WHITE), sh // 2)
        if self.login_error:
            self._center(self.font_small.render(self.login_error, True, (230, 90, 90)), sh // 2 + 40)
        self._center(self.font_small.render(f"Min {C.MIN_PASSWORD_LENGTH} chars. [Enter] to create, [Esc] back", True, (160, 160, 160)), sh - 60)

    def _draw_main_menu(self) -> None:
        sw, sh = self.screen.get_size()
        title = self.font_big.render("Cantillon Crush", True, C.BITCOIN_ORANGE)
        if title.get_width() > sw * 0.9:
            sc = (sw * 0.9) / title.get_width()
            title = pygame.transform.scale(title, (int(title.get_width() * sc), int(title.get_height() * sc)))
        self._center(title, sh // 4)
        assert self.profile is not None and self.player is not None
        cur = C.CURRENCY_NAME[self.player.permanent_tier]
        nxt = self.player.next_unlock_tier()
        if nxt is not None:
            prog = f"{self.player.balance}/{self.player.next_unlock_cost()} {cur} -> {C.CURRENCY_NAME[nxt]}"
        else:
            prog = "all currencies unlocked"
        info = f"Player: {self.profile.username}    Next level: {self.profile.highest_level_completed + 1}"
        self._center(self.font_small.render(info, True, C.WHITE), sh // 4 + 56)
        self._center(self.font_small.render(prog, True, C.GOLD_YELLOW), sh // 4 + 82)
        y = sh // 2
        for text in ("[1] Select Level", "[2] Currency", "[L] Log out", "[Q] Quit"):
            self._center(self.font_med.render(text, True, C.WHITE), y)
            y += 46
        self._center(self.font_small.render(f"Equipped: {C.CURRENCY_NAME[self.player.selected_tier]}", True, (200, 200, 100)), sh - 50)

    def _draw_level_select(self) -> None:
        sw, sh = self.screen.get_size()
        self._center(self.font_big.render("Select Level", True, C.BITCOIN_ORANGE), sh // 8)
        assert self.profile is not None
        max_level = self.profile.highest_level_completed + 1
        self._center(self.font_small.render(
            "Most recently unlocked at top.  [Up/Down] move  [Space] play  [Esc] back",
            True, (180, 180, 180)), sh // 8 + 44)

        # Vertical list, newest first; window scrolls to keep the cursor visible
        levels_desc = list(range(max_level, 0, -1))
        visible = 9
        idx = max_level - self.level_cursor  # position of cursor in descending list
        start = max(0, min(idx - visible // 2, max(0, len(levels_desc) - visible)))
        shown = levels_desc[start:start + visible]

        if start > 0:
            self._center(self.font_small.render("^ newer", True, (140, 140, 140)), sh // 8 + 80)
        y = sh // 8 + 110
        for n in shown:
            is_cursor = (n == self.level_cursor)
            is_newest = (n == max_level)
            label = f"Level {n}" + ("   (newest)" if is_newest else "")
            color = C.BITCOIN_ORANGE if is_cursor else (C.GOLD_YELLOW if is_newest else C.WHITE)
            surf = self.font_med.render(label, True, color)
            rect = surf.get_rect(center=(sw // 2, y))
            if is_cursor:
                pygame.draw.rect(self.screen, (70, 55, 20), (rect.x - 18, rect.y - 5, rect.width + 36, rect.height + 10))
                pygame.draw.rect(self.screen, C.BITCOIN_ORANGE, (rect.x - 18, rect.y - 5, rect.width + 36, rect.height + 10), 2)
            self.screen.blit(surf, rect)
            y += 42
        if start + visible < len(levels_desc):
            self._center(self.font_small.render("v older", True, (140, 140, 140)), y + 4)

    def _draw_character_select(self) -> None:
        sw, sh = self.screen.get_size()
        self._center(self.font_med.render("Character Select", True, C.BITCOIN_ORANGE), 36)
        assert self.profile is not None and self.player is not None
        unlocked = self.profile.get_unlocked_tiers()
        tiers = list(C.Tier)
        card_w = (sw - 80) // len(tiers)
        card_h = 150
        card_y = 80
        for i, tier in enumerate(tiers):
            x = 40 + i * card_w
            is_unlocked = tier in unlocked
            is_selected = tier == self.player.selected_tier
            border = C.BITCOIN_ORANGE if is_selected else (C.WHITE if is_unlocked else (90, 90, 90))
            pygame.draw.rect(self.screen, border, (x, card_y, card_w - 10, card_h), 2)
            ccx = x + (card_w - 10) // 2
            if is_unlocked:
                preview = pygame.transform.scale(sprites.player_sprite(tier), (64, 64))
                self.screen.blit(preview, preview.get_rect(center=(ccx, card_y + 50)))
                self.screen.blit(self.font_small.render(f"[{i+1}] {C.CURRENCY_NAME[tier]}", True, C.WHITE),
                                 self.font_small.render(f"[{i+1}] {C.CURRENCY_NAME[tier]}", True, C.WHITE).get_rect(center=(ccx, card_y + 110)))
            else:
                # LOCKED overlay — hide sprite + history
                lock = pygame.Surface((card_w - 12, card_h - 4), pygame.SRCALPHA)
                lock.fill((0, 0, 0, 200))
                self.screen.blit(lock, (x + 1, card_y + 2))
                locktxt = self.font_med.render("LOCKED", True, (200, 80, 80))
                self.screen.blit(locktxt, locktxt.get_rect(center=(ccx, card_y + 50)))
                cost = C.TIER_CONFIG[tier][1]
                prev = C.CURRENCY_NAME[C.PREV_TIER[tier]]
                self._wrap_text(f"Unlock {C.CURRENCY_NAME[tier]} with {cost} {prev}",
                               x + 6, card_y + 80, card_w - 22, (200, 200, 200), center_x=ccx)

        # History panel for the equipped (unlocked) tier only
        sel = self.player.selected_tier
        if sel in unlocked:
            h = TIER_HISTORY[sel]
            y = card_y + card_h + 24
            self.screen.blit(self.font_med.render(h.display_name, True, C.BITCOIN_ORANGE), (40, y))
            y += 34
            y = self._wrap_text(f"Began: {h.began}", 40, y, sw - 80, C.WHITE) + 8
            y = self._wrap_text(f"Status: {h.ended}", 40, y, sw - 80, C.WHITE) + 8
            y = self._wrap_text("Uses: " + "; ".join(h.uses[:3]), 40, y, sw - 80, (200, 220, 200)) + 8
            self._wrap_text("Limits: " + "; ".join(h.limits[:3]), 40, y, sw - 80, (220, 200, 200))
        self._center(self.font_small.render("Number = equip (unlocked only).  [Esc] back", True, (170, 170, 170)), sh - 24)

    def _wrap_text(self, text, x, y, max_width, color, center_x=None) -> int:
        words = text.split()
        line, line_y = "", y
        for w in words:
            test = (line + " " + w).strip()
            if self.font_small.render(test, True, color).get_width() > max_width and line:
                self._blit_line(line, x, line_y, color, center_x)
                line_y += 22
                line = w
            else:
                line = test
        if line:
            self._blit_line(line, x, line_y, color, center_x)
            line_y += 22
        return line_y

    def _blit_line(self, line, x, y, color, center_x) -> None:
        surf = self.font_small.render(line, True, color)
        if center_x is not None:
            self.screen.blit(surf, surf.get_rect(center=(center_x, y + 10)))
        else:
            self.screen.blit(surf, (x, y))

    def _draw_level(self) -> None:
        assert self.current_level is not None and self.player is not None
        sw, sh = self.screen.get_size()
        self.screen.blit(sprites.background_surface(sw, sh), (0, 0))
        lvl = self.current_level
        lvl.banker.draw(self.screen)
        if lvl.banker.current_speech:
            bubble = sprites.speech_bubble(lvl.banker.current_speech, self.font_small)
            bx = max(4, min(sw - bubble.get_width() - 4, int(lvl.banker.x) - bubble.get_width() // 4))
            by = max(4, int(lvl.banker.y) - sprites.BANKER_H // 2 - bubble.get_height() - 4)
            self.screen.blit(bubble, (bx, by))
        for e in lvl.enemies:
            e.draw(self.screen)
        for p in lvl.player_projectiles:
            spr = sprites.projectile_sprite(p.tier, p.is_powerup)
            self.screen.blit(spr, spr.get_rect(center=(int(p.x), int(p.y))))
        self.player.draw(self.screen)
        self._draw_hud()

    def _draw_hud(self) -> None:
        assert self.current_level is not None and self.player is not None
        lvl = self.current_level
        sw, _ = self.screen.get_size()
        heart = sprites.heart_sprite()
        for i in range(self.player.lives):
            self.screen.blit(heart, (10 + i * 22, 10))
        # Currency progress toward next unlock
        cur = C.CURRENCY_NAME[self.player.permanent_tier]
        nxt = self.player.next_unlock_tier()
        if nxt is not None:
            total = self.player.balance + self.player.run_coins
            prog = f"{cur}: {total}/{self.player.next_unlock_cost()} -> {C.CURRENCY_NAME[nxt]}"
        else:
            prog = f"{cur} (max tier)"
        ps = self.font_small.render(prog, True, C.GOLD_YELLOW)
        self.screen.blit(ps, (sw // 2 - ps.get_width() // 2, 10))
        lvls = self.font_small.render(f"Level {lvl.level_number}", True, (180, 180, 180))
        self.screen.blit(lvls, (sw - lvls.get_width() - 10, 10))
        eq = self.font_small.render(f"Firing: {C.CURRENCY_NAME[self.player.selected_tier]}", True, (200, 200, 100))
        self.screen.blit(eq, (10, 34))
        if self.player.powerup_active:
            pu = self.font_small.render(f"ORANGE LASER {self.player.powerup_time_remaining:.1f}s", True, C.BITCOIN_ORANGE)
            self.screen.blit(pu, (sw // 2 - pu.get_width() // 2, 34))

    def _draw_level_complete(self) -> None:
        sw, sh = self.screen.get_size()
        self._center(self.font_big.render("LEVEL COMPLETE", True, C.BITCOIN_ORANGE), sh // 2 - 90)
        assert self.current_level is not None and self.player is not None
        cur = C.CURRENCY_NAME[self.player.permanent_tier]
        self._center(self.font_med.render(f"Earned {self.current_level.coins_earned} {cur}", True, C.WHITE), sh // 2 - 30)
        if self.pending_unlock is not None:
            self._center(self.font_med.render(f"UNLOCKED: {C.CURRENCY_NAME[self.pending_unlock]}!", True, C.GOLD_YELLOW), sh // 2 + 10)
        else:
            nxt = self.player.next_unlock_tier()
            if nxt is not None:
                self._center(self.font_small.render(
                    f"{self.player.balance}/{self.player.next_unlock_cost()} {cur} toward {C.CURRENCY_NAME[nxt]}",
                    True, (200, 200, 120)), sh // 2 + 12)
        self._center(self.font_small.render("[Space] next level   [Esc] menu", True, (180, 180, 180)), sh // 2 + 70)

    def _draw_game_over(self) -> None:
        sw, sh = self.screen.get_size()
        self._center(self.font_big.render("GAME OVER", True, (220, 60, 60)), sh // 2 - 40)
        self._center(self.font_small.render("[Space] back to menu", True, (180, 180, 180)), sh // 2 + 40)
