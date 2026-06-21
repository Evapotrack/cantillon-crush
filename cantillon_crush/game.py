"""Main game loop + state machine.

Flow:
  TITLE -> PROFILE_SELECT -> (LOGIN_PASSWORD | CREATE_USERNAME -> CREATE_PASSWORD)
        -> MAIN_MENU
  MAIN_MENU -> CHARACTER_SELECT -> MAIN_MENU
  MAIN_MENU -> LEVEL_PLAYING -> (LEVEL_COMPLETE | GAME_OVER) -> MAIN_MENU
  MAIN_MENU -> quit
"""

from __future__ import annotations

import math
import random
from dataclasses import dataclass, field
from enum import Enum

import pygame

from cantillon_crush import __version__
from cantillon_crush import constants as C
from cantillon_crush import audio
from cantillon_crush import sprites
from cantillon_crush.bankers import Banker
from cantillon_crush.enemies import Asteroid, KardashevAlien, UFO, spawn_enemy
from cantillon_crush.input import KEY_ESCAPE, KEY_FIRE, KEY_LEFT, KEY_RIGHT
from cantillon_crush.levels import get_level
from cantillon_crush.milestones import MilestoneState, milestone_info, newly_met
from cantillon_crush.player import AttachmentSpark, Player
from cantillon_crush.profile import (
    Profile, create_profile, list_profiles, login as do_login, profile_exists,
)


class GameState(Enum):
    TITLE = "title"
    PROFILE_SELECT = "profile_select"
    LOGIN_PASSWORD = "login_password"
    CREATE_USERNAME = "create_username"
    CREATE_PASSWORD = "create_password"
    MAIN_MENU = "main_menu"
    CHARACTER_SELECT = "character_select"
    SKIN_SELECT = "skin_select"
    ATTACHMENT_SELECT = "attachment_select"
    LEVEL_SELECT = "level_select"
    MILESTONES = "milestones"
    INFO = "info"
    LEVEL_PLAYING = "level_playing"
    LEVEL_COMPLETE = "level_complete"
    GAME_OVER = "game_over"


ENEMY_SPAWN_INTERVAL_BASE = 1.4


@dataclass
class KillParticle:
    """Tiny single-pixel spark spawned at an enemy death point.

    Pure pixel-art: a small rect of `color` that drifts in `(vx, vy)` and
    fades out over `life` seconds (no anti-aliasing, no per-particle
    surface allocation — drawn each frame with a single screen.fill on a
    pygame.Rect). v0.13.89 minor visual polish.
    """
    x: float
    y: float
    vx: float
    vy: float
    color: tuple
    life: float = 0.30          # seconds remaining
    size: int = 2

    def update(self, dt: float) -> None:
        self.x += self.vx * dt
        self.y += self.vy * dt
        self.vy += 120 * dt      # slight gravity so sparks arc down
        self.life -= dt

    @property
    def alive(self) -> bool:
        return self.life > 0


@dataclass
class MuzzleFlash:
    """One-shot ~2-frame white glow at projectile spawn point. Drawn as a
    handful of stacked pixel rects so it stays inside the retro aesthetic.
    """
    x: float
    y: float
    life: float = 0.08           # seconds remaining (~5 frames @60fps)
    color: tuple = (255, 240, 180)

    def update(self, dt: float) -> None:
        self.life -= dt

    @property
    def alive(self) -> bool:
        return self.life > 0


# One-line historical taglines shown under the focused card on the Currency
# screen. Kept short so they don't crowd the cards.
_TIER_TAGLINE = {
    C.Tier.SEASHELLS:     "Cowrie shells — first non-state currency (~1200 BCE)",
    C.Tier.SILVER:        "Silver — Sumerian standard (~3000 BCE); Lydian coinage 600 BCE",
    C.Tier.GOLD:          "Gold — Egyptian shekels (~1500 BCE); Lydian coinage 600 BCE",
    C.Tier.BITCOIN:       "Bitcoin — Genesis Block, January 3, 2009",
    C.Tier.SATOSHI_LASER: "Laser Eyes — Feb 2021 #LaserRayUntil100k meme",
}


@dataclass
class Level:
    level_number: int
    banker: Banker                                    # primary banker
    extra_bankers: list = field(default_factory=list)  # secret level adds 2 more
    theme_name: str = ""
    theme_key: str = ""
    enemies: list = field(default_factory=list)
    player_projectiles: list = field(default_factory=list)
    sparks: list = field(default_factory=list)  # active AttachmentSpark instances
    # v0.13.89: minor visual polish — short-lived pixel particles spawned
    # on enemy death + one-frame muzzle glows on player fire. Pure cosmetic;
    # never read by gameplay logic.
    kill_particles: list = field(default_factory=list)
    muzzle_flashes: list = field(default_factory=list)
    energy_earned: int = 0
    spawn_timer: float = 0.0
    spawn_interval: float = ENEMY_SPAWN_INTERVAL_BASE
    enemies_remaining_to_spawn: int = 20
    powerup_prob_mult: float = 1.0
    quantum_prob_mult: float = 1.0
    is_secret: bool = False
    # World events: asteroid + UFO entities currently on screen, with
    # independent cooldown timers. Negative cooldowns block firing until
    # they tick up to 0 (start-of-level grace period).
    world_events: list = field(default_factory=list)
    asteroid_cd: float = -10.0
    ufo_cd: float = -10.0

    def all_bankers(self):
        yield self.banker
        for b in self.extra_bankers:
            yield b


