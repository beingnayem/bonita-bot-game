"""Main Pygame-CE application controller, screen manager, and 60 FPS loop."""
from __future__ import annotations

import os
import numpy as np
import pygame

from ..agent import DQN
from ..analytics import AnalyticsStorage, BehaviorTracker, Insight, InsightEngine
from ..game import World
from .components import ToastNotification
from .layout import choose_initial_window_size
from .screens import GameOverOverlay, GameplayScreen, InsightsScreen, MenuScreen, PauseOverlay
from .theme import UITheme


class SoundEngine:
    """Lightweight procedural sound effects with graceful fallback if mixer is unavailable."""

    def __init__(self) -> None:
        self.enabled = False
        self._sounds: dict[str, pygame.mixer.Sound] = {}
        try:
            if not pygame.mixer.get_init():
                pygame.mixer.init(frequency=22050, size=-16, channels=1, buffer=512)
            self._sounds["step"] = self._tone(320, 0.035, 0.08)
            self._sounds["fruit"] = self._chord((523.25, 659.25, 783.99), 0.14, 0.14)
            self._sounds["win"] = self._chord((523.25, 659.25, 783.99, 1046.5), 0.28, 0.16)
            self._sounds["caught"] = self._tone(165, 0.24, 0.16, sweep=95)
            self.enabled = True
        except Exception:
            self.enabled = False

    @staticmethod
    def _tone(freq: float, dur: float, vol: float, sweep: float | None = None) -> pygame.mixer.Sound:
        sr = 22050
        n = max(1, int(sr * dur))
        t = np.linspace(0.0, dur, n, endpoint=False)
        freqs = np.linspace(freq, sweep, n) if sweep is not None else freq
        wave = np.sin(2.0 * np.pi * freqs * t)
        env = np.linspace(1.0, 0.05, n)
        samples = (wave * env * vol * 32767).astype(np.int16)
        return pygame.sndarray.make_sound(samples)

    @staticmethod
    def _chord(freqs: tuple[float, ...], dur: float, vol: float) -> pygame.mixer.Sound:
        sr = 22050
        n = max(1, int(sr * dur))
        t = np.linspace(0.0, dur, n, endpoint=False)
        wave = sum(np.sin(2.0 * np.pi * f * t) for f in freqs) / len(freqs)
        env = np.linspace(1.0, 0.03, n)
        samples = (wave * env * vol * 32767).astype(np.int16)
        return pygame.sndarray.make_sound(samples)

    def play(self, name: str, muted: bool) -> None:
        if muted or not self.enabled:
            return
        snd = self._sounds.get(name)
        if snd is not None:
            try:
                snd.play()
            except Exception:
                pass


