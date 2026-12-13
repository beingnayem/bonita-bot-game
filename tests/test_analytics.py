import os
import sqlite3
import tempfile

from ecosystem.agent import DQN
from ecosystem.analytics import AnalyticsStorage, BehaviorTracker, InsightEngine
from ecosystem.game import GOAL_FRUIT, World


def test_sqlite_persistence_and_migration():
    with tempfile.TemporaryDirectory() as d:
        db_path = os.path.join(d, "analytics.db")
        storage = AnalyticsStorage(db_path)
        assert storage.available

        row_id = storage.save_match(
            {
                "result": "SURVIVED",
                "turns_survived": 34,
                "fruits_collected": 8,
                "score": 8,
                "training_updates_total": 120,
                "training_updates_match": 22,
                "env_steps_match": 33,
                "epsilon_start": 0.25,
                "epsilon_end": 0.23,
                "player_actions": [10, 12, 5, 4, 3],
                "predator_actions": [8, 9, 7, 6, 3],
                "exploratory_actions": 8,
                "exploitative_actions": 25,
                "total_reward": -4.2,
                "mean_reward": -0.13,
                "mean_loss": 0.04,
                "avg_distance": 7.5,
                "bush_turns": 5,
                "direction_changes": 9,
                "close_direction_changes": 3,
                "close_moves": 7,
                "pursuit_close_count": 15,
                "capture_attempts": 2,
                "post_fruit_actions": [1, 4, 1, 1, 0],
                "escape_actions": [2, 3, 1, 1, 0],
                "heatmap": {"2,7": 3, "3,7": 2},
            }
        )
        assert row_id == 1

        loaded = storage.load_matches()
        assert len(loaded) == 1
        assert loaded[0]["result"] == "SURVIVED"
        assert loaded[0]["fruits_collected"] == 8
        assert loaded[0]["player_actions"] == [10, 12, 5, 4, 3]

        stats = storage.get_aggregate_stats()
        assert stats["matches_played"] == 1
        assert stats["wins"] == 1
        assert stats["best_score"] == 8
        assert stats["heatmap_grid"][7][2] == 3

        # Re-open existing DB and verify compatibility
        storage2 = AnalyticsStorage(db_path)
        assert storage2.get_aggregate_stats()["matches_played"] == 1


def test_sqlite_handles_older_schema_and_corrupt_file():
    with tempfile.TemporaryDirectory() as d:
        old_db = os.path.join(d, "old.db")
        with sqlite3.connect(old_db) as conn:
            conn.execute("CREATE TABLE matches (id INTEGER PRIMARY KEY AUTOINCREMENT, timestamp TEXT NOT NULL, result TEXT NOT NULL)")
            conn.execute("INSERT INTO matches (timestamp, result) VALUES ('2025-01-01T00:00:00Z', 'CAUGHT')")
            conn.commit()
        storage = AnalyticsStorage(old_db)
        assert storage.available
        matches = storage.load_matches()
        assert len(matches) == 1
        assert matches[0]["result"] == "CAUGHT"

        bad_db = os.path.join(d, "corrupt.db")
        with open(bad_db, "wb") as f:
            f.write(b"not a valid sqlite database")
        bad_storage = AnalyticsStorage(bad_db)
        assert not bad_storage.available
        assert bad_storage.load_matches() == []


def test_tracker_and_threshold_gated_insights():
    with tempfile.TemporaryDirectory() as d:
        agent = DQN(24, 5, os.path.join(d, "brain.npz"))
        world = World(agent)
        storage = AnalyticsStorage(os.path.join(d, "analytics.db"))
        tracker = BehaviorTracker(storage)
        tracker.begin_match(world, agent)

        # Before enough samples, InsightEngine should NOT fabricate directional biases
        sparse_snap = tracker.combined_snapshot(world, agent)
        sparse_insights = InsightEngine.generate(sparse_snap)
        assert all(i.category != "MOVEMENT PATTERNS" or "Bias" not in i.title for i in sparse_insights)

        # Simulate 14 EAST/NORTH/WAIT steps safely without crashing
        world.rocks.clear()
        world.player = (2, 7)
        world.predator = (16, 7)
        world.fruits = {(3, 7), (4, 7), (5, 7), (6, 7)}
        for _ in range(10):
            if world.done:
                break
            world.step(1)  # EAST
            tracker.record_step(world.last_step_info, world, agent)

        snap = tracker.combined_snapshot(world, agent)
        assert snap["live_match"].player_actions[1] == tracker.current.player_actions[1]
        assert sum(snap["predator_actions"]) == tracker.current.env_steps
        assert snap["exploratory_actions"] + snap["exploitative_actions"] == tracker.current.env_steps

        insights = InsightEngine.generate(snap)
        assert len(insights) >= 2
        assert any("EAST" in i.title.upper() or "east" in i.explanation.lower() for i in insights)
        assert all(i.kind in ("Measured", "Heuristic") for i in insights)
        assert all(i.confidence in ("High", "Medium", "Low") for i in insights)

        # Force completion and verify single SQLite write + no double counting
        world.score = GOAL_FRUIT
        world.done = True
        world.result = "SURVIVED"
        tracker.finalize_match(world, agent)
        assert tracker.persisted_current
        assert storage.get_aggregate_stats()["matches_played"] == 1
        final_snap = tracker.combined_snapshot(world, agent)
        assert sum(final_snap["player_actions"]) == sum(tracker.current.player_actions)
