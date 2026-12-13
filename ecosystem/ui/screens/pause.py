"""Pause overlay with Resume, Restart, AI Insights, and Return to Main Menu."""
from __future__ import annotations

import pygame

from ..components import Badge, Button, Card, TextRenderer
from ..layout import LayoutManager
from ..theme import UITheme


class PauseOverlay:
    """Centered modal pause menu rendered cleanly over the gameplay screen."""

    def __init__(self) -> None:
        self.buttons: list[tuple[str, Button]] = []

    def draw(
        self,
        surface: pygame.Surface,
        theme: UITheme,
        app: object,
        mouse_pos: tuple[int, int],
    ) -> None:
        sw, sh = surface.get_size()
        surface.blit(theme.shade_surface(sw, sh, 195), (0, 0))

        rect = LayoutManager.modal_rect(sw, sh, width_ratio=0.38, height_ratio=0.54, min_w=380, max_w=500, min_h=340, max_h=430)
        Card.draw(surface, rect, theme, bg=theme.PANEL, border=theme.BORDER_ACTIVE, radius=16, accent_top=theme.GOLD)

        pad = 26
        Badge.draw(surface, (rect.x + pad, rect.y + 20), "SIMULATION PAUSED", theme, theme.GOLD, theme.GOLD_DIM, theme.GOLD, 11)
        TextRenderer.draw_text(
            surface,
            "FIELD STUDY PAUSED",
            (rect.x + pad, rect.y + 52),
            theme.font(24, bold=True),
            theme.TEXT_PRIMARY,
        )
        TextRenderer.draw_text(
            surface,
            f"Turn {app.world.turn}  •  Fruits {app.world.score}/8  •  DQN Updates {app.agent.steps:,}",
            (rect.x + pad, rect.y + 86),
            theme.font(12, mono=True),
            theme.TEXT_SECONDARY,
            max_width=rect.width - pad * 2,
        )

        actions = [
            ("resume", "RESUME MATCH (P)", "primary"),
            ("restart", "RESTART MATCH (R)", "secondary"),
            ("insights", "AI INSIGHTS DASHBOARD (I)", "secondary"),
            ("menu", "RETURN TO MAIN MENU", "danger"),
        ]
        btn_top = rect.y + 124
        avail_h = rect.bottom - 24 - btn_top
        gap = 10
        btn_h = min(46, max(36, (avail_h - gap * (len(actions) - 1)) // len(actions)))
        bw = rect.width - pad * 2

        self.buttons = []
        for idx, (action_id, label, variant) in enumerate(actions):
            by = btn_top + idx * (btn_h + gap)
            btn = Button(pygame.Rect(rect.x + pad, by, bw, btn_h), label, variant=variant, font_size=14, radius=10)
            btn.draw(surface, theme, mouse_pos)
            self.buttons.append((action_id, btn))

    def handle_click(self, pos: tuple[int, int]) -> str | None:
        for action_id, btn in self.buttons:
            if btn.hit_test(pos):
                return action_id
        return None
