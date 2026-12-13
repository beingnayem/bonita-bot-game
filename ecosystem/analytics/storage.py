"""SQLite persistence for completed match summaries and behavioral analytics."""
from __future__ import annotations

import json
import os
import sqlite3
from datetime import datetime, timezone
from typing import Any

from ..game import H, W

SCHEMA_VERSION = "1"

_MATCH_COLUMNS: list[tuple[str, str]] = [
    ("id", "INTEGER PRIMARY KEY AUTOINCREMENT"),
    ("timestamp", "TEXT NOT NULL"),
    ("result", "TEXT NOT NULL"),
    ("turns_survived", "INTEGER NOT NULL DEFAULT 0"),
    ("fruits_collected", "INTEGER NOT NULL DEFAULT 0"),
    ("score", "INTEGER NOT NULL DEFAULT 0"),
    ("training_updates_total", "INTEGER NOT NULL DEFAULT 0"),
    ("training_updates_match", "INTEGER NOT NULL DEFAULT 0"),
    ("env_steps_match", "INTEGER NOT NULL DEFAULT 0"),
    ("epsilon_start", "REAL NOT NULL DEFAULT 0.3"),
    ("epsilon_end", "REAL NOT NULL DEFAULT 0.3"),
    ("player_actions_json", "TEXT NOT NULL DEFAULT '[0,0,0,0,0]'"),
    ("predator_actions_json", "TEXT NOT NULL DEFAULT '[0,0,0,0,0]'"),
    ("exploratory_actions", "INTEGER NOT NULL DEFAULT 0"),
    ("exploitative_actions", "INTEGER NOT NULL DEFAULT 0"),
    ("total_reward", "REAL NOT NULL DEFAULT 0.0"),
    ("mean_reward", "REAL NOT NULL DEFAULT 0.0"),
    ("mean_loss", "REAL"),
    ("avg_distance", "REAL NOT NULL DEFAULT 0.0"),
    ("bush_turns", "INTEGER NOT NULL DEFAULT 0"),
    ("direction_changes", "INTEGER NOT NULL DEFAULT 0"),
    ("close_direction_changes", "INTEGER NOT NULL DEFAULT 0"),
    ("close_moves", "INTEGER NOT NULL DEFAULT 0"),
    ("pursuit_close_count", "INTEGER NOT NULL DEFAULT 0"),
    ("capture_attempts", "INTEGER NOT NULL DEFAULT 0"),
    ("post_fruit_actions_json", "TEXT NOT NULL DEFAULT '[0,0,0,0,0]'"),
    ("escape_actions_json", "TEXT NOT NULL DEFAULT '[0,0,0,0,0]'"),
    ("heatmap_json", "TEXT NOT NULL DEFAULT '{}'"),
]


def _safe_action_list(raw: Any) -> list[int]:
    try:
        vals = json.loads(raw) if isinstance(raw, str) else list(raw)
        if isinstance(vals, list) and len(vals) == 5:
            return [int(v) for v in vals]
    except Exception:
        pass
    return [0, 0, 0, 0, 0]


def _safe_heatmap(raw: Any) -> dict[str, int]:
    try:
        data = json.loads(raw) if isinstance(raw, str) else dict(raw)
        if isinstance(data, dict):
            return {str(k): int(v) for k, v in data.items() if int(v) > 0}
    except Exception:
        pass
    return {}


