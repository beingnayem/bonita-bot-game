"""Premium Main Menu screen for Ecosystem: The Survival Experiment."""
from __future__ import annotations

import math
import pygame

from ...game import GOAL_FRUIT, MAX_TURNS
from ..components import Badge, Button, Card, ProgressBar, TextRenderer
from ..layout import LayoutManager
from ..theme import UITheme

APP_VERSION = "v2.0"


class MenuScreen:
    """Renders the main menu and handles CTA/keyboard navigation."""

    def __init__(self) -> None:
        self.cta_button: Button | None = None
        self.insights_button: Button | None = None

    def draw(
        self,
        surface: pygame.Surface,
        theme: UITheme,
        app: object,
        mouse_pos: tuple[int, int],
        ticks_ms: int,
    ) -> None:
        sw, sh = surface.get_size()
        t = LayoutManager.tokens(sw, sh)
        layout = LayoutManager.menu_layout(sw, sh)

        # Subtle background field dots (deterministic, zero per-frame alloc)
        for i in range(18):
            bx = (i * 113 + 37) % sw
            by = (i * 157 + 53) % sh
            pygame.draw.circle(surface, (18, 36, 52), (bx, by), 2)

        # Header
        hdr = layout["header"]
        TextRenderer.draw_text(
            surface,
            "FIELD STUDY // 001",
            (hdr.x, hdr.y + 2),
            theme.font(12, bold=True),
            theme.CYAN,
        )
        TextRenderer.draw_text(
            surface,
            "ECOSYSTEM",
            (hdr.x, hdr.y + 18),
            theme.font(int(40 * t.scale), bold=True),
            theme.TEXT_PRIMARY,
        )
        TextRenderer.draw_text(
            surface,
            "THE SURVIVAL EXPERIMENT",
            (hdr.x + 2, hdr.y + int(60 * t.scale)),
            theme.font(int(15 * t.scale), bold=True),
            theme.EMERALD,
        )

        # Right side of header: AI learning status + model update count
        Badge.draw(
            surface,
            (hdr.right, hdr.y + 8),
            "ONLINE DQN LEARNING ACTIVE",
            theme,
            theme.EMERALD,
            theme.EMERALD_DIM,
            theme.EMERALD,
            font_size=11,
            align="right",
        )
        TextRenderer.draw_text(
            surface,
            f"MODEL TRAINING UPDATES: {app.agent.steps:,}",
            (hdr.right, hdr.y + 40),
            theme.font(13, bold=True, mono=True),
            theme.TEXT_SECONDARY,
            align="right",
        )
        TextRenderer.draw_text(
            surface,
            f"EXPLORATION EPSILON: {app.agent.epsilon * 100:.1f}%",
            (hdr.right, hdr.y + 59),
            theme.font(12, mono=True),
            theme.VIOLET,
            align="right",
        )

        # Hero Card
        hero = layout["hero"]
        Card.draw(surface, hero, theme, radius=t.radius_lg, accent_top=theme.CYAN)
        TextRenderer.draw_text(
            surface,
            "HUMAN RANGER VS. ADAPTIVE DQN PREDATOR",
            (hero.x + t.pad_card, hero.y + t.pad_card),
            theme.font(11, bold=True),
            theme.TEXT_MUTED,
        )

        # Ecosystem Illustration inside hero
        illus = layout["illus"]
        self._draw_hero_illustration(surface, illus, theme, ticks_ms)

        # Description below illustration, cleanly above buttons
        cta = layout["cta_btn"]
        ins = layout["insights_btn"]
        desc_y = illus.bottom + int(12 * t.scale)
        desc_rect = pygame.Rect(
            hero.x + t.pad_card,
            desc_y,
            hero.width - 2 * t.pad_card,
            max(36, cta.y - desc_y - 10),
        )
        TextRenderer.draw_wrapped(
            surface,
            "Navigate procedural terrain, harvest 8 energy fruits, and evade a Deep Q-Network predator that learns from every move via experience replay.",
            desc_rect,
            theme.font(max(13, int(14 * t.scale))),
            theme.TEXT_SECONDARY,
            line_gap=4,
            max_lines=3,
        )

        self.cta_button = Button(cta, "ENTER THE WILD  ->", variant="primary", font_size=15, radius=t.radius_md)
        self.insights_button = Button(ins, "AI INSIGHTS", variant="secondary", font_size=14, radius=t.radius_md)
        self.cta_button.draw(surface, theme, mouse_pos)
        self.insights_button.draw(surface, theme, mouse_pos)

        # Right Top: Experiment Information Card
        info = layout["info_card"]
        Card.draw(surface, info, theme, radius=t.radius_lg, accent_top=theme.EMERALD)
        ix = info.x + t.pad_card
        iy = info.y + t.pad_card + 2
        iw = info.width - 2 * t.pad_card
        TextRenderer.draw_text(surface, "EXPERIMENT PARAMETERS", (ix, iy), theme.font(12, bold=True), theme.TEXT_MUTED)

        items = [
            (theme.GOLD, f"Collect {GOAL_FRUIT} Energy Fruits", "Harvest spawning fruits to win early."),
            (theme.CYAN, f"Survive {MAX_TURNS} Turns", "Outlast the Stalker until extraction."),
            (theme.CORAL, "Adaptive DQN Predator", "Selects moves from a 24-feature state."),
            (theme.EMERALD, "Online Learning Enabled", f"Persisted to data/predator_brain.npz."),
        ]
        row_start = iy + 26
        row_h = max(36, (info.bottom - t.pad_card - row_start) // len(items))
        title_f = theme.font(13, bold=True)
        sub_f = theme.font(11)
        for idx, (dot_col, title_txt, sub_txt) in enumerate(items):
            ry = row_start + idx * row_h
            pygame.draw.circle(surface, dot_col, (ix + 7, ry + 10), 5)
            TextRenderer.draw_text(surface, title_txt, (ix + 20, ry + 1), title_f, theme.TEXT_PRIMARY, max_width=iw - 22)
            TextRenderer.draw_text(surface, sub_txt, (ix + 20, ry + 19), sub_f, theme.TEXT_MUTED, max_width=iw - 22)

        # Right Bottom: AI Intelligence Preview Card
        prev = layout["preview_card"]
        Card.draw(surface, prev, theme, radius=t.radius_lg, accent_top=theme.VIOLET)
        px = prev.x + t.pad_card
        py = prev.y + t.pad_card + 2
        pw = prev.width - 2 * t.pad_card
        TextRenderer.draw_text(surface, "AI INTELLIGENCE PREVIEW", (px, py), theme.font(12, bold=True), theme.TEXT_MUTED)

        snap = app.tracker.combined_snapshot(app.world, app.agent)
        insights = app.get_cached_insights(snap)

        stat_y = py + 26
        col_w = pw // 3
        stats = [
            ("MATCHES", f"{snap['matches_played']}", theme.TEXT_PRIMARY),
            ("SURVIVAL", f"{snap['survival_rate'] * 100:.0f}%" if snap["matches_played"] else "--", theme.EMERALD),
            ("UPDATES", f"{app.agent.steps:,}", theme.CORAL),
        ]
        for idx, (lbl, val, col) in enumerate(stats):
            sx = px + idx * col_w
            TextRenderer.draw_text(surface, lbl, (sx, stat_y), theme.font(10, bold=True), theme.TEXT_MUTED)
            TextRenderer.draw_text(surface, val, (sx, stat_y + 15), theme.font(17, bold=True, mono=True), col)

        bar_y = stat_y + 44
        policy_focus = max(0.0, min(1.0, 1.0 - app.agent.epsilon))
        TextRenderer.draw_text(
            surface,
            f"POLICY EXPLOITATION  ({policy_focus * 100:.0f}% GREEDY / {app.agent.epsilon * 100:.1f}% EXPLORE)",
            (px, bar_y),
            theme.font(10, bold=True),
            theme.VIOLET,
            max_width=pw,
        )
        ProgressBar.draw(surface, pygame.Rect(px, bar_y + 16, pw, 7), policy_focus, theme.VIOLET, theme.BG_ELEVATED)

        # Latest behavioral insights box inside preview card
        box_y = bar_y + 34
        box_h = max(56, prev.bottom - t.pad_card - box_y)
        box_rect = pygame.Rect(px, box_y, pw, box_h)
        pygame.draw.rect(surface, theme.BG_ELEVATED, box_rect, border_radius=8)
        pygame.draw.rect(surface, theme.BORDER, box_rect, 1, border_radius=8)

        iy_box = box_rect.y + 8
        for idx, ins in enumerate(insights[:2]):
            if iy_box + 28 > box_rect.bottom:
                break
            TextRenderer.draw_text(
                surface,
                f"{ins.category} • {ins.title.upper()}",
                (box_rect.x + 10, iy_box),
                theme.font(10, bold=True),
                theme.CYAN if idx == 0 else theme.EMERALD,
                max_width=box_rect.width - 105,
            )
            TextRenderer.draw_text(
                surface,
                ins.metric_label,
                (box_rect.right - 10, iy_box),
                theme.font(10, bold=True, mono=True),
                theme.GOLD,
                align="right",
            )
            iy_box = TextRenderer.draw_wrapped(
                surface,
                ins.explanation,
                pygame.Rect(box_rect.x + 10, iy_box + 15, box_rect.width - 20, max(16, box_rect.bottom - iy_box - 18)),
                theme.font(11),
                theme.TEXT_SECONDARY,
                line_gap=2,
                max_lines=2,
            )
            iy_box += 6

        # Footer
        ftr = layout["footer"]
        pygame.draw.line(surface, theme.DIVIDER, (ftr.x, ftr.y), (ftr.right, ftr.y), 1)
        TextRenderer.draw_text(
            surface,
            "WASD / ARROWS MOVE  •  SPACE WAIT  •  P PAUSE  •  I INSIGHTS  •  ENTER START",
            (ftr.x, ftr.y + 10),
            theme.font(11, bold=True),
            theme.TEXT_MUTED,
            max_width=ftr.width - 120,
        )
        TextRenderer.draw_text(
            surface,
            f"ECOSYSTEM {APP_VERSION}",
            (ftr.right, ftr.y + 10),
            theme.font(11, mono=True),
            theme.TEXT_MUTED,
            align="right",
        )

    def _draw_hero_illustration(
        self,
        surface: pygame.Surface,
        rect: pygame.Rect,
        theme: UITheme,
        ticks_ms: int,
    ) -> None:
        pygame.draw.rect(surface, theme.BOARD_BG, rect, border_radius=12)
        pygame.draw.rect(surface, theme.BORDER, rect, 1, border_radius=12)

        prev_clip = surface.get_clip()
        surface.set_clip(rect)
        try:
            # Subtle tactical grid inside illustration
            step = 34
            for gx in range(rect.x + step, rect.right, step):
                pygame.draw.line(surface, (20, 39, 53), (gx, rect.y), (gx, rect.bottom), 1)
            for gy in range(rect.y + step, rect.bottom, step):
                pygame.draw.line(surface, (20, 39, 53), (rect.x, gy), (rect.right, gy), 1)

            cy = rect.centery - 6
            rx = rect.x + int(rect.width * 0.27)
            sx = rect.x + int(rect.width * 0.73)
            fx = rect.centerx
            fy = cy - 26

            # Cover bush & rock accents
            pygame.draw.circle(surface, theme.BUSH_BASE, (rx - 48, cy + 28), 16)
            pygame.draw.circle(surface, theme.BUSH_MID, (rx - 52, cy + 24), 10)
            pygame.draw.polygon(
                surface,
                theme.ROCK_BASE,
                [(sx + 42, cy + 22), (sx + 60, cy + 16), (sx + 66, cy + 32), (sx + 46, cy + 36)],
            )

            # Sight / pursuit link
            pulse = 0.5 + 0.5 * math.sin(ticks_ms * 0.004)
            pygame.draw.line(surface, (58, 86, 102), (rx + 28, cy), (sx - 28, cy), 2)

            # Fruit in upper center
            pygame.draw.circle(surface, theme.GOLD_DIM, (fx, fy), int(14 + 2 * pulse))
            pygame.draw.circle(surface, theme.GOLD, (fx, fy), 8)
            pygame.draw.circle(surface, (255, 240, 185), (fx - 2, fy - 2), 3)
            TextRenderer.draw_text(
                surface, "ENERGY FRUIT", (fx, fy + 16), theme.font(10, bold=True), theme.GOLD, align="center"
            )

            # Human Ranger (left)
            pygame.draw.circle(surface, theme.CYAN_DIM, (rx, cy), 28)
            pygame.draw.circle(surface, theme.CYAN, (rx, cy), 28, 2)
            pts_r = [(rx, cy - 13), (rx + 13, cy), (rx, cy + 13), (rx - 13, cy)]
            pygame.draw.polygon(surface, theme.CYAN, pts_r)
            pygame.draw.circle(surface, theme.TEXT_PRIMARY, (rx, cy), 4)
            TextRenderer.draw_text(
                surface, "RANGER (YOU)", (rx, cy + 34), theme.font(11, bold=True), theme.CYAN, align="center"
            )

            # Stalker AI (right)
            pygame.draw.circle(surface, theme.CORAL_DIM, (sx, cy), int(28 + 3 * pulse))
            pygame.draw.circle(surface, theme.CORAL, (sx, cy), 28, 2)
            pts_s = [(sx - 13, cy - 10), (sx + 14, cy), (sx - 13, cy + 10), (sx - 6, cy)]
            pygame.draw.polygon(surface, theme.CORAL, pts_s)
            pygame.draw.circle(surface, theme.TEXT_PRIMARY, (sx + 2, cy), 3)
            TextRenderer.draw_text(
                surface, "STALKER AI (DQN)", (sx, cy + 34), theme.font(11, bold=True), theme.CORAL, align="center"
            )
        finally:
            surface.set_clip(prev_clip)

    def handle_click(self, pos: tuple[int, int]) -> str | None:
        if self.cta_button and self.cta_button.hit_test(pos):
            return "start"
        if self.insights_button and self.insights_button.hit_test(pos):
            return "insights"
        return None
