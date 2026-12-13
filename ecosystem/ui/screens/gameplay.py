"""Gameplay screen: Top HUD, cached Ecosystem Board with feedback FX, and adaptive Sidebar."""
from __future__ import annotations

import math
from dataclasses import dataclass
import pygame

from ...game import ACTION_NAMES, GOAL_FRUIT, H, MAX_TURNS, W
from ..components import Badge, Button, Card, ProgressBar, ScrollContainer, TextRenderer
from ..layout import LayoutManager
from ..theme import UITheme


@dataclass
class VisualEffect:
    kind: str  # "trail_player" | "trail_predator" | "fruit_burst" | "caught_flash"
    grid_pos: tuple[int, int]
    created_ms: int
    duration_ms: int
    color: tuple[int, int, int]
    label: str = ""


class GameplayScreen:
    """Renders the active gameplay view and handles board FX and sidebar scrolling."""

    def __init__(self) -> None:
        self.btn_insights: Button | None = None
        self.btn_pause: Button | None = None
        self.btn_restart: Button | None = None
        self.sidebar_scroll = ScrollContainer()
        self.sidebar_rect = pygame.Rect(0, 0, 100, 100)
        self.effects: list[VisualEffect] = []

        # Cached static terrain surface keyed by (map_version, cell, bw, bh)
        self._terrain_key: tuple[int, int, int, int] | None = None
        self._terrain_surface: pygame.Surface | None = None

    def clear_effects(self) -> None:
        self.effects.clear()

    def on_step_feedback(self, step_info: dict | None, ticks_ms: int) -> None:
        if not step_info:
            return
        p_prev = tuple(step_info["player_prev"])
        p_pos = tuple(step_info["player_pos"])
        if p_prev != p_pos:
            non_player = [fx for fx in self.effects if fx.kind != "trail_player"]
            player_trails = [fx for fx in self.effects if fx.kind == "trail_player"][-1:]
            self.effects = non_player + player_trails
            self.effects.append(VisualEffect("trail_player", p_prev, ticks_ms, 280, (68, 223, 219)))
        if step_info.get("predator_acted"):
            a_prev = tuple(step_info["predator_prev"])
            a_pos = tuple(step_info["predator_pos"])
            if a_prev != a_pos:
                non_pred = [fx for fx in self.effects if fx.kind != "trail_predator"]
                pred_trails = [fx for fx in self.effects if fx.kind == "trail_predator"][-1:]
                self.effects = non_pred + pred_trails
                self.effects.append(VisualEffect("trail_predator", a_prev, ticks_ms, 280, (255, 107, 99)))
        if step_info.get("collected_fruit") and step_info.get("collected_pos"):
            self.effects.append(
                VisualEffect("fruit_burst", tuple(step_info["collected_pos"]), ticks_ms, 540, (255, 204, 92), "+1")
            )
        if step_info.get("result") == "CAUGHT":
            self.effects.append(VisualEffect("caught_flash", p_pos, ticks_ms, 700, (255, 107, 99)))

    def _get_terrain_surface(self, world: object, bw: int, bh: int, cell: int, theme: UITheme) -> pygame.Surface:
        key = (world.map_version, cell, bw, bh)
        if self._terrain_key == key and self._terrain_surface is not None:
            return self._terrain_surface

        surf = pygame.Surface((bw, bh))
        surf.fill(theme.BOARD_BG)

        for y in range(H):
            for x in range(W):
                tile = pygame.Rect(x * cell, y * cell, cell - 1, cell - 1)
                if x == 0 or y == 0 or x == W - 1 or y == H - 1:
                    pygame.draw.rect(surf, theme.TILE_BORDER, tile, border_radius=max(2, cell // 10))
                    inner = tile.inflate(-max(4, cell // 4), -max(4, cell // 4))
                    pygame.draw.rect(surf, (19, 34, 46), inner, 1, border_radius=2)
                else:
                    col = theme.TILE_A if (x + y) % 2 == 0 else theme.TILE_B
                    pygame.draw.rect(surf, col, tile, border_radius=max(2, cell // 9))

        # Rocks: faceted stone obstacles
        for rx, ry in world.rocks:
            cx = rx * cell + cell // 2
            cy = ry * cell + cell // 2
            r = max(6, int(cell * 0.37))
            shadow = [
                (cx - r + 2, cy + 3),
                (cx - int(r * 0.4), cy - r + 3),
                (cx + int(r * 0.7), cy - int(r * 0.6) + 3),
                (cx + r, cy + int(r * 0.4) + 3),
                (cx, cy + r + 2),
            ]
            stone = [
                (cx - r, cy + 1),
                (cx - int(r * 0.45), cy - r),
                (cx + int(r * 0.65), cy - int(r * 0.65)),
                (cx + r, cy + int(r * 0.35)),
                (cx - int(r * 0.1), cy + r),
            ]
            facet = [
                (cx - int(r * 0.45), cy - r),
                (cx + int(r * 0.65), cy - int(r * 0.65)),
                (cx + int(r * 0.1), cy - int(r * 0.1)),
                (cx - int(r * 0.6), cy - int(r * 0.1)),
            ]
            pygame.draw.polygon(surf, theme.ROCK_SHADOW, shadow)
            pygame.draw.polygon(surf, theme.ROCK_BASE, stone)
            pygame.draw.polygon(surf, theme.ROCK_HIGHLIGHT, facet)

        # Bushes: organic permeable cover
        for bx, by in world.bushes:
            cx = bx * cell + cell // 2
            cy = by * cell + cell // 2
            r = max(6, int(cell * 0.36))
            pygame.draw.circle(surf, theme.BUSH_BASE, (cx, cy + 1), r)
            pygame.draw.circle(surf, theme.BUSH_MID, (cx - r // 3, cy - r // 6), max(3, int(r * 0.62)))
            pygame.draw.circle(surf, theme.BUSH_MID, (cx + r // 3, cy - r // 8), max(3, int(r * 0.56)))
            pygame.draw.circle(surf, theme.BUSH_HIGHLIGHT, (cx - r // 5, cy - r // 3), max(2, int(r * 0.34)))

        self._terrain_key = key
        self._terrain_surface = surf
        return surf

    def draw(
        self,
        surface: pygame.Surface,
        theme: UITheme,
        app: object,
        mouse_pos: tuple[int, int],
        ticks_ms: int,
    ) -> None:
        sw, sh = surface.get_size()
        layout = LayoutManager.gameplay_layout(sw, sh)
        t = layout["tokens"]
        hud: pygame.Rect = layout["hud"]
        board_frame: pygame.Rect = layout["board_frame"]
        board_inner: pygame.Rect = layout["board_inner"]
        cell: int = layout["cell"]
        sidebar: pygame.Rect = layout["sidebar"]
        footer: pygame.Rect = layout["footer"]
        self.sidebar_rect = sidebar

        world = app.world
        agent = app.agent

        # A. TOP HUD
        Card.draw(surface, hud, theme, bg=theme.PANEL, radius=t.radius_md, shadow=False)
        TextRenderer.draw_text(
            surface,
            "ECOSYSTEM",
            (hud.x + 14, hud.y + 10),
            theme.font(18, bold=True),
            theme.TEXT_PRIMARY,
        )
        sub_rect = TextRenderer.draw_text(
            surface,
            "THE SURVIVAL EXPERIMENT",
            (hud.x + 14, hud.y + 33),
            theme.font(10, bold=True),
            theme.TEXT_MUTED,
        )

        # Match status & turn indicator in center-left of HUD
        badge_x = max(hud.x + 196, sub_rect.right + 16)
        if world.done:
            status_lbl = "SURVIVED" if world.result == "SURVIVED" else "CAUGHT"
            s_fg = theme.EMERALD if world.result == "SURVIVED" else theme.CORAL
            s_bg = theme.EMERALD_DIM if world.result == "SURVIVED" else theme.CORAL_DIM
        elif app.paused:
            status_lbl = "PAUSED"
            s_fg, s_bg = theme.GOLD, theme.GOLD_DIM
        else:
            status_lbl = "ACTIVE MATCH"
            s_fg, s_bg = theme.EMERALD, theme.EMERALD_DIM

        b_rect = Badge.draw(surface, (badge_x, hud.y + (hud.height - 24) // 2), status_lbl, theme, s_fg, s_bg, s_fg, 11)
        turn_x = b_rect.right + 14
        TextRenderer.draw_text(
            surface,
            f"TURN {world.turn:02d}/{MAX_TURNS}",
            (turn_x, hud.y + 12),
            theme.font(13, bold=True, mono=True),
            theme.TEXT_PRIMARY,
        )
        learn_text = (
            f"DQN ONLINE  •  {agent.steps:,} UPDATES"
            if len(agent.memory) >= agent.batch_size
            else f"REPLAY WARMUP {len(agent.memory)}/{agent.batch_size}"
        )
        learn_col = theme.CYAN if len(agent.memory) >= agent.batch_size else theme.GOLD
        if b_rect.right + 220 < layout["btn_insights"].x:
            TextRenderer.draw_text(surface, learn_text, (turn_x, hud.y + 32), theme.font(11, mono=True), learn_col)

        # HUD Action Buttons
        self.btn_insights = Button(layout["btn_insights"], "AI INSIGHTS", variant="ghost", font_size=12, radius=8)
        self.btn_pause = Button(
            layout["btn_pause"],
            "RESUME" if app.paused else "PAUSE",
            variant="secondary",
            font_size=12,
            radius=8,
            active=app.paused,
        )
        self.btn_restart = Button(layout["btn_restart"], "RESTART", variant="secondary", font_size=12, radius=8)
        buttons_disabled = app.paused or world.done
        self.btn_insights.draw(surface, theme, mouse_pos, disabled=buttons_disabled)
        self.btn_pause.draw(surface, theme, mouse_pos, disabled=world.done)
        self.btn_restart.draw(surface, theme, mouse_pos, disabled=buttons_disabled)

        # B. MAIN ECOSYSTEM BOARD
        dist = world.distance()
        frame_border = theme.CORAL if (dist <= 3 and not world.done) else theme.BORDER
        Card.draw(surface, board_frame, theme, bg=theme.BOARD_BG, border=frame_border, radius=t.radius_md)

        terrain = self._get_terrain_surface(world, board_inner.width, board_inner.height, cell, theme)
        surface.blit(terrain, board_inner.topleft)

        # Prune expired FX and render active trail FX underneath actors
        self.effects = [fx for fx in self.effects if (ticks_ms - fx.created_ms) < fx.duration_ms]
        for fx in self.effects:
            progress = max(0.0, min(1.0, (ticks_ms - fx.created_ms) / max(1, fx.duration_ms)))
            if fx.kind in ("trail_player", "trail_predator"):
                gx, gy = fx.grid_pos
                cx = board_inner.x + gx * cell + cell // 2
                cy = board_inner.y + gy * cell + cell // 2
                r = max(3, int((cell * 0.24) * (1.0 - progress * 0.55)))
                factor = max(0.0, min(1.0, 1.0 - progress * 0.65))
                shade = tuple(max(0, min(255, int(c * factor))) for c in fx.color)
                pygame.draw.circle(surface, shade, (cx, cy), r)

        # Fruits
        pulse = 0.5 + 0.5 * math.sin(ticks_ms * 0.0055)
        for fx, fy in world.fruits:
            cx = board_inner.x + fx * cell + cell // 2
            cy = board_inner.y + fy * cell + cell // 2
            halo_r = max(6, int(cell * (0.28 + 0.05 * pulse)))
            core_r = max(4, int(cell * 0.20))
            pygame.draw.circle(surface, theme.GOLD_DIM, (cx, cy), halo_r)
            pygame.draw.circle(surface, theme.GOLD, (cx, cy), core_r)
            pygame.draw.circle(surface, (255, 244, 198), (cx - max(1, core_r // 3), cy - max(1, core_r // 3)), max(2, core_r // 3))

        # Optional subtle Line-of-Sight indicator between predator and player
        if world._line_of_sight() and not world.done:
            pcx = board_inner.x + world.player[0] * cell + cell // 2
            pcy = board_inner.y + world.player[1] * cell + cell // 2
            acx = board_inner.x + world.predator[0] * cell + cell // 2
            acy = board_inner.y + world.predator[1] * cell + cell // 2
            pygame.draw.line(surface, (82, 42, 48), (acx, acy), (pcx, pcy), 1)

        # Predator (Stalker AI)
        self._draw_predator(surface, board_inner, cell, world.predator, dist, theme, ticks_ms)

        # Player (Ranger)
        hidden_in_bush = world.player in world.bushes and not world._line_of_sight()
        self._draw_player(surface, board_inner, cell, world.player, hidden_in_bush, theme)

        # Foreground FX (fruit bursts & caught flash)
        for fx in self.effects:
            progress = max(0.0, min(1.0, (ticks_ms - fx.created_ms) / max(1, fx.duration_ms)))
            gx, gy = fx.grid_pos
            cx = board_inner.x + gx * cell + cell // 2
            cy = board_inner.y + gy * cell + cell // 2
            if fx.kind == "fruit_burst":
                ring_r = int(cell * (0.28 + 0.45 * progress))
                pygame.draw.circle(surface, theme.GOLD, (cx, cy), ring_r, 2)
                if fx.label:
                    TextRenderer.draw_text(
                        surface,
                        fx.label,
                        (cx, cy - int(12 + 16 * progress)),
                        theme.font(12, bold=True, mono=True),
                        theme.GOLD,
                        align="center",
                    )
            elif fx.kind == "caught_flash":
                ring_r = int(cell * (0.4 + 0.65 * progress))
                pygame.draw.circle(surface, theme.CORAL, (cx, cy), ring_r, 3)

        # C. INFORMATION SIDEBAR (scrollable & clipped if compact height)
        self._draw_sidebar(surface, sidebar, theme, app, t)

        # Toast notification
        if not app.paused and not world.done:
            app.toast.draw(surface, layout["toast"], theme)

        # Footer
        pygame.draw.line(surface, theme.DIVIDER, (footer.x, footer.y), (footer.right, footer.y), 1)
        TextRenderer.draw_text(
            surface,
            "WASD / ARROWS MOVE  •  SPACE WAIT  •  P PAUSE  •  R RESTART  •  I INSIGHTS  •  M MUTE",
            (footer.x, footer.y + 9),
            theme.font(11, bold=True),
            theme.TEXT_MUTED,
            max_width=footer.width - 120,
        )
        TextRenderer.draw_text(
            surface,
            "AUDIO: MUTED" if app.muted else "ESC: MENU",
            (footer.right, footer.y + 9),
            theme.font(11, mono=True),
            theme.TEXT_MUTED,
            align="right",
        )

    def _draw_player(
        self,
        surface: pygame.Surface,
        board_inner: pygame.Rect,
        cell: int,
        pos: tuple[int, int],
        hidden_in_bush: bool,
        theme: UITheme,
    ) -> None:
        cx = board_inner.x + pos[0] * cell + cell // 2
        cy = board_inner.y + pos[1] * cell + cell // 2
        outer = max(8, int(cell * 0.40))
        diamond = max(6, int(cell * 0.30))
        pygame.draw.circle(surface, theme.CYAN_DIM, (cx, cy), outer)
        if hidden_in_bush:
            pygame.draw.circle(surface, theme.EMERALD, (cx, cy), outer, 2)
        else:
            pygame.draw.circle(surface, theme.CYAN, (cx, cy), outer, 1)
        pts = [(cx, cy - diamond), (cx + diamond, cy), (cx, cy + diamond), (cx - diamond, cy)]
        pygame.draw.polygon(surface, theme.CYAN, pts)
        pygame.draw.circle(surface, theme.TEXT_PRIMARY, (cx, cy), max(2, cell // 11))

    def _draw_predator(
        self,
        surface: pygame.Surface,
        board_inner: pygame.Rect,
        cell: int,
        pos: tuple[int, int],
        dist: int,
        theme: UITheme,
        ticks_ms: int,
    ) -> None:
        cx = board_inner.x + pos[0] * cell + cell // 2
        cy = board_inner.y + pos[1] * cell + cell // 2
        pulse = 0.5 + 0.5 * math.sin(ticks_ms * 0.008)
        outer = max(8, int(cell * (0.40 + (0.06 * pulse if dist <= 4 else 0.0))))
        r = max(6, int(cell * 0.31))
        pygame.draw.circle(surface, theme.CORAL_DIM, (cx, cy), outer)
        pygame.draw.circle(surface, theme.CORAL, (cx, cy), outer, 2 if dist <= 4 else 1)
        pts = [(cx, cy - r), (cx + r, cy + int(r * 0.72)), (cx, cy + int(r * 0.25)), (cx - r, cy + int(r * 0.72))]
        pygame.draw.polygon(surface, theme.CORAL, pts)
        pygame.draw.circle(surface, theme.TEXT_PRIMARY, (cx, cy - max(1, r // 6)), max(2, cell // 11))

    def _draw_sidebar(
        self,
        surface: pygame.Surface,
        sidebar: pygame.Rect,
        theme: UITheme,
        app: object,
        t: object,
    ) -> None:
        world = app.world
        agent = app.agent
        snap = app.tracker.combined_snapshot(world, agent)
        insights = app.get_cached_insights(snap)

        compact = sidebar.height < 640
        pad = 12 if compact else 14
        card_gap = 8 if compact else 10
        inner_w = sidebar.width - 10  # leave room for scrollbar if overflowing

        # Compute card heights cleanly so each card fits its content without overflow
        h_mission = 76 if compact else 88
        h_survival = 82 if compact else 94
        h_predator = 104 if compact else 118
        h_match = 80 if compact else 92
        top_insights = insights[:2]
        insight_font = theme.font(11)
        ins_blocks: list[tuple[str, str, list[str]]] = []
        ins_content_h = 34
        for ins in top_insights:
            lines = TextRenderer.wrap_text(ins.explanation, insight_font, inner_w - pad * 2)[:3]
            ins_blocks.append((ins.category, ins.metric_label, lines))
            ins_content_h += 18 + len(lines) * (insight_font.get_linesize() + 2) + 8
        h_insights = max(112, ins_content_h + 10)

        total_h = h_mission + h_survival + h_predator + h_match + h_insights + card_gap * 4
        self.sidebar_scroll.content_height = total_h
        self.sidebar_scroll.clamp(sidebar)

        prev_clip = surface.get_clip()
        surface.set_clip(sidebar)
        try:
            y = sidebar.y - self.sidebar_scroll.scroll_y
            x = sidebar.x

            # 1. Mission Progress
            c1 = pygame.Rect(x, y, inner_w, h_mission)
            Card.draw(surface, c1, theme, radius=t.radius_md, shadow=False, accent_top=theme.GOLD)
            TextRenderer.draw_text(surface, "MISSION PROGRESS", (c1.x + pad, c1.y + 10), theme.font(11, bold=True), theme.TEXT_MUTED)
            TextRenderer.draw_text(
                surface,
                f"{world.score:02d} / {GOAL_FRUIT:02d} FRUITS",
                (c1.x + pad, c1.y + 28),
                theme.font(19 if compact else 21, bold=True, mono=True),
                theme.GOLD,
            )
            ProgressBar.draw(
                surface,
                pygame.Rect(c1.x + pad, c1.bottom - 18, c1.width - pad * 2, 7),
                world.score / GOAL_FRUIT,
                theme.GOLD,
                theme.BG_ELEVATED,
            )
            y += h_mission + card_gap

            # 2. Survival Statistics
            c2 = pygame.Rect(x, y, inner_w, h_survival)
            Card.draw(surface, c2, theme, radius=t.radius_md, shadow=False, accent_top=theme.CYAN)
            TextRenderer.draw_text(surface, "SURVIVAL STATISTICS", (c2.x + pad, c2.y + 10), theme.font(11, bold=True), theme.TEXT_MUTED)
            TextRenderer.draw_text(
                surface,
                f"TURN {world.turn:02d} / {MAX_TURNS}",
                (c2.x + pad, c2.y + 28),
                theme.font(18 if compact else 20, bold=True, mono=True),
                theme.TEXT_PRIMARY,
            )
            dist = world.distance()
            dist_col = theme.CORAL if dist <= 3 else (theme.GOLD if dist <= 6 else theme.EMERALD)
            TextRenderer.draw_text(
                surface,
                f"GAP {dist}T",
                (c2.right - pad, c2.y + 32),
                theme.font(13, bold=True, mono=True),
                dist_col,
                align="right",
            )
            ProgressBar.draw(
                surface,
                pygame.Rect(c2.x + pad, c2.bottom - 18, c2.width - pad * 2, 7),
                world.turn / MAX_TURNS,
                theme.CYAN,
                theme.BG_ELEVATED,
            )
            y += h_survival + card_gap

            # 3. Predator Intelligence
            c3 = pygame.Rect(x, y, inner_w, h_predator)
            Card.draw(surface, c3, theme, radius=t.radius_md, shadow=False, accent_top=theme.CORAL)
            TextRenderer.draw_text(surface, "PREDATOR INTELLIGENCE", (c3.x + pad, c3.y + 10), theme.font(11, bold=True), theme.TEXT_MUTED)
            TextRenderer.draw_text(
                surface,
                f"{agent.steps:,}",
                (c3.x + pad, c3.y + 28),
                theme.font(19 if compact else 21, bold=True, mono=True),
                theme.CORAL,
            )
            TextRenderer.draw_text(
                surface,
                "TRAINING UPDATES",
                (c3.x + pad, c3.y + 52),
                theme.font(10, bold=True),
                theme.TEXT_MUTED,
            )
            TextRenderer.draw_text(
                surface,
                f"EPS {agent.epsilon * 100:.1f}%",
                (c3.right - pad, c3.y + 30),
                theme.font(13, bold=True, mono=True),
                theme.VIOLET,
                align="right",
            )
            TextRenderer.draw_text(
                surface,
                f"LAST: {ACTION_NAMES[world.last_ai_action]}",
                (c3.right - pad, c3.y + 49),
                theme.font(11, bold=True, mono=True),
                theme.TEXT_SECONDARY,
                align="right",
            )
            l_status = (
                "ONLINE WEIGHT UPDATES ACTIVE"
                if len(agent.memory) >= agent.batch_size
                else f"REPLAY BUFFER {len(agent.memory)}/{agent.batch_size}"
            )
            TextRenderer.draw_text(
                surface,
                l_status,
                (c3.x + pad, c3.bottom - 24),
                theme.font(10, bold=True),
                theme.EMERALD if len(agent.memory) >= agent.batch_size else theme.GOLD,
                max_width=c3.width - pad * 2,
            )
            y += h_predator + card_gap

            # 4. Match Statistics
            c4 = pygame.Rect(x, y, inner_w, h_match)
            Card.draw(surface, c4, theme, radius=t.radius_md, shadow=False, accent_top=theme.EMERALD)
            TextRenderer.draw_text(surface, "MATCH STATISTICS", (c4.x + pad, c4.y + 10), theme.font(11, bold=True), theme.TEXT_MUTED)
            stat_cols = [
                ("PLAYED", f"{snap['matches_played']}", theme.TEXT_PRIMARY),
                ("WINS", f"{snap['wins']}", theme.EMERALD),
                ("CAUGHT", f"{snap['losses']}", theme.CORAL),
                ("BEST", f"{snap['best_score']}", theme.GOLD),
            ]
            cw = (c4.width - pad * 2) // 4
            for i, (lbl, val, col) in enumerate(stat_cols):
                sx = c4.x + pad + i * cw
                TextRenderer.draw_text(surface, lbl, (sx, c4.y + 30), theme.font(10, bold=True), theme.TEXT_MUTED)
                TextRenderer.draw_text(surface, val, (sx, c4.y + 46), theme.font(16, bold=True, mono=True), col)
            y += h_match + card_gap

            # 5. AI Behavior Insights
            c5 = pygame.Rect(x, y, inner_w, h_insights)
            Card.draw(surface, c5, theme, radius=t.radius_md, shadow=False, accent_top=theme.VIOLET)
            TextRenderer.draw_text(surface, "AI BEHAVIOR INSIGHTS", (c5.x + pad, c5.y + 10), theme.font(11, bold=True), theme.TEXT_MUTED)
            iy = c5.y + 30
            for cat, metric_lbl, lines in ins_blocks:
                TextRenderer.draw_text(
                    surface,
                    cat,
                    (c5.x + pad, iy),
                    theme.font(10, bold=True),
                    theme.CYAN,
                    max_width=c5.width - pad * 2 - 80,
                )
                TextRenderer.draw_text(
                    surface,
                    metric_lbl,
                    (c5.right - pad, iy),
                    theme.font(10, bold=True, mono=True),
                    theme.GOLD,
                    align="right",
                )
                iy += 16
                for ln in lines:
                    TextRenderer.draw_text(surface, ln, (c5.x + pad, iy), insight_font, theme.TEXT_SECONDARY)
                    iy += insight_font.get_linesize() + 2
                iy += 6
        finally:
            surface.set_clip(prev_clip)

        self.sidebar_scroll.draw_scrollbar(surface, sidebar, theme)

    def handle_click(self, pos: tuple[int, int], paused: bool, done: bool) -> str | None:
        if self.btn_pause and not done and self.btn_pause.hit_test(pos):
            return "pause"
        if not paused and not done:
            if self.btn_insights and self.btn_insights.hit_test(pos):
                return "insights"
            if self.btn_restart and self.btn_restart.hit_test(pos):
                return "restart"
        return None