class AnalyticsStorage:
    """Manages SQLite persistence separately from DQN model weights."""

    def __init__(self, db_path: str):
        self.db_path = db_path
        self.available = True
        self.last_error: str | None = None
        self._init_db()

    def _connect(self) -> sqlite3.Connection:
        os.makedirs(os.path.dirname(self.db_path) or ".", exist_ok=True)
        conn = sqlite3.connect(self.db_path, timeout=5.0)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_db(self) -> None:
        try:
            with self._connect() as conn:
                conn.execute(
                    "CREATE TABLE IF NOT EXISTS schema_meta ("
                    "key TEXT PRIMARY KEY, value TEXT NOT NULL)"
                )
                cols_sql = ", ".join(f"{name} {typedef}" for name, typedef in _MATCH_COLUMNS)
                conn.execute(f"CREATE TABLE IF NOT EXISTS matches ({cols_sql})")
                existing = {
                    row["name"] for row in conn.execute("PRAGMA table_info(matches)").fetchall()
                }
                for name, typedef in _MATCH_COLUMNS:
                    if name not in existing and name != "id":
                        conn.execute(f"ALTER TABLE matches ADD COLUMN {name} {typedef}")
                conn.execute(
                    "INSERT OR REPLACE INTO schema_meta (key, value) VALUES ('schema_version', ?)",
                    (SCHEMA_VERSION,),
                )
                conn.commit()
            self.available = True
            self.last_error = None
        except sqlite3.Error as exc:
            self.available = False
            self.last_error = str(exc)

    def save_match(self, summary: dict[str, Any]) -> int | None:
        """Persist a completed match summary once at match end."""
        if not self.available:
            self._init_db()
            if not self.available:
                return None
        timestamp = summary.get("timestamp") or datetime.now(timezone.utc).isoformat(timespec="seconds")
        try:
            with self._connect() as conn:
                cur = conn.execute(
                    """
                    INSERT INTO matches (
                        timestamp, result, turns_survived, fruits_collected, score,
                        training_updates_total, training_updates_match, env_steps_match,
                        epsilon_start, epsilon_end,
                        player_actions_json, predator_actions_json,
                        exploratory_actions, exploitative_actions,
                        total_reward, mean_reward, mean_loss, avg_distance,
                        bush_turns, direction_changes, close_direction_changes, close_moves,
                        pursuit_close_count, capture_attempts,
                        post_fruit_actions_json, escape_actions_json, heatmap_json
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        str(timestamp),
                        str(summary.get("result", "UNKNOWN")),
                        int(summary.get("turns_survived", 0)),
                        int(summary.get("fruits_collected", 0)),
                        int(summary.get("score", 0)),
                        int(summary.get("training_updates_total", 0)),
                        int(summary.get("training_updates_match", 0)),
                        int(summary.get("env_steps_match", 0)),
                        float(summary.get("epsilon_start", 0.3)),
                        float(summary.get("epsilon_end", 0.3)),
                        json.dumps([int(x) for x in summary.get("player_actions", [0] * 5)]),
                        json.dumps([int(x) for x in summary.get("predator_actions", [0] * 5)]),
                        int(summary.get("exploratory_actions", 0)),
                        int(summary.get("exploitative_actions", 0)),
                        float(summary.get("total_reward", 0.0)),
                        float(summary.get("mean_reward", 0.0)),
                        None if summary.get("mean_loss") is None else float(summary["mean_loss"]),
                        float(summary.get("avg_distance", 0.0)),
                        int(summary.get("bush_turns", 0)),
                        int(summary.get("direction_changes", 0)),
                        int(summary.get("close_direction_changes", 0)),
                        int(summary.get("close_moves", 0)),
                        int(summary.get("pursuit_close_count", 0)),
                        int(summary.get("capture_attempts", 0)),
                        json.dumps([int(x) for x in summary.get("post_fruit_actions", [0] * 5)]),
                        json.dumps([int(x) for x in summary.get("escape_actions", [0] * 5)]),
                        json.dumps(summary.get("heatmap", {})),
                    ),
                )
                conn.commit()
                return int(cur.lastrowid)
        except sqlite3.Error as exc:
            self.last_error = str(exc)
            return None

    def load_matches(self, limit: int = 100) -> list[dict[str, Any]]:
        """Return persisted matches in chronological order (oldest first among the latest `limit`)."""
        if not self.available:
            return []
        try:
            with self._connect() as conn:
                rows = conn.execute(
                    "SELECT * FROM matches ORDER BY id DESC LIMIT ?", (max(1, int(limit)),)
                ).fetchall()
        except sqlite3.Error as exc:
            self.last_error = str(exc)
            return []
        parsed: list[dict[str, Any]] = []
        for row in reversed(rows):
            parsed.append(
                {
                    "id": int(row["id"]),
                    "timestamp": str(row["timestamp"]),
                    "result": str(row["result"]),
                    "turns_survived": int(row["turns_survived"]),
                    "fruits_collected": int(row["fruits_collected"]),
                    "score": int(row["score"]),
                    "training_updates_total": int(row["training_updates_total"]),
                    "training_updates_match": int(row["training_updates_match"]),
                    "env_steps_match": int(row["env_steps_match"]),
                    "epsilon_start": float(row["epsilon_start"]),
                    "epsilon_end": float(row["epsilon_end"]),
                    "player_actions": _safe_action_list(row["player_actions_json"]),
                    "predator_actions": _safe_action_list(row["predator_actions_json"]),
                    "exploratory_actions": int(row["exploratory_actions"]),
                    "exploitative_actions": int(row["exploitative_actions"]),
                    "total_reward": float(row["total_reward"]),
                    "mean_reward": float(row["mean_reward"]),
                    "mean_loss": None if row["mean_loss"] is None else float(row["mean_loss"]),
                    "avg_distance": float(row["avg_distance"]),
                    "bush_turns": int(row["bush_turns"]),
                    "direction_changes": int(row["direction_changes"]),
                    "close_direction_changes": int(row["close_direction_changes"]),
                    "close_moves": int(row["close_moves"]),
                    "pursuit_close_count": int(row["pursuit_close_count"]),
                    "capture_attempts": int(row["capture_attempts"]),
                    "post_fruit_actions": _safe_action_list(row["post_fruit_actions_json"]),
                    "escape_actions": _safe_action_list(row["escape_actions_json"]),
                    "heatmap": _safe_heatmap(row["heatmap_json"]),
                }
            )
        return parsed

    def get_aggregate_stats(self, limit: int = 200) -> dict[str, Any]:
        """Compute aggregate historical stats and timelines from stored matches."""
        matches = self.load_matches(limit=limit)
        total = len(matches)
        if total == 0:
            return {
                "matches_played": 0,
                "wins": 0,
                "losses": 0,
                "survival_rate": 0.0,
                "best_score": 0,
                "avg_turns": 0.0,
                "avg_fruits": 0.0,
                "player_actions": [0, 0, 0, 0, 0],
                "predator_actions": [0, 0, 0, 0, 0],
                "post_fruit_actions": [0, 0, 0, 0, 0],
                "escape_actions": [0, 0, 0, 0, 0],
                "exploratory_actions": 0,
                "exploitative_actions": 0,
                "heatmap_grid": [[0 for _ in range(W)] for _ in range(H)],
                "reward_timeline": [],
                "survival_timeline": [],
                "matches": [],
            }

        wins = sum(1 for m in matches if m["result"] == "SURVIVED")
        losses = total - wins
        best_score = max(m["score"] for m in matches)
        avg_turns = sum(m["turns_survived"] for m in matches) / total
        avg_fruits = sum(m["fruits_collected"] for m in matches) / total

        p_actions = [0, 0, 0, 0, 0]
        a_actions = [0, 0, 0, 0, 0]
        pf_actions = [0, 0, 0, 0, 0]
        esc_actions = [0, 0, 0, 0, 0]
        exp_count = 0
        greedy_count = 0
        grid = [[0 for _ in range(W)] for _ in range(H)]
        reward_timeline: list[float] = []
        survival_timeline: list[int] = []

        for m in matches:
            for i in range(5):
                p_actions[i] += m["player_actions"][i]
                a_actions[i] += m["predator_actions"][i]
                pf_actions[i] += m["post_fruit_actions"][i]
                esc_actions[i] += m["escape_actions"][i]
            exp_count += m["exploratory_actions"]
            greedy_count += m["exploitative_actions"]
            reward_timeline.append(m["mean_reward"])
            survival_timeline.append(m["turns_survived"])
            for key, count in m["heatmap"].items():
                try:
                    xs, ys = key.split(",")
                    gx, gy = int(xs), int(ys)
                    if 0 <= gx < W and 0 <= gy < H:
                        grid[gy][gx] += count
                except Exception:
                    continue

        return {
            "matches_played": total,
            "wins": wins,
            "losses": losses,
            "survival_rate": wins / total,
            "best_score": best_score,
            "avg_turns": avg_turns,
            "avg_fruits": avg_fruits,
            "player_actions": p_actions,
            "predator_actions": a_actions,
            "post_fruit_actions": pf_actions,
            "escape_actions": esc_actions,
            "exploratory_actions": exp_count,
            "exploitative_actions": greedy_count,
            "heatmap_grid": grid,
            "reward_timeline": reward_timeline,
            "survival_timeline": survival_timeline,
            "matches": matches,
        }