class EcosystemApp:
    """Fixed-size Hyprland-safe Pygame-CE application for Ecosystem."""

    def __init__(self, size: tuple[int, int] | None = None, data_dir: str | None = None) -> None:
        pygame.init()
        pygame.display.set_caption("ECOSYSTEM // The Survival Experiment")

        if size is not None:
            self.window_size = (int(size[0]), int(size[1]))
        else:
            info = pygame.display.Info()
            self.window_size = choose_initial_window_size(info.current_w, info.current_h)

        # Fixed-size window: intentionally omits pygame.RESIZABLE to prevent Hyprland window shaking.
        self.screen = pygame.display.set_mode(self.window_size)
        self.clock = pygame.time.Clock()
        self.theme = UITheme()
        self.sound = SoundEngine()
        self.toast = ToastNotification()

        pkg_root = os.path.dirname(os.path.dirname(os.path.dirname(__file__)))
        self.data_dir = data_dir or os.path.join(pkg_root, "data")
        os.makedirs(self.data_dir, exist_ok=True)

        self.agent = DQN(24, 5, os.path.join(self.data_dir, "predator_brain.npz"))
        self.world = World(self.agent)
        self.storage = AnalyticsStorage(os.path.join(self.data_dir, "analytics.db"))
        self.tracker = BehaviorTracker(self.storage)
        self.tracker.begin_match(self.world, self.agent)

        self.mode = "menu"  # "menu" | "game" | "insights"
        self.insights_return_mode = "menu"
        self.paused = False
        self.muted = False
        self.running = True

        self.menu_screen = MenuScreen()
        self.gameplay_screen = GameplayScreen()
        self.pause_overlay = PauseOverlay()
        self.game_over_overlay = GameOverOverlay()
        self.insights_screen = InsightsScreen()

        self._insights_cache_key: tuple[int, int, int, int, bool] | None = None
        self._insights_cache: list[Insight] = []

    def get_cached_insights(self, snapshot: dict) -> list[Insight]:
        key = (
            self.world.map_version,
            self.world.turn,
            self.agent.steps,
            snapshot.get("matches_played", 0),
            self.tracker.persisted_current,
        )
        if self._insights_cache_key != key:
            self._insights_cache = InsightEngine.generate(snapshot)
            self._insights_cache_key = key
        return self._insights_cache

    def start_match(self) -> None:
        self.world.restart()
        self.tracker.begin_match(self.world, self.agent)
        self.gameplay_screen.clear_effects()
        self.gameplay_screen.sidebar_scroll.reset()
        self.paused = False
        self.mode = "game"
        self._insights_cache_key = None

    def open_insights(self, return_to: str) -> None:
        self.insights_return_mode = return_to
        self.insights_screen.reset_scroll()
        self.mode = "insights"

    def close_insights(self) -> None:
        self.mode = self.insights_return_mode

    def player_move(self, action: int) -> None:
        if self.world.done or self.paused:
            return
        self.world.step(action)
        info = self.world.last_step_info
        self.tracker.record_step(info, self.world, self.agent)
        self.gameplay_screen.on_step_feedback(info, pygame.time.get_ticks())
        self._insights_cache_key = None

        if self.world.done:
            self.tracker.finalize_match(self.world, self.agent)
            if self.world.result == "CAUGHT":
                self.sound.play("caught", self.muted)
                self.toast.show("The Stalker caught you!", self.theme.CORAL)
            else:
                self.sound.play("win", self.muted)
                self.toast.show("You survived the ecosystem!", self.theme.EMERALD)
        elif info and info.get("collected_fruit"):
            self.sound.play("fruit", self.muted)
            self.toast.show(f"Energy fruit harvested ({self.world.score}/8)", self.theme.GOLD, 1600)
        else:
            self.sound.play("step", self.muted)

    def handle_event(self, event: pygame.event.Event) -> None:
        if event.type == pygame.QUIT:
            self.running = False
            return

        if event.type == pygame.MOUSEWHEEL:
            mouse_pos = pygame.mouse.get_pos()
            if self.mode == "game" and not self.paused and not self.world.done:
                self.gameplay_screen.sidebar_scroll.handle_wheel(
                    self.gameplay_screen.sidebar_rect, mouse_pos, event.y
                )
            elif self.mode == "insights":
                self.insights_screen.scroll.handle_wheel(
                    self.insights_screen.scroll_viewport, mouse_pos, event.y
                )
            return

        if event.type == pygame.KEYDOWN:
            self._handle_keydown(event.key)
            return

        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            self._handle_click(event.pos)

    def _handle_keydown(self, key: int) -> None:
        if key == pygame.K_m:
            self.muted = not self.muted
            self.toast.show("Audio muted" if self.muted else "Audio unmuted", self.theme.TEXT_SECONDARY, 1400)
            return

        if self.mode == "menu":
            if key in (pygame.K_RETURN, pygame.K_SPACE):
                self.start_match()
            elif key == pygame.K_i:
                self.open_insights("menu")
            elif key == pygame.K_ESCAPE:
                self.running = False
            return

        if self.mode == "insights":
            if key == pygame.K_ESCAPE:
                self.close_insights()
            elif key == pygame.K_1:
                self.insights_screen.active_tab = "overview"
                self.insights_screen.reset_scroll()
            elif key == pygame.K_2:
                self.insights_screen.active_tab = "behavior"
                self.insights_screen.reset_scroll()
            elif key == pygame.K_3:
                self.insights_screen.active_tab = "report"
                self.insights_screen.reset_scroll()
            return

        if self.mode == "game":
            if key == pygame.K_ESCAPE:
                if self.world.done:
                    self.mode = "menu"
                    self.agent.save()
                elif self.paused:
                    self.paused = False
                else:
                    self.paused = True
                return

            if key == pygame.K_i:
                self.open_insights("game")
                return

            if key == pygame.K_p and not self.world.done:
                self.paused = not self.paused
                return

            if key == pygame.K_r:
                self.start_match()
                self.toast.show("New ecosystem generated", self.theme.CYAN)
                return

            if self.world.done:
                if key in (pygame.K_RETURN, pygame.K_SPACE):
                    self.start_match()
                return

            if not self.paused:
                mapping = {
                    pygame.K_UP: 0,
                    pygame.K_w: 0,
                    pygame.K_RIGHT: 1,
                    pygame.K_d: 1,
                    pygame.K_DOWN: 2,
                    pygame.K_s: 2,
                    pygame.K_LEFT: 3,
                    pygame.K_a: 3,
                    pygame.K_SPACE: 4,
                }
                if key in mapping:
                    self.player_move(mapping[key])

    def _handle_click(self, pos: tuple[int, int]) -> None:
        if self.mode == "menu":
            action = self.menu_screen.handle_click(pos)
            if action == "start":
                self.start_match()
            elif action == "insights":
                self.open_insights("menu")
            return

        if self.mode == "insights":
            action = self.insights_screen.handle_click(pos)
            if action == "back":
                self.close_insights()
            return

        if self.mode == "game":
            if self.world.done:
                action = self.game_over_overlay.handle_click(pos)
                if action == "play_again":
                    self.start_match()
                elif action == "insights":
                    self.open_insights("game")
                elif action == "menu":
                    self.agent.save()
                    self.mode = "menu"
                return

            if self.paused:
                action = self.pause_overlay.handle_click(pos)
                if action == "resume":
                    self.paused = False
                elif action == "restart":
                    self.start_match()
                    self.toast.show("New ecosystem generated", self.theme.CYAN)
                elif action == "insights":
                    self.open_insights("game")
                elif action == "menu":
                    self.agent.save()
                    self.paused = False
                    self.mode = "menu"
                return

            action = self.gameplay_screen.handle_click(pos, self.paused, self.world.done)
            if action == "pause":
                self.paused = not self.paused
            elif action == "restart":
                self.start_match()
                self.toast.show("New ecosystem generated", self.theme.CYAN)
            elif action == "insights":
                self.open_insights("game")

    def render_frame(self, mouse_pos: tuple[int, int] | None = None, ticks_ms: int | None = None) -> None:
        mp = mouse_pos if mouse_pos is not None else pygame.mouse.get_pos()
        now = ticks_ms if ticks_ms is not None else pygame.time.get_ticks()
        self.screen.fill(self.theme.BG)

        if self.mode == "menu":
            self.menu_screen.draw(self.screen, self.theme, self, mp, now)
        elif self.mode == "insights":
            self.insights_screen.draw(self.screen, self.theme, self, mp)
        elif self.mode == "game":
            self.gameplay_screen.draw(self.screen, self.theme, self, mp, now)
            if self.world.done:
                self.game_over_overlay.draw(self.screen, self.theme, self, mp)
            elif self.paused:
                self.pause_overlay.draw(self.screen, self.theme, self, mp)

    def run(self) -> None:
        while self.running:
            self.clock.tick(60)
            for event in pygame.event.get():
                self.handle_event(event)
            self.render_frame()
            pygame.display.flip()
        self.shutdown()

    def shutdown(self) -> None:
        self.agent.save()
        pygame.quit()
