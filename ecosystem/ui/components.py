"""Reusable Pygame UI primitives with text wrapping, clipping, and scroll containers."""
from __future__ import annotations

import pygame

from .theme import UITheme


class TextRenderer:
    """Helpers for clean, non-overflowing text alignment, wrapping, and truncation."""

    @staticmethod
    def ellipsize(text: str, font: pygame.font.Font, max_width: int) -> str:
        if max_width <= 8:
            return ""
        if font.size(text)[0] <= max_width:
            return text
        ellipsis = "..."
        ew = font.size(ellipsis)[0]
        if ew >= max_width:
            return ""
        lo, hi = 0, len(text)
        while lo < hi:
            mid = (lo + hi + 1) // 2
            if font.size(text[:mid])[0] + ew <= max_width:
                lo = mid
            else:
                hi = mid - 1
        return text[:lo].rstrip() + ellipsis

    @staticmethod
    def wrap_text(text: str, font: pygame.font.Font, max_width: int) -> list[str]:
        if max_width <= 20:
            return [text]
        words = text.split()
        if not words:
            return [""]
        lines: list[str] = []
        current = words[0]
        for word in words[1:]:
            candidate = f"{current} {word}"
            if font.size(candidate)[0] <= max_width:
                current = candidate
            else:
                lines.append(current)
                current = word
        lines.append(current)
        return lines

    @classmethod
    def draw_text(
        cls,
        surface: pygame.Surface,
        text: str,
        pos: tuple[int, int],
        font: pygame.font.Font,
        color: tuple[int, int, int],
        align: str = "left",
        max_width: int | None = None,
    ) -> pygame.Rect:
        rendered_text = cls.ellipsize(str(text), font, max_width) if max_width is not None else str(text)
        surf = font.render(rendered_text, True, color)
        rect = surf.get_rect()
        if align == "center":
            rect.midtop = pos
        elif align == "right":
            rect.topright = pos
        else:
            rect.topleft = pos
        surface.blit(surf, rect)
        return rect

    @classmethod
    def draw_wrapped(
        cls,
        surface: pygame.Surface,
        text: str,
        rect: pygame.Rect,
        font: pygame.font.Font,
        color: tuple[int, int, int],
        line_gap: int = 3,
        max_lines: int | None = None,
    ) -> int:
        lines = cls.wrap_text(str(text), font, rect.width)
        if max_lines is not None and len(lines) > max_lines:
            lines = lines[:max_lines]
            lines[-1] = cls.ellipsize(lines[-1], font, rect.width)
        y = rect.y
        lh = font.get_linesize()
        for idx, line in enumerate(lines):
            if y + lh > rect.bottom and idx > 0:
                break
            surf = font.render(line, True, color)
            surface.blit(surf, (rect.x, y))
            y += lh + line_gap
        return y


