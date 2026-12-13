"""Dedicated AI Behavior Insights Dashboard with charts, heatmap, and categorized insights."""
from __future__ import annotations

import pygame

from ...analytics.insights import CATEGORIES
from ..charts import ChartRenderer
from ..components import Badge, Button, Card, ScrollContainer, TextRenderer
from ..layout import LayoutManager
from ..theme import UITheme

_ACTION_SHORT = ["NORTH", "EAST", "SOUTH", "WEST", "WAIT"]


class InsightsScreen:
    """Interactive analytics dashboard backed by live and SQLite-persisted telemetry."""

    def __init__(self) -> None:
        self.active_tab = "overview"  # "overview" | "behavior" | "report"
        self.active_category = "ALL"
        self.btn_back: Button | None = None
        self.tab_buttons: list[tuple[str, Button]] = []
        self.filter_buttons: list[tuple[str, Button]] = []
        self.scroll = ScrollContainer()
        self.scroll_viewport = pygame.Rect(0, 0, 100, 100)

    def reset_scroll(self) -> None:
        self.scroll.reset()

    def draw(
        self,
        surface: pygame.Surface,
        theme: UITheme,
        app: object,
        mouse_pos: tuple[int, int],
    ) -> None:
        sw, sh = surface.get_size()
        layout = LayoutManager.insights_layout(sw, sh)
        t = layout["tokens"]
        header: pygame.Rect = layout["header"]
        tab_bar: pygame.Rect = layout["tab_bar"]
        body: pygame.Rect = layout["body"]
        footer: pygame.Rect = layout["footer"]

        snap = app.tracker.combined_snapshot(app.world, app.agent)
        insights = app.get_cached_insights(snap)

        # Header
        Card.draw(surface, header, theme, radius=t.radius_md, shadow=False)
        TextRenderer.draw_text(
            surface,
            "AI BEHAVIOR INSIGHTS",
            (header.x + 14, header.y + 10),
            theme.font(18, bold=True),
            theme.TEXT_PRIMARY,
        )
        TextRenderer.draw_text(
            surface,
            f"SQLITE TELEMETRY ({snap['matches_played']} MATCH(ES))  •  MODEL UPDATES {snap['agent_steps']:,}",
            (header.x + 14, header.y + 33),
            theme.font(11, mono=True),
            theme.CYAN,
            max_width=max(200, layout["btn_back"].x - header.x - 28),
        )
        self.btn_back = Button(layout["btn_back"], "<- BACK (ESC)", variant="secondary", font_size=12, radius=8)
        self.btn_back.draw(surface, theme, mouse_pos)

        # Tabs
        tabs = [
            ("overview", "OVERVIEW & LEARNING"),
            ("behavior", "PLAYER & HEATMAP"),
            ("report", f"INSIGHTS REPORT ({len(insights)})"),
        ]
        self.tab_buttons = []
        tx = tab_bar.x
        tab_w = min(220, (tab_bar.width - t.gap_sm * 2) // 3)
        for tab_id, label in tabs:
            btn = Button(
                pygame.Rect(tx, tab_bar.y, tab_w, tab_bar.height),
                label,
                variant="ghost",
                font_size=12,
                radius=8,
                active=(self.active_tab == tab_id),
            )
            btn.draw(surface, theme, mouse_pos)
            self.tab_buttons.append((tab_id, btn))
            tx += tab_w + t.gap_sm

        # Body content
        self.filter_buttons = []
        if self.active_tab == "overview":
            self._draw_overview(surface, body, theme, snap, t)
        elif self.active_tab == "behavior":
            self._draw_behavior(surface, body, theme, snap, t)
        else:
            self._draw_report(surface, body, theme, insights, t, mouse_pos)

        # Footer
        pygame.draw.line(surface, theme.DIVIDER, (footer.x, footer.y), (footer.right, footer.y), 1)
        TextRenderer.draw_text(
            surface,
            "1 / 2 / 3 SWITCH TABS  •  SCROLL TO BROWSE INSIGHTS  •  ESC RETURN",
            (footer.x, footer.y + 9),
            theme.font(11, bold=True),
            theme.TEXT_MUTED,
            max_width=footer.width - 220,
        )
        TextRenderer.draw_text(
            surface,
            "DATA: data/analytics.db",
            (footer.right, footer.y + 9),
            theme.font(11, mono=True),
            theme.TEXT_MUTED,
            align="right",
        )

    def _draw_overview(
        self,
        surface: pygame.Surface,
        body: pygame.Rect,
        theme: UITheme,
        snap: dict,
        t: object,
    ) -> None:
        self.scroll_viewport = pygame.Rect(0, 0, 0, 0)
        kpi_h = max(68, min(82, int(body.height * 0.145)))
        kpis = [
            ("MATCHES PLAYED", f"{snap['matches_played']}", f"{snap['wins']}W / {snap['losses']}L", theme.TEXT_PRIMARY),
            (
                "SURVIVAL RATE",
                f"{snap['survival_rate'] * 100:.0f}%" if snap["matches_played"] else "--",
                f"Best {snap['best_score']}/8 fruits",
                theme.EMERALD,
            ),
            (
                "AVG SURVIVAL",
                f"{snap['avg_turns']:.1f}t" if snap["matches_played"] else "--",
                f"{snap['avg_fruits']:.1f} avg fruits",
                theme.GOLD,
            ),
            (
                "TRAINING UPDATES",
                f"{snap['agent_steps']:,}",
                f"Replay {snap['replay_size']:,} steps",
                theme.CORAL,
            ),
            (
                "EXPLORATION (EPS)",
                f"{snap['agent_epsilon'] * 100:.1f}%",
                f"{snap['exploitative_actions']} greedy / {snap['exploratory_actions']} rand",
                theme.VIOLET,
            ),
        ]
        kw = (body.width - t.gap * (len(kpis) - 1)) // len(kpis)
        for i, (lbl, val, sub, col) in enumerate(kpis):
            kr = pygame.Rect(body.x + i * (kw + t.gap), body.y, kw, kpi_h)
            Card.draw(surface, kr, theme, radius=t.radius_md, shadow=False, accent_top=col)
            TextRenderer.draw_text(surface, lbl, (kr.x + 12, kr.y + 10), theme.font(10, bold=True), theme.TEXT_MUTED, max_width=kr.width - 24)
            TextRenderer.draw_text(surface, val, (kr.x + 12, kr.y + 26), theme.font(19, bold=True, mono=True), col, max_width=kr.width - 24)
            TextRenderer.draw_text(surface, sub, (kr.x + 12, kr.bottom - 18), theme.font(10, mono=True), theme.TEXT_SECONDARY, max_width=kr.width - 24)

        grid_top = body.y + kpi_h + t.gap
        grid_h = body.bottom - grid_top
        col_w = (body.width - t.gap) // 2
        row_h = (grid_h - t.gap) // 2

        cards = [
            (
                pygame.Rect(body.x, grid_top, col_w, row_h),
                "PREDATOR MEAN REWARD HISTORY",
                "Per-match average step reward over completed sessions",
                theme.CORAL,
                "reward_line",
            ),
            (
                pygame.Rect(body.x + col_w + t.gap, grid_top, col_w, row_h),
                "PREDATOR ACTION DISTRIBUTION",
                "Observed directional + WAIT choices across sessions",
                theme.CYAN,
                "predator_bar",
            ),
            (
                pygame.Rect(body.x, grid_top + row_h + t.gap, col_w, row_h),
                "EXPLORATION VS. EXPLOITATION",
                "Actual random vs. Q-network greedy predator decisions",
                theme.VIOLET,
                "explore_donut",
            ),
            (
                pygame.Rect(body.x + col_w + t.gap, grid_top + row_h + t.gap, col_w, row_h),
                "SURVIVAL TIMELINE (TURNS)",
                "Turns survived across historical matches",
                theme.EMERALD,
                "survival_line",
            ),
        ]

        for rect, title, subtitle, accent, kind in cards:
            Card.draw(surface, rect, theme, radius=t.radius_md, shadow=False, accent_top=accent)
            TextRenderer.draw_text(surface, title, (rect.x + 14, rect.y + 10), theme.font(12, bold=True), theme.TEXT_PRIMARY)
            TextRenderer.draw_text(surface, subtitle, (rect.x + 14, rect.y + 26), theme.font(10), theme.TEXT_MUTED, max_width=rect.width - 28)
            chart_rect = pygame.Rect(rect.x + 12, rect.y + 44, rect.width - 24, max(60, rect.height - 56))
            if kind == "reward_line":
                ChartRenderer.draw_line_chart(
                    surface,
                    chart_rect,
                    snap["reward_timeline"],
                    theme,
                    theme.CORAL,
                    zero_line=True,
                    empty_msg="Complete at least 1 match to record reward history.",
                )
            elif kind == "predator_bar":
                ChartRenderer.draw_bar_chart(
                    surface,
                    chart_rect,
                    _ACTION_SHORT,
                    snap["predator_actions"],
                    theme,
                    theme.CORAL,
                    empty_msg="No predator actions recorded yet.",
                )
            elif kind == "explore_donut":
                ChartRenderer.draw_donut(
                    surface,
                    chart_rect,
                    snap["exploitative_actions"],
                    snap["exploratory_actions"],
                    theme,
                    theme.CYAN,
                    theme.VIOLET,
                    "Learned Policy (Greedy)",
                    "Random Exploration",
                )
            elif kind == "survival_line":
                ChartRenderer.draw_line_chart(
                    surface,
                    chart_rect,
                    [float(v) for v in snap["survival_timeline"]],
                    theme,
                    theme.EMERALD,
                    zero_line=False,
                    empty_msg="Complete matches to visualize survival turn trends.",
                    value_fmt="{:.0f}t",
                )

    def _draw_behavior(
        self,
        surface: pygame.Surface,
        body: pygame.Rect,
        theme: UITheme,
        snap: dict,
        t: object,
    ) -> None:
        self.scroll_viewport = pygame.Rect(0, 0, 0, 0)
        left_w = int(body.width * 0.54)
        right_w = body.width - left_w - t.gap
        left_rect = pygame.Rect(body.x, body.y, left_w, body.height)

        Card.draw(surface, left_rect, theme, radius=t.radius_md, shadow=False, accent_top=theme.CYAN)
        TextRenderer.draw_text(
            surface, "PLAYER MOVEMENT HEATMAP (20 x 14)", (left_rect.x + 14, left_rect.y + 12), theme.font(13, bold=True), theme.TEXT_PRIMARY
        )
        TextRenderer.draw_text(
            surface,
            "Cumulative tile occupancy across recorded sessions and active match",
            (left_rect.x + 14, left_rect.y + 30),
            theme.font(11),
            theme.TEXT_MUTED,
            max_width=left_rect.width - 28,
        )
        hm_rect = pygame.Rect(left_rect.x + 14, left_rect.y + 52, left_rect.width - 28, left_rect.height - 66)
        ChartRenderer.draw_heatmap(surface, hm_rect, snap["heatmap_grid"], theme)

        # Right column: top Player Actions, bottom Escape Vectors + Match Log
        top_h = int((body.height - t.gap) * 0.46)
        bot_h = body.height - top_h - t.gap
        r_top = pygame.Rect(left_rect.right + t.gap, body.y, right_w, top_h)
        r_bot = pygame.Rect(left_rect.right + t.gap, r_top.bottom + t.gap, right_w, bot_h)

        Card.draw(surface, r_top, theme, radius=t.radius_md, shadow=False, accent_top=theme.GOLD)
        TextRenderer.draw_text(surface, "PLAYER ACTION DISTRIBUTION", (r_top.x + 14, r_top.y + 10), theme.font(12, bold=True), theme.TEXT_PRIMARY)
        total_p = sum(snap["player_actions"])
        wait_pct = (snap["player_actions"][4] / total_p * 100.0) if total_p > 0 else 0.0
        TextRenderer.draw_text(
            surface,
            f"Total actions: {total_p}  •  Waiting frequency: {wait_pct:.1f}%",
            (r_top.x + 14, r_top.y + 26),
            theme.font(10, mono=True),
            theme.TEXT_SECONDARY,
        )
        ChartRenderer.draw_bar_chart(
            surface,
            pygame.Rect(r_top.x + 12, r_top.y + 44, r_top.width - 24, max(50, r_top.height - 56)),
            _ACTION_SHORT,
            snap["player_actions"],
            theme,
            theme.GOLD,
            empty_msg="No player moves recorded yet.",
        )

        Card.draw(surface, r_bot, theme, radius=t.radius_md, shadow=False, accent_top=theme.EMERALD)
        TextRenderer.draw_text(surface, "RECENT MATCHES & ESCAPE TENDENCY", (r_bot.x + 14, r_bot.y + 10), theme.font(12, bold=True), theme.TEXT_PRIMARY)
        esc = snap["escape_actions"]
        esc_total = sum(esc[:4])
        if esc_total > 0:
            top_e = max(range(4), key=lambda i: esc[i])
            esc_summary = f"Close-range evasion (<=6 tiles): {_ACTION_SHORT[top_e]} {esc[top_e]/esc_total*100:.0f}% (n={esc_total})"
        else:
            esc_summary = "Close-range evasion sample: awaiting predator proximity (<=6 tiles)"
        TextRenderer.draw_text(
            surface,
            esc_summary,
            (r_bot.x + 14, r_bot.y + 28),
            theme.font(11),
            theme.CYAN,
            max_width=r_bot.width - 28,
        )

        # Recent SQLite match log table
        log_rect = pygame.Rect(r_bot.x + 12, r_bot.y + 50, r_bot.width - 24, r_bot.height - 62)
        pygame.draw.rect(surface, theme.BG_ELEVATED, log_rect, border_radius=8)
        recent = list(reversed(snap["matches"][-8:]))
        if not recent:
            TextRenderer.draw_text(
                surface,
                "No completed matches persisted yet.",
                (log_rect.centerx, log_rect.centery - 8),
                theme.font(12),
                theme.TEXT_MUTED,
                align="center",
            )
        else:
            row_h = 22
            ly = log_rect.y + 8
            hdr_f = theme.font(10, bold=True, mono=True)
            row_f = theme.font(11, mono=True)
            TextRenderer.draw_text(surface, "MATCH   RESULT     TURNS   FRUITS   REWARD   EPS", (log_rect.x + 10, ly), hdr_f, theme.TEXT_MUTED)
            ly += 18
            for m in recent:
                if ly + row_h > log_rect.bottom:
                    break
                res_col = theme.EMERALD if m["result"] == "SURVIVED" else theme.CORAL
                line = f"#{m['id']:<5d}  {m['result']:<9s}  {m['turns_survived']:>3d}t    {m['fruits_collected']:>2d}/8     {m['mean_reward']:>+5.2f}   {m['epsilon_end']*100:>4.1f}%"
                TextRenderer.draw_text(surface, line, (log_rect.x + 10, ly), row_f, res_col, max_width=log_rect.width - 20)
                ly += row_h

    def _draw_report(
        self,
        surface: pygame.Surface,
        body: pygame.Rect,
        theme: UITheme,
        insights: list,
        t: object,
        mouse_pos: tuple[int, int],
    ) -> None:
        # Category Filter Bar
        filter_h = 32
        fx = body.x
        cats = ("ALL",) + CATEGORIES
        for cat in cats:
            short = "ALL" if cat == "ALL" else cat.split()[0]
            fw = max(72, min(140, theme.font(11, bold=True).size(short)[0] + 22))
            if fx + fw > body.right:
                break
            btn = Button(
                pygame.Rect(fx, body.y, fw, filter_h),
                short,
                variant="ghost",
                font_size=11,
                radius=16,
                active=(self.active_category == cat),
            )
            btn.draw(surface, theme, mouse_pos)
            self.filter_buttons.append((cat, btn))
            fx += fw + 8

        filtered = insights if self.active_category == "ALL" else [i for i in insights if i.category == self.active_category]
        viewport = pygame.Rect(body.x, body.y + filter_h + t.gap_sm, body.width, max(120, body.height - filter_h - t.gap_sm))
        self.scroll_viewport = viewport

        if not filtered:
            ChartRenderer.draw_empty_state(
                surface, viewport, theme, f"No insights meet sample thresholds for {self.active_category} yet."
            )
            return

        cols = 2 if viewport.width >= 900 else 1
        card_w = (viewport.width - 14 - (t.gap if cols == 2 else 0)) // cols
        exp_font = theme.font(12)

        # Pre-calculate card rows & heights cleanly
        prepared: list[tuple[object, list[str], int]] = []
        for ins in filtered:
            lines = TextRenderer.wrap_text(ins.explanation, exp_font, card_w - 28)
            ch = max(108, 64 + len(lines) * (exp_font.get_linesize() + 3) + 16)
            prepared.append((ins, lines, ch))

        total_h = 0
        row_positions: list[tuple[pygame.Rect, object, list[str]]] = []
        idx = 0
        ry = 0
        while idx < len(prepared):
            pair = prepared[idx : idx + cols]
            row_h = max(p[2] for p in pair)
            for c_idx, (ins, lines, _) in enumerate(pair):
                cx = viewport.x + c_idx * (card_w + t.gap)
                row_positions.append((pygame.Rect(cx, viewport.y + ry, card_w, row_h), ins, lines))
            ry += row_h + t.gap
            idx += cols
        total_h = max(0, ry - t.gap)
        self.scroll.content_height = total_h
        self.scroll.clamp(viewport)

        prev_clip = surface.get_clip()
        surface.set_clip(viewport)
        try:
            for base_rect, ins, lines in row_positions:
                r = base_rect.move(0, -self.scroll.scroll_y)
                if r.bottom < viewport.top or r.top > viewport.bottom:
                    continue
                accent = {
                    "MOVEMENT PATTERNS": theme.GOLD,
                    "ESCAPE BEHAVIOR": theme.CYAN,
                    "PREDATOR INTELLIGENCE": theme.CORAL,
                    "LEARNING PROGRESS": theme.VIOLET,
                    "MATCH PERFORMANCE": theme.EMERALD,
                }.get(ins.category, theme.CYAN)
                Card.draw(surface, r, theme, radius=t.radius_md, shadow=False, accent_top=accent)

                Badge.draw(surface, (r.x + 14, r.y + 12), ins.category, theme, accent, theme.BG_ELEVATED, accent, 10)
                Badge.draw(
                    surface,
                    (r.right - 14, r.y + 12),
                    f"{ins.kind.upper()} • {ins.confidence.upper()} (n={ins.sample_size})",
                    theme,
                    theme.TEXT_SECONDARY,
                    theme.BG_ELEVATED,
                    theme.BORDER,
                    10,
                    align="right",
                )
                TextRenderer.draw_text(
                    surface,
                    ins.title,
                    (r.x + 14, r.y + 40),
                    theme.font(14, bold=True),
                    theme.TEXT_PRIMARY,
                    max_width=r.width - 130,
                )
                TextRenderer.draw_text(
                    surface,
                    ins.metric_label,
                    (r.right - 14, r.y + 42),
                    theme.font(12, bold=True, mono=True),
                    accent,
                    align="right",
                )
                ly = r.y + 64
                for ln in lines:
                    TextRenderer.draw_text(surface, ln, (r.x + 14, ly), exp_font, theme.TEXT_SECONDARY)
                    ly += exp_font.get_linesize() + 3
        finally:
            surface.set_clip(prev_clip)

        self.scroll.draw_scrollbar(surface, viewport, theme)

    def handle_click(self, pos: tuple[int, int]) -> str | None:
        if self.btn_back and self.btn_back.hit_test(pos):
            return "back"
        for tab_id, btn in self.tab_buttons:
            if btn.hit_test(pos):
                if self.active_tab != tab_id:
                    self.active_tab = tab_id
                    self.scroll.reset()
                return None
        for cat, btn in self.filter_buttons:
            if btn.hit_test(pos):
                self.active_category = cat
                self.scroll.reset()
                return None
        return None
