"""Visual theme tokens, cached fonts, and cached translucent surfaces."""
from __future__ import annotations

import pygame


class UITheme:
    """Deep navy & forest-inspired design system with cached Pygame resources."""

    # Core surfaces
    BG = (8, 15, 25)
    BG_ELEVATED = (12, 22, 35)
    PANEL = (16, 28, 44)
    PANEL_ALT = (21, 36, 55)
    PANEL_HOVER = (28, 47, 70)
    BOARD_BG = (11, 23, 33)
    TILE_A = (16, 33, 44)
    TILE_B = (14, 29, 40)
    TILE_BORDER = (24, 43, 55)

    # Borders & shadows
    BORDER = (36, 59, 83)
    BORDER_ACTIVE = (62, 102, 134)
    DIVIDER = (32, 51, 71)
    SHADOW = (3, 7, 13)

    # Accents
    EMERALD = (63, 217, 138)
    EMERALD_DIM = (24, 78, 57)
    CYAN = (68, 223, 219)
    CYAN_DIM = (21, 74, 80)
    CORAL = (255, 107, 99)
    CORAL_DIM = (92, 38, 42)
    GOLD = (255, 204, 92)
    GOLD_DIM = (88, 68, 28)
    VIOLET = (167, 139, 250)
    VIOLET_DIM = (58, 48, 92)

    # Text
    TEXT_PRIMARY = (242, 248, 252)
    TEXT_SECONDARY = (186, 206, 222)
    TEXT_MUTED = (142, 166, 188)
    TEXT_DARK = (8, 22, 30)

    # Entities & terrain
    ROCK_BASE = (74, 92, 104)
    ROCK_HIGHLIGHT = (112, 134, 146)
    ROCK_SHADOW = (44, 57, 67)
    BUSH_BASE = (27, 98, 69)
    BUSH_MID = (41, 134, 90)
    BUSH_HIGHLIGHT = (74, 174, 118)

    def __init__(self) -> None:
        self._font_cache: dict[tuple[str, int, bool], pygame.font.Font] = {}
        self._shade_cache: dict[tuple[int, int, int], pygame.Surface] = {}
        # DejaVu Sans has wider stems and open counters that stay sharp under 1.2x scaling
        self._ui_family = "dejavusans,liberationsans,arial"
        self._mono_family = "dejavusansmono,liberationmono,consolas"

    def font(self, size: int, bold: bool = False, mono: bool = False) -> pygame.font.Font:
        raw = int(round(size))
        px = max(12, raw + 2 if raw <= 12 else (raw + 1 if raw <= 15 else raw))
        family = self._mono_family if mono else self._ui_family
        key = (family, px, bool(bold))
        cached = self._font_cache.get(key)
        if cached is not None:
            return cached
        f = pygame.font.SysFont(family, px, bold=bold)
        self._font_cache[key] = f
        return f

    def shade_surface(self, width: int, height: int, alpha: int = 190) -> pygame.Surface:
        key = (width, height, alpha)
        cached = self._shade_cache.get(key)
        if cached is not None:
            return cached
        surf = pygame.Surface((width, height), pygame.SRCALPHA)
        surf.fill((4, 10, 17, alpha))
        self._shade_cache.clear()
        self._shade_cache[key] = surf
        return surf

    def clear_caches(self) -> None:
        self._font_cache.clear()
        self._shade_cache.clear()
