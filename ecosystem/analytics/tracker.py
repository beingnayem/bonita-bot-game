"""Real-time behavioral telemetry tracker for player and DQN predator."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from ..game import H, W
from .storage import AnalyticsStorage


@dataclass
class MatchMetrics:
    """In-memory behavioral observations for a single match."""

    training_updates_start: int = 0
    training_updates_end: int = 0
    epsilon_start: float = 0.3
    epsilon_end: float = 0.3
    env_steps: int = 0
    turns: int = 0
    score: int = 0
    result: str | None = None

    # Player tracking
    player_actions: list[int] = field(default_factory=lambda: [0, 0, 0, 0, 0])
    recent_player_actions: list[int] = field(default_factory=list)
    last_move_dir: int | None = None
    consecutive_dir_streak: int = 0
    max_consecutive_dir: int = 0
    direction_changes: int = 0
    close_direction_changes: int = 0
    close_moves: int = 0
    blocked_moves: int = 0
    obstacle_adjacent_turns: int = 0
    bush_turns: int = 0
    bush_hidden_turns: int = 0
    visited_tiles: dict[tuple[int, int], int] = field(default_factory=dict)
    revisited_count: int = 0
    last_turn_collected_fruit: bool = False
    post_fruit_actions: list[int] = field(default_factory=lambda: [0, 0, 0, 0, 0])
    fruit_collection_turns: list[int] = field(default_factory=list)
    escape_actions: list[int] = field(default_factory=lambda: [0, 0, 0, 0, 0])

    # Predator tracking
    predator_actions: list[int] = field(default_factory=lambda: [0, 0, 0, 0, 0])
    exploratory_actions: int = 0
    exploitative_actions: int = 0
    rewards: list[float] = field(default_factory=list)
    losses: list[float] = field(default_factory=list)
    distances: list[int] = field(default_factory=list)
    distance_deltas: list[int] = field(default_factory=list)
    pursuit_close_count: int = 0
    pursuit_widen_count: int = 0
    pursuit_hold_count: int = 0
    capture_attempts: int = 0
    los_turns: int = 0

    def to_storage_summary(self) -> dict[str, Any]:
        avg_dist = sum(self.distances) / len(self.distances) if self.distances else 0.0
        total_rew = sum(self.rewards)
        mean_rew = total_rew / len(self.rewards) if self.rewards else 0.0
        mean_loss = sum(self.losses) / len(self.losses) if self.losses else None
        heatmap = {f"{x},{y}": c for (x, y), c in self.visited_tiles.items() if c > 0}
        return {
            "result": self.result or "UNKNOWN",
            "turns_survived": self.turns,
            "fruits_collected": self.score,
            "score": self.score,
            "training_updates_total": self.training_updates_end,
            "training_updates_match": max(0, self.training_updates_end - self.training_updates_start),
            "env_steps_match": self.env_steps,
            "epsilon_start": self.epsilon_start,
            "epsilon_end": self.epsilon_end,
            "player_actions": list(self.player_actions),
            "predator_actions": list(self.predator_actions),
            "exploratory_actions": self.exploratory_actions,
            "exploitative_actions": self.exploitative_actions,
            "total_reward": total_rew,
            "mean_reward": mean_rew,
            "mean_loss": mean_loss,
            "avg_distance": avg_dist,
            "bush_turns": self.bush_turns,
            "direction_changes": self.direction_changes,
            "close_direction_changes": self.close_direction_changes,
            "close_moves": self.close_moves,
            "pursuit_close_count": self.pursuit_close_count,
            "capture_attempts": self.capture_attempts,
            "post_fruit_actions": list(self.post_fruit_actions),
            "escape_actions": list(self.escape_actions),
            "heatmap": heatmap,
        }


class BehaviorTracker:
    """Tracks live match behavior and merges it with SQLite historical analytics."""

    def __init__(self, storage: AnalyticsStorage):
        self.storage = storage
        self.current = MatchMetrics()
        self.persisted_current = False
        self.history = self.storage.get_aggregate_stats()

    def refresh_history(self) -> None:
        self.history = self.storage.get_aggregate_stats()

    def begin_match(self, world: Any, agent: Any) -> None:
        self.current = MatchMetrics(
            training_updates_start=int(agent.steps),
            training_updates_end=int(agent.steps),
            epsilon_start=float(agent.epsilon),
            epsilon_end=float(agent.epsilon),
        )
        self.current.visited_tiles[world.player] = 1
        self.current.distances.append(int(world.distance()))
        self.persisted_current = False

    def record_step(self, step_info: dict[str, Any] | None, world: Any, agent: Any) -> None:
        if not step_info:
            return
        m = self.current
        m.turns = int(step_info["turn"])
        m.score = int(world.score)
        m.result = step_info.get("result")
        m.training_updates_end = int(agent.steps)
        m.epsilon_end = float(agent.epsilon)

        p_act = int(step_info["player_action"])
        if 0 <= p_act < 5:
            m.player_actions[p_act] += 1
            m.recent_player_actions.append(p_act)

        if step_info.get("player_blocked"):
            m.blocked_moves += 1
        if step_info.get("near_obstacle"):
            m.obstacle_adjacent_turns += 1
        if step_info.get("in_bush"):
            m.bush_turns += 1
            if not step_info.get("line_of_sight"):
                m.bush_hidden_turns += 1

        p_pos = tuple(step_info["player_pos"])
        prev_visits = m.visited_tiles.get(p_pos, 0)
        if prev_visits > 0 and p_pos != tuple(step_info["player_prev"]):
            m.revisited_count += 1
        m.visited_tiles[p_pos] = prev_visits + 1

        # Post-fruit movement tracking (what direction did player move right after collecting a fruit?)
        if m.last_turn_collected_fruit and 0 <= p_act < 5:
            m.post_fruit_actions[p_act] += 1
        m.last_turn_collected_fruit = bool(step_info.get("collected_fruit"))
        if step_info.get("collected_fruit"):
            m.fruit_collection_turns.append(m.turns)

        dist_before = int(step_info["dist_before_predator"])
        dist_after = int(step_info["dist_after_predator"])
        m.distances.append(dist_after)

        # Directional streaks & changes (only count directional moves 0..3)
        if 0 <= p_act <= 3:
            if m.last_move_dir is not None and p_act != m.last_move_dir:
                m.direction_changes += 1
                if dist_before <= 5:
                    m.close_direction_changes += 1
            if dist_before <= 5:
                m.close_moves += 1
            if p_act == m.last_move_dir:
                m.consecutive_dir_streak += 1
            else:
                m.consecutive_dir_streak = 1
            m.max_consecutive_dir = max(m.max_consecutive_dir, m.consecutive_dir_streak)
            m.last_move_dir = p_act

        if dist_before <= 6 and 0 <= p_act < 5:
            m.escape_actions[p_act] += 1

        if step_info.get("line_of_sight"):
            m.los_turns += 1

        if step_info.get("predator_acted"):
            m.env_steps += 1
            a_act = int(step_info["predator_action"])
            if 0 <= a_act < 5:
                m.predator_actions[a_act] += 1
            if step_info.get("predator_exploratory"):
                m.exploratory_actions += 1
            else:
                m.exploitative_actions += 1

            if dist_before <= 3:
                m.capture_attempts += 1

            delta = dist_before - dist_after
            m.distance_deltas.append(delta)
            if delta > 0:
                m.pursuit_close_count += 1
            elif delta < 0:
                m.pursuit_widen_count += 1
            else:
                m.pursuit_hold_count += 1

        if step_info.get("reward") is not None:
            m.rewards.append(float(step_info["reward"]))
        if step_info.get("loss") is not None:
            m.losses.append(float(step_info["loss"]))

    def finalize_match(self, world: Any, agent: Any) -> int | None:
        if self.persisted_current or not world.done:
            return None
        self.current.result = world.result
        self.current.score = int(world.score)
        self.current.turns = int(world.turn)
        self.current.training_updates_end = int(agent.steps)
        self.current.epsilon_end = float(agent.epsilon)
        row_id = self.storage.save_match(self.current.to_storage_summary())
        self.persisted_current = True
        self.refresh_history()
        return row_id

    def combined_snapshot(self, world: Any, agent: Any) -> dict[str, Any]:
        """Return combined historical + live match metrics without double-counting persisted matches."""
        h = self.history
        m = self.current
        include_live = (not self.persisted_current) and (m.turns > 0)

        p_actions = list(h["player_actions"])
        a_actions = list(h["predator_actions"])
        pf_actions = list(h["post_fruit_actions"])
        esc_actions = list(h["escape_actions"])
        exp_count = int(h["exploratory_actions"])
        greedy_count = int(h["exploitative_actions"])
        grid = [list(row) for row in h["heatmap_grid"]]

        if include_live:
            for i in range(5):
                p_actions[i] += m.player_actions[i]
                a_actions[i] += m.predator_actions[i]
                pf_actions[i] += m.post_fruit_actions[i]
                esc_actions[i] += m.escape_actions[i]
            exp_count += m.exploratory_actions
            greedy_count += m.exploitative_actions
            for (gx, gy), c in m.visited_tiles.items():
                if 0 <= gx < W and 0 <= gy < H:
                    grid[gy][gx] += c

        return {
            "matches_played": int(h["matches_played"]),
            "wins": int(h["wins"]),
            "losses": int(h["losses"]),
            "survival_rate": float(h["survival_rate"]),
            "best_score": max(int(h["best_score"]), int(world.score)),
            "avg_turns": float(h["avg_turns"]),
            "avg_fruits": float(h["avg_fruits"]),
            "player_actions": p_actions,
            "predator_actions": a_actions,
            "post_fruit_actions": pf_actions,
            "escape_actions": esc_actions,
            "exploratory_actions": exp_count,
            "exploitative_actions": greedy_count,
            "heatmap_grid": grid,
            "reward_timeline": list(h["reward_timeline"]),
            "survival_timeline": list(h["survival_timeline"]),
            "matches": list(h["matches"]),
            "live_match": m,
            "live_persisted": self.persisted_current,
            "agent_steps": int(agent.steps),
            "agent_epsilon": float(agent.epsilon),
            "replay_size": len(agent.memory),
        }