class Card:
    """Elevated container card with subtle shadow and crisp 1px border."""

    @staticmethod
    def draw(
        surface: pygame.Surface,
        rect: pygame.Rect,
        theme: UITheme,
        bg: tuple[int, int, int] | None = None,
        border: tuple[int, int, int] | None = None,
        radius: int = 12,
        shadow: bool = True,
        accent_top: tuple[int, int, int] | None = None,
    ) -> None:
        if shadow:
            shadow_rect = rect.move(0, 3)
            pygame.draw.rect(surface, theme.SHADOW, shadow_rect, border_radius=radius)
        pygame.draw.rect(surface, bg or theme.PANEL, rect, border_radius=radius)
        pygame.draw.rect(surface, border or theme.BORDER, rect, 1, border_radius=radius)
        if accent_top is not None:
            bar_w = min(48, max(20, rect.width // 4))
            pygame.draw.rect(
                surface,
                accent_top,
                pygame.Rect(rect.x + 14, rect.y, bar_w, 3),
                border_radius=2,
            )


class Button:
    """Interactive rounded button with hover feedback and safe label truncation."""

    def __init__(
        self,
        rect: pygame.Rect,
        label: str,
        variant: str = "secondary",  # "primary" | "secondary" | "danger" | "ghost" | "emerald"
        font_size: int = 14,
        radius: int = 10,
        active: bool = False,
    ) -> None:
        self.rect = rect
        self.label = label
        self.variant = variant
        self.font_size = font_size
        self.radius = radius
        self.active = active

    def hit_test(self, pos: tuple[int, int]) -> bool:
        return self.rect.collidepoint(pos)

    def draw(
        self,
        surface: pygame.Surface,
        theme: UITheme,
        mouse_pos: tuple[int, int],
        disabled: bool = False,
    ) -> None:
        hovered = (not disabled) and self.rect.collidepoint(mouse_pos)
        if self.variant == "primary":
            bg = (92, 236, 232) if hovered else theme.CYAN
            border = theme.CYAN
            fg = theme.TEXT_DARK
        elif self.variant == "emerald":
            bg = (84, 229, 154) if hovered else theme.EMERALD
            border = theme.EMERALD
            fg = theme.TEXT_DARK
        elif self.variant == "danger":
            bg = (112, 46, 51) if hovered else theme.CORAL_DIM
            border = theme.CORAL
            fg = theme.TEXT_PRIMARY
        elif self.variant == "ghost":
            bg = theme.PANEL_ALT if (hovered or self.active) else theme.BG_ELEVATED
            border = theme.CYAN if self.active else (theme.BORDER_ACTIVE if hovered else theme.BORDER)
            fg = theme.CYAN if self.active else theme.TEXT_PRIMARY
        else:
            bg = theme.PANEL_HOVER if (hovered or self.active) else theme.PANEL_ALT
            border = theme.CYAN if self.active else (theme.BORDER_ACTIVE if hovered else theme.BORDER)
            fg = theme.TEXT_PRIMARY

        if disabled:
            bg = theme.BG_ELEVATED
            border = theme.BORDER
            fg = theme.TEXT_MUTED

        pygame.draw.rect(surface, bg, self.rect, border_radius=self.radius)
        pygame.draw.rect(surface, border, self.rect, 1, border_radius=self.radius)

        font = theme.font(self.font_size, bold=True)
        txt = TextRenderer.ellipsize(self.label, font, max(16, self.rect.width - 16))
        txt_surf = font.render(txt, True, fg)
        surface.blit(txt_surf, txt_surf.get_rect(center=self.rect.center))


class Badge:
    """Compact status pill."""

    @staticmethod
    def draw(
        surface: pygame.Surface,
        pos: tuple[int, int],
        text: str,
        theme: UITheme,
        fg: tuple[int, int, int],
        bg: tuple[int, int, int],
        border: tuple[int, int, int] | None = None,
        font_size: int = 11,
        align: str = "left",
        max_width: int | None = None,
    ) -> pygame.Rect:
        font = theme.font(font_size, bold=True)
        label = TextRenderer.ellipsize(text, font, max_width - 16) if max_width else text
        tw, th = font.size(label)
        pw = tw + 16
        ph = th + 8
        if align == "right":
            rect = pygame.Rect(pos[0] - pw, pos[1], pw, ph)
        elif align == "center":
            rect = pygame.Rect(pos[0] - pw // 2, pos[1], pw, ph)
        else:
            rect = pygame.Rect(pos[0], pos[1], pw, ph)
        pygame.draw.rect(surface, bg, rect, border_radius=ph // 2)
        if border:
            pygame.draw.rect(surface, border, rect, 1, border_radius=ph // 2)
        txt_surf = font.render(label, True, fg)
        surface.blit(txt_surf, txt_surf.get_rect(center=rect.center))
        return rect


class ProgressBar:
    """Clean rounded progress bar."""

    @staticmethod
    def draw(
        surface: pygame.Surface,
        rect: pygame.Rect,
        fraction: float,
        fill_color: tuple[int, int, int],
        track_color: tuple[int, int, int] = (31, 49, 67),
    ) -> None:
        clamped = max(0.0, min(1.0, float(fraction)))
        radius = max(2, rect.height // 2)
        pygame.draw.rect(surface, track_color, rect, border_radius=radius)
        if clamped > 0.0:
            fw = max(rect.height, int(round(rect.width * clamped)))
            fw = min(rect.width, fw)
            pygame.draw.rect(
                surface,
                fill_color,
                pygame.Rect(rect.x, rect.y, fw, rect.height),
                border_radius=radius,
            )


class ToastNotification:
    """Non-blocking toast pill rendered safely without covering controls."""

    def __init__(self) -> None:
        self.message = ""
        self.accent = (68, 223, 219)
        self.until_ms = 0

    def show(self, message: str, accent: tuple[int, int, int] = (68, 223, 219), duration_ms: int = 2200) -> None:
        self.message = message
        self.accent = accent
        self.until_ms = pygame.time.get_ticks() + duration_ms

    def draw(self, surface: pygame.Surface, rect: pygame.Rect, theme: UITheme) -> None:
        now = pygame.time.get_ticks()
        if not self.message or now >= self.until_ms:
            return
        pygame.draw.rect(surface, theme.SHADOW, rect.move(0, 2), border_radius=rect.height // 2)
        pygame.draw.rect(surface, theme.PANEL_ALT, rect, border_radius=rect.height // 2)
        pygame.draw.rect(surface, self.accent, rect, 1, border_radius=rect.height // 2)
        font = theme.font(12, bold=True)
        txt = TextRenderer.ellipsize(self.message, font, rect.width - 28)
        surf = font.render(txt, True, theme.TEXT_PRIMARY)
        surface.blit(surf, surf.get_rect(center=rect.center))


class ScrollContainer:
    """Clipped scrollable region with mouse-wheel support and slim scrollbar."""

    def __init__(self) -> None:
        self.scroll_y = 0
        self.content_height = 0

    def reset(self) -> None:
        self.scroll_y = 0

    def handle_wheel(self, viewport: pygame.Rect, mouse_pos: tuple[int, int], delta_y: int) -> bool:
        if not viewport.collidepoint(mouse_pos):
            return False
        max_scroll = max(0, self.content_height - viewport.height)
        if max_scroll <= 0:
            self.scroll_y = 0
            return False
        self.scroll_y = max(0, min(max_scroll, self.scroll_y - delta_y * 34))
        return True

    def clamp(self, viewport: pygame.Rect) -> None:
        max_scroll = max(0, self.content_height - viewport.height)
        self.scroll_y = max(0, min(max_scroll, self.scroll_y))

    def draw_scrollbar(self, surface: pygame.Surface, viewport: pygame.Rect, theme: UITheme) -> None:
        if self.content_height <= viewport.height or self.content_height <= 0:
            return
        track = pygame.Rect(viewport.right - 5, viewport.y + 4, 4, viewport.height - 8)
        pygame.draw.rect(surface, theme.BG_ELEVATED, track, border_radius=2)
        ratio = viewport.height / self.content_height
        thumb_h = max(24, int(track.height * ratio))
        max_scroll = max(1, self.content_height - viewport.height)
        thumb_y = track.y + int((track.height - thumb_h) * (self.scroll_y / max_scroll))
        pygame.draw.rect(
            surface,
            theme.BORDER_ACTIVE,
            pygame.Rect(track.x, thumb_y, track.width, thumb_h),
            border_radius=2,
        )