class GameEngine:
    def __init__(self, screen: pygame.Surface) -> None:
        self.screen = screen
        self.clock = pygame.time.Clock()
        self.state = GameState.TITLE
        self.profile: Profile | None = None
        self.player: Player | None = None
        self.current_level: Level | None = None
        self.pending_milestones: list = []
        self.skin_cursor: int = 0
        self.attachment_cursor: int = 0
        # Character Select tier cursor + a flag for the unlock-confirmation
        # overlay (Y/N) added 2026-06-17 (v0.13.3).
        self.tier_cursor: int = 0
        self.pending_unlock_confirm: bool = False
        # Milestones cursor for arrow-key navigation (v0.13.4).
        self.milestone_cursor: int = 0
        # Quantum-bomb purple-flash timer (drawn over the play field for
        # the duration; ticks down each frame). User request v0.13.4.
        self._quantum_flash: float = 0.0
        # Player-damage red-flash timer (v0.13.89): brief full-screen red
        # tint when the player takes a hit, peaking at the start and
        # fading out over PLAYER_HIT_FLASH_SEC. Drawn after gameplay but
        # under the HUD so health/score stay readable.
        self._player_hit_flash: float = 0.0
        # Global music mute (toggled by [M] or bottom-right click).
        # Persists in profile.settings; restored on _init_player_from_profile.
        self.muted: bool = False
        self._mute_btn_rect: pygame.Rect | None = None
        # Global back button (top-left), drawn on every screen that has a
        # natural "previous" state. Click = same as pressing Esc.
        self._back_btn_rect: pygame.Rect | None = None
        # Ambient Stink'n branding: tiny candle sprites + logo float
        # across the background of every screen, very rarely (~1 every
        # 8 seconds) and at low alpha so gameplay isn't disrupted.
        # Each entry is a dict {x, y, vx, bob_phase, sprite}.
        self._floating_stinkn: list[dict] = []
        self.title_elapsed: float = 0.0
        self.milestones_elapsed: float = 0.0
        # Toast queue — milestones can stack three deep when one run satisfies
        # several at once; each pops in turn for `duration` seconds.
        self.toast_queue: list[tuple[str, float, tuple[int, int, int]]] = []
        self.message: str = ""
        self.message_timer: float = 0.0
        self.message_color: tuple[int, int, int] = C.BITCOIN_ORANGE
        # Login flow state
        self.profiles_list: list[str] = []
        self.entry_username: str = ""
        self.input_buffer: str = ""
        self.login_error: str = ""
        self.level_cursor: int = 1
        # Fonts
        # Larger fonts (bumped 2026-06-17 for laptop-screen readability).
        # v0.13.13: bumped another 5% per user request.
        # v0.13.87: all three fonts bumped ~5% per user request
        # (23→24, 34→36, 59→62). Field Guide / Level Select margins all
        # absorb the width growth; Level Select labels have scale-to-fit.
        self.font_small = pygame.font.SysFont("Courier", 24)
        self.font_med = pygame.font.SysFont("Courier", 36, bold=True)
        self.font_big = pygame.font.SysFont("Courier", 62, bold=True)
        # Countdown from when LEVEL_PLAYING is entered until the gameplay
        # track starts (gives a moment of silence as the level "lands").
        self._gameplay_music_delay: float = 0.0
        # Accumulated time inside the current level (drives the parallax
        # starfield background so it scrolls smoothly during gameplay).
        self._level_elapsed: float = 0.0
        # Start the menu theme on the title screen.
        audio.play_menu_music()

    # ─── helpers ─────────────────────────────────────────────────────────

    def _to(self, s: GameState) -> None:
        self.state = s
        # Music routing v0.13.58: gameplay tracks stream continuously
        # through LEVEL_COMPLETE / GAME_OVER and into the next level if
        # it shares the same audio file (e.g. L11 -> L12 both on
        # gameplay_bitcoin). The pygame mixer is started with loops=-1
        # in audio.play_gameplay_music, so if the song hits its end
        # during a LEVEL_COMPLETE pause it loops back to the start
        # automatically — no manual restart needed.
        if s == GameState.LEVEL_PLAYING and self.current_level is not None:
            target = audio._gameplay_track_for(self.current_level.level_number)
            if audio.current_track() == target:
                # Same audio file as the previous level — keep streaming
                # (no stop + 1.5s delay, since that gap only mattered for
                # cutting from the menu theme).
                self._gameplay_music_delay = 0.0
            else:
                # Different track (tier changed): stop the current track,
                # delay 1.5s, then start the new one.
                audio.stop_music()
                self._gameplay_music_delay = 1.5
        elif s in (GameState.LEVEL_COMPLETE, GameState.GAME_OVER):
            # Leave the gameplay track playing through the result screen.
            # If the song loops mid-screen, that's fine — pygame handles
            # the wrap-around for loops=-1 tracks.
            self._gameplay_music_delay = 0.0
        else:
            self._gameplay_music_delay = 0.0
            audio.play_menu_music()

    def show_message(self, text: str, duration: float = 2.0,
                     color: tuple[int, int, int] = C.BITCOIN_ORANGE) -> None:
        """Show a toast immediately, replacing any active one."""
        self.message = text
        self.message_timer = duration
        self.message_color = color

    def queue_message(self, text: str, duration: float = 2.0,
                      color: tuple[int, int, int] = C.BITCOIN_ORANGE) -> None:
        """Append a toast to the queue (drains one at a time as each expires)."""
        if not self.message:
            self.show_message(text, duration, color)
            return
        # Cap queue depth so a cascading milestone unlock doesn't lock the
        # UI for 20+ seconds of forced toasts (closes code-review #11).
        # Dedupe consecutive identical messages, then drop oldest beyond cap.
        if self.toast_queue and self.toast_queue[-1][0] == text:
            return
        self.toast_queue.append((text, duration, color))
        while len(self.toast_queue) > 4:
            self.toast_queue.pop(0)

    def _init_player_from_profile(self) -> None:
        assert self.profile is not None
        self.player = Player()
        self.player.energy_current = self.profile.energy_current
        self.player.energy_lifetime = self.profile.energy_lifetime
        self.player.owned_skins = list(self.profile.owned_skins)
        self.player.skin = self.profile.selected_skin
        # Restore mute preference from the profile (defaults to False).
        self.muted = bool(self.profile.settings.get("muted", False))
        audio.set_muted(self.muted)
        self.player.owned_attachments = list(self.profile.owned_attachments)
        self.player.attachment = self.profile.selected_attachment
        for tier in C.Tier:
            if tier.value == self.profile.permanent_tier:
                self.player.permanent_tier = tier
            if tier.value == self.profile.selected_tier:
                self.player.selected_tier = tier
        self.player.stinkn_ammo_selected = bool(
            getattr(self.profile, "stinkn_ammo_selected", False))

    def _save_profile(self) -> None:
        if self.profile is None or self.player is None:
            return
        # Guest profile is ephemeral — sync to in-memory state but never write
        # to disk. Wipes when the user quits/closes the app/logs out.
        if getattr(self.profile, "is_guest", False):
            self.profile.energy_current = self.player.energy_current
            self.profile.energy_lifetime = self.player.energy_lifetime
            self.profile.owned_skins = list(self.player.owned_skins)
            self.profile.selected_skin = self.player.skin
            self.profile.owned_attachments = list(self.player.owned_attachments)
            self.profile.selected_attachment = self.player.attachment
            self.profile.permanent_tier = self.player.permanent_tier.value
            self.profile.selected_tier = self.player.selected_tier.value
            self.profile.stinkn_ammo_selected = self.player.stinkn_ammo_selected
            self.profile.settings["muted"] = self.muted
            return
        self.profile.energy_current = self.player.energy_current
        self.profile.energy_lifetime = self.player.energy_lifetime
        self.profile.owned_skins = list(self.player.owned_skins)
        self.profile.selected_skin = self.player.skin
        self.profile.owned_attachments = list(self.player.owned_attachments)
        self.profile.selected_attachment = self.player.attachment
        self.profile.permanent_tier = self.player.permanent_tier.value
        self.profile.selected_tier = self.player.selected_tier.value
        self.profile.stinkn_ammo_selected = self.player.stinkn_ammo_selected
        self.profile.settings["muted"] = self.muted
        self.profile.save()

    def _toggle_mute(self) -> None:
        """Flip music mute state, persist it, and apply via the audio layer."""
        self.muted = not self.muted
        audio.set_muted(self.muted)
        if self.profile is not None:
            self.profile.settings["muted"] = self.muted
            # Best-effort save; Guest profile is in-memory only.
            try:
                self._save_profile()
            except Exception:
                pass
        self.show_message("Music: muted" if self.muted else "Music: on", 1.2)

    def _milestone_state(self) -> MilestoneState:
        assert self.player is not None and self.profile is not None
        return MilestoneState(
            permanent_tier=self.player.permanent_tier,
            owned_skins=frozenset(self.player.owned_skins),
            owned_attachments=frozenset(self.player.owned_attachments),
            energy_lifetime=self.player.energy_lifetime,
            highest_level_completed=self.profile.highest_level_completed,
            secret_completed=bool(self.profile.settings.get("secret_completed", False)),
        )

    def _check_milestones(self) -> None:
        """Detect newly-met milestones and queue a toast per strain candle.

        Side effect: Jekyll Survivor auto-grants the secret 13th skin
        (Stink'n Candle).
        """
        if self.profile is None or self.player is None:
            return
        already = set(self.profile.milestones_met)
        new = newly_met(self._milestone_state(), already)
        for key in new:
            self.profile.milestones_met.append(key)
            title, _desc, _strain = milestone_info(key)
            self.queue_message(f"Milestone: {title}", 2.4, C.STINKN_YELLOW)
            if key == "jekyll_survivor" and C.SECRET_SKIN_KEY not in self.player.owned_skins:
                self.player.owned_skins.append(C.SECRET_SKIN_KEY)
                self.queue_message(
                    f"Secret Skin Unlocked: {C.SECRET_SKIN_NAME}",
                    2.4, C.STINKN_YELLOW)
        if new:
            self._save_profile()

    def _finish_login(self, profile: Profile) -> None:
        self.profile = profile
        self._init_player_from_profile()
        self.input_buffer = ""
        self.login_error = ""
        self._to(GameState.MAIN_MENU)

    def _finish_guest_login(self) -> None:
        """Create an ephemeral in-memory Guest profile that never touches disk."""
        guest = Profile(username="Guest", password_hash="")
        guest.is_guest = True
        self.profile = guest
        self._init_player_from_profile()
        self.input_buffer = ""
        self.login_error = ""
        self._to(GameState.MAIN_MENU)

    # ─── level setup ─────────────────────────────────────────────────────

    def start_level(self, level_number: int) -> None:
        assert self.player is not None
        is_secret = (level_number == C.SECRET_LEVEL_NUMBER)
        if is_secret:
            theme_name, theme_key = C.SECRET_LEVEL_NAME, C.SECRET_LEVEL_EMBLEM
            # Three Jekyll-attendee bankers shuffling across the screen.
            archetypes = list(C.SECRET_LEVEL_BANKERS)
            xs = [C.BASE_WIDTH * (i + 1) / (len(archetypes) + 1)
                  for i in range(len(archetypes))]
            bankers = []
            for a, bx in zip(archetypes, xs):
                b = Banker(archetype=a, x=bx)
                b.level_difficulty_multiplier = (
                    1.0 + 0.05 * (C.FINAL_LEVEL - 1)) * C.GLOBAL_DIFFICULTY_MULT
                bankers.append(b)
            # v0.13.17: previous 488-enemy / 0.30s tick still cleared too
            # easily on Laser+Pirate Sword. Bumped to ~610 enemies on a
            # 0.22s tick with SECRET_LEVEL_ENEMY_HP_MULT also bumped to 3.5x
            # — Jekyll is now a war of attrition, not a clear-the-screen run.
            spawn_interval = 0.22 / C.GLOBAL_DIFFICULTY_MULT
            enemies_to_spawn = int(250 + C.FINAL_LEVEL * 20)
            self.current_level = Level(
                level_number=level_number, banker=bankers[0],
                extra_bankers=bankers[1:],
                theme_name=theme_name, theme_key=theme_key,
                spawn_interval=spawn_interval,
                enemies_remaining_to_spawn=enemies_to_spawn,
                powerup_prob_mult=C.SECRET_POWERUP_PROBABILITY_MULT,
                quantum_prob_mult=C.SECRET_QUANTUM_PROBABILITY_MULT,
                is_secret=True,
            )
        else:
            lc = get_level(level_number)
            theme_name, theme_key = C.level_theme(level_number)
            archetype = lc.banker_archetype
            if theme_key in C.MODERN_BANKER_KEYS:
                archetype = C.BankerArchetype.TECH_CBDC
            banker = Banker(archetype=archetype, x=C.BASE_WIDTH / 2)
            # v0.13.24 mid-playthrough tuning: small bump to length + curve.
            # Banker growth 0.08 -> 0.09/level (~5-7% harder mid-game).
            # Enemy count 50+8L -> 55+9L (~10% longer per level).
            in_laser_block = level_number in C.LASER_BLOCK_LEVELS
            # v0.13.62: banker growth 0.12 -> 0.13/level. L10 banker mult
            # 3.22 -> 3.36 (small additional press on top of HP curve).
            base_banker_mult = (1.0 + 0.13 * (level_number - 1)) * C.GLOBAL_DIFFICULTY_MULT
            # v0.13.56: Laser-block bonuses now graduated per-level via the
            # LASER_BLOCK_TUNING dict so L15 isn't a brick wall.
            base_banker_mult *= C.laser_block_setting(level_number, "banker_mult", 1.0)
            banker.level_difficulty_multiplier = base_banker_mult
            # v0.13.63: floor 0.28 -> 0.22s so L10+ actually arrives at
            # ~4.5 enemies/sec — fast enough to outpace Silver+Cannabis
            # clear rate.
            floor = C.laser_block_setting(level_number, "spawn_floor", 0.22)
            spawn_interval = max(
                floor, (ENEMY_SPAWN_INTERVAL_BASE - (level_number - 1) * 0.13)
                / C.GLOBAL_DIFFICULTY_MULT)
            # v0.13.61: bumped 75+12L -> 80+13L after L8 still too easy
            # on Silver + Cannabis. L8: 171 -> 184 (+8%), L17: 279 -> 301.
            enemies_to_spawn = int(80 + level_number * 13)
            # v0.13.70: per-level multiplier softens specific problem
            # levels identified in the data (L4 wall, L11 CBDC intro).
            override = C.LEVEL_COUNT_OVERRIDES.get(level_number, 1.0)
            enemies_to_spawn = int(enemies_to_spawn * override)
            enemies_to_spawn = int(enemies_to_spawn
                                    * C.laser_block_setting(level_number, "count_mult", 1.0))
            # Kardashev bonus level (L18): roughly double the spawn density
            # and count of L17. Combined with KARDASHEV_LEVEL_ENEMY_HP_MULT
            # this gives the alien chaff real teeth against Laser+Pirate
            # Sword loadouts (v0.13.17).
            if level_number == C.BONUS_LEVEL_NUMBER:
                spawn_interval = 0.30 / C.GLOBAL_DIFFICULTY_MULT
                enemies_to_spawn = int(100 + level_number * 16)
            self.current_level = Level(
                level_number=level_number, banker=banker,
                theme_name=theme_name, theme_key=theme_key,
                spawn_interval=spawn_interval,
                enemies_remaining_to_spawn=enemies_to_spawn,
            )
        self.player.x = C.BASE_WIDTH / 2
        self.player.y = C.BASE_HEIGHT - 60
        self.player.run_energy = 0
        self.player.move_left = self.player.move_right = False
        # Laser-block (L15-L17) per-level clamps on pierce + lives + invuln,
        # graduated via LASER_BLOCK_TUNING so L15 starts gentle and L17 is
        # the brutal final fight (v0.13.56).
        if level_number in C.LASER_BLOCK_LEVELS:
            self.player.lives = C.laser_block_setting(
                level_number, "lives", C.PLAYER_START_LIVES)
            self.player.max_laser_pierce = C.laser_block_setting(
                level_number, "pierce", C.LASER_PIERCE_MAX)
            self.player.invuln_after_hit = C.laser_block_setting(
                level_number, "invuln", C.PLAYER_INVULN_AFTER_HIT)
        else:
            self.player.lives = C.PLAYER_START_LIVES
            self.player.max_laser_pierce = C.LASER_PIERCE_MAX
            self.player.invuln_after_hit = C.PLAYER_INVULN_AFTER_HIT
        self._level_elapsed = 0.0
        self.player.powerup_active = False
        # Metrics: count the run start (v0.13.65). One per attempt — the
        # totals.runs counter is the denominator for kills/run, deaths/run
        # success rate, etc.
        if self.profile is not None:
            self.profile.record_run_started()
        self._save_profile()  # auto-save when a level is selected/started
        self.show_message(f"Level {level_number}: {theme_name}", 2.2)
        self._to(GameState.LEVEL_PLAYING)

    # ─── events ──────────────────────────────────────────────────────────

    def handle_event(self, event: pygame.event.Event) -> bool:
        if event.type == pygame.QUIT:
            self._save_profile()
            return False
        if event.type == pygame.MOUSEBUTTONDOWN:
            # Click the mute button (bottom-right of every screen) first —
            # higher priority than any state-specific click handler.
            if (self._mute_btn_rect is not None
                    and self._mute_btn_rect.collidepoint(event.pos)):
                self._toggle_mute()
                return True
            # Click the back button (top-left of every screen with a
            # natural previous state). Synthesizes an Esc keypress so the
            # existing per-state handlers fire — no parallel routing table
            # to keep in sync.
            if (self._back_btn_rect is not None
                    and self._back_btn_rect.collidepoint(event.pos)):
                synthetic = pygame.event.Event(
                    pygame.KEYDOWN, {"key": KEY_ESCAPE,
                                      "mod": 0, "unicode": "",
                                      "scancode": 0})
                return self._handle_keydown(synthetic)
            # Click to proceed past the title screen.
            if self.state == GameState.TITLE:
                self.profiles_list = list_profiles()
                self._to(GameState.PROFILE_SELECT)
                return True
            # Click a tier card on the Currency screen to focus it. Second
            # click on the focused card acts on it (equip/unlock).
            if self.state == GameState.CHARACTER_SELECT:
                rects = getattr(self, "_tier_card_rects", [])
                for i, rect in enumerate(rects):
                    if rect.collidepoint(event.pos):
                        if self.tier_cursor == i:
                            self._act_on_tier_cursor()
                        else:
                            self.tier_cursor = i
                        break
            # Click a milestone card to view its description (v0.13.35).
            if self.state == GameState.MILESTONES:
                rects = getattr(self, "_milestone_card_rects", [])
                for i, rect in enumerate(rects):
                    if rect.collidepoint(event.pos):
                        self.milestone_cursor = i
                        break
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

        # Global music mute toggle — works on every screen including
        # gameplay. Bound to M so it doesn't collide with movement (A/D)
        # or fire (Space).
        if key == pygame.K_m:
            self._toggle_mute()
            return True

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
            if key == pygame.K_g:
                # Guest: ephemeral in-memory profile, no password, never saved.
                # Wipes on quit/close/log-out (no JSON file is ever written).
                self._finish_guest_login()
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
                assert self.profile is not None and self.player is not None
                self.level_cursor = min(
                    C.highest_unlocked_level(
                        self.profile.highest_level_completed,
                        all_skins_owned=self.profile.all_main_skins_owned()),
                    max(1, self.profile.highest_level_completed + 1))
                self._to(GameState.LEVEL_SELECT)
            elif key == pygame.K_2:
                # Default the cursor to the currently-equipped tier (or the
                # Stink'n Purple card when that special ammo is active).
                tiers = list(C.Tier)
                if C.SECRET_SKIN_KEY in self.player.owned_skins:
                    tiers.append(C.STINKN_AMMO_KEY)
                if self.player.stinkn_ammo_selected and \
                        C.STINKN_AMMO_KEY in tiers:
                    self.tier_cursor = tiers.index(C.STINKN_AMMO_KEY)
                else:
                    self.tier_cursor = tiers.index(self.player.selected_tier)
                self.pending_unlock_confirm = False
                self._to(GameState.CHARACTER_SELECT)
            elif key == pygame.K_3:
                self.attachment_cursor = 0
                self._to(GameState.ATTACHMENT_SELECT)
            elif key == pygame.K_4:
                self._to(GameState.SKIN_SELECT)
            elif key == pygame.K_5:
                self._to(GameState.MILESTONES)
            elif key == pygame.K_6:
                self._to(GameState.INFO)
            elif key == pygame.K_l:
                # log out
                self._save_profile()
                self.profile = None
                self.player = None
                self.profiles_list = list_profiles()
                self._to(GameState.PROFILE_SELECT)
            return True

        if s == GameState.LEVEL_SELECT:
            assert self.profile is not None and self.player is not None
            max_level = C.highest_unlocked_level(
                self.profile.highest_level_completed,
                all_skins_owned=self.profile.all_main_skins_owned())
            from cantillon_crush.milestones import triple_crown_met as _tc
            # Secret level appears once it's been unlocked (Triple Crown) OR
            # purchased (Jekyll Survivor buyout flips secret_completed).
            secret_open = (_tc(self._milestone_state()) or
                           bool(self.profile.settings.get("secret_completed", False)))
            # The level list, ascending (oldest -> newest -> secret if any).
            choices = list(range(1, max_level + 1))
            if secret_open:
                choices.append(C.SECRET_LEVEL_NUMBER)
            if key == KEY_ESCAPE:
                self._to(GameState.MAIN_MENU)
            elif key in (pygame.K_UP, KEY_RIGHT, pygame.K_w, pygame.K_d):
                # toward newer (top of list)
                i = choices.index(self.level_cursor) if self.level_cursor in choices else len(choices) - 1
                self.level_cursor = choices[min(len(choices) - 1, i + 1)]
            elif key in (pygame.K_DOWN, KEY_LEFT, pygame.K_s, pygame.K_a):
                # toward older (bottom)
                i = choices.index(self.level_cursor) if self.level_cursor in choices else 0
                self.level_cursor = choices[max(0, i - 1)]
            elif key in (KEY_FIRE, pygame.K_RETURN):
                self.start_level(self.level_cursor)
            return True

        if s == GameState.MILESTONES:
            if key == KEY_ESCAPE:
                self._to(GameState.MAIN_MENU)
            elif key == pygame.K_b:
                self._buy_jekyll_survivor()
            elif key in (pygame.K_LEFT, pygame.K_a):
                self.milestone_cursor = max(0, self.milestone_cursor - 1)
            elif key in (pygame.K_RIGHT, pygame.K_d):
                self.milestone_cursor = min(
                    len(C.MILESTONES) - 1, self.milestone_cursor + 1)
            elif key in (pygame.K_UP, pygame.K_w):
                self.milestone_cursor = max(0, self.milestone_cursor - 4)
            elif key in (pygame.K_DOWN, pygame.K_s):
                self.milestone_cursor = min(
                    len(C.MILESTONES) - 1, self.milestone_cursor + 4)
            return True

        if s == GameState.SKIN_SELECT:
            self._handle_skin_select_key(key)
            return True

        if s == GameState.ATTACHMENT_SELECT:
            self._handle_attachment_select_key(key)
            return True

        if s == GameState.INFO:
            self._to(GameState.MAIN_MENU)  # any key returns
            return True

        if s == GameState.CHARACTER_SELECT:
            # Esc cancels a pending confirmation; only backs out of the
            # screen entirely when no confirmation is open.
            if key == KEY_ESCAPE and not self.pending_unlock_confirm:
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
                assert self.profile is not None and self.player is not None
                nxt_level = self.profile.highest_level_completed + 1
                if nxt_level <= C.highest_unlocked_level(
                        self.profile.highest_level_completed,
                        all_skins_owned=self.profile.all_main_skins_owned()):
                    self.start_level(nxt_level)
                else:
                    # Out of unlocked levels — back to menu so player can spend Energy.
                    self._to(GameState.MAIN_MENU)
            elif key == KEY_ESCAPE:
                self._to(GameState.MAIN_MENU)
            return True

        if s == GameState.GAME_OVER:
            # [Space] retries the same level (v0.13.57). Falls back to
            # menu if there's no level on file (defensive — shouldn't
            # happen since current_level is only cleared by start_level).
            if key == KEY_FIRE:
                if self.current_level is not None:
                    self.start_level(self.current_level.level_number)
                else:
                    self._to(GameState.MAIN_MENU)
            elif key == KEY_ESCAPE:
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

    SKIN_COLS = 4

    def _handle_skin_select_key(self, key: int) -> None:
        assert self.profile is not None and self.player is not None
        n = len(C.SKINS) + 1   # +1 for the secret Stink'n Candle card
        if key == KEY_ESCAPE:
            self._to(GameState.MAIN_MENU)
            return
        if key in (KEY_LEFT, pygame.K_a):
            self.skin_cursor = (self.skin_cursor - 1) % n
        elif key in (KEY_RIGHT, pygame.K_d):
            self.skin_cursor = (self.skin_cursor + 1) % n
        elif key == pygame.K_UP:
            self.skin_cursor = (self.skin_cursor - self.SKIN_COLS) % n
        elif key == pygame.K_DOWN:
            self.skin_cursor = (self.skin_cursor + self.SKIN_COLS) % n
        elif key == pygame.K_BACKSPACE:
            # revert to default (tier sprite)
            self.player.skin = ""
            self.profile.selected_skin = ""
            self._save_profile()
            self.show_message("Default skin", 1.2)
        elif key in (KEY_FIRE, pygame.K_RETURN):
            # Cursor 0..len(SKINS)-1 = main wardrobe; len(SKINS) = secret card.
            if self.skin_cursor == len(C.SKINS):
                self._handle_secret_skin_action()
                return
            skin_key = C.SKIN_KEYS[self.skin_cursor]
            if skin_key in self.player.owned_skins:
                self.player.skin = skin_key
                self.profile.selected_skin = skin_key
                self._save_profile()
                self.show_message("Skin Saved", 1.5)
            elif self.player.can_buy_skin(skin_key):
                self.player.buy_skin(skin_key)
                self._save_profile()
                self.queue_message(
                    f"Skin Unlocked: {C.SKIN_NAME[skin_key]}", 2.0, C.STINKN_YELLOW)
                self._check_milestones()
            else:
                cost = C.SKIN_COST[skin_key]
                if skin_key == C.MEWTWO_KEY and not all(
                        k in self.player.owned_skins for k in C.SKIN_KEYS if k != C.MEWTWO_KEY):
                    self.show_message("Unlock all other skins first", 2.0)
                else:
                    need = cost - self.player.energy_current
                    self.show_message(f"Need {need} more Energy", 2.0)

    def _buy_jekyll_survivor(self) -> None:
        """[B] on the milestones screen: pay the buyout to flip secret_completed.

        Gated 2026-06-17 v0.13.12 behind the full Triple Crown (all levels
        beaten + every purchasable item owned). The buyout is no longer a
        shortcut — it's a post-prereq alternative to actually beating the
        secret level fight.
        """
        assert self.profile is not None and self.player is not None
        if self.profile.settings.get("secret_completed", False):
            self.show_message("Already met", 1.5)
            return
        # Triple Crown prerequisite: every level beaten + every tier owned
        # + every skin owned + every attachment owned.
        from cantillon_crush.milestones import triple_crown_met
        if not triple_crown_met(self._milestone_state()):
            self.show_message(
                "Buyout locked: complete all levels + own all items first", 2.6)
            return
        cost = C.SECRET_BUYOUT_ENERGY
        if self.player.energy_current < cost:
            need = cost - self.player.energy_current
            self.show_message(f"Buyout: {cost:,} Energy (need {need:,} more)", 2.5)
            return
        self.player.energy_current -= cost
        self.profile.settings["secret_completed"] = True
        self._save_profile()
        self.queue_message("Secret Bought: Jekyll Survivor", 2.4, C.STINKN_YELLOW)
        self._check_milestones()

    def _handle_secret_skin_action(self) -> None:
        """Equip the secret skin if owned, else buy it for the ridiculous price."""
        assert self.profile is not None and self.player is not None
        if C.SECRET_SKIN_KEY in self.player.owned_skins:
            self.player.skin = C.SECRET_SKIN_KEY
            self.profile.selected_skin = C.SECRET_SKIN_KEY
            self._save_profile()
            self.show_message("Skin Saved", 1.5)
            return
        # Buyout gated behind full Triple Crown (all levels + all items).
        from cantillon_crush.milestones import triple_crown_met
        if not triple_crown_met(self._milestone_state()):
            self.show_message(
                "Locked: complete all levels + own all items first", 2.6)
            return
        cost = C.SECRET_SKIN_BUYOUT_ENERGY
        if self.player.energy_current >= cost:
            self.player.energy_current -= cost
            self.player.owned_skins.append(C.SECRET_SKIN_KEY)
            self._save_profile()
            self.queue_message(
                f"Secret Skin Bought: {C.SECRET_SKIN_NAME}", 2.4, C.STINKN_YELLOW)
            self._check_milestones()
        else:
            need = cost - self.player.energy_current
            self.show_message(f"Buyout: {cost} Energy (need {need} more)", 2.4)

    def _handle_attachment_select_key(self, key: int) -> None:
        """Attachments screen: arrows move, Space buys/equips, Backspace removes."""
        assert self.profile is not None and self.player is not None
        n = len(C.ATTACHMENTS)
        if key == KEY_ESCAPE:
            self._to(GameState.MAIN_MENU)
            return
        if key in (KEY_LEFT, pygame.K_a, pygame.K_UP, pygame.K_w):
            self.attachment_cursor = (self.attachment_cursor - 1) % n
            return
        if key in (KEY_RIGHT, pygame.K_d, pygame.K_DOWN, pygame.K_s):
            self.attachment_cursor = (self.attachment_cursor + 1) % n
            return
        if key == pygame.K_BACKSPACE:
            self.player.equip_attachment("")
            self._save_profile()
            self.show_message("Attachment Removed", 1.5)
            return
        if key in (KEY_FIRE, pygame.K_RETURN):
            akey = C.ATTACHMENT_KEYS[self.attachment_cursor]
            if akey in self.player.owned_attachments:
                self.player.equip_attachment(akey)
                self._save_profile()
                self.show_message("Attachment Equipped", 1.5)
            elif self.player.can_buy_attachment(akey):
                self.player.buy_attachment(akey)
                self.player.equip_attachment(akey)
                self._save_profile()
                self.queue_message(
                    f"Attachment Unlocked: {C.ATTACHMENT_NAME[akey]}",
                    2.0, C.STINKN_YELLOW)
                self._check_milestones()
            else:
                cost = C.ATTACHMENT_COST[akey]
                need = cost - self.player.energy_current
                self.show_message(f"Need {need} more Energy", 2.0)

    def _handle_character_select_key(self, key: int) -> None:
        """Arrow-key tier navigation + Enter to act + Y/N confirmation
        before spending Energy on a tier unlock (v0.13.3)."""
        assert self.profile is not None and self.player is not None
        tiers = list(C.Tier)
        if C.SECRET_SKIN_KEY in self.player.owned_skins:
            tiers.append(C.STINKN_AMMO_KEY)

        # Pending confirmation overlay intercepts input first.
        if self.pending_unlock_confirm:
            if key in (pygame.K_y, KEY_FIRE, pygame.K_RETURN):
                self.pending_unlock_confirm = False
                self._commit_unlock_next_tier()
            elif key in (pygame.K_n, KEY_ESCAPE):
                self.pending_unlock_confirm = False
                self.show_message("Unlock cancelled", 1.2)
            return

        # Number keys still work as direct shortcuts (1-5 = direct equip
        # if unlocked). Backward compatible with v0.13.2 muscle memory.
        tier_keys = {
            pygame.K_1: 0, pygame.K_2: 1, pygame.K_3: 2,
            pygame.K_4: 3, pygame.K_5: 4,
        }
        if key in tier_keys:
            self.tier_cursor = tier_keys[key]
            self._act_on_tier_cursor()
            return

        # Arrow-key navigation.
        if key in (pygame.K_LEFT, pygame.K_a):
            self.tier_cursor = max(0, self.tier_cursor - 1)
            return
        if key in (pygame.K_RIGHT, pygame.K_d):
            self.tier_cursor = min(len(tiers) - 1, self.tier_cursor + 1)
            return

        # Enter / Space = act on cursor.
        if key in (KEY_FIRE, pygame.K_RETURN):
            self._act_on_tier_cursor()

    def _act_on_tier_cursor(self) -> None:
        """Equip the focused tier if unlocked; else if it's the next
        purchasable tier, raise the unlock-confirmation prompt."""
        assert self.profile is not None and self.player is not None
        # Rebuild the same tiers list the draw routine used so the cursor
        # index resolves correctly when the Stink'n Purple card is present.
        tiers_list: list = list(C.Tier)
        stinkn_owned = C.SECRET_SKIN_KEY in self.player.owned_skins
        if stinkn_owned:
            tiers_list.append(C.STINKN_AMMO_KEY)
        if self.tier_cursor >= len(tiers_list):
            return
        tier = tiers_list[self.tier_cursor]

        # Stink'n Purple special ammo — equip toggle.
        if tier == C.STINKN_AMMO_KEY:
            if not stinkn_owned:
                return
            self.player.stinkn_ammo_selected = True
            self.profile.stinkn_ammo_selected = True
            self._save_profile()
            self.show_message("Stink'n Purple equipped", 1.5)
            return

        if tier in self.player.unlocked_tiers():
            self.player.selected_tier = tier
            # Picking a normal tier clears the Stink'n Purple override.
            self.player.stinkn_ammo_selected = False
            self.profile.selected_tier = tier.value
            self.profile.stinkn_ammo_selected = False
            self._save_profile()
            self.show_message("Currency Saved", 1.5)
            return

        nxt = self.player.next_unlock_tier()
        if tier == nxt:
            cost = self.player.next_unlock_cost()
            if not self.player.can_unlock_next_tier():
                need = cost - self.player.energy_current
                self.show_message(f"Need {need} more Energy", 2.0)
                return
            # Raise the confirmation overlay; the draw routine reads
            # pending_unlock_confirm and renders the Y/N prompt.
            self.pending_unlock_confirm = True
        else:
            self.show_message(f"Unlock {C.CURRENCY_NAME[nxt]} first", 2.0)

    def _commit_unlock_next_tier(self) -> None:
        """Actually spend the Energy and unlock the next tier."""
        assert self.profile is not None and self.player is not None
        nxt = self.player.next_unlock_tier()
        if nxt is None:
            return
        self.player.unlock_next_tier()
        self._save_profile()
        self.queue_message(
            f"Currency Unlocked: {C.CURRENCY_NAME[nxt]} (+damage)",
            2.0, C.GOLD_YELLOW)
        # Auto-equip the freshly unlocked tier for convenience.
        self.player.selected_tier = nxt
        self.profile.selected_tier = nxt.value
        self._save_profile()
        self._check_milestones()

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
            # Visual polish (v0.13.89): brief muzzle glow when a shot
            # actually fires (shoot() returns [] during the cooldown).
            if shots:
                self._spawn_muzzle_flash(self.player.x, self.player.y - 18)

    # ─── update ──────────────────────────────────────────────────────────

    def update(self, dt: float) -> None:
        if self.message_timer > 0:
            self.message_timer -= dt
            if self.message_timer <= 0:
                self.message = ""
                if self.toast_queue:
                    text, dur, color = self.toast_queue.pop(0)
                    self.show_message(text, dur, color)
        # Ambient floating-Stink'n items run on every state so the
        # branding lives in negative space without disrupting gameplay
        # (v0.13.71).
        self._tick_floating_stinkn(dt)
        if self.state == GameState.TITLE:
            self.title_elapsed += dt
        elif self.state == GameState.MILESTONES:
            self.milestones_elapsed += dt
        elif self.state == GameState.LEVEL_PLAYING:
            # Defer the level music start by ~1.5 s so the menu->level
            # transition has a beat of silence before the new track begins.
            if self._gameplay_music_delay > 0:
                self._gameplay_music_delay -= dt
                if self._gameplay_music_delay <= 0 and self.current_level is not None:
                    audio.play_gameplay_music(self.current_level.level_number)
            self._update_level(dt)

    def _roll_specials(self, level: int) -> tuple[bool, bool, bool]:
        """Return (orange_glow, quantum_bomb, coldcard). Mutually exclusive;
        rarer specials roll first so they aren't blocked by the common one.

        Multipliers from the current Level (e.g. the secret Jekyll level) make
        special dollars appear far more often than usual.
        """
        lvl = self.current_level
        qmult = lvl.quantum_prob_mult if lvl is not None else 1.0
        pmult = lvl.powerup_prob_mult if lvl is not None else 1.0
        if level >= C.COLDCARD_MIN_LEVEL and random.random() < C.COLDCARD_PROBABILITY:
            return (False, False, True)
        if level >= C.QUANTUM_MIN_LEVEL and random.random() < C.QUANTUM_PROBABILITY * qmult:
            return (False, True, False)
        if level >= C.POWERUP_MIN_LEVEL and random.random() < C.POWERUP_GLOW_PROBABILITY:
            return (True, False, False)
        return (False, False, False)

    def _denomination_for(self, level: int, etype: C.EnemyType) -> str:
        if etype != C.EnemyType.HYPERINFLATION_NOTE:
            return "$"
        scales = ["100", "1K", "1M", "1Q"]
        return scales[min(len(scales) - 1, (level - 1) // 5)]

    def _update_level(self, dt: float) -> None:
        assert self.current_level is not None and self.player is not None
        lvl = self.current_level
        self._level_elapsed += dt
        if self._quantum_flash > 0:
            self._quantum_flash = max(0.0, self._quantum_flash - dt)
        if self._player_hit_flash > 0:
            self._player_hit_flash = max(0.0, self._player_hit_flash - dt)
        # Tick cosmetic particles + muzzle flashes; drop expired ones.
        for kp in lvl.kill_particles[:]:
            kp.update(dt)
            if not kp.alive:
                lvl.kill_particles.remove(kp)
        for mf in lvl.muzzle_flashes[:]:
            mf.update(dt)
            if not mf.alive:
                lvl.muzzle_flashes.remove(mf)
        self.player.update(dt, C.BASE_WIDTH)
        for b in lvl.all_bankers():
            b.update(dt, C.BASE_WIDTH)

        pool = C.level_enemy_pool(lvl.level_number, lvl.theme_key)
        for b in list(lvl.all_bankers()):
            if b.try_fire() and lvl.enemies_remaining_to_spawn > 0:
                etype = random.choice(pool)
                glow, quantum, coldcard = self._roll_specials(lvl.level_number)
                e = spawn_enemy(etype, x=b.x, y=b.y + 30,
                                orange_glow=glow, quantum_bomb=quantum, coldcard=coldcard,
                                denomination=self._denomination_for(lvl.level_number, etype))
                self._apply_secret_hp_scaling(lvl, e)
                lvl.enemies.append(e)
                if self.profile is not None:
                    self.profile.record_enemy_spawn(lvl.level_number, etype.value)
                lvl.enemies_remaining_to_spawn = max(0, lvl.enemies_remaining_to_spawn - 1)

        lvl.spawn_timer += dt
        if lvl.spawn_timer >= lvl.spawn_interval and lvl.enemies_remaining_to_spawn > 0:
            lvl.spawn_timer = 0
            etype = random.choice(pool)
            glow, quantum, coldcard = self._roll_specials(lvl.level_number)
            e = spawn_enemy(etype, x=random.uniform(40, C.BASE_WIDTH - 40), y=10,
                          orange_glow=glow, quantum_bomb=quantum, coldcard=coldcard,
                          denomination=self._denomination_for(lvl.level_number, etype))
            self._apply_secret_hp_scaling(lvl, e)
            lvl.enemies.append(e)
            if self.profile is not None:
                self.profile.record_enemy_spawn(lvl.level_number, etype.value)
            lvl.enemies_remaining_to_spawn = max(0, lvl.enemies_remaining_to_spawn - 1)

        for proj in lvl.player_projectiles[:]:
            proj.update(dt)
            # Emit attachment sparks along the projectile's flight path.
            if proj.attachment and not proj.is_offscreen():
                self._emit_sparks(proj, dt)
            if proj.is_offscreen():
                lvl.player_projectiles.remove(proj)
        for spark in lvl.sparks[:]:
            spark.update(dt)
            if spark.is_expired(C.BASE_WIDTH, C.BASE_HEIGHT):
                lvl.sparks.remove(spark)
        for enemy in lvl.enemies[:]:
            # Coldcard pickups heat-seek the player instead of running their
            # host-type movement (v0.13.77).
            if enemy.coldcard:
                enemy.coldcard_update(dt, self.player.x, self.player.y)
            else:
                enemy.update(dt, self.player.x)
            if enemy.is_offscreen(C.BASE_HEIGHT):
                # Pass-through tracking (v0.13.68): enemy exited off the
                # bottom unkilled. Lets balance analysis see which enemy
                # types the player ignores vs engages — the camp-and-spray
                # detector.
                if self.profile is not None:
                    self.profile.record_enemy_passed(
                        lvl.level_number, enemy.enemy_type.value)
                lvl.enemies.remove(enemy)
            elif isinstance(enemy, KardashevAlien) and enemy.pending_scatter:
                enemy.pending_scatter = False
                self._spawn_alien_scatter(enemy)

        # ─── World events (asteroid + UFO) ──────────────────────────
        self._tick_world_events(dt)

        self._handle_projectile_collisions()
        self._handle_spark_collisions()
        self._handle_player_enemy_collisions()
        self._handle_world_event_collisions()

        # Death-on-the-final-frame race: if the player's last life and the
        # last enemy both die on the same tick, the level-complete branch
        # used to fire first and bump highest_level_completed before the
        # game-over branch overrode the state. Check death first so a loss
        # never silently counts as a win (v0.13.18).
        if self.player.lives <= 0:
            self._game_over()
        elif lvl.enemies_remaining_to_spawn == 0 and not lvl.enemies:
            self._complete_level()

    def _apply_secret_hp_scaling(self, lvl: Level, enemy) -> None:
        """Apply per-level enemy HP + speed multipliers. Hard levels
        (Kardashev L18 bonus + Jekyll L99 secret) use their dedicated
        mults; standard levels above the growth-start level use the
        standard curve. The Laser block also speeds enemies up to force
        positional play. Skips scatter orbs."""
        if enemy.enemy_type == C.EnemyType.KARDASHEV_SCATTER:
            return
        if lvl.is_secret:
            mult = C.SECRET_LEVEL_ENEMY_HP_MULT
        elif lvl.level_number == C.BONUS_LEVEL_NUMBER:
            mult = C.KARDASHEV_LEVEL_ENEMY_HP_MULT
        else:
            mult = C.standard_level_hp_mult(lvl.level_number)
            # Laser-block HP bonus is now per-level (LASER_BLOCK_TUNING)
            # so L15 doesn't get the L17 endgame multiplier.
            mult *= C.laser_block_setting(lvl.level_number, "hp_mult", 1.0)
        if mult > 1.0:
            enemy.hp = max(1, int(round(enemy.hp * mult)))
        # Enemy speed bonus is also per-level in the Laser block.
        speed_bonus = C.laser_block_setting(lvl.level_number, "speed_mult", 1.0)
        if speed_bonus != 1.0:
            enemy.speed_modifier *= speed_bonus

    def _tick_world_events(self, dt: float) -> None:
        """Advance asteroid/UFO cooldowns, roll new spawns, update active
        events, and drain UFO drop signals into scatter-orb spawns."""
        assert self.current_level is not None
        lvl = self.current_level
        # Cooldown tick (negative values are the start-of-level grace period).
        lvl.asteroid_cd += dt
        lvl.ufo_cd += dt

        # Secret level dials the frequency up + shortens cooldowns.
        event_mult = (C.SECRET_LEVEL_WORLD_EVENT_MULT
                      if lvl.is_secret else 1.0)
        cooldown = (C.SECRET_LEVEL_WORLD_EVENT_COOLDOWN_SEC
                    if lvl.is_secret else C.WORLD_EVENT_COOLDOWN_SEC)

        if lvl.asteroid_cd >= 0:
            if random.random() < C.WORLD_EVENT_ASTEROID_PROB_PER_SEC * event_mult * dt:
                self._spawn_asteroid(lvl)
                lvl.asteroid_cd = -cooldown
        if lvl.ufo_cd >= 0:
            if random.random() < C.WORLD_EVENT_UFO_PROB_PER_SEC * event_mult * dt:
                self._spawn_ufo(lvl)
                lvl.ufo_cd = -cooldown

        for ev in lvl.world_events[:]:
            prev_state = getattr(ev, "state", None)
            ev.update(dt)
            # UFO mid-hover drop: spawn 5 alien creatures fanning out.
            if isinstance(ev, UFO) and ev.ready_to_drop:
                ev.dropped = True
                self._ufo_release_aliens(ev)
            # Departure SFX bookend (when state transitions to leaving /
            # active-end of asteroid trajectory). Plays once per event.
            if isinstance(ev, UFO) and prev_state == "paused" and ev.state == "leaving":
                audio.play_sfx("ufo_hum")
            if isinstance(ev, Asteroid) and prev_state == "active" and ev.state == "done":
                audio.play_sfx("asteroid_whoosh")
            if ev.is_done:
                lvl.world_events.remove(ev)

    def _spawn_asteroid(self, lvl: Level) -> None:
        """Telegraph + spawn an asteroid aimed at the player's current
        position with some jitter, so it actually threatens the player
        instead of skimming overhead."""
        import math as _m
        assert self.player is not None
        radius = C.ASTEROID_SIZE / 2
        # Pick an entry edge (left, right, or top). All paths converge
        # toward the player area, but the entry choice randomizes the
        # angle so the player can't camp one corner.
        edge = random.choice(("left", "right", "top"))
        if edge == "left":
            x = -radius
            y = random.uniform(C.BASE_HEIGHT * 0.10,
                                C.BASE_HEIGHT * 0.40)
        elif edge == "right":
            x = C.BASE_WIDTH + radius
            y = random.uniform(C.BASE_HEIGHT * 0.10,
                                C.BASE_HEIGHT * 0.40)
        else:  # top
            x = random.uniform(C.BASE_WIDTH * 0.20,
                                C.BASE_WIDTH * 0.80)
            y = -radius
        # Aim at the player with ~120px jitter so it's a threat, not
        # a perfect tracker.
        target_x = self.player.x + random.uniform(-120, 120)
        target_y = self.player.y + random.uniform(-60, 40)
        dx = target_x - x
        dy = target_y - y
        dist = _m.hypot(dx, dy) or 1.0
        vx = (dx / dist) * C.ASTEROID_SPEED
        vy = (dy / dist) * C.ASTEROID_SPEED
        ast = Asteroid(x=x, y=y, vx=vx, vy=vy, radius=radius)
        lvl.world_events.append(ast)
        # Whoosh on arrival (and the same SFX plays on departure via the
        # world-events update path so the streak has a sonic bookend).
        audio.play_sfx("asteroid_whoosh")
        self.show_message("ASTEROID INCOMING!", 1.0, C.BITCOIN_ORANGE)

    def _spawn_ufo(self, lvl: Level) -> None:
        """Slide a UFO in from a random side."""
        from_left = random.random() < 0.5
        y = C.BASE_HEIGHT * C.UFO_HOVER_Y_FRAC
        if from_left:
            x = -100
            direction = 1
        else:
            x = C.BASE_WIDTH + 100
            direction = -1
        lvl.world_events.append(UFO(x=x, y=y, direction=direction))
        audio.play_sfx("ufo_hum")
        self.show_message("UFO!", 1.0, (160, 230, 255))

    def _ufo_release_aliens(self, ufo: UFO) -> None:
        """Drop actual alien enemies (not their projectiles) from the UFO
        belly, spread across the mid-field. HP overridden to UFO_ALIEN_HP
        so they're killable on every ammo tier — at base 8 HP a Kardashev
        alien is unkillable on Seashells/Silver. Marked with a flag for
        metrics so UFO drops vs normal alien spawns can be told apart."""
        assert self.current_level is not None
        n = C.UFO_ALIEN_RELEASE_COUNT
        # Fan the drop horizontally so the player can't camp one spot.
        spread = 320
        for i in range(n):
            offset = -spread / 2 + (spread * i / max(1, n - 1))
            alien = spawn_enemy(C.EnemyType.KARDASHEV_ALIEN,
                                 x=ufo.x + offset, y=ufo.y + 30)
            alien.hp = C.UFO_ALIEN_HP
            # Tag for metrics — distinguished from native L18 alien spawns.
            alien.from_ufo = True
            self.current_level.enemies.append(alien)
            # Spawn metric so per-level alien counts reflect UFO drops too.
            if self.profile is not None:
                self.profile.record_enemy_spawn(
                    self.current_level.level_number,
                    C.EnemyType.KARDASHEV_ALIEN.value)

    def _draw_world_events(self) -> None:
        """Draw asteroids + UFOs, including the asteroid's telegraph streak."""
        assert self.current_level is not None
        lvl = self.current_level
        for ev in lvl.world_events:
            if isinstance(ev, Asteroid):
                if ev.state == "telegraph":
                    # Pulsing warning tracer along the actual flight path
                    # so the player sees where the asteroid will go, not
                    # just that one's coming. Draws a thick line from the
                    # entry edge along the velocity direction.
                    pulse = 0.5 + 0.5 * (ev.timer / C.ASTEROID_TELEGRAPH_SEC)
                    import math as _m
                    speed = _m.hypot(ev.vx, ev.vy) or 1.0
                    end_x = int(ev.x + (ev.vx / speed) * 1600)
                    end_y = int(ev.y + (ev.vy / speed) * 1600)
                    tracer = pygame.Surface(
                        (C.BASE_WIDTH, C.BASE_HEIGHT), pygame.SRCALPHA)
                    pygame.draw.line(tracer, (255, 120, 40, int(140 * pulse)),
                                      (int(ev.x), int(ev.y)),
                                      (end_x, end_y), 18)
                    pygame.draw.line(tracer, (255, 200, 100, int(200 * pulse)),
                                      (int(ev.x), int(ev.y)),
                                      (end_x, end_y), 6)
                    self.screen.blit(tracer, (0, 0))
                    # Pulsing circle at the entry point as the source
                    pygame.draw.circle(self.screen, (255, 200, 100),
                                       (int(ev.x), int(ev.y)),
                                       int(20 + 12 * pulse), 4)
                elif ev.is_active:
                    spr = sprites.asteroid_sprite(C.ASTEROID_SIZE)
                    # Rotate sprite to face travel direction.
                    import math as _m
                    angle_deg = -_m.degrees(_m.atan2(ev.vy, ev.vx))
                    spr = pygame.transform.rotate(spr, angle_deg)
                    self.screen.blit(spr, spr.get_rect(
                        center=(int(ev.x), int(ev.y))))
            elif isinstance(ev, UFO):
                spr = sprites.ufo_sprite(int(ev.width), int(ev.height))
                self.screen.blit(spr, spr.get_rect(
                    center=(int(ev.x), int(ev.y))))

    def _handle_world_event_collisions(self) -> None:
        """Asteroid sweeps the screen: instakill any enemy it overlaps
        and 1-shot KO the player (bypasses invuln). UFOs don't damage."""
        assert self.current_level is not None and self.player is not None
        lvl = self.current_level
        for ev in lvl.world_events:
            if not isinstance(ev, Asteroid) or not ev.is_active:
                continue
            arect = ev.get_rect()
            for enemy in lvl.enemies[:]:
                if enemy.get_rect().colliderect(arect):
                    # Vaporize — credit the player like a kill so the
                    # asteroid feels rewarding, not just lossy.
                    gained = C.energy_per_kill(lvl.level_number)
                    lvl.energy_earned += gained
                    self.player.add_run_energy(gained)
                    if self.profile is not None:
                        self.profile.record_enemy_kill(
                            lvl.level_number, enemy.enemy_type.value)
                        # Asteroid hit also counts as an impact.
                        self.profile.record_enemy_impact(
                            lvl.level_number, enemy.enemy_type.value)
                        self.profile.record_event_kill("asteroid")
                    self._spawn_kill_particles(enemy)
                    lvl.enemies.remove(enemy)
            # Player check — true instakill, ignores invuln.
            if self.player.get_rect().colliderect(arect):
                self.player.lives = 0
                self._player_hit_flash = C.PLAYER_HIT_FLASH_SEC

    def _spawn_alien_scatter(self, alien: KardashevAlien) -> None:
        """Discharge the alien's charged blast: a downward fan of scatter orbs."""
        assert self.current_level is not None
        SPEED = 360.0
        for angle_deg in (-50, -25, 0, 25, 50):
            rad = math.radians(angle_deg)
            vx = math.sin(rad) * SPEED
            vy = math.cos(rad) * SPEED
            orb = spawn_enemy(C.EnemyType.KARDASHEV_SCATTER,
                              x=alien.x, y=alien.y + 20)
            orb.vx = vx
            orb.vy = vy
            self.current_level.enemies.append(orb)

    def _emit_sparks(self, proj, dt: float) -> None:
        """Spawn radiating sparks off a projectile based on its attachment."""
        assert self.current_level is not None and self.player is not None
        a = proj.attachment
        rate = C.ATTACHMENT_EMIT_PER_SEC.get(a, 0.0)
        if rate <= 0:
            return
        proj.emit_timer += dt
        interval = 1.0 / rate
        # Cap how many sparks we emit per frame so dt spikes don't flood.
        burst = 0
        while proj.emit_timer >= interval and burst < 3:
            proj.emit_timer -= interval
            burst += 1
            speed = C.ATTACHMENT_SPEED.get(a, 240.0)
            lifetime = C.ATTACHMENT_LIFETIME.get(a, 0.6)
            damage = self.player.attachment_spark_damage()
            # Laser block halves spark damage so Pirate Sword stops being a
            # passive 70 DPS rain on top of the main fire.
            if self.current_level.level_number in C.LASER_BLOCK_LEVELS:
                damage = max(1, int(round(
                    damage * C.LASER_BLOCK_SPARK_DAMAGE_MULT)))
            # Fan: one spark to each side, alternating angle.
            for sgn in (-1.0, 1.0):
                # v0.13.79: fan slightly wider (base 35->38, jitter ±15->±19)
                # so the attachment spray covers a touch more of the field.
                ang = sgn * (38 + random.uniform(-19, 19))  # degrees from vertical
                rad = math.radians(ang)
                vx = speed * math.sin(rad)
                vy = -speed * math.cos(rad) * 0.4  # mostly sideways, slight upward
                spark = AttachmentSpark(
                    x=proj.x, y=proj.y, vx=vx, vy=vy,
                    attachment=a, damage=damage, lifetime=lifetime,
                    angle=random.uniform(0, 360),
                    spin=random.uniform(-540, 540),
                )
                self.current_level.sparks.append(spark)

    def _handle_spark_collisions(self) -> None:
        """Sparks deal `damage` to any enemy they touch, then despawn."""
        assert self.current_level is not None and self.player is not None
        lvl = self.current_level
        for spark in lvl.sparks[:]:
            srect = pygame.Rect(int(spark.x) - 8, int(spark.y) - 8, 16, 16)
            for enemy in lvl.enemies[:]:
                if enemy.get_rect().colliderect(srect):
                    killed = enemy.take_damage(spark.damage)
                    # Impact metric (v0.13.68): spark hits also count.
                    if self.profile is not None:
                        self.profile.record_enemy_impact(
                            lvl.level_number, enemy.enemy_type.value)
                    if killed:
                        if enemy.coldcard:
                            self._collect_coldcard(lvl, enemy)
                            if spark in lvl.sparks:
                                lvl.sparks.remove(spark)
                            break
                        if enemy.quantum_bomb:
                            # _detonate_quantum already credits every cleared
                            # enemy (including this one) and records kills
                            # for each. Mirror the projectile path's early
                            # break so we don't double-credit the trigger.
                            self._detonate_quantum(lvl)
                            if spark in lvl.sparks:
                                lvl.sparks.remove(spark)
                            break
                        if enemy.orange_glow:
                            self.player.activate_powerup()
                            self.show_message("ORANGE LASER!", 1.5)
                        gained = C.energy_per_kill(lvl.level_number)
                        lvl.energy_earned += gained
                        self.player.add_run_energy(gained)
                        # Spark-kill metrics (v0.13.65) — counted same as
                        # main-fire kills so balance analysis can compare.
                        if self.profile is not None:
                            self.profile.record_enemy_kill(
                                lvl.level_number, enemy.enemy_type.value)
                        self._spawn_kill_particles(enemy)
                        if enemy in lvl.enemies:
                            lvl.enemies.remove(enemy)
                    if spark in lvl.sparks:
                        lvl.sparks.remove(spark)
                    break

    def _handle_projectile_collisions(self) -> None:
        assert self.current_level is not None and self.player is not None
        lvl = self.current_level
        for proj in lvl.player_projectiles[:]:
            proj_rect = pygame.Rect(int(proj.x) - 5, int(proj.y) - 8,
                                     sprites.PROJECTILE_W, sprites.PROJECTILE_H)
            # Bankers absorb shots for Energy rewards but never die.
            # Half the per-kill rate so they're a steady minor income, not
            # a replacement for clearing enemies (added v0.13.1).
            banker_hit = False
            for b in lvl.all_bankers():
                if b.get_rect().colliderect(proj_rect):
                    b.on_hit()
                    audio.play_sfx("banker_ouch")
                    gained = max(1, C.energy_per_kill(lvl.level_number) // 2)
                    lvl.energy_earned += gained
                    self.player.add_run_energy(gained)
                    proj.pierces_remaining -= 1
                    banker_hit = True
                    break
            if banker_hit and proj.pierces_remaining <= 0:
                if proj in lvl.player_projectiles:
                    lvl.player_projectiles.remove(proj)
                continue
            for enemy in lvl.enemies[:]:
                if enemy.get_rect().colliderect(proj_rect):
                    killed = enemy.take_damage(self.player.damage_per_shot)
                    # Impact metric (v0.13.68): hit landed, killed or not.
                    if self.profile is not None:
                        self.profile.record_enemy_impact(
                            lvl.level_number, enemy.enemy_type.value)
                    # Aliens get a full-volume laser zap; standard enemies
                    # get a very quiet tick (per-key volume mult keeps the
                    # spam-prone sound subtle texture, not feedback noise).
                    if enemy.enemy_type in (C.EnemyType.KARDASHEV_ALIEN,
                                              C.EnemyType.KARDASHEV_SCATTER):
                        audio.play_sfx("alien_laser")
                    else:
                        audio.play_sfx("impact")
                    if killed and enemy.coldcard:
                        self._collect_coldcard(lvl, enemy)
                        if proj in lvl.player_projectiles:
                            lvl.player_projectiles.remove(proj)
                        break
                    if killed and enemy.quantum_bomb:
                        self._detonate_quantum(lvl)
                        if proj in lvl.player_projectiles:
                            lvl.player_projectiles.remove(proj)
                        break
                    if killed and enemy.orange_glow:
                        self.player.activate_powerup()
                        self.show_message("ORANGE LASER!", 1.5)
                    if killed:
                        gained = C.energy_per_kill(lvl.level_number)
                        lvl.energy_earned += gained
                        self.player.add_run_energy(gained)  # banked at level end
                        # Per-profile metrics tracking (v0.13.65).
                        if self.profile is not None:
                            self.profile.record_enemy_kill(
                                lvl.level_number, enemy.enemy_type.value)
                            if getattr(enemy, "from_ufo", False):
                                self.profile.record_event_kill("ufo_alien_drop")
                        self._spawn_kill_particles(enemy)
                        if enemy in lvl.enemies:
                            lvl.enemies.remove(enemy)
                    proj.pierces_remaining -= 1
                    if proj.pierces_remaining <= 0:
                        if proj in lvl.player_projectiles:
                            lvl.player_projectiles.remove(proj)
                        break

    # ─── visual polish helpers (v0.13.89) ──────────────────────────────
    # Small cosmetic-only effects: ~4 single-pixel sparks at an enemy
    # death point, and a one-shot muzzle glow at the player's projectile
    # spawn. Neither allocates per-frame surfaces; both are drawn with
    # direct screen.fill on pygame.Rect so we stay inside the 60fps
    # budget. Pure pixel-art aesthetic (no anti-aliasing, no gradients).

    _ENEMY_PARTICLE_COLORS: dict = {
        # Per-type tint so the spark matches the enemy that died, e.g.
        # green for dollars, hyperinflation pink, alien purple. Fallback
        # is a neutral warm white.
        C.EnemyType.DOLLAR_BILL:       (120, 220, 140),
        C.EnemyType.HYPERINFLATION_NOTE: (255, 120, 200),
        C.EnemyType.STABLECOIN:        (200, 200, 240),
        C.EnemyType.CBDC_DRONE:        (140, 200, 255),
        C.EnemyType.KARDASHEV_ALIEN:   (200, 140, 255),
        C.EnemyType.KARDASHEV_SCATTER: (200, 140, 255),
    }

    def _spawn_kill_particles(self, enemy) -> None:
        """Emit ~4 short-lived pixel sparks at the enemy's center."""
        if self.current_level is None:
            return
        lvl = self.current_level
        # Hard cap so heavy clears (e.g. quantum bomb tail-collateral) can
        # never balloon the particle pool.
        if len(lvl.kill_particles) > 80:
            return
        color = self._ENEMY_PARTICLE_COLORS.get(
            enemy.enemy_type, (240, 220, 180))
        # Orange-glow + quantum specials get a flashier tint so the
        # "this dropped something" feedback reads through the spark burst.
        if getattr(enemy, "orange_glow", False):
            color = (255, 165, 50)
        elif getattr(enemy, "quantum_bomb", False):
            color = (200, 120, 255)
        for _ in range(4):
            ang = random.uniform(0, math.tau)
            speed = random.uniform(50, 140)
            lvl.kill_particles.append(KillParticle(
                x=float(enemy.x), y=float(enemy.y),
                vx=math.cos(ang) * speed,
                vy=math.sin(ang) * speed - 30,   # bias upward initially
                color=color,
                life=random.uniform(0.22, 0.34),
                size=2,
            ))

    def _spawn_muzzle_flash(self, x: float, y: float) -> None:
        """One-shot small glow at the player's projectile spawn point."""
        if self.current_level is None:
            return
        if len(self.current_level.muzzle_flashes) > 12:
            return
        self.current_level.muzzle_flashes.append(MuzzleFlash(x=x, y=y))

    def _detonate_quantum(self, lvl) -> None:
        """Quantum Bomb: clear every enemy on screen (each counts) + freeze
        banker fire + trigger a brief screen-wide purple flash effect."""
        gained_each = C.energy_per_kill(lvl.level_number)
        for _e in lvl.enemies:
            lvl.energy_earned += gained_each
            self.player.add_run_energy(gained_each)
            # Metrics: count each cleared enemy by type + special bucket.
            # Quantum bombs both impact and kill in a single event.
            if self.profile is not None:
                self.profile.record_enemy_kill(
                    lvl.level_number, _e.enemy_type.value)
                self.profile.record_enemy_impact(
                    lvl.level_number, _e.enemy_type.value)
                self.profile.record_event_kill("quantum_bomb")
        lvl.enemies.clear()
        for b in lvl.all_bankers():
            b.firing_pause_timer = C.QUANTUM_PAUSE_SECONDS
        # Purple-flash effect runs for 0.6 seconds, peaking at the start
        # and fading out. Drawn in _draw_level.
        self._quantum_flash = 0.6
        self.show_message("QUANTUM BOMB!", 1.8)

    def _handle_player_enemy_collisions(self) -> None:
        assert self.current_level is not None and self.player is not None
        lvl = self.current_level
        player_rect = self.player.get_rect()
        for enemy in lvl.enemies[:]:
            if enemy.get_rect().colliderect(player_rect):
                if enemy.coldcard:
                    self._collect_coldcard(lvl, enemy)
                    continue
                # During post-hit i-frames the player is immune; enemies pass
                # through harmlessly rather than being destroyed for free.
                if self.player.is_invulnerable:
                    continue
                alive = self.player.take_hit()
                # Visual polish (v0.13.89): brief full-screen red tint so
                # losing a life reads instantly even when the player is
                # focused on the bullet field, not the heart counter.
                self._player_hit_flash = C.PLAYER_HIT_FLASH_SEC
                if enemy in lvl.enemies:
                    lvl.enemies.remove(enemy)
                if not alive:
                    return

    def _collect_coldcard(self, lvl, enemy) -> None:
        """Coldcard mk5 hardware-wallet pickup: +1 life (capped at
        PLAYER_MAX_LIVES), no energy reward, no damage. Triggered by
        shooting OR touching the target."""
        if self.player.gain_life():
            self.show_message("COLDCARD +1 LIFE!", 1.8)
        else:
            self.show_message(f"COLDCARD — LIVES FULL ({C.PLAYER_MAX_LIVES})", 1.8)
        if self.profile is not None:
            self.profile.record_enemy_impact(
                lvl.level_number, enemy.enemy_type.value)
            self.profile.record_event_kill("coldcard_pickup")
        if enemy in lvl.enemies:
            lvl.enemies.remove(enemy)

    def _complete_level(self) -> None:
        assert self.current_level is not None and self.profile is not None
        self.player.bank_run(C.LEVEL_COMPLETE_BONUS_COINS)
        lvl_num = self.current_level.level_number
        if self.current_level.is_secret:
            # Beating the secret level flips a flag the milestone evaluator
            # reads. highest_level_completed is left untouched (secret # > 17).
            self.profile.settings["secret_completed"] = True
        else:
            if lvl_num > self.profile.highest_level_completed:
                self.profile.highest_level_completed = lvl_num
        # Metrics: append a completion record with the loadout that
        # cleared the level (v0.13.65).
        self.profile.record_completion(
            level_number=lvl_num,
            tier=self.player.selected_tier.value,
            attachment=self.player.attachment or "",
            energy_earned=self.current_level.energy_earned
                           + C.LEVEL_COMPLETE_BONUS_COINS,
            lives_left=self.player.lives,
        )
        self._save_profile()
        self._check_milestones()
        self._to(GameState.LEVEL_COMPLETE)

    def _game_over(self) -> None:
        # Partial forfeit (v0.13.70): keep DEATH_FORFEIT_FRACTION of the
        # run's accumulated energy and bank that. Previously was 100%
        # forfeit which made the tier ladder unreachable at observed
        # death rates (Gus playthrough: 84% death rate → couldn't ever
        # afford Laser at 70K cost).
        kept = int(self.player.run_energy * C.DEATH_FORFEIT_FRACTION)
        self.player.run_energy = kept
        self.player.bank_run(0)
        # Metrics: record the death WITH the loadout the player died with
        # so balance analysis can see when an upgrade was forced by
        # necessity vs chosen (v0.13.68).
        if self.profile is not None and self.current_level is not None:
            self.profile.record_death(
                self.current_level.level_number,
                tier=self.player.selected_tier.value,
                attachment=self.player.attachment or "")
        self._save_profile()
        self._check_milestones()
        self._to(GameState.GAME_OVER)

    # ─── drawing ─────────────────────────────────────────────────────────

    def draw(self) -> None:
        self.screen.fill(C.BLACK)
        # Ambient Stink'n branding drifts BEHIND everything else, so
        # individual state draws hide most of it but the negative space
        # of menus / corners / gameplay edges shows a glimpse.
        self._draw_floating_stinkn()
        draw_fn = {
            GameState.TITLE: self._draw_title,
            GameState.PROFILE_SELECT: self._draw_profile_select,
            GameState.LOGIN_PASSWORD: self._draw_login_password,
            GameState.CREATE_USERNAME: self._draw_create_username,
            GameState.CREATE_PASSWORD: self._draw_create_password,
            GameState.MAIN_MENU: self._draw_main_menu,
            GameState.CHARACTER_SELECT: self._draw_character_select,
            GameState.SKIN_SELECT: self._draw_skin_select,
            GameState.LEVEL_SELECT: self._draw_level_select,
            GameState.MILESTONES: self._draw_milestones,
            GameState.ATTACHMENT_SELECT: self._draw_attachment_select,
            GameState.INFO: self._draw_info,
            GameState.LEVEL_PLAYING: self._draw_level,
            GameState.LEVEL_COMPLETE: self._draw_level_complete,
            GameState.GAME_OVER: self._draw_game_over,
        }.get(self.state)
        if draw_fn:
            draw_fn()
        if self.message:
            self._draw_toast(self.message)
        # Back button (top-left) and mute button (bottom-right) — drawn
        # LAST so they sit on top of everything including modals/toasts.
        self._draw_back_button()
        self._draw_mute_button()

    # Screens where the back button is hidden (no natural "previous"
    # state to go to — these ARE the previous state for everything else).
    _BACK_BUTTON_HIDDEN_STATES = (
        GameState.TITLE,
        GameState.PROFILE_SELECT,
        GameState.LEVEL_PLAYING,  # Esc forfeits — don't add a click affordance
    )

    # Floating-Stink'n constants. Tuned to feel like a rare easter egg
    # rather than a parallax layer.
    _FLOATING_SPAWN_RATE_PER_SEC = 0.12   # ~1 every 8 seconds
    _FLOATING_DRIFT_SPEED_MIN = 20.0
    _FLOATING_DRIFT_SPEED_MAX = 45.0
    _FLOATING_ALPHA_MIN = 35
    _FLOATING_ALPHA_MAX = 75

    def _tick_floating_stinkn(self, dt: float) -> None:
        """Spawn + advance floating Stink'n background items."""
        # Spawn roll (Bernoulli per-frame for a target per-second rate).
        if random.random() < self._FLOATING_SPAWN_RATE_PER_SEC * dt:
            self._spawn_floating_stinkn()
        sw, sh = self.screen.get_size()
        for item in self._floating_stinkn[:]:
            item["x"] += item["vx"] * dt
            item["bob_phase"] += dt * 1.2
            # Items expire when fully off the screen on the exit side.
            w = item["sprite"].get_width()
            if item["vx"] > 0 and item["x"] > sw + 50:
                self._floating_stinkn.remove(item)
            elif item["vx"] < 0 and item["x"] + w < -50:
                self._floating_stinkn.remove(item)

    def _spawn_floating_stinkn(self) -> None:
        """Pick a candle strain or the Stink'n logo and place it just
        off-screen on a random side at a random y."""
        sw, sh = self.screen.get_size()
        # 70% candles, 30% logo — candles read more clearly at small size.
        if random.random() < 0.70:
            strain = random.choice(C.STINKN_STRAIN_KEYS)
            size = random.randint(40, 64)
            spr = sprites.candle_sprite(strain, size, unlocked=True).copy()
        else:
            w = random.randint(70, 110)
            spr = sprites.stinkn_logo(w).copy()
        # Subtle alpha so they live in negative space without flashing.
        spr.set_alpha(random.randint(self._FLOATING_ALPHA_MIN,
                                       self._FLOATING_ALPHA_MAX))
        from_left = random.random() < 0.5
        speed = random.uniform(self._FLOATING_DRIFT_SPEED_MIN,
                                self._FLOATING_DRIFT_SPEED_MAX)
        if from_left:
            x = -spr.get_width() - 10
            vx = speed
        else:
            x = sw + 10
            vx = -speed
        y = random.uniform(sh * 0.08, sh * 0.88)
        self._floating_stinkn.append({
            "x": x, "y": y, "vx": vx,
            "bob_phase": random.uniform(0.0, 6.28),
            "sprite": spr,
        })

    def _draw_floating_stinkn(self) -> None:
        """Blit each floating item with a gentle vertical sine bob.

        Called at the start of every frame (after the black fill) so the
        per-state draw functions overlay on top — items show through any
        negative space in the UI without disrupting active gameplay.
        """
        import math as _m
        for item in self._floating_stinkn:
            y = item["y"] + _m.sin(item["bob_phase"]) * 6
            self.screen.blit(item["sprite"], (int(item["x"]), int(y)))

    def _draw_back_button(self) -> None:
        """Top-left clickable back arrow. Click = same as pressing Esc."""
        if self.state in self._BACK_BUTTON_HIDDEN_STATES:
            self._back_btn_rect = None
            return
        btn_w, btn_h = 50, 40
        margin = 10
        rect = pygame.Rect(margin, margin, btn_w, btn_h)
        self._back_btn_rect = rect
        bg = pygame.Surface((btn_w, btn_h), pygame.SRCALPHA)
        bg.fill((0, 0, 0, 180))
        self.screen.blit(bg, rect.topleft)
        pygame.draw.rect(self.screen, (200, 200, 220), rect, 2, border_radius=6)
        # Arrow glyph — left-pointing chevron.
        cx, cy = rect.center
        col = (220, 220, 240)
        pygame.draw.polygon(self.screen, col, [
            (cx - 8, cy),
            (cx + 4, cy - 9),
            (cx + 4, cy + 9),
        ])
        pygame.draw.line(self.screen, col, (cx - 6, cy), (cx + 11, cy), 3)

    def _draw_mute_button(self) -> None:
        """Bottom-right music mute/unmute affordance — click or press M.

        Simple speaker icon drawn from primitives so it renders identically
        across fonts. Slash overlay = muted, sound waves = playing.
        """
        sw, sh = self.screen.get_size()
        btn_w, btn_h = 50, 40
        margin = 10
        rect = pygame.Rect(sw - btn_w - margin, sh - btn_h - margin,
                           btn_w, btn_h)
        self._mute_btn_rect = rect
        bg = pygame.Surface((btn_w, btn_h), pygame.SRCALPHA)
        bg.fill((0, 0, 0, 180))
        self.screen.blit(bg, rect.topleft)
        border = (180, 80, 80) if self.muted else (120, 200, 120)
        pygame.draw.rect(self.screen, border, rect, 2, border_radius=6)

        cx, cy = rect.center
        icon_col = (240, 120, 120) if self.muted else (200, 230, 200)
        # Speaker cabinet (thin rect on the left).
        pygame.draw.rect(self.screen, icon_col, (cx - 12, cy - 5, 5, 10))
        # Cone (trapezoid expanding right).
        pygame.draw.polygon(self.screen, icon_col, [
            (cx - 7, cy - 5), (cx - 7, cy + 5),
            (cx + 2, cy + 10), (cx + 2, cy - 10),
        ])
        if self.muted:
            # Red diagonal slash.
            pygame.draw.line(self.screen, (240, 80, 80),
                             (cx - 14, cy - 12), (cx + 12, cy + 12), 3)
        else:
            # Two arc waves.
            import math
            for r in (7, 11):
                pygame.draw.arc(self.screen, icon_col,
                                (cx + 2 - r, cy - r, r * 2, r * 2),
                                -math.pi / 3, math.pi / 3, 2)

    def _draw_toast(self, text: str) -> None:
        surf = self.font_med.render(text, True, self.message_color)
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
        self._center(self.font_small.render("Crush the fiat. Stack the sound.", True, (180, 180, 180)), sh - 80)
        self._center(self.font_small.render(
            "music by andrewbrown1.bandcamp.com",
            True, (140, 140, 160)), sh - 50)
        # Bottom-left so the global mute button (bottom-right) doesn't sit
        # on top of it (v0.13.31).
        ver = self.font_small.render(f"v{__version__}", True, (120, 120, 120))
        self.screen.blit(ver, (12, sh - ver.get_height() - 10))

    def _draw_profile_select(self) -> None:
        sw, sh = self.screen.get_size()
        self._center(self.font_big.render("Choose Player", True, C.BITCOIN_ORANGE), sh // 5)
        y = sh // 5 + 110
        if not self.profiles_list:
            self._center(self.font_small.render("No saved players yet.", True, (180, 180, 180)), y)
            y += 44
        for i, name in enumerate(self.profiles_list[:8]):
            self._center(self.font_med.render(f"[{i+1}] {name}", True, C.WHITE), y)
            y += 48
        y += 28
        self._center(self.font_med.render("[N] New player", True, C.GOLD_YELLOW), y)
        y += 48
        self._center(self.font_med.render("[G] Guest (no save)", True, (140, 200, 220)), y)
        self._center(self.font_small.render("[Q] Quit", True, (160, 160, 160)), y + 56)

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
        assert self.profile is not None and self.player is not None

        # Title (large, centered).
        title = self.font_big.render("Cantillon Crush", True, C.BITCOIN_ORANGE)
        if title.get_width() > sw * 0.9:
            sc = (sw * 0.9) / title.get_width()
            title = pygame.transform.scale(
                title, (int(title.get_width() * sc), int(title.get_height() * sc)))
        self._center(title, 90)

        # Currently equipped currency, BIG, directly under the title.
        cur_name = C.CURRENCY_NAME[self.player.selected_tier].upper()
        cur_label = self.font_med.render(
            f"Currency: {cur_name}", True, C.GOLD_YELLOW)
        self._center(cur_label, 150)

        # Player + progress info (small, centered).
        info = f"Player: {self.profile.username}"
        if getattr(self.profile, "is_guest", False):
            info += "  (Guest — progress not saved)"
        info += f"    Next level: {self.profile.highest_level_completed + 1}"
        self._center(self.font_small.render(info, True, C.WHITE), 195)

        nxt = self.player.next_unlock_tier()
        if nxt is not None:
            cost = self.player.next_unlock_cost()
            prog = f"Next tier: {C.CURRENCY_NAME[nxt]} ({self.player.energy_current}/{cost} Energy)"
        else:
            prog = "All currencies unlocked"
        self._center(self.font_small.render(prog, True, C.GOLD_YELLOW), 225)
        self._center(self.font_small.render(
            f"Energy wallet: {self.player.energy_current}    Lifetime: {self.player.energy_lifetime}",
            True, (120, 220, 160)), 255)

        # Menu options, LEFT-ALIGNED at sw/4 for laptop-screen UX.
        left_x = sw // 4
        y = 320
        for text in ("[1] Select Level", "[2] Currency", "[3] Attachments",
                     "[4] Skins", "[5] Milestones", "[6] Guide",
                     "[L] Log out", "[Q] Quit"):
            surf = self.font_med.render(text, True, C.WHITE)
            self.screen.blit(surf, (left_x, y))
            y += 48

        # Footer: equipped skin. ALL_SKIN_NAME covers the 12 main skins +
        # the secret Stink'n Candle — using the main-only dict crashed for
        # players who'd been auto-granted the secret skin via Jekyll Survivor.
        skin_label = (C.ALL_SKIN_NAME.get(self.player.skin, self.player.skin)
                      if self.player.skin else "default")
        self._center(self.font_small.render(
            f"Skin: {skin_label}",
            True, (200, 200, 100)), sh - 36)

    def _draw_skin_select(self) -> None:
        sw, sh = self.screen.get_size()
        assert self.profile is not None and self.player is not None
        unlocked = self.profile.get_unlocked_skins()

        # ─── Header ────────────────────────────────────────────────────
        title = self.font_big.render("Skins", True, C.BITCOIN_ORANGE)
        self.screen.blit(title, title.get_rect(midtop=(sw // 2, 22)))
        wallet = self.font_small.render(
            f"Wallet: {self.player.energy_current} Energy",
            True, (180, 220, 180))
        self.screen.blit(wallet, wallet.get_rect(midtop=(sw // 2, 90)))

        # ─── 4x3 grid of 12 main skins ────────────────────────────────
        cols = 4
        rows = 3
        # Card heights bumped 130 -> 148 to give the sprite -> name gap
        # real breathing room (was only 5px between sprite bottom and name
        # top, which looked crowded with the bold name font).
        card_w, card_h = 170, 148
        gap = 14
        grid_w = cols * card_w + (cols - 1) * gap
        start_x = (sw - grid_w) // 2
        start_y = 130
        self._skin_card_rects: list[pygame.Rect] = []

        # 13 entries total: 12 main + 1 secret.
        entries = [(k, n, c, False) for k, n, c in C.SKINS]
        entries.append((C.SECRET_SKIN_KEY, C.SECRET_SKIN_NAME, 0, True))

        for i in range(len(C.SKINS)):
            key, name, cost, _is_secret = entries[i]
            r, c = divmod(i, cols)
            x = start_x + c * (card_w + gap)
            y = start_y + r * (card_h + gap)
            rect = pygame.Rect(x, y, card_w, card_h)
            self._skin_card_rects.append(rect)
            self._draw_skin_card(rect, key, name, cost, unlocked,
                                 is_secret=False, is_cursor=(i == self.skin_cursor))

        # ─── Secret card row (full-width-ish, distinct treatment) ─────
        secret_idx = len(C.SKINS)
        secret_key, secret_name, _, _ = entries[secret_idx]
        # Wider secret card so the locked-state message + buyout amount
        # actually fit beside the icon without overflowing (v0.13.34).
        secret_w = 640
        secret_h = 92
        secret_x = (sw - secret_w) // 2
        secret_y = start_y + rows * (card_h + gap) + 10
        secret_rect = pygame.Rect(secret_x, secret_y, secret_w, secret_h)
        self._skin_card_rects.append(secret_rect)
        self._draw_skin_card(secret_rect, secret_key, secret_name, 0, unlocked,
                             is_secret=True,
                             is_cursor=(self.skin_cursor == secret_idx))

        # ─── Focused skin tagline + footer ────────────────────────────
        fkey, fname, _cost, _secret = entries[self.skin_cursor]
        desc = C.SKIN_DESC.get(fkey, "")
        tag_y = secret_y + secret_h + 18
        if tag_y < sh - 50:
            self._wrap_text(desc, 60, tag_y, sw - 120, (200, 200, 200),
                            center_x=sw // 2)

        # Adaptive footer.
        is_unlocked = self.skin_cursor < len(C.SKINS) and \
            C.SKIN_KEYS[self.skin_cursor] in unlocked
        if self.skin_cursor == secret_idx:
            is_unlocked = C.SECRET_SKIN_KEY in unlocked
        if is_unlocked and self.player.skin != fkey:
            action = "[Space] equip"
        elif not is_unlocked:
            action = "[Space] buy"
        else:
            action = ""
        bits = ["arrows choose"]
        if action:
            bits.append(action)
        bits.append("Backspace default")
        bits.append("Esc back")
        footer = "    ".join(bits)
        self._center(self.font_small.render(footer, True, (160, 160, 160)),
                     sh - 22)

    def _draw_skin_card(self, rect: pygame.Rect, key: str, name: str,
                        cost: int, unlocked_set, is_secret: bool,
                        is_cursor: bool) -> None:
        """Draw a single skin card — uniform layout, sprite always visible."""
        assert self.player is not None
        is_unlocked = key in unlocked_set
        is_equipped = (self.player.skin == key)
        x, y, w, h = rect.x, rect.y, rect.width, rect.height
        ccx = x + w // 2

        # Background.
        if is_secret:
            rain = sprites.binary_rain_layer(
                w - 4, h - 4, self.milestones_elapsed, unlocked=is_unlocked)
            self.screen.blit(rain, (x + 2, y + 2))
        else:
            bg = (50, 38, 18) if is_cursor else (28, 26, 36)
            pygame.draw.rect(self.screen, bg, rect)

        # Border (single clear state).
        if is_cursor:
            pygame.draw.rect(self.screen, C.BITCOIN_ORANGE, rect, 4)
        elif is_equipped:
            pygame.draw.rect(self.screen, C.GOLD_YELLOW, rect, 3)
        elif is_unlocked:
            pygame.draw.rect(self.screen, (190, 190, 190), rect, 2)
        elif is_secret:
            pygame.draw.rect(self.screen, C.GOLD_YELLOW, rect, 2)
        else:
            pygame.draw.rect(self.screen, (80, 80, 90), rect, 2)

        if is_secret:
            # Solid dark backdrop OVER the rain so text is always readable.
            tint = pygame.Surface((w - 4, h - 4), pygame.SRCALPHA)
            tint.fill((10, 10, 16, 200))
            self.screen.blit(tint, (x + 2, y + 2))
            # Icon on the LEFT, name + state on the RIGHT.
            icon_size = h - 20
            icon_y = y + 10
            if is_unlocked:
                icon = pygame.transform.scale(
                    sprites.skin_sprite(key), (icon_size, icon_size))
            else:
                icon = sprites.secret_locked_sprite(icon_size)
            self.screen.blit(icon, (x + 10, icon_y))
            tx = x + icon_size + 26
            nm = self.font_med.render(name, True, C.STINKN_YELLOW)
            self.screen.blit(nm, (tx, y + 12))
            if is_equipped:
                state_text = "EQUIPPED"
                state_color = C.GOLD_YELLOW
            elif is_unlocked:
                state_text = "owned (Stink'n)"
                state_color = (180, 230, 180)
            else:
                # Only surface the buyout once the player has met the
                # Triple Crown prerequisite. Otherwise show "LOCKED" so the
                # buyout doesn't read as a shortcut.
                from cantillon_crush.milestones import triple_crown_met as _tc
                if _tc(self._milestone_state()):
                    state_text = f"Buyout: {C.SECRET_SKIN_BUYOUT_ENERGY:,} Energy"
                    state_color = (C.GOLD_YELLOW
                                   if self.player.energy_current >= C.SECRET_SKIN_BUYOUT_ENERGY
                                   else (200, 160, 100))
                else:
                    state_text = "LOCKED — beat all levels + own all items"
                    state_color = (200, 160, 100)
            # Auto-shrink the status line if it'd overflow the right edge
            # of the wider card (e.g. localized strings later).
            st = self.font_small.render(state_text, True, state_color)
            avail = (x + w - 12) - tx
            if st.get_width() > avail:
                scale = avail / st.get_width()
                st = pygame.transform.scale(
                    st, (int(st.get_width() * scale), int(st.get_height() * scale)))
            self.screen.blit(st, (tx, y + 52))
            return

        # Main grid card layout (148px tall): sprite top, name middle,
        # state bottom — gaps re-balanced to ~14px between each row so
        # nothing reads as crowded.
        spr_size = 56
        spr = pygame.transform.scale(sprites.skin_sprite(key), (spr_size, spr_size))
        if not is_unlocked:
            dim = pygame.Surface((spr_size, spr_size), pygame.SRCALPHA)
            dim.fill((0, 0, 0, 150))
            spr = spr.copy()
            spr.blit(dim, (0, 0))
        self.screen.blit(spr, spr.get_rect(center=(ccx, y + 38)))

        name_color = C.WHITE if is_unlocked else (130, 130, 140)
        nm = self.font_small.render(name, True, name_color)
        if nm.get_width() > w - 12:
            scale = (w - 12) / nm.get_width()
            nm = pygame.transform.scale(
                nm, (int(nm.get_width() * scale), int(nm.get_height() * scale)))
        self.screen.blit(nm, nm.get_rect(center=(ccx, y + 92)))

        # State line.
        if is_equipped:
            state_text = "EQUIPPED"
            state_color = C.GOLD_YELLOW
        elif is_unlocked:
            state_text = "owned"
            state_color = (180, 180, 180)
        else:
            state_text = f"{cost} Energy"
            state_color = (220, 180, 100)
        st = self.font_small.render(state_text, True, state_color)
        self.screen.blit(st, st.get_rect(center=(ccx, y + 124)))

    def _draw_attachment_select(self) -> None:
        """3 attachment cards — same Currency-screen pattern: uniform cards,
        single state line, focused-only description at bottom."""
        sw, sh = self.screen.get_size()
        assert self.profile is not None and self.player is not None
        title = self.font_big.render("Attachments", True, C.BITCOIN_ORANGE)
        self.screen.blit(title, title.get_rect(midtop=(sw // 2, 36)))
        sub = self.font_small.render(
            "Radiate sparks off your shots — each hits for a % of ammo damage.",
            True, (200, 200, 200))
        self.screen.blit(sub, sub.get_rect(midtop=(sw // 2, 100)))
        wallet = self.font_small.render(
            f"Wallet: {self.player.energy_current} Energy",
            True, (180, 220, 180))
        self.screen.blit(wallet, wallet.get_rect(midtop=(sw // 2, 128)))

        # ─── 3 evenly-spaced cards ────────────────────────────────────
        n = len(C.ATTACHMENTS)
        gap = 24
        card_w = min(280, (sw - 80 - (n - 1) * gap) // n)
        card_h = 260
        start_x = (sw - (n * card_w + (n - 1) * gap)) // 2
        y = 180
        self._att_card_rects: list[pygame.Rect] = []

        for i, (key, name, cost, mult, _r, _t, _s, _col, _desc) in enumerate(C.ATTACHMENTS):
            x = start_x + i * (card_w + gap)
            rect = pygame.Rect(x, y, card_w, card_h)
            self._att_card_rects.append(rect)
            is_cursor = (i == self.attachment_cursor)
            is_owned = key in self.player.owned_attachments
            is_equipped = (self.player.attachment == key)
            ccx = x + card_w // 2

            bg = (50, 38, 18) if is_cursor else (28, 26, 36)
            pygame.draw.rect(self.screen, bg, rect)
            if is_cursor:
                pygame.draw.rect(self.screen, C.BITCOIN_ORANGE, rect, 4)
            elif is_equipped:
                pygame.draw.rect(self.screen, C.GOLD_YELLOW, rect, 3)
            elif is_owned:
                pygame.draw.rect(self.screen, (190, 190, 190), rect, 2)
            else:
                pygame.draw.rect(self.screen, (80, 80, 90), rect, 2)

            # Spark preview row (fan of 5 sparks, dimmed if locked).
            preview_y = y + 50
            for ang in (-50, -25, 0, 25, 50):
                spark = sprites.attachment_spark_sprite(key, 40, ang)
                if not is_owned:
                    spark = spark.copy()
                    dim = pygame.Surface(spark.get_size(), pygame.SRCALPHA)
                    dim.fill((0, 0, 0, 120))
                    spark.blit(dim, (0, 0))
                self.screen.blit(spark, spark.get_rect(
                    center=(ccx + int(ang * 1.6), preview_y)))

            # Name + damage multiplier line.
            name_color = C.WHITE if is_owned else (160, 160, 170)
            nm = self.font_med.render(name, True, name_color)
            if nm.get_width() > card_w - 16:
                scale = (card_w - 16) / nm.get_width()
                nm = pygame.transform.scale(
                    nm, (int(nm.get_width() * scale), int(nm.get_height() * scale)))
            self.screen.blit(nm, nm.get_rect(center=(ccx, y + 130)))
            mult_pct = f"{int(round(mult * 100))}% of ammo damage"
            mp = self.font_small.render(mult_pct, True, (200, 200, 120))
            self.screen.blit(mp, mp.get_rect(center=(ccx, y + 165)))

            # State line.
            if is_equipped:
                state_text = "EQUIPPED"
                state_color = C.GOLD_YELLOW
            elif is_owned:
                state_text = "owned"
                state_color = (180, 180, 180)
            else:
                state_text = f"{cost} Energy"
                state_color = (C.GOLD_YELLOW
                               if self.player.energy_current >= cost
                               else (220, 180, 100))
            st = self.font_med.render(state_text, True, state_color)
            self.screen.blit(st, st.get_rect(center=(ccx, y + card_h - 36)))

        # ─── Focused-only description at the bottom ──────────────────
        focused = C.ATTACHMENTS[self.attachment_cursor]
        focused_key, _, _, _, _, _, _, _, focused_desc = focused
        desc_y = y + card_h + 20
        self._wrap_text(focused_desc, 60, desc_y, sw - 120,
                        (200, 200, 200), center_x=sw // 2)

        # ─── Adaptive footer ─────────────────────────────────────────
        is_owned = focused_key in self.player.owned_attachments
        is_equipped = (self.player.attachment == focused_key)
        if is_equipped:
            action = ""
        elif is_owned:
            action = "[Space] equip"
        else:
            action = "[Space] buy"
        bits = ["L/R choose"]
        if action:
            bits.append(action)
        bits.append("Backspace remove")
        bits.append("Esc back")
        self._center(self.font_small.render("    ".join(bits), True, (160, 160, 160)),
                     sh - 24)

    def _draw_milestones(self) -> None:
        sw, sh = self.screen.get_size()
        assert self.profile is not None and self.player is not None
        self.milestone_cursor = max(0, min(
            len(C.MILESTONES) - 1, self.milestone_cursor))
        met = set(self.profile.milestones_met)

        # ─── Header: Stink'n logo + "MILESTONES" in green caps ───────
        # Reads visually as "Stink'n MILESTONES" — the logo on the left
        # supplies the "Stink'n" half so the user can see at a glance
        # which screen they're on.
        logo_h = 96
        logo = sprites.stinkn_logo(int(logo_h * 1.8))
        hdr_text = self.font_big.render("MILESTONES", True, (90, 200, 110))
        gap = 18
        total_w = logo.get_width() + gap + hdr_text.get_width()
        x0 = (sw - total_w) // 2
        logo_y = 8
        self.screen.blit(logo, (x0, logo_y))
        text_y = logo_y + (logo.get_height() - hdr_text.get_height()) // 2
        self.screen.blit(hdr_text, (x0 + logo.get_width() + gap, text_y))
        hdr_y = logo_y + logo.get_height() + 6

        # ─── 4x3 grid of compact milestone cards ──────────────────────
        cols = 4
        card_w, card_h = 200, 110
        gap = 12
        grid_w = cols * card_w + (cols - 1) * gap
        start_x = (sw - grid_w) // 2
        start_y = hdr_y + 36

        # Pre-render binary rain once per frame for any secret-card slot.
        rain_locked = sprites.binary_rain_layer(
            card_w - 4, card_h - 4, self.milestones_elapsed, unlocked=False)
        rain_unlocked = sprites.binary_rain_layer(
            card_w - 4, card_h - 4, self.milestones_elapsed, unlocked=True)

        # Track card rects so MOUSEBUTTONDOWN can map a click back to a
        # milestone index (added v0.13.35).
        self._milestone_card_rects: list[pygame.Rect] = []

        for i, (key, title, _desc, strain, kind, _thr) in enumerate(C.MILESTONES):
            r, c = divmod(i, cols)
            x = start_x + c * (card_w + gap)
            y = start_y + r * (card_h + gap)
            unlocked = key in met
            is_secret = (kind == "secret_completed")
            is_cursor = (i == self.milestone_cursor)
            self._milestone_card_rects.append(
                pygame.Rect(x, y, card_w, card_h))

            # Card background.
            if is_secret:
                rain = rain_unlocked if unlocked else rain_locked
                self.screen.blit(rain, (x + 2, y + 2))
            else:
                bg = (50, 38, 18) if is_cursor else (28, 24, 34)
                pygame.draw.rect(self.screen, bg, (x, y, card_w, card_h))

            # Single clear border state.
            if is_cursor:
                pygame.draw.rect(self.screen, C.BITCOIN_ORANGE,
                                 (x, y, card_w, card_h), 4)
            elif is_secret:
                col = C.GOLD_YELLOW if not unlocked else C.BITCOIN_ORANGE
                pygame.draw.rect(self.screen, col,
                                 (x, y, card_w, card_h), 3 if unlocked else 2)
            elif unlocked:
                pygame.draw.rect(self.screen, C.STINKN_YELLOW,
                                 (x, y, card_w, card_h), 3)
            else:
                pygame.draw.rect(self.screen, (80, 80, 90),
                                 (x, y, card_w, card_h), 2)

            # Icon (left side) + title (right side).
            icon_size = card_h - 24
            icon_y = y + 12
            if is_secret and not unlocked:
                icon = sprites.secret_locked_sprite(icon_size)
            else:
                # Lit flame iff the milestone is met — the wick stays
                # there either way, so locked candles still read as
                # "ready to light".
                icon = sprites.candle_sprite(strain, icon_size,
                                              unlocked=unlocked)
            self.screen.blit(icon, (x + 10, icon_y))

            # Title + status to the right of the icon, stacked.
            tx = x + icon_size + 22
            tw = card_w - (icon_size + 30)
            title_color = (C.STINKN_YELLOW if unlocked
                           else (160, 160, 170))
            t = self.font_small.render(title, True, title_color)
            if t.get_width() > tw:
                scale = tw / t.get_width()
                t = pygame.transform.scale(
                    t, (int(t.get_width() * scale), int(t.get_height() * scale)))
            self.screen.blit(t, (tx, y + 24))
            status_text = "MET" if unlocked else "—"
            status_color = C.GOLD_YELLOW if unlocked else (120, 120, 130)
            st = self.font_small.render(status_text, True, status_color)
            self.screen.blit(st, (tx, y + card_h - 30))

        # ─── Focused milestone detail panel + adaptive footer ─────────
        focused = C.MILESTONES[self.milestone_cursor]
        f_key, f_title, f_desc, _f_strain, _f_kind, _f_thr = focused
        detail_y = start_y + 3 * (card_h + gap) + 18
        if detail_y < sh - 80:
            t = self.font_med.render(f_title, True, C.BITCOIN_ORANGE)
            self.screen.blit(t, t.get_rect(midtop=(sw // 2, detail_y)))
            self._wrap_text(f_desc, 80, detail_y + 38, sw - 160,
                            (210, 210, 210), center_x=sw // 2)

        # Adaptive footer.
        secret_done = self.profile.settings.get("secret_completed", False)
        bits = [f"Met: {len(met)}/{len(C.MILESTONES)}",
                f"Lifetime Energy: {self.player.energy_lifetime}",
                "arrows browse"]
        if not secret_done:
            bits.append(f"[B] Buy Jekyll Survivor: {C.SECRET_BUYOUT_ENERGY:,}")
        bits.append("Esc back")
        self._center(self.font_small.render("    ".join(bits), True, (170, 170, 170)),
                     sh - 22)

    def _draw_info(self) -> None:
        sw, sh = self.screen.get_size()
        self._center(self.font_big.render("Field Guide", True, C.BITCOIN_ORANGE), 44)

        # (sprite-getter, name, description, color)
        def enemy_icon(et, glow=False, quantum=False, coldcard=False):
            return pygame.transform.scale(
                sprites.enemy_sprite(et, "$", glow, quantum, coldcard), (40, 40))

        rows = [
            (enemy_icon(C.EnemyType.DOLLAR_BILL), "Evil Fiat",
             "Basic dollar. 1 hit. The bread-and-butter foe.", C.WHITE),
            (enemy_icon(C.EnemyType.HYPERINFLATION_NOTE), "Hyperinflation Note",
             "Red, fast, zigzags. 2 hits. Denomination grows each era.", (230, 120, 120)),
            (enemy_icon(C.EnemyType.STABLECOIN), "Stablecoin",
             "Teal pegged token. 2 hits. Fought in the Bitcoin era.", (90, 210, 200)),
            (enemy_icon(C.EnemyType.CBDC_DRONE), "CBDC Drone",
             "Homes in on you. 3 hits. Fought in the laser-eyes era.", (120, 170, 240)),
            (enemy_icon(C.EnemyType.DOLLAR_BILL, glow=True), "Orange Laser (rare)",
             "Glowing dollar. Shoot it for a 7s orange insta-kill laser.", C.BITCOIN_ORANGE),
            (enemy_icon(C.EnemyType.DOLLAR_BILL, quantum=True), "Quantum Bomb (very rare)",
             "Purple atom dollar. Clears the screen + freezes the banker 3s.", (200, 150, 255)),
            (enemy_icon(C.EnemyType.DOLLAR_BILL, coldcard=True), "Coldcard mk5 (very rare)",
             f"Orange wallet, homes in. Shoot/touch: +1 life (max {C.PLAYER_MAX_LIVES}).",
             C.BITCOIN_ORANGE),
        ]
        y = 110
        for icon, name, desc, color in rows:
            self.screen.blit(icon, (sw // 2 - 320, y))
            self.screen.blit(self.font_med.render(name, True, color), (sw // 2 - 270, y - 4))
            self.screen.blit(self.font_small.render(desc, True, (200, 200, 200)), (sw // 2 - 270, y + 24))
            y += 70

        self._center(self.font_small.render("Press any key to return", True, (170, 170, 170)), sh - 40)

    def _draw_level_select(self) -> None:
        sw, sh = self.screen.get_size()
        assert self.profile is not None and self.player is not None
        max_level = C.highest_unlocked_level(
            self.profile.highest_level_completed,
            all_skins_owned=self.profile.all_main_skins_owned())

        # Vertical list, newest first; window scrolls to keep the cursor visible.
        # If Triple Crown is met, the secret Jekyll level appears at the very top.
        levels_desc = list(range(max_level, 0, -1))
        from cantillon_crush.milestones import triple_crown_met
        secret_open = (triple_crown_met(self._milestone_state()) or
                       bool(self.profile.settings.get("secret_completed", False)))
        if secret_open:
            levels_desc.insert(0, C.SECRET_LEVEL_NUMBER)

        # ─── Top preview panel: large emblem + name + historical description
        # for whichever level the cursor is currently focused on. Replaces the
        # tiny inline emblems with one big focused presentation. ────────────
        focus = self.level_cursor if self.level_cursor in levels_desc else levels_desc[0]
        is_focus_secret = (focus == C.SECRET_LEVEL_NUMBER)
        if is_focus_secret:
            fname, fkey = C.SECRET_LEVEL_NAME, C.SECRET_LEVEL_EMBLEM
            fdesc = "Three Jekyll Island plotters at once. Boosted special drops."
        else:
            fname, fkey = C.level_theme(focus)
            fdesc = C.level_description(focus)

        # Big emblem on the left of the preview panel.
        preview_y = 50
        emblem_big = sprites.level_emblem(fkey, 130)
        self.screen.blit(emblem_big, (sw // 2 - 360, preview_y))
        # Title + level number to the right of the emblem.
        title_color = C.GOLD_YELLOW if is_focus_secret else C.BITCOIN_ORANGE
        prefix = "???" if is_focus_secret else f"Level {focus}"
        title_surf = self.font_big.render(prefix, True, title_color)
        self.screen.blit(title_surf, (sw // 2 - 210, preview_y + 6))
        name_surf = self.font_med.render(fname, True, C.WHITE)
        self.screen.blit(name_surf, (sw // 2 - 210, preview_y + 72))
        # Wrap the historical description under the title.
        self._wrap_text(fdesc, sw // 2 - 210, preview_y + 120, 580, (210, 210, 210))

        # ─── Compact list below the preview panel ──────────────────────────
        list_top = preview_y + 200
        self._center(self.font_small.render(
            "[Up/Down] move  [Space] play  [Esc] back",
            True, (180, 180, 180)), list_top)

        visible = 8
        idx = levels_desc.index(focus)
        start = max(0, min(idx - visible // 2, max(0, len(levels_desc) - visible)))
        shown = levels_desc[start:start + visible]

        if start > 0:
            self._center(self.font_small.render("^ newer", True, (140, 140, 140)), list_top + 32)
        y = list_top + 64
        row_w = 600
        for n in shown:
            is_cursor = (n == self.level_cursor)
            is_secret = (n == C.SECRET_LEVEL_NUMBER)
            is_newest = (n == max_level) and not is_secret
            if is_secret:
                tname, tkey = C.SECRET_LEVEL_NAME, C.SECRET_LEVEL_EMBLEM
                label = f"???  {tname}"
            else:
                tname, tkey = C.level_theme(n)
                suffix = "  (newest)" if is_newest else ""
                label = f"Lv {n}  {tname}{suffix}"
            if is_secret:
                color = C.BITCOIN_ORANGE if is_cursor else C.GOLD_YELLOW
            else:
                color = C.BITCOIN_ORANGE if is_cursor else (C.GOLD_YELLOW if is_newest else C.WHITE)
            if is_cursor:
                pygame.draw.rect(self.screen, (70, 55, 20),
                                 (sw // 2 - row_w // 2, y - 22, row_w, 44))
                pygame.draw.rect(self.screen, C.BITCOIN_ORANGE,
                                 (sw // 2 - row_w // 2, y - 22, row_w, 44), 2)
            emblem = sprites.level_emblem(tkey, 36)
            self.screen.blit(emblem, emblem.get_rect(
                center=(sw // 2 - row_w // 2 + 28, y)))
            # Scale-to-fit so labels like "Lv 1  Barter & Cattle  (newest)"
            # don't overflow the right side of the 600px cursor box
            # (v0.13.66). Available width = row_w - emblem offset - padding.
            surf = self.font_med.render(label, True, color)
            avail_w = row_w - 64 - 14
            if surf.get_width() > avail_w:
                scale = avail_w / surf.get_width()
                surf = pygame.transform.scale(
                    surf, (int(surf.get_width() * scale),
                            int(surf.get_height() * scale)))
            self.screen.blit(surf, surf.get_rect(
                midleft=(sw // 2 - row_w // 2 + 64, y)))
            # Row spacing 48 -> 54 so the 44px-tall orange cursor box has
            # 10px clearance to the next row instead of 4px (was too tight
            # with bold font_med rendering).
            y += 54
        if start + visible < len(levels_desc):
            self._center(self.font_small.render("v older", True, (140, 140, 140)), y + 4)

    def _draw_character_select(self) -> None:
        sw, sh = self.screen.get_size()
        assert self.profile is not None and self.player is not None
        unlocked = self.player.unlocked_tiers()
        # v0.13.75: once the Stink'n Candle skin is owned, the Currency
        # screen grows a 6th card — the Stink'n Purple special ammo. It's
        # always "unlocked" alongside the skin and equipping it clears
        # the normal tier ammo until the player picks a different card.
        tiers: list = list(C.Tier)
        stinkn_unlocked = C.SECRET_SKIN_KEY in self.player.owned_skins
        if stinkn_unlocked:
            tiers.append(C.STINKN_AMMO_KEY)
        self.tier_cursor = max(0, min(len(tiers) - 1, self.tier_cursor))

        # ─── Header ────────────────────────────────────────────────────
        title = self.font_big.render("Currency", True, C.BITCOIN_ORANGE)
        self.screen.blit(title, title.get_rect(midtop=(sw // 2, 36)))
        wallet_line = self.font_small.render(
            f"Wallet: {self.player.energy_current} Energy",
            True, (180, 220, 180))
        self.screen.blit(wallet_line,
                         wallet_line.get_rect(midtop=(sw // 2, 110)))

        # ─── Card grid: 5 evenly-spaced cards, uniform layout ──────────
        n = len(tiers)
        gap = 16
        card_w = (sw - 80 - (n - 1) * gap) // n
        card_h = 200
        card_y = 160
        start_x = (sw - (n * card_w + (n - 1) * gap)) // 2
        self._tier_card_rects: list[pygame.Rect] = []

        for i, tier in enumerate(tiers):
            x = start_x + i * (card_w + gap)
            rect = pygame.Rect(x, card_y, card_w, card_h)
            self._tier_card_rects.append(rect)
            is_stinkn = (tier == C.STINKN_AMMO_KEY)
            if is_stinkn:
                is_unlocked = stinkn_unlocked
                is_equipped = self.player.stinkn_ammo_selected
            else:
                is_unlocked = tier in unlocked
                is_equipped = (tier == self.player.selected_tier
                                and not self.player.stinkn_ammo_selected)
            is_focused = (i == self.tier_cursor)

            # Subtle card background (warm for focused).
            bg = (50, 38, 18) if is_focused else (28, 26, 36)
            pygame.draw.rect(self.screen, bg, rect)

            # Single clear border state per card:
            #   focused: thick orange    equipped: gold    locked: gray
            #   unlocked-but-not-equipped: white
            if is_focused:
                pygame.draw.rect(self.screen, C.BITCOIN_ORANGE, rect, 4)
            elif is_equipped:
                pygame.draw.rect(self.screen, C.GOLD_YELLOW, rect, 3)
            elif is_unlocked:
                pygame.draw.rect(self.screen, (190, 190, 190), rect, 2)
            else:
                pygame.draw.rect(self.screen, (80, 80, 90), rect, 2)

            ccx = x + card_w // 2

            # Tier sprite — always visible, just dimmed when locked.
            if is_stinkn:
                # Larger purple-fireball icon for the synthetic Stink'n card.
                base = sprites.stinkn_projectile_sprite()
                spr = pygame.transform.scale(base, (80, 80))
            else:
                spr = pygame.transform.scale(sprites.player_sprite(tier), (80, 80))
            if not is_unlocked:
                dim = pygame.Surface((80, 80), pygame.SRCALPHA)
                dim.fill((0, 0, 0, 140))
                spr = spr.copy()
                spr.blit(dim, (0, 0))
            self.screen.blit(spr, spr.get_rect(center=(ccx, card_y + 60)))

            # Name row — shrink-to-fit so wider names like "COWRIE SHELLS"
            # don't overflow narrow cards.
            name_color = C.WHITE if is_unlocked else (130, 130, 140)
            display_name = (C.STINKN_AMMO_NAME if is_stinkn
                             else C.CURRENCY_NAME[tier]).upper()
            name = self.font_med.render(display_name, True, name_color)
            if name.get_width() > card_w - 16:
                scale = (card_w - 16) / name.get_width()
                name = pygame.transform.scale(
                    name, (int(name.get_width() * scale),
                           int(name.get_height() * scale)))
            self.screen.blit(name, name.get_rect(center=(ccx, card_y + 130)))

            # State row: EQUIPPED / LOCKED / cost.
            if is_equipped:
                state = self.font_small.render("EQUIPPED", True, C.GOLD_YELLOW)
            elif is_unlocked:
                state = self.font_small.render("owned", True, (180, 180, 180))
            elif is_stinkn:
                # Locked Stink'n card never shows here (only appended once
                # the skin is owned) but keep the branch defensive.
                state = self.font_small.render("Locked", True, (220, 180, 100))
            else:
                state = self.font_small.render(
                    f"{C.TIER_ENERGY_COST[tier]} Energy",
                    True, (220, 180, 100))
            self.screen.blit(state, state.get_rect(center=(ccx, card_y + 168)))

        # ─── One-line tagline strip for the focused tier ──────────────
        focused_tier = tiers[self.tier_cursor]
        focused_is_stinkn = (focused_tier == C.STINKN_AMMO_KEY)
        if focused_is_stinkn:
            tag = C.STINKN_AMMO_TAGLINE
        else:
            tag = _TIER_TAGLINE.get(focused_tier, "")
        if tag:
            tag_y = card_y + card_h + 32
            self._center(self.font_small.render(tag, True, (200, 200, 200)), tag_y)

        # ─── Compact footer ───────────────────────────────────────────
        next_tier = self.player.next_unlock_tier()
        if focused_is_stinkn:
            already = self.player.stinkn_ammo_selected
            action_hint = "" if already else "[Enter] equip"
        elif next_tier is not None and focused_tier == next_tier and \
                focused_tier not in unlocked:
            action_hint = "[Enter] unlock"
        elif focused_tier in unlocked and (
                focused_tier != self.player.selected_tier
                or self.player.stinkn_ammo_selected):
            action_hint = "[Enter] equip"
        else:
            action_hint = ""
        bits = ["L/R choose"]
        if action_hint:
            bits.append(action_hint)
        bits.append("Esc back")
        footer = "    ".join(bits)
        self._center(self.font_small.render(footer, True, (160, 160, 160)),
                     sh - 30)

        # Confirmation modal sits on top of everything.
        if self.pending_unlock_confirm:
            self._draw_unlock_confirm_overlay()

    def _draw_unlock_confirm_overlay(self) -> None:
        sw, sh = self.screen.get_size()
        assert self.player is not None
        nxt = self.player.next_unlock_tier()
        if nxt is None:
            return
        cost = self.player.next_unlock_cost()
        wallet = self.player.energy_current

        # Heavy dim so the screen beneath stops competing for attention.
        dim = pygame.Surface((sw, sh), pygame.SRCALPHA)
        dim.fill((0, 0, 0, 220))
        self.screen.blit(dim, (0, 0))

        # Modal panel — centered, generous padding.
        panel_w, panel_h = min(640, sw - 80), 260
        px = (sw - panel_w) // 2
        py = (sh - panel_h) // 2
        pygame.draw.rect(self.screen, (24, 22, 32), (px, py, panel_w, panel_h))
        pygame.draw.rect(self.screen, C.BITCOIN_ORANGE,
                         (px, py, panel_w, panel_h), 3)

        # Top-line question.
        q = self.font_med.render(
            f"Unlock {C.CURRENCY_NAME[nxt].upper()}?",
            True, C.BITCOIN_ORANGE)
        self.screen.blit(q, q.get_rect(center=(sw // 2, py + 50)))

        # Cost detail.
        cost_line = self.font_med.render(
            f"Spend {cost} Energy", True, C.WHITE)
        self.screen.blit(cost_line,
                         cost_line.get_rect(center=(sw // 2, py + 110)))

        # Wallet-before/after, soft small text.
        after = wallet - cost
        sub = self.font_small.render(
            f"wallet {wallet}  ->  {after}",
            True, (180, 180, 200))
        self.screen.blit(sub, sub.get_rect(center=(sw // 2, py + 152)))

        # Two big clear buttons.
        confirm = self.font_med.render("[Y] Confirm",
                                       True, (140, 230, 150))
        cancel = self.font_med.render("[N] Cancel",
                                      True, (230, 140, 140))
        self.screen.blit(confirm,
                         confirm.get_rect(midright=(sw // 2 - 24, py + 210)))
        self.screen.blit(cancel,
                         cancel.get_rect(midleft=(sw // 2 + 24, py + 210)))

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
        # Slow horizontal star parallax during gameplay so the background
        # feels alive instead of static. Driven by the level's accumulated
        # elapsed time so the scroll rate is independent of framerate.
        self.screen.blit(
            sprites.background_surface(sw, sh, self._level_elapsed * 30),
            (0, 0))
        lvl = self.current_level
        for b in lvl.all_bankers():
            b.draw(self.screen)
            if b.current_speech:
                bubble = sprites.speech_bubble(b.current_speech, self.font_small)
                bx = max(4, min(sw - bubble.get_width() - 4, int(b.x) - bubble.get_width() // 4))
                by = max(4, int(b.y) - sprites.BANKER_H // 2 - bubble.get_height() - 4)
                self.screen.blit(bubble, (bx, by))
        for e in lvl.enemies:
            e.draw(self.screen)
        for p in lvl.player_projectiles:
            # v0.13.75: Stink'n Purple ammo (selected on the Currency screen
            # once the Stink'n Candle skin is unlocked) overrides the tier
            # art with an oversized purple fireball AND boosts damage to
            # STINKN_AMMO_DAMAGE. Equipped skin alone still drives the
            # smaller cosmetic purple fireball as before.
            if p.stinkn and not p.is_powerup:
                spr = sprites.stinkn_projectile_sprite()
                if p.spin:
                    spr = pygame.transform.rotate(spr, p.angle)
            elif self.player.skin == C.SECRET_SKIN_KEY:
                spr = sprites.stinkn_fireball_sprite(p.is_powerup)
            else:
                spr = sprites.projectile_sprite(p.tier, p.is_powerup)
            self.screen.blit(spr, spr.get_rect(center=(int(p.x), int(p.y))))
        # World events (asteroid + UFO) — drawn over enemies, under HUD.
        self._draw_world_events()
        # Radiating attachment sparks (cannabis leaves / energy swords /
        # pirate cutlasses). Render size bumped 26 -> 32 in v0.13.59 so
        # the now-fuller 9-leaflet cannabis fan + swords read cleanly at
        # gameplay distance.
        for spark in lvl.sparks:
            spr = sprites.attachment_spark_sprite(spark.attachment, 32, spark.angle)
            self.screen.blit(spr, spr.get_rect(center=(int(spark.x), int(spark.y))))
        # Kill particles (v0.13.89): tiny pixel sparks left at enemy
        # death points. Drawn as solid rects (pixel-art aesthetic) over
        # the play field but under the player so they read as background
        # debris, not foreground UI.
        for kp in lvl.kill_particles:
            # Fade by shrinking — keeps it pixel-clean (no alpha surfaces).
            t = max(0.0, min(1.0, kp.life / 0.30))
            if t > 0.5:
                size = kp.size + 1
            elif t > 0.15:
                size = kp.size
            else:
                size = max(1, kp.size - 1)
            self.screen.fill(kp.color, pygame.Rect(
                int(kp.x) - size // 2, int(kp.y) - size // 2, size, size))
        # Muzzle flash (v0.13.89): one-shot 3-rect glow at the player's
        # gun. Stays inside the retro look — just stacked solid pixels.
        for mf in lvl.muzzle_flashes:
            t = max(0.0, min(1.0, mf.life / 0.08))
            r = max(1, int(round(3 + 2 * t)))   # 5px at peak, 3px at end
            self.screen.fill(mf.color, pygame.Rect(
                int(mf.x) - r // 2, int(mf.y) - r // 2, r, r))
            # Cross-shape adds a tiny sparkle without smooth gradients.
            self.screen.fill(mf.color, pygame.Rect(
                int(mf.x) - r, int(mf.y), max(1, 2 * r - 1), 1))
            self.screen.fill(mf.color, pygame.Rect(
                int(mf.x), int(mf.y) - r, 1, max(1, 2 * r - 1)))
        self.player.draw(self.screen)
        # Quantum-bomb purple-flash screen effect: peaks at start,
        # fades out over 0.6s. Drawn AFTER everything so it veils the
        # whole play field briefly. Two stacked passes for richer color.
        if self._quantum_flash > 0:
            t = self._quantum_flash / 0.6   # 1.0 -> 0.0
            sw_, sh_ = self.screen.get_size()
            outer = pygame.Surface((sw_, sh_), pygame.SRCALPHA)
            outer.fill((160, 70, 220, int(160 * t)))
            self.screen.blit(outer, (0, 0))
            inner = pygame.Surface((sw_, sh_), pygame.SRCALPHA)
            inner.fill((255, 200, 255, int(80 * t)))
            self.screen.blit(inner, (0, 0), special_flags=pygame.BLEND_RGBA_ADD)
        # Player hit-flash (v0.13.89): brief red full-screen tint after
        # the player takes damage. Peaks at the start and fades out over
        # PLAYER_HIT_FLASH_SEC. Drawn over gameplay so the impact reads
        # instantly, but under the HUD so lives + score remain crisp.
        if self._player_hit_flash > 0:
            t = self._player_hit_flash / C.PLAYER_HIT_FLASH_SEC
            sw_, sh_ = self.screen.get_size()
            tint = pygame.Surface((sw_, sh_), pygame.SRCALPHA)
            tint.fill((220, 30, 30, int(140 * t)))
            self.screen.blit(tint, (0, 0))
        self._draw_hud()

    def _draw_hud(self) -> None:
        assert self.current_level is not None and self.player is not None
        lvl = self.current_level
        sw, _ = self.screen.get_size()
        heart = sprites.heart_sprite()
        for i in range(self.player.lives):
            self.screen.blit(heart, (10 + i * 22, 10))
        # Energy total only — levels unlock by completion now, so the
        # "tier ready" hint during gameplay was noise (v0.13.9).
        wallet_plus_run = self.player.energy_current + self.player.run_energy
        prog = f"Energy: {wallet_plus_run}"
        ps = self.font_small.render(prog, True, C.GOLD_YELLOW)
        self.screen.blit(ps, (sw // 2 - ps.get_width() // 2, 10))
        lvls = self.font_small.render(f"Level {lvl.level_number}", True, (180, 180, 180))
        self.screen.blit(lvls, (sw - lvls.get_width() - 10, 10))
        tname = self.font_small.render(lvl.theme_name, True, (150, 150, 160))
        self.screen.blit(tname, (sw - tname.get_width() - 10, 32))
        firing = f"Firing: {C.CURRENCY_NAME[self.player.selected_tier]}"
        if self.player.attachment:
            firing += f" + {C.ATTACHMENT_NAME[self.player.attachment]}"
        eq = self.font_small.render(firing, True, (200, 200, 100))
        self.screen.blit(eq, (10, 34))
        # Profile name in the left HUD column so the player can see whose
        # run is in progress at a glance (v0.13.59). Guest profiles get a
        # subtle tag so the no-save state isn't surprising at run-end.
        if self.profile is not None:
            pname = self.profile.username
            if getattr(self.profile, "is_guest", False):
                pname += " (guest)"
            pn = self.font_small.render(
                f"Player: {pname}", True, (150, 200, 170))
            self.screen.blit(pn, (10, 58))
        if self.player.powerup_active:
            pu = self.font_small.render(f"ORANGE LASER {self.player.powerup_time_remaining:.1f}s", True, C.BITCOIN_ORANGE)
            self.screen.blit(pu, (sw // 2 - pu.get_width() // 2, 34))

    def _draw_level_complete(self) -> None:
        sw, sh = self.screen.get_size()
        assert self.current_level is not None and self.player is not None and self.profile is not None
        lvl = self.current_level
        is_secret = lvl.is_secret

        # ─── Header: "LEVEL N COMPLETE" + theme name ───────────────────
        if is_secret:
            top_line = "SECRET LEVEL CLEARED"
            theme_name = C.SECRET_LEVEL_NAME
        else:
            top_line = f"LEVEL {lvl.level_number} COMPLETE"
            theme_name = lvl.theme_name
        self._center(self.font_big.render(top_line, True, C.BITCOIN_ORANGE),
                     sh // 2 - 150)
        self._center(self.font_med.render(theme_name, True, C.GOLD_YELLOW),
                     sh // 2 - 92)

        # ─── Currency + Attachment used + Earnings ────────────────────
        cur_name = C.CURRENCY_NAME[self.player.selected_tier].upper()
        att_key = self.player.attachment
        att_name = (C.ATTACHMENT_NAME.get(att_key, "").upper()
                    if att_key else "NONE")
        loadout = f"Fired with: {cur_name}   |   Attachment: {att_name}"
        self._center(self.font_small.render(
            loadout, True, C.GOLD_YELLOW), sh // 2 - 60)
        earned = lvl.energy_earned + C.LEVEL_COMPLETE_BONUS_COINS
        self._center(self.font_med.render(
            f"Earned {earned} Energy", True, C.WHITE), sh // 2 - 24)

        nxt = self.player.next_unlock_tier()
        if nxt is not None:
            cost = self.player.next_unlock_cost()
            wallet = self.player.energy_current
            cur_name = C.CURRENCY_NAME[nxt]
            if wallet >= cost:
                msg = f"Wallet: {wallet} Energy   |   {cur_name} ready (costs {cost})"
                color = C.GOLD_YELLOW
            else:
                msg = f"Wallet: {wallet} Energy   |   need {cost - wallet} more for {cur_name}"
                color = (200, 200, 120)
        else:
            wallet = self.player.energy_current
            msg = f"Wallet: {wallet} Energy   |   All currencies unlocked"
            color = (200, 200, 120)
        self._center(self.font_small.render(msg, True, color), sh // 2 + 4)

        # ─── Next Level section ───────────────────────────────────────
        # Secret level beat -> "Next: Main Menu". Otherwise show the
        # next level's number + theme + a one-line historical tagline.
        next_n = lvl.level_number + 1
        max_unlocked = C.highest_unlocked_level(
            self.profile.highest_level_completed,
            all_skins_owned=self.profile.all_main_skins_owned())
        if is_secret or next_n > max_unlocked:
            heading = "NEXT"
            line1 = "Return to menu"
            line2 = ""
        else:
            heading = f"NEXT  ->  LEVEL {next_n}"
            t_name, _ = C.level_theme(next_n)
            line1 = t_name
            line2 = C.level_description(next_n)
        self._center(self.font_med.render(heading, True, C.BITCOIN_ORANGE),
                     sh // 2 + 60)
        if line1:
            self._center(self.font_small.render(line1, True, C.WHITE),
                         sh // 2 + 100)
        if line2:
            self._wrap_text(line2, 60, sh // 2 + 124, sw - 120,
                            (200, 200, 200), center_x=sw // 2)

        self._center(self.font_small.render(
            "[Space] continue   [Esc] menu", True, (180, 180, 180)),
            sh - 30)

    def _draw_game_over(self) -> None:
        sw, sh = self.screen.get_size()
        lvl = self.current_level
        self._center(self.font_big.render("GAME OVER", True, (220, 60, 60)),
                     sh // 2 - 160)

        # Which level failed + theme.
        if lvl is not None:
            if lvl.is_secret:
                failed_label = "Secret level failed"
                theme = C.SECRET_LEVEL_NAME
            else:
                failed_label = f"Level {lvl.level_number} failed"
                theme = lvl.theme_name
            self._center(self.font_med.render(
                failed_label, True, C.GOLD_YELLOW), sh // 2 - 88)
            if theme:
                self._center(self.font_small.render(
                    theme, True, C.WHITE), sh // 2 - 48)
            # Partial-forfeit (v0.13.70): the player keeps a fraction of
            # what they earned this run. Show the split honestly so the
            # GAME OVER text matches what the wallet actually shows.
            kept_pct = int(C.DEATH_FORFEIT_FRACTION * 100)
            kept = int(lvl.energy_earned * C.DEATH_FORFEIT_FRACTION)
            forfeit = lvl.energy_earned - kept
            self._center(self.font_small.render(
                f"Earned this run: {lvl.energy_earned} Energy",
                True, (180, 180, 180)), sh // 2 - 22)
            self._center(self.font_small.render(
                f"Kept {kept_pct}%: {kept}    Forfeited: {forfeit}",
                True, (200, 160, 100)), sh // 2 + 4)
            self._center(self.font_small.render(
                f"Wallet: {self.player.energy_current} Energy",
                True, (200, 200, 120)), sh // 2 + 30)

        # Action prompts — Retry highlighted as primary action.
        self._center(self.font_med.render(
            "[Space] RETRY LEVEL",
            True, C.BITCOIN_ORANGE), sh // 2 + 80)
        self._center(self.font_small.render(
            "[Esc] Main menu",
            True, (180, 180, 180)), sh // 2 + 120)
