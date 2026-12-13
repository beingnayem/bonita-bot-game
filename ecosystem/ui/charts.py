"""Pygame primitive chart renderers grounded in actual collected data."""
from __future__ import annotations

import math
import pygame

from .components import TextRenderer
from .theme import UITheme


class ChartRenderer:
    """Draws line charts, bar charts, donut rings, and 2D spatial heatmaps."""

    @staticmethod
    def draw_empty_state(
        surface: pygame.Surface,
        rect: pygame.Rect,
        theme: UITheme,
        message: str,
    ) -> None:
        pygame.draw.rect(surface, theme.BG_ELEVATED, rect, border_radius=8)
        pygame.draw.rect(surface, theme.BORDER, rect, 1, border_radius=8)
        font = theme.font(12)
        wrap_rect = rect.inflate(-24, -16)
        lines = TextRenderer.wrap_text(message, font, wrap_rect.width)
        lh = font.get_linesize()
        total_h = len(lines) * (lh + 2)
        y = rect.centery - total_h // 2
        for line in lines:
            TextRenderer.draw_text(surface, line, (rect.centerx, y), font, theme.TEXT_MUTED, align="center")
            y += lh + 2

    @classmethod
    def draw_line_chart(
        cls,
        surface: pygame.Surface,
        rect: pygame.Rect,
        values: list[float],
        theme: UITheme,
        line_color: tuple[int, int, int],
        zero_line: bool = True,
        empty_msg: str = "Complete matches to plot trend.",
        value_fmt: str = "{:.2f}",
    ) -> None:
        if not values:
            cls.draw_empty_state(surface, rect, theme, empty_msg)
            return

        pad_l, pad_r, pad_t, pad_b = 46, 14, 14, 24
        plot = pygame.Rect(
            rect.x + pad_l,
            rect.y + pad_t,
            max(40, rect.width - pad_l - pad_r),
            max(40, rect.height - pad_t - pad_b),
        )
        pygame.draw.rect(surface, theme.BG_ELEVATED, rect, border_radius=8)

        vmin = min(values)
        vmax = max(values)
        if zero_line:
            vmin = min(vmin, 0.0)
            vmax = max(vmax, 0.0)
        if abs(vmax - vmin) < 1e-6:
            vmin -= 1.0
            vmax += 1.0
        span = vmax - vmin

        # Gridlines & Y labels
        small_font = theme.font(10, mono=True)
        for step in (0.0, 0.5, 1.0):
            gy = plot.bottom - int(step * plot.height)
            pygame.draw.line(surface, theme.DIVIDER, (plot.x, gy), (plot.right, gy), 1)
            val = vmin + step * span
            TextRenderer.draw_text(
                surface,
                value_fmt.format(val),
                (plot.x - 6, gy - 6),
                small_font,
                theme.TEXT_MUTED,
                align="right",
            )

        if zero_line and vmin < 0.0 < vmax:
            zy = plot.bottom - int(((0.0 - vmin) / span) * plot.height)
            pygame.draw.line(surface, theme.BORDER_ACTIVE, (plot.x, zy), (plot.right, zy), 1)

        n = len(values)
        points: list[tuple[int, int]] = []
        for idx, val in enumerate(values):
            px = plot.centerx if n == 1 else plot.x + int((idx / (n - 1)) * plot.width)
            py = plot.bottom - int(((val - vmin) / span) * plot.height)
            points.append((px, py))

        if len(points) >= 2:
            pygame.draw.lines(surface, line_color, False, points, 2)
        for pt in points:
            pygame.draw.circle(surface, theme.BG_ELEVATED, pt, 4)
            pygame.draw.circle(surface, line_color, pt, 3)

        TextRenderer.draw_text(surface, "M1" if n > 1 else "M1", (plot.x, plot.bottom + 5), small_font, theme.TEXT_MUTED)
        if n > 1:
            TextRenderer.draw_text(
                surface, f"M{n}", (plot.right, plot.bottom + 5), small_font, theme.TEXT_MUTED, align="right"
            )

    @classmethod
    def draw_bar_chart(
        cls,
        surface: pygame.Surface,
        rect: pygame.Rect,
        labels: list[str],
        counts: list[int],
        theme: UITheme,
        bar_color: tuple[int, int, int],
        empty_msg: str = "No actions recorded yet.",
    ) -> None:
        total = sum(counts)
        if total <= 0:
            cls.draw_empty_state(surface, rect, theme, empty_msg)
            return

        pygame.draw.rect(surface, theme.BG_ELEVATED, rect, border_radius=8)
        pad_x, pad_top, pad_bot = 14, 22, 26
        plot = pygame.Rect(
            rect.x + pad_x,
            rect.y + pad_top,
            max(60, rect.width - pad_x * 2),
            max(40, rect.height - pad_top - pad_bot),
        )
        max_c = max(counts)
        n = len(counts)
        slot_w = plot.width / max(1, n)
        bar_w = max(14, min(42, int(slot_w * 0.56)))
        val_font = theme.font(10, bold=True, mono=True)
        lbl_font = theme.font(10, bold=True)

        pygame.draw.line(surface, theme.DIVIDER, (plot.x, plot.bottom), (plot.right, plot.bottom), 1)
        for i, (lbl, cnt) in enumerate(zip(labels, counts)):
            cx = int(plot.x + (i + 0.5) * slot_w)
            bh = int((cnt / max_c) * (plot.height - 6)) if max_c > 0 else 0
            if cnt > 0:
                bh = max(4, bh)
            bar_rect = pygame.Rect(cx - bar_w // 2, plot.bottom - bh, bar_w, bh)
            pygame.draw.rect(surface, bar_color, bar_rect, border_top_left_radius=5, border_top_right_radius=5)
            pct = (cnt / total) * 100.0
            TextRenderer.draw_text(
                surface,
                f"{pct:.0f}%",
                (cx, max(rect.y + 4, bar_rect.y - 14)),
                val_font,
                theme.TEXT_SECONDARY,
                align="center",
            )
            TextRenderer.draw_text(
                surface,
                lbl[:5],
                (cx, plot.bottom + 6),
                lbl_font,
                theme.TEXT_MUTED,
                align="center",
            )

    @classmethod
    def draw_donut(
        cls,
        surface: pygame.Surface,
        rect: pygame.Rect,
        primary_val: int,
        secondary_val: int,
        theme: UITheme,
        primary_color: tuple[int, int, int],
        secondary_color: tuple[int, int, int],
        primary_label: str,
        secondary_label: str,
    ) -> None:
        total = primary_val + secondary_val
        if total <= 0:
            cls.draw_empty_state(surface, rect, theme, "No predator decisions tracked yet.")
            return

        pygame.draw.rect(surface, theme.BG_ELEVATED, rect, border_radius=8)
        radius = max(24, min(rect.height // 2 - 14, rect.width // 4 - 8, 52))
        thickness = max(8, radius // 3)
        cx = rect.x + 18 + radius
        cy = rect.centery

        ring_rect = pygame.Rect(cx - radius, cy - radius, radius * 2, radius * 2)
        pygame.draw.circle(surface, secondary_color, (cx, cy), radius, thickness)

        frac = primary_val / total
        if frac > 0.0:
            # Draw segmented arc points for crisp, anti-artifact ring on Pygame-CE
            steps = max(12, int(72 * frac))
            pts_outer = []
            pts_inner = []
            r_in = radius - thickness
            start_ang = -math.pi / 2
            end_ang = start_ang + 2 * math.pi * frac
            for s in range(steps + 1):
                ang = start_ang + (end_ang - start_ang) * (s / steps)
                ca, sa = math.cos(ang), math.sin(ang)
                pts_outer.append((cx + radius * ca, cy + radius * sa))
                pts_inner.append((cx + r_in * ca, cy + r_in * sa))
            poly = pts_outer + list(reversed(pts_inner))
            if len(poly) >= 3:
                pygame.draw.polygon(surface, primary_color, poly)

        center_font = theme.font(14, bold=True, mono=True)
        TextRenderer.draw_text(
            surface,
            f"{frac * 100:.0f}%",
            (cx, cy - center_font.get_linesize() // 2),
            center_font,
            theme.TEXT_PRIMARY,
            align="center",
        )

        # Legend on right side of donut
        lx = ring_rect.right + 16
        avail_w = max(60, rect.right - lx - 10)
        lbl_font = theme.font(12, bold=True)
        sub_font = theme.font(11, mono=True)

        ly1 = cy - 22
        pygame.draw.circle(surface, primary_color, (lx + 5, ly1 + 7), 5)
        TextRenderer.draw_text(surface, primary_label, (lx + 16, ly1), lbl_font, theme.TEXT_PRIMARY, max_width=avail_w - 16)
        TextRenderer.draw_text(
            surface, f"{primary_val} ({frac * 100:.0f}%)", (lx + 16, ly1 + 16), sub_font, theme.TEXT_SECONDARY, max_width=avail_w - 16
        )

        ly2 = cy + 12
        pygame.draw.circle(surface, secondary_color, (lx + 5, ly2 + 7), 5)
        TextRenderer.draw_text(surface, secondary_label, (lx + 16, ly2), lbl_font, theme.TEXT_PRIMARY, max_width=avail_w - 16)
        TextRenderer.draw_text(
            surface,
            f"{secondary_val} ({(1.0 - frac) * 100:.0f}%)",
            (lx + 16, ly2 + 16),
            sub_font,
            theme.TEXT_SECONDARY,
            max_width=avail_w - 16,
        )

    @classmethod
    def draw_heatmap(
        cls,
        surface: pygame.Surface,
        rect: pygame.Rect,
        grid: list[list[int]],
        theme: UITheme,
    ) -> None:
        rows = len(grid)
        cols = len(grid[0]) if rows else 0
        max_val = max((max(r) for r in grid), default=0)
        if rows == 0 or cols == 0 or max_val <= 0:
            cls.draw_empty_state(surface, rect, theme, "Move in the ecosystem to record spatial heatmap.")
            return

        pygame.draw.rect(surface, theme.BG_ELEVATED, rect, border_radius=8)
        pad = 10
        avail_w = max(40, rect.width - pad * 2)
        avail_h = max(40, rect.height - pad * 2 - 18)
        cell = max(6, min(avail_w // cols, avail_h // rows))
        gw = cell * cols
        gh = cell * rows
        ox = rect.x + (rect.width - gw) // 2
        oy = rect.y + pad + max(0, (avail_h - gh) // 2)

        for y in range(rows):
            for x in range(cols):
                v = grid[y][x]
                tile = pygame.Rect(ox + x * cell, oy + y * cell, cell - 1, cell - 1)
                if v <= 0:
                    col = (18, 32, 46)
                else:
                    ratio = math.sqrt(v / max_val)
                    if ratio < 0.5:
                        t = ratio * 2.0
                        col = (
                            int(20 + t * (68 - 20)),
                            int(60 + t * (223 - 60)),
                            int(78 + t * (219 - 78)),
                        )
                    else:
                        t = (ratio - 0.5) * 2.0
                        col = (
                            int(68 + t * (255 - 68)),
                            int(223 + t * (204 - 223)),
                            int(219 + t * (92 - 219)),
                        )
                pygame.draw.rect(surface, col, tile, border_radius=2)

        legend_font = theme.font(10)
        TextRenderer.draw_text(
            surface,
            f"Peak tile visits: {max_val}",
            (rect.centerx, oy + gh + 4),
            legend_font,
            theme.TEXT_MUTED,
            align="center",
        )
