"""Responsive container-based layout engine for fixed-size desktop resolutions."""
from __future__ import annotations

from dataclasses import dataclass
import pygame

from ..game import H, W

TARGET_RESOLUTIONS: tuple[tuple[int, int], ...] = (
    (1280, 720),
    (1366, 768),
    (1600, 900),
    (1920, 1080),
)


def choose_initial_window_size(desktop_w: int, desktop_h: int) -> tuple[int, int]:
    """Select the largest standard window preset that fits comfortably inside desktop bounds."""
    if desktop_w <= 0 or desktop_h <= 0:
        return (1366, 768)
    for w, h in reversed(TARGET_RESOLUTIONS):
        if w <= desktop_w - 60 and h <= desktop_h - 50:
            return (w, h)
    return (max(960, min(1280, desktop_w - 24)), max(640, min(720, desktop_h - 24)))


@dataclass(frozen=True)
class LayoutTokens:
    sw: int
    sh: int
    scale: float
    pad_outer: int
    pad_card: int
    gap: int
    gap_sm: int
    radius_lg: int
    radius_md: int
    radius_sm: int
    hud_h: int
    footer_h: int


class LayoutManager:
    """Computes non-overlapping, proportional screen regions from window dimensions."""

    @staticmethod
    def tokens(sw: int, sh: int) -> LayoutTokens:
        scale = max(0.88, min(1.32, min(sw / 1366.0, sh / 768.0)))
        return LayoutTokens(
            sw=sw,
            sh=sh,
            scale=scale,
            pad_outer=max(16, min(32, int(22 * scale))),
            pad_card=max(12, min(22, int(16 * scale))),
            gap=max(10, min(20, int(14 * scale))),
            gap_sm=max(6, min(12, int(8 * scale))),
            radius_lg=max(12, min(18, int(16 * scale))),
            radius_md=max(8, min(14, int(12 * scale))),
            radius_sm=max(6, min(10, int(8 * scale))),
            hud_h=max(56, min(76, int(64 * scale))),
            footer_h=max(32, min(42, int(36 * scale))),
        )

    @classmethod
    def menu_layout(cls, sw: int, sh: int) -> dict[str, pygame.Rect]:
        t = cls.tokens(sw, sh)
        x0 = t.pad_outer
        full_w = sw - 2 * t.pad_outer
        header_h = max(72, int(86 * t.scale))
        header = pygame.Rect(x0, t.pad_outer - 4, full_w, header_h)

        footer = pygame.Rect(x0, sh - t.footer_h - 8, full_w, t.footer_h)

        body_top = header.bottom + t.gap
        body_h = max(320, footer.top - body_top - t.gap)

        left_w = int(full_w * 0.59)
        right_w = full_w - left_w - t.gap
        hero = pygame.Rect(x0, body_top, left_w, body_h)

        right_x = hero.right + t.gap
        info_h = int(body_h * 0.50)
        preview_h = body_h - info_h - t.gap
        info_card = pygame.Rect(right_x, body_top, right_w, info_h)
        preview_card = pygame.Rect(right_x, info_card.bottom + t.gap, right_w, preview_h)

        btn_h = max(44, min(56, int(50 * t.scale)))
        btn_y = hero.bottom - t.pad_card - btn_h
        cta_w = min(250, int((hero.width - 2 * t.pad_card - t.gap) * 0.56))
        sec_w = min(210, hero.width - 2 * t.pad_card - cta_w - t.gap)
        cta_btn = pygame.Rect(hero.x + t.pad_card, btn_y, cta_w, btn_h)
        insights_btn = pygame.Rect(cta_btn.right + t.gap, btn_y, sec_w, btn_h)

        # Illustration sits inside top/middle of hero card, cleanly above description & buttons
        desc_reserve = int(76 * t.scale) + btn_h + t.pad_card * 2
        illus_top = hero.y + t.pad_card + int(24 * t.scale)
        illus_h = max(140, btn_y - desc_reserve - illus_top + int(18 * t.scale))
        illus_rect = pygame.Rect(hero.x + t.pad_card, illus_top, hero.width - 2 * t.pad_card, illus_h)

        return {
            "header": header,
            "hero": hero,
            "illus": illus_rect,
            "cta_btn": cta_btn,
            "insights_btn": insights_btn,
            "info_card": info_card,
            "preview_card": preview_card,
            "footer": footer,
        }

    @classmethod
    def gameplay_layout(cls, sw: int, sh: int) -> dict[str, object]:
        t = cls.tokens(sw, sh)
        x0 = t.pad_outer
        full_w = sw - 2 * t.pad_outer

        hud = pygame.Rect(x0, max(10, t.pad_outer // 2), full_w, t.hud_h)
        footer = pygame.Rect(x0, sh - t.footer_h - 6, full_w, t.footer_h)

        content_top = hud.bottom + t.gap
        content_bottom = footer.top - t.gap_sm
        avail_h = max(320, content_bottom - content_top)

        sidebar_w = max(300, min(430, int(sw * 0.275)))
        board_avail_w = max(420, full_w - sidebar_w - t.gap)

        frame_pad = 8
        cell = max(20, min((board_avail_w - frame_pad * 2) // W, (avail_h - frame_pad * 2) // H))
        bw = cell * W
        bh = cell * H
        frame_w = bw + frame_pad * 2
        frame_h = bh + frame_pad * 2

        # Center combined (board + gap + sidebar) horizontally inside full_w if extra width exists
        total_used_w = frame_w + t.gap + sidebar_w
        start_x = x0 + max(0, (full_w - total_used_w) // 2)
        board_frame = pygame.Rect(start_x, content_top + max(0, (avail_h - frame_h) // 2), frame_w, frame_h)
        board_inner = pygame.Rect(board_frame.x + frame_pad, board_frame.y + frame_pad, bw, bh)
        sidebar = pygame.Rect(board_frame.right + t.gap, content_top, sidebar_w, avail_h)

        # HUD button geometry (right-aligned inside HUD rect)
        btn_h = max(34, min(44, hud.height - 16))
        btn_y = hud.y + (hud.height - btn_h) // 2
        w_restart = max(104, int(112 * t.scale))
        w_pause = max(104, int(112 * t.scale))
        w_insights = max(116, int(124 * t.scale))

        btn_restart = pygame.Rect(hud.right - 12 - w_restart, btn_y, w_restart, btn_h)
        btn_pause = pygame.Rect(btn_restart.x - t.gap_sm - w_pause, btn_y, w_pause, btn_h)
        btn_insights = pygame.Rect(btn_pause.x - t.gap_sm - w_insights, btn_y, w_insights, btn_h)

        # Toast floats neatly centered along top edge of board area without blocking HUD buttons or sidebar
        toast_w = min(380, board_frame.width - 20)
        toast_rect = pygame.Rect(
            board_frame.centerx - toast_w // 2,
            hud.bottom + 6,
            toast_w,
            34,
        )

        return {
            "tokens": t,
            "hud": hud,
            "btn_insights": btn_insights,
            "btn_pause": btn_pause,
            "btn_restart": btn_restart,
            "board_frame": board_frame,
            "board_inner": board_inner,
            "cell": cell,
            "sidebar": sidebar,
            "footer": footer,
            "toast": toast_rect,
        }

    @classmethod
    def modal_rect(
        cls,
        sw: int,
        sh: int,
        width_ratio: float = 0.44,
        height_ratio: float = 0.56,
        min_w: int = 420,
        max_w: int = 640,
        min_h: int = 320,
        max_h: int = 560,
    ) -> pygame.Rect:
        mw = max(min(min_w, sw - 40), min(max_w, int(sw * width_ratio)))
        mh = max(min(min_h, sh - 40), min(max_h, int(sh * height_ratio)))
        mw = min(mw, sw - 32)
        mh = min(mh, sh - 32)
        return pygame.Rect((sw - mw) // 2, (sh - mh) // 2, mw, mh)

    @classmethod
    def insights_layout(cls, sw: int, sh: int) -> dict[str, object]:
        t = cls.tokens(sw, sh)
        x0 = t.pad_outer
        full_w = sw - 2 * t.pad_outer
        header = pygame.Rect(x0, max(10, t.pad_outer // 2), full_w, t.hud_h)
        tab_h = max(36, int(38 * t.scale))
        tab_bar = pygame.Rect(x0, header.bottom + t.gap_sm, full_w, tab_h)
        footer = pygame.Rect(x0, sh - t.footer_h - 6, full_w, t.footer_h)
        body = pygame.Rect(
            x0,
            tab_bar.bottom + t.gap,
            full_w,
            max(280, footer.top - tab_bar.bottom - t.gap - t.gap_sm),
        )
        btn_back_w = max(130, int(146 * t.scale))
        btn_h = max(34, min(42, header.height - 16))
        btn_back = pygame.Rect(
            header.right - 12 - btn_back_w,
            header.y + (header.height - btn_h) // 2,
            btn_back_w,
            btn_h,
        )
        return {
            "tokens": t,
            "header": header,
            "btn_back": btn_back,
            "tab_bar": tab_bar,
            "body": body,
            "footer": footer,
        }
