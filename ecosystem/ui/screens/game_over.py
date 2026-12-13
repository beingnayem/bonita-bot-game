"""Game-over overlay displaying match outcome, summary, and AI behavioral insights."""
from __future__ import annotations

import pygame

from ...game import GOAL_FRUIT, MAX_TURNS
from ..components import Badge, Button, Card, TextRenderer
from ..layout import LayoutManager
from ..theme import UITheme


class GameOverOverlay:
    """Rewarding, informative post-match summary overlay."""

    def __init__(self) -> None:
        self.btn_play_again: Button | None = None
        self.btn_insights: Button | None = None
        self.btn_menu: Button | None = None

    def draw(
        self,
        surface: pygame.Surface,
        theme: UITheme,
        app: object,
        mouse_pos: tuple[int, int],
    ) -> None:
        sw, sh = surface.get_size()
        surface.blit(theme.shade_surface(sw, sh, 205), (0, 0))

        rect = LayoutManager.modal_rect(
            sw, sh, width_ratio=0.58, height_ratio=0.72, min_w=540, max_w=780, min_h=440, max_h=600
        )
        survived = app.world.result == "SURVIVED"
        accent = theme.EMERALD if survived else theme.CORAL
        accent_dim = theme.EMERALD_DIM if survived else theme.CORAL_DIM

        Card.draw(surface, rect, theme, bg=theme.PANEL, border=accent, radius=16, accent_top=accent)

        pad = 24
        badge_txt = "EXTRACTION COMPLETE" if survived else "PREDATOR CAPTURE"
        Badge.draw(surface, (rect.x + pad, rect.y + 18), badge_txt, theme, accent, accent_dim, accent, 11)

        title = "YOU SURVIVED" if survived else "THE STALKER CAUGHT YOU"
        TextRenderer.draw_text(surface, title, (rect.x + pad, rect.y + 48), theme.font(26, bold=True), accent)

        if survived and app.world.score >= GOAL_FRUIT:
            summary = f"Collected all {GOAL_FRUIT} energy fruits in {app.world.turn} turns while evading the adaptive predator."
        elif survived:
            summary = f"Endured the full {MAX_TURNS}-turn survival window with {app.world.score} fruit(s) collected."
        else:
            summary = f"The Stalker intercepted you on turn {app.world.turn} after collecting {app.world.score} fruit(s)."

        y = TextRenderer.draw_wrapped(
            surface,
            summary,
            pygame.Rect(rect.x + pad, rect.y + 84, rect.width - pad * 2, 46),
            theme.font(13),
            theme.TEXT_SECONDARY,
            line_gap=3,
            max_lines=2,
        )

        # 4-metric summary strip
        m = app.tracker.current
        updates_match = max(0, app.agent.steps - m.training_updates_start)
        stat_rect = pygame.Rect(rect.x + pad, max(y + 6, rect.y + 128), rect.width - pad * 2, 74)
        pygame.draw.rect(surface, theme.BG_ELEVATED, stat_rect, border_radius=10)
        pygame.draw.rect(surface, theme.BORDER, stat_rect, 1, border_radius=10)

        metrics = [
            ("FINAL SCORE", f"{app.world.score} / {GOAL_FRUIT}", theme.GOLD),
            ("TURNS SURVIVED", f"{app.world.turn} / {MAX_TURNS}", theme.TEXT_PRIMARY),
            ("AI UPDATES", f"{app.agent.steps:,} (+{updates_match})", theme.CORAL),
            ("EXPLORATION", f"{app.agent.epsilon * 100:.1f}%", theme.VIOLET),
        ]
        col_w = stat_rect.width // 4
        for i, (lbl, val, col) in enumerate(metrics):
            mx = stat_rect.x + 14 + i * col_w
            TextRenderer.draw_text(surface, lbl, (mx, stat_rect.y + 12), theme.font(10, bold=True), theme.TEXT_MUTED)
            TextRenderer.draw_text(
                surface,
                val,
                (mx, stat_rect.y + 32),
                theme.font(17, bold=True, mono=True),
                col,
                max_width=col_w - 16,
            )

        # Bottom buttons
        btn_h = 44
        btn_y = rect.bottom - pad - btn_h
        gap = 12
        avail_w = rect.width - pad * 2
        w_play = int(avail_w * 0.38)
        w_ins = int(avail_w * 0.34)
        w_menu = avail_w - w_play - w_ins - gap * 2

        self.btn_play_again = Button(pygame.Rect(rect.x + pad, btn_y, w_play, btn_h), "PLAY AGAIN (ENTER)", variant="primary", font_size=13)
        self.btn_insights = Button(
            pygame.Rect(self.btn_play_again.rect.right + gap, btn_y, w_ins, btn_h),
            "FULL AI INSIGHTS (I)",
            variant="secondary",
            font_size=13,
        )
        self.btn_menu = Button(
            pygame.Rect(self.btn_insights.rect.right + gap, btn_y, w_menu, btn_h),
            "MAIN MENU",
            variant="ghost",
            font_size=13,
        )

        # Relevant AI Behavior Insights panel between stat strip and buttons
        ins_top = stat_rect.bottom + 14
        ins_h = max(90, btn_y - 16 - ins_top)
        ins_rect = pygame.Rect(rect.x + pad, ins_top, rect.width - pad * 2, ins_h)
        pygame.draw.rect(surface, theme.BG_ELEVATED, ins_rect, border_radius=10)
        pygame.draw.rect(surface, theme.BORDER, ins_rect, 1, border_radius=10)
        TextRenderer.draw_text(
            surface,
            "RELEVANT AI BEHAVIOR INSIGHTS",
            (ins_rect.x + 14, ins_rect.y + 10),
            theme.font(11, bold=True),
            theme.CYAN,
        )

        snap = app.tracker.combined_snapshot(app.world, app.agent)
        insights = app.get_cached_insights(snap)[:3]
        iy = ins_rect.y + 32
        exp_font = theme.font(12)
        for ins in insights:
            if iy + 32 > ins_rect.bottom:
                break
            TextRenderer.draw_text(
                surface,
                f"[{ins.category}] {ins.title}",
                (ins_rect.x + 14, iy),
                theme.font(11, bold=True),
                theme.TEXT_PRIMARY,
                max_width=ins_rect.width - 140,
            )
            TextRenderer.draw_text(
                surface,
                f"{ins.metric_label} • {ins.kind}",
                (ins_rect.right - 14, iy),
                theme.font(10, bold=True, mono=True),
                theme.GOLD,
                align="right",
            )
            iy += 16
            iy = TextRenderer.draw_wrapped(
                surface,
                ins.explanation,
                pygame.Rect(ins_rect.x + 14, iy, ins_rect.width - 28, max(20, ins_rect.bottom - iy - 4)),
                exp_font,
                theme.TEXT_SECONDARY,
                line_gap=2,
                max_lines=2,
            )
            iy += 6

        self.btn_play_again.draw(surface, theme, mouse_pos)
        self.btn_insights.draw(surface, theme, mouse_pos)
        self.btn_menu.draw(surface, theme, mouse_pos)

    def handle_click(self, pos: tuple[int, int]) -> str | None:
        if self.btn_play_again and self.btn_play_again.hit_test(pos):
            return "play_again"
        if self.btn_insights and self.btn_insights.hit_test(pos):
            return "insights"
        if self.btn_menu and self.btn_menu.hit_test(pos):
            return "menu"
        return None
