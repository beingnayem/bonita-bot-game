import os
import tempfile
import time

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")

import pygame
import pytest

from ecosystem.agent import DQN
from ecosystem.game import GOAL_FRUIT
from ecosystem.ui import EcosystemApp
from ecosystem.ui.layout import TARGET_RESOLUTIONS, LayoutManager


def _rects_overlap(a: pygame.Rect, b: pygame.Rect) -> bool:
    return a.colliderect(b)


@pytest.mark.parametrize("res", TARGET_RESOLUTIONS)
def test_layout_has_no_overlaps_across_target_resolutions(res):
    sw, sh = res
    screen_rect = pygame.Rect(0, 0, sw, sh)

    menu = LayoutManager.menu_layout(sw, sh)
    for name, r in menu.items():
        assert screen_rect.contains(r), f"Menu rect {name}={r} out of bounds at {res}"
    assert not _rects_overlap(menu["hero"], menu["info_card"])
    assert not _rects_overlap(menu["hero"], menu["preview_card"])
    assert not _rects_overlap(menu["info_card"], menu["preview_card"])
    assert not _rects_overlap(menu["cta_btn"], menu["insights_btn"])
    assert not _rects_overlap(menu["illus"], menu["cta_btn"])
    assert not _rects_overlap(menu["hero"], menu["footer"])

    gp = LayoutManager.gameplay_layout(sw, sh)
    for name in ("hud", "btn_insights", "btn_pause", "btn_restart", "board_frame", "board_inner", "sidebar", "footer", "toast"):
        assert screen_rect.contains(gp[name]), f"Gameplay rect {name}={gp[name]} out of bounds at {res}"
    assert not _rects_overlap(gp["hud"], gp["board_frame"])
    assert not _rects_overlap(gp["hud"], gp["sidebar"])
    assert not _rects_overlap(gp["board_frame"], gp["sidebar"])
    assert not _rects_overlap(gp["board_frame"], gp["footer"])
    assert not _rects_overlap(gp["sidebar"], gp["footer"])
    assert not _rects_overlap(gp["btn_insights"], gp["btn_pause"])
    assert not _rects_overlap(gp["btn_pause"], gp["btn_restart"])

    ins = LayoutManager.insights_layout(sw, sh)
    for name in ("header", "btn_back", "tab_bar", "body", "footer"):
        assert screen_rect.contains(ins[name]), f"Insights rect {name}={ins[name]} out of bounds at {res}"
    assert not _rects_overlap(ins["header"], ins["tab_bar"])
    assert not _rects_overlap(ins["tab_bar"], ins["body"])
    assert not _rects_overlap(ins["body"], ins["footer"])


def test_full_ui_flows_and_model_compatibility():
    # Verify existing saved model loads cleanly into a temporary copy test
    real_model_path = os.path.join(
        os.path.dirname(os.path.dirname(__file__)), "data", "predator_brain.npz"
    )
    if os.path.exists(real_model_path):
        loaded_agent = DQN(24, 5, real_model_path)
        assert loaded_agent.steps >= 0

    with tempfile.TemporaryDirectory() as d:
        app = EcosystemApp(size=(1280, 720), data_dir=d)
        try:
            # Verify fixed-size window (not resizable, not fullscreen)
            flags = app.screen.get_flags()
            assert not (flags & pygame.RESIZABLE)
            assert not (flags & pygame.FULLSCREEN)

            # 1. Menu rendering & click CTA -> start game
            app.render_frame(mouse_pos=(0, 0), ticks_ms=100)
            cta_center = app.menu_screen.cta_button.rect.center
            app.handle_event(pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=cta_center))
            assert app.mode == "game"

            # 2. Gameplay rendering, player move, fruit collection, predator move
            app.world.rocks.clear()
            app.world.player = (4, 7)
            app.world.predator = (15, 7)
            app.world.fruits = {(5, 7)}
            app.render_frame(ticks_ms=200)
            app.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_d))
            assert app.world.turn == 1
            assert app.world.score == 1
            assert app.tracker.current.turns == 1

            # 3. Pause & Resume
            app.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_p))
            assert app.paused
            app.render_frame(ticks_ms=300)
            resume_btn = next(b for aid, b in app.pause_overlay.buttons if aid == "resume")
            app.handle_event(pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=resume_btn.rect.center))
            assert not app.paused

            # 4. Restart
            app.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_r))
            assert app.world.turn == 0
            assert app.world.score == 0

            # 5. Game-over (SURVIVED) & SQLite persistence
            app.world.rocks.clear()
            app.world.player = (4, 7)
            app.world.predator = (16, 7)
            app.world.score = GOAL_FRUIT - 1
            app.world.fruits = {(5, 7)}
            app.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_RIGHT))
            assert app.world.done
            assert app.world.result == "SURVIVED"
            app.render_frame(ticks_ms=400)
            assert app.storage.get_aggregate_stats()["matches_played"] == 1

            # 6. Open Insights from Game-Over, inspect all 3 tabs, return
            ins_btn = app.game_over_overlay.btn_insights
            app.handle_event(pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=ins_btn.rect.center))
            assert app.mode == "insights"
            for tab_key in (pygame.K_1, pygame.K_2, pygame.K_3):
                app.handle_event(pygame.event.Event(pygame.KEYDOWN, key=tab_key))
                app.render_frame(ticks_ms=500)
            app.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_ESCAPE))
            assert app.mode == "game"

            # 7. Play Again from Game-Over
            play_again_btn = app.game_over_overlay.btn_play_again
            app.handle_event(pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=play_again_btn.rect.center))
            assert not app.world.done
            assert app.world.turn == 0

            # 8. Game-over (CAUGHT) & Return to Menu
            app.world.rocks.clear()
            app.world.player = (10, 7)
            app.world.predator = (11, 7)
            app.player_move(4)  # wait -> adjacent capture possible or force direct capture check
            if not app.world.done:
                app.world.player = (10, 7)
                app.world.predator = (10, 7)
                app.world.done = True
                app.world.result = "CAUGHT"
                app.tracker.finalize_match(app.world, app.agent)
            app.render_frame(ticks_ms=600)
            menu_btn = app.game_over_overlay.btn_menu
            app.handle_event(pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=menu_btn.rect.center))
            assert app.mode == "menu"

            # 9. Model checkpoint saved on disk
            app.agent.save()
            assert os.path.exists(os.path.join(d, "predator_brain.npz"))
        finally:
            app.shutdown()


@pytest.mark.parametrize("res", TARGET_RESOLUTIONS)
def test_render_performance_all_resolutions(res):
    with tempfile.TemporaryDirectory() as d:
        app = EcosystemApp(size=res, data_dir=d)
        try:
            # Warmup font/terrain caches
            app.render_frame(ticks_ms=100)
            app.start_match()
            app.render_frame(ticks_ms=120)

            start = time.perf_counter()
            for i in range(20):
                app.render_frame(ticks_ms=150 + i * 16)
            elapsed_ms = (time.perf_counter() - start) * 1000.0 / 20.0
            # Software dummy surface should still be very fast (< 16.6ms target; allow generous CI headroom)
            assert elapsed_ms < 25.0, f"Slow frame render at {res}: {elapsed_ms:.2f} ms/frame"
        finally:
            app.shutdown()
