"""Audio playback — menu theme music + (future) gameplay tracks.

Menu music loops continuously across every non-gameplay screen (title,
profile select, login, main menu, character/skin/attachment/milestones/
level select, info). It stops when LEVEL_PLAYING starts and resumes when
the player returns to any menu screen.

Implementation notes:
- pygame.mixer.music is the right API for streamed background tracks: it
  streams from disk instead of fully decoding, supports loop = -1 for
  infinite repeat, and there's only one music slot (so playing a new track
  cleanly replaces the current one).
- Assets are loaded lazily and resolved relative to the package directory,
  so this works for both `python -m cantillon_crush` and a frozen .app
  (where `__file__` lives inside the bundle and assets/ is shipped via
  PyInstaller --add-data).
- Mixer init is wrapped in try/except so a machine without working audio
  (CI sandbox, headless test runner) doesn't crash the game; calls become
  silent no-ops.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pygame

# Track whether the mixer is actually available. Set on first init attempt.
_MIXER_OK: bool | None = None
# User-set mute state. Re-applied automatically after every play() call so
# track changes don't unmute on their own (v0.13.10).
_MUTED: bool = False
# What track key is currently playing, or None if nothing is.
_CURRENT_TRACK: str | None = None

# Loaded short SFX (pygame.mixer.Sound), keyed by name (e.g. 'impact').
# Loaded lazily on first init() so the mixer is ready.
_SFX: dict[str, "pygame.mixer.Sound"] = {}
# Last-play timestamp per SFX key — used to suppress rapid replays so the
# audio doesn't become a wall on high-DPS loadouts.
_SFX_LAST_PLAY: dict[str, float] = {}
# Minimum gap between consecutive plays of the same SFX (seconds).
_SFX_SUPPRESS_WINDOW = 0.08
# Master SFX volume — independent of the music volume controls.
SFX_VOLUME = 0.55
# Per-key volume multipliers applied on top of SFX_VOLUME at load time.
# The standard-enemy impact tick fires on every projectile hit, so it
# sits well below the rarer banker / alien sounds in the mix.
_SFX_VOLUME_MULT = {
    "impact": 0.10,       # very quiet — texture, not feedback (was 0.15)
    "banker_ouch": 1.0,
    "alien_laser": 1.0,
    "asteroid_whoosh": 0.95,
    "ufo_hum": 0.85,
}
# Loaded but stopped — used so resuming the menu theme after gameplay doesn't
# re-stream the file from disk every time.
_LOADED_TRACK: str | None = None
# Volume per category (0.0 to 1.0).
MENU_VOLUME = 0.55
GAMEPLAY_VOLUME = 0.45  # slightly quieter so SFX (planned) can sit on top

# Per-track linear gain multipliers used to even out perceived loudness across
# the bundled MP3s (so no track is jarringly louder than another). Apply at
# play time: effective_volume = base * _TRACK_GAIN.get(track_key, 1.0)
#
# Default = 1.0; populate this with measured offsets when we have ReplayGain
# numbers. Run scripts/measure_audio_levels.py to regenerate the values.
# Per-level intro-skip in seconds — for tracks with long uneventful intros,
# specify how many seconds to skip before the loop starts. Applies to
# gameplay tracks only (the menu theme always starts at 0:00).
# Default audio-start offset PER TRACK. Because most tiers share a single
# gameplay track across multiple levels, the right unit is the track, not
# the level — once a "skip the slow intro" decision is made for the gold
# track, it applies to every gold-tier level (v0.13.23 policy).
_TRACK_AUDIO_OFFSET: dict[str, float] = {
    "gameplay_cowrie": 13.0,   # L1/L2 — was per-level L1=11/L2=2, now unified
    "gameplay_silver": 1.0,    # L4/L5/L6/L7 — +1s per L6 request
    "gameplay_gold": 9.0,      # L8/L9/L10 (was 5/0/7) — unified +4s on L8
    "gameplay_bitcoin": 15.0,  # L11/L12/L13/L14 — was 10.0, +5s per L12 request
    "gameplay_laser": 0.0,     # L15/L16/L17
    "gameplay_secret": 0.0,    # L99
    "gameplay_kardashev": 0.0,  # L18 (Kardashev I bonus)
}

# Per-level overrides for tracks where one specific level needs a different
# offset than its track default (e.g. the very long L1 intro on the cowrie
# track). Entries here win over _TRACK_AUDIO_OFFSET.
_LEVEL_AUDIO_OFFSET: dict[int, float] = {
    # Currently empty — every track-sharing block is unified.
}


def _audio_offset_for_level(level_number: int) -> float:
    """Where to start the gameplay track for this level.

    Per-level override wins; otherwise fall back to the track default so a
    decision made for one level in a tier propagates to its siblings.
    """
    if level_number in _LEVEL_AUDIO_OFFSET:
        return _LEVEL_AUDIO_OFFSET[level_number]
    return _TRACK_AUDIO_OFFSET.get(_gameplay_track_for(level_number), 0.0)


_TRACK_GAIN: dict[str, float] = {
    # Conservative defaults pulled in by ear from the source MP3s:
    # - menu_theme is loudest (full-mix track), trim slightly
    # - the Andrew Brown gameplay tracks are quieter, leave at 1.0
    # - secret + laser tracks tend to be punchier, trim a hair
    "menu_theme":       0.85,
    "gameplay_cowrie":  1.00,
    "gameplay_silver":  1.00,
    "gameplay_gold":    1.00,
    "gameplay_bitcoin": 1.00,
    "gameplay_laser":   0.90,
    "gameplay_secret":  0.90,
    "gameplay_kardashev": 0.95,
}


def _effective_volume(track_key: str, base: float) -> float:
    """Apply the per-track loudness offset on top of the category base volume."""
    return max(0.0, min(1.0, base * _TRACK_GAIN.get(track_key, 1.0)))


# Per-tier gameplay tracks. The track for a given level is picked via
# constants.tier_for_level(level_number); the secret level (#99) maps to
# Tier.SATOSHI_LASER in that helper but takes its own dedicated track here.
def _gameplay_track_for(level_number: int) -> str:
    """Return the audio track key to play for a level, including the secret one."""
    # Lazy import to avoid a circular dep at module load.
    from cantillon_crush import constants as C

    if level_number == C.SECRET_LEVEL_NUMBER:
        return "gameplay_secret"
    # Kardashev bonus level gets its own dedicated track so the alien
    # fight doesn't reuse the Laser-block soundtrack.
    if level_number == C.BONUS_LEVEL_NUMBER:
        return "gameplay_kardashev"
    tier = C.tier_for_level(level_number)
    return {
        C.Tier.SEASHELLS: "gameplay_cowrie",
        C.Tier.SILVER: "gameplay_silver",
        C.Tier.GOLD: "gameplay_gold",
        C.Tier.BITCOIN: "gameplay_bitcoin",
        C.Tier.SATOSHI_LASER: "gameplay_laser",
    }.get(tier, "gameplay_cowrie")


def _assets_dir() -> Path:
    """Locate the bundled assets dir.

    Works for both source runs (`assets/` next to the package) and a frozen
    PyInstaller .app (where `--add-data assets:assets` places it next to the
    package inside Contents/Frameworks/).
    """
    pkg_dir = Path(__file__).resolve().parent
    candidates = [
        pkg_dir.parent / "assets",                  # source layout
        pkg_dir / "assets",                          # alternate
        Path(getattr(sys, "_MEIPASS", "")) / "assets",  # PyInstaller _MEIPASS
    ]
    for c in candidates:
        if c and c.is_dir():
            return c
    return pkg_dir.parent / "assets"   # best-effort fallback


def _track_path(key: str) -> Path | None:
    """Resolve a track key (e.g. 'menu_theme') to a real file path."""
    base = _assets_dir() / "audio"
    for ext in (".mp3", ".ogg", ".wav"):
        p = base / f"{key}{ext}"
        if p.is_file():
            return p
    return None


def init() -> bool:
    """Initialize the pygame mixer. Idempotent. Returns True if audio is ready.

    Retries silently if a previous attempt failed (closes code-review #8 —
    Bluetooth audio that connects 3s after launch shouldn't permanently
    silence the game). Successful inits are cached; failures are NOT cached.
    """
    global _MIXER_OK
    if _MIXER_OK is True:
        return True
    try:
        # 44.1 kHz / 16-bit / stereo — matches the menu theme MP3.
        # NOTE: pre_init only affects the NEXT mixer.init(), and is a no-op
        # if pygame.init() already auto-initialized the mixer (code-review
        # #13). It's still cheap and harmless on first launch.
        pygame.mixer.pre_init(frequency=44100, size=-16, channels=2, buffer=1024)
        pygame.mixer.init()
        _MIXER_OK = True
        _load_sfx()
    except (pygame.error, RuntimeError, OSError):
        # Don't cache the failure — next call will retry. OSError covers
        # ALSA / CoreAudio device-busy errors that aren't pygame.error.
        _MIXER_OK = None
        return False
    return _MIXER_OK


def play_menu_music() -> None:
    """Start (or resume) the looping menu theme. No-op if already playing."""
    global _CURRENT_TRACK, _LOADED_TRACK
    if not init():
        return
    if _CURRENT_TRACK == "menu_theme":
        return
    path = _track_path("menu_theme")
    if path is None:
        return
    try:
        if _LOADED_TRACK != "menu_theme":
            pygame.mixer.music.load(str(path))
        pygame.mixer.music.set_volume(_effective_volume("menu_theme", MENU_VOLUME))
        pygame.mixer.music.play(loops=-1)
        # Re-apply mute if it was set before this play() — pygame's play()
        # resumes audio even from a paused-mute state.
        if _MUTED:
            pygame.mixer.music.pause()
        # Only commit cache state after play() succeeds (code-review #9).
        _LOADED_TRACK = "menu_theme"
        _CURRENT_TRACK = "menu_theme"
    except pygame.error:
        # If playback fails (e.g. no audio device on the host), don't crash —
        # the game stays fully playable, just silent.
        _CURRENT_TRACK = None


def play_gameplay_music(level_number: int) -> None:
    """Start (or switch to) the looping gameplay track for the given level.

    Picks the track from the level's tier (cowrie/silver/gold/bitcoin/laser),
    with the secret level (#99) getting its own dedicated track. No-op if
    already playing the same track. If the file is missing, falls through to
    silence rather than crashing.
    """
    global _CURRENT_TRACK, _LOADED_TRACK
    if not init():
        return
    track = _gameplay_track_for(level_number)
    if _CURRENT_TRACK == track:
        return
    path = _track_path(track)
    if path is None:
        # No track for this tier on disk yet — fall through to silence.
        stop_music()
        return
    start_offset = _audio_offset_for_level(level_number)
    try:
        pygame.mixer.music.load(str(path))
        pygame.mixer.music.set_volume(_effective_volume(track, GAMEPLAY_VOLUME))
        # pygame.mixer.music.play(start=N) seeks to N seconds in BEFORE
        # playback begins. Looping after that point repeats the WHOLE
        # track (loop point is start of file), which is what we want.
        pygame.mixer.music.play(loops=-1, start=start_offset)
        if _MUTED:
            pygame.mixer.music.pause()
        _LOADED_TRACK = track
        _CURRENT_TRACK = track
    except pygame.error:
        _CURRENT_TRACK = None


def set_muted(muted: bool) -> None:
    """Pause/resume the current music track without losing position.

    Idempotent — safe to call repeatedly with the same value. Also
    stashes the state at module level so subsequent track changes
    (menu->gameplay etc.) re-apply the mute automatically.
    """
    global _MUTED
    _MUTED = bool(muted)
    if not init():
        return
    try:
        if _MUTED:
            pygame.mixer.music.pause()
        else:
            pygame.mixer.music.unpause()
    except pygame.error:
        pass


def stop_music() -> None:
    """Stop whatever's playing. Safe to call when nothing is."""
    global _CURRENT_TRACK
    if not init():
        return
    try:
        pygame.mixer.music.stop()
    except pygame.error:
        pass
    _CURRENT_TRACK = None


def set_menu_volume(volume: float) -> None:
    """Adjust the menu theme volume (0.0..1.0). Persists across stop/play."""
    global MENU_VOLUME
    MENU_VOLUME = max(0.0, min(1.0, volume))
    if not init():
        return
    if _CURRENT_TRACK == "menu_theme":
        try:
            pygame.mixer.music.set_volume(_effective_volume("menu_theme", MENU_VOLUME))
        except pygame.error:
            pass


def current_track() -> str | None:
    """Test helper: return the name of the playing track, or None."""
    return _CURRENT_TRACK


# ─────────────────────────────────────────────────────────────────────────────
# Short SFX — impact / banker_ouch / alien_laser (v0.13.46)
# ─────────────────────────────────────────────────────────────────────────────


_SFX_KEYS = ("impact", "banker_ouch", "alien_laser",
              "asteroid_whoosh", "ufo_hum")


def _load_sfx() -> None:
    """Load the short impact-sound WAVs into pygame.mixer.Sound objects.

    Failures (missing files / mixer not ready) are silent — the rest of the
    game stays playable without SFX, just quieter."""
    import time as _time  # local to keep module-level imports lean

    for key in _SFX_KEYS:
        if key in _SFX:
            continue
        path = _track_path(key)
        if path is None:
            continue
        try:
            snd = pygame.mixer.Sound(str(path))
            snd.set_volume(SFX_VOLUME * _SFX_VOLUME_MULT.get(key, 1.0))
            _SFX[key] = snd
        except (pygame.error, OSError):
            pass


def play_sfx(key: str) -> None:
    """Play a short impact sound, respecting mute + per-key rate limiting.

    Sparks deliberately don't call this — the user wanted spark impacts
    silent so high-DPS loadouts don't become a noise wall.
    """
    if _MUTED or not _MIXER_OK:
        return
    snd = _SFX.get(key)
    if snd is None:
        return
    import time as _time
    now = _time.monotonic()
    if now - _SFX_LAST_PLAY.get(key, 0.0) < _SFX_SUPPRESS_WINDOW:
        return
    _SFX_LAST_PLAY[key] = now
    try:
        snd.play()
    except pygame.error:
        pass
