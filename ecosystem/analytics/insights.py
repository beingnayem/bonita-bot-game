"""Threshold-gated AI Behavior Insights engine grounded in observed telemetry."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from ..game import ACTION_NAMES

CATEGORIES = (
    "MOVEMENT PATTERNS",
    "ESCAPE BEHAVIOR",
    "PREDATOR INTELLIGENCE",
    "LEARNING PROGRESS",
    "MATCH PERFORMANCE",
)

_DIR_LABELS = ("north", "east", "south", "west", "wait")


@dataclass(frozen=True)
class Insight:
    category: str
    title: str
    explanation: str
    metric_label: str
    kind: str  # "Measured" | "Heuristic"
    confidence: str  # "High" | "Medium" | "Low"
    sample_size: int
    priority: int = 50


def _confidence_from_n(n: int, med: int = 10, high: int = 25) -> str:
    if n >= high:
        return "High"
    if n >= med:
        return "Medium"
    return "Low"


class InsightEngine:
    """Translates live and historical behavioral telemetry into verifiable insights."""

    @staticmethod
    def generate(snapshot: dict[str, Any]) -> list[Insight]:
        insights: list[Insight] = []
        live = snapshot.get("live_match")
        live_persisted = bool(snapshot.get("live_persisted", False))
        p_actions: list[int] = snapshot.get("player_actions", [0, 0, 0, 0, 0])
        a_actions: list[int] = snapshot.get("predator_actions", [0, 0, 0, 0, 0])
        pf_actions: list[int] = snapshot.get("post_fruit_actions", [0, 0, 0, 0, 0])
        esc_actions: list[int] = snapshot.get("escape_actions", [0, 0, 0, 0, 0])
        matches: list[dict[str, Any]] = snapshot.get("matches", [])

        # 1. MOVEMENT PATTERNS
        dir_moves = p_actions[:4]
        total_dir = sum(dir_moves)
        total_player = sum(p_actions)

        if total_dir >= 8:
            top_idx = max(range(4), key=lambda i: dir_moves[i])
            top_pct = (dir_moves[top_idx] / total_dir) * 100.0
            conf = _confidence_from_n(total_dir, med=16, high=40)
            if top_pct >= 34.0:
                insights.append(
                    Insight(
                        category="MOVEMENT PATTERNS",
                        title=f"{ACTION_NAMES[top_idx].title()}ward Bias Detected",
                        explanation=(
                            f"The player has moved {_DIR_LABELS[top_idx]} in "
                            f"{top_pct:.0f}% of directional actions ({dir_moves[top_idx]}/{total_dir})."
                        ),
                        metric_label=f"{top_pct:.0f}% ({dir_moves[top_idx]}/{total_dir})",
                        kind="Measured",
                        confidence=conf,
                        sample_size=total_dir,
                        priority=90,
                    )
                )
            elif total_dir >= 16:
                insights.append(
                    Insight(
                        category="MOVEMENT PATTERNS",
                        title="Balanced Multi-Directional Routing",
                        explanation=(
                            f"Directional movement is distributed across routes "
                            f"(peak {_DIR_LABELS[top_idx]} at {top_pct:.0f}% across {total_dir} moves)."
                        ),
                        metric_label=f"Peak {top_pct:.0f}% (n={total_dir})",
                        kind="Measured",
                        confidence=conf,
                        sample_size=total_dir,
                        priority=65,
                    )
                )

        if total_player >= 10:
            wait_count = p_actions[4]
            wait_pct = (wait_count / total_player) * 100.0
            if wait_pct >= 20.0:
                insights.append(
                    Insight(
                        category="MOVEMENT PATTERNS",
                        title="Frequent Holding / Waiting",
                        explanation=(
                            f"Waiting accounts for {wait_pct:.0f}% of player turns "
                            f"({wait_count}/{total_player}), slowing map traversal."
                        ),
                        metric_label=f"{wait_pct:.0f}% WAIT",
                        kind="Measured",
                        confidence=_confidence_from_n(total_player, med=16, high=40),
                        sample_size=total_player,
                        priority=76,
                    )
                )

        if live is not None and len(live.recent_player_actions) >= 12:
            seq = live.recent_player_actions
            half = len(seq) // 2
            early_wait = sum(1 for a in seq[:half] if a == 4) / half
            late_wait = sum(1 for a in seq[half:] if a == 4) / (len(seq) - half)
            if late_wait - early_wait >= 0.15 and sum(1 for a in seq[half:] if a == 4) >= 2:
                insights.append(
                    Insight(
                        category="MOVEMENT PATTERNS",
                        title="Wait Frequency Rising",
                        explanation=(
                            f"Wait actions increased from {early_wait*100:.0f}% early in this match "
                            f"to {late_wait*100:.0f}% in recent turns."
                        ),
                        metric_label=f"+{(late_wait-early_wait)*100:.0f} pp",
                        kind="Measured",
                        confidence=_confidence_from_n(len(seq), med=14, high=30),
                        sample_size=len(seq),
                        priority=80,
                    )
                )

        pf_dir = pf_actions[:4]
        pf_total = sum(pf_dir)
        if pf_total >= 3:
            pf_top = max(range(4), key=lambda i: pf_dir[i])
            pf_pct = (pf_dir[pf_top] / pf_total) * 100.0
            if pf_pct >= 40.0:
                insights.append(
                    Insight(
                        category="MOVEMENT PATTERNS",
                        title="Post-Fruit Exit Habit",
                        explanation=(
                            f"After collecting fruit, the player moved {_DIR_LABELS[pf_top]} "
                            f"in {pf_dir[pf_top]} of {pf_total} observed follow-up turns ({pf_pct:.0f}%)."
                        ),
                        metric_label=f"{pf_pct:.0f}% (n={pf_total})",
                        kind="Heuristic",
                        confidence=_confidence_from_n(pf_total, med=5, high=12),
                        sample_size=pf_total,
                        priority=82,
                    )
                )

        if live is not None and live.turns >= 8 and live.bush_turns >= 3:
            bush_pct = (live.bush_turns / live.turns) * 100.0
            insights.append(
                Insight(
                    category="MOVEMENT PATTERNS",
                    title="Foliage Cover Utilization",
                    explanation=(
                        f"Player occupied bush cover on {live.bush_turns}/{live.turns} turns "
                        f"({live.bush_hidden_turns} out of direct line-of-sight), damping predator displacement signal."
                    ),
                    metric_label=f"{bush_pct:.0f}% turns",
                    kind="Measured",
                    confidence=_confidence_from_n(live.turns, med=12, high=25),
                    sample_size=live.turns,
                    priority=70,
                )
            )

        # 2. ESCAPE BEHAVIOR
        esc_dir = esc_actions[:4]
        esc_total = sum(esc_dir)
        if esc_total >= 5:
            esc_top = max(range(4), key=lambda i: esc_dir[i])
            esc_pct = (esc_dir[esc_top] / esc_total) * 100.0
            if esc_pct >= 36.0:
                insights.append(
                    Insight(
                        category="ESCAPE BEHAVIOR",
                        title=f"Preferred {ACTION_NAMES[esc_top].title()} Escape Vector",
                        explanation=(
                            f"When the predator closed within 6 tiles, the player moved "
                            f"{_DIR_LABELS[esc_top]} in {esc_pct:.0f}% of evasion moves ({esc_dir[esc_top]}/{esc_total})."
                        ),
                        metric_label=f"{esc_pct:.0f}% (n={esc_total})",
                        kind="Heuristic",
                        confidence=_confidence_from_n(esc_total, med=10, high=24),
                        sample_size=esc_total,
                        priority=88,
                    )
                )

        close_moves_total = (live.close_moves if live and not live_persisted else 0) + sum(
            m.get("close_moves", 0) for m in matches
        )
        close_turns_changes = (
            live.close_direction_changes if live and not live_persisted else 0
        ) + sum(m.get("close_direction_changes", 0) for m in matches)

        if close_moves_total >= 6:
            evasion_turn_rate = (close_turns_changes / close_moves_total) * 100.0
            if evasion_turn_rate >= 45.0:
                insights.append(
                    Insight(
                        category="ESCAPE BEHAVIOR",
                        title="Sharp Evasive Juking Under Pressure",
                        explanation=(
                            f"When the Stalker is within 5 tiles, the player changes direction on "
                            f"{evasion_turn_rate:.0f}% of moves ({close_turns_changes}/{close_moves_total})."
                        ),
                        metric_label=f"{evasion_turn_rate:.0f}% turns",
                        kind="Heuristic",
                        confidence=_confidence_from_n(close_moves_total, med=12, high=28),
                        sample_size=close_moves_total,
                        priority=84,
                    )
                )
            elif live is not None and live.max_consecutive_dir >= 4:
                insights.append(
                    Insight(
                        category="ESCAPE BEHAVIOR",
                        title="Linear Sprint Corridors",
                        explanation=(
                            f"Player held a single direction for up to {live.max_consecutive_dir} consecutive turns, "
                            f"with {evasion_turn_rate:.0f}% direction changes in close pursuit."
                        ),
                        metric_label=f"{live.max_consecutive_dir} streak",
                        kind="Measured",
                        confidence=_confidence_from_n(close_moves_total, med=10, high=24),
                        sample_size=close_moves_total,
                        priority=68,
                    )
                )

        # 3. PREDATOR INTELLIGENCE
        total_pred = sum(a_actions)
        exp_n = int(snapshot.get("exploratory_actions", 0))
        greedy_n = int(snapshot.get("exploitative_actions", 0))
        eps = float(snapshot.get("agent_epsilon", 0.3))

        if total_pred >= 8:
            p_top = max(range(5), key=lambda i: a_actions[i])
            p_pct = (a_actions[p_top] / total_pred) * 100.0
            insights.append(
                Insight(
                    category="PREDATOR INTELLIGENCE",
                    title="Predator Action Tendency",
                    explanation=(
                        f"Across {total_pred} predator steps, {_DIR_LABELS[p_top].upper()} is its most frequent "
                        f"choice ({p_pct:.0f}%); WAIT occurred {a_actions[4]} time(s)."
                    ),
                    metric_label=f"{ACTION_NAMES[p_top]} {p_pct:.0f}%",
                    kind="Measured",
                    confidence=_confidence_from_n(total_pred, med=20, high=60),
                    sample_size=total_pred,
                    priority=74,
                )
            )

        if live is not None and len(live.distance_deltas) >= 6:
            closed = live.pursuit_close_count
            total_d = len(live.distance_deltas)
            close_rate = (closed / total_d) * 100.0
            avg_delta = sum(live.distance_deltas) / total_d
            if len(live.distances) >= 8:
                early_d = sum(live.distances[: len(live.distances) // 2]) / (len(live.distances) // 2)
                late_d = sum(live.distances[len(live.distances) // 2 :]) / (
                    len(live.distances) - len(live.distances) // 2
                )
                trend_word = "decreased" if late_d < early_d - 0.5 else ("widened" if late_d > early_d + 0.5 else "remained steady")
            else:
                trend_word = "shifted"
            insights.append(
                Insight(
                    category="PREDATOR INTELLIGENCE",
                    title="Pursuit Gap Dynamics",
                    explanation=(
                        f"Predator reduced separation on {closed}/{total_d} steps ({close_rate:.0f}%, "
                        f"mean delta {avg_delta:+.2f} tiles/step); average separation {trend_word} over the match."
                    ),
                    metric_label=f"{close_rate:.0f}% closing",
                    kind="Measured",
                    confidence=_confidence_from_n(total_d, med=15, high=35),
                    sample_size=total_d,
                    priority=86,
                )
            )

        if (exp_n + greedy_n) >= 10:
            greedy_pct = (greedy_n / (exp_n + greedy_n)) * 100.0
            if eps <= 0.15:
                title = "Policy-Driven Action Selection"
                desc = (
                    f"Epsilon has decayed to {eps*100:.1f}%, so {greedy_pct:.0f}% of tracked decisions "
                    f"({greedy_n}/{exp_n + greedy_n}) follow learned Q-values rather than random exploration."
                )
            else:
                title = "Active Exploration-Exploitation Mix"
                desc = (
                    f"With epsilon at {eps*100:.1f}%, {greedy_pct:.0f}% of tracked decisions use the Q-network "
                    f"while {100.0 - greedy_pct:.0f}% sample exploratory moves ({exp_n + greedy_n} decisions)."
                )
            insights.append(
                Insight(
                    category="PREDATOR INTELLIGENCE",
                    title=title,
                    explanation=desc,
                    metric_label=f"{greedy_pct:.0f}% greedy",
                    kind="Measured",
                    confidence=_confidence_from_n(exp_n + greedy_n, med=20, high=60),
                    sample_size=exp_n + greedy_n,
                    priority=85,
                )
            )

        # 4. LEARNING PROGRESS
        steps = int(snapshot.get("agent_steps", 0))
        replay = int(snapshot.get("replay_size", 0))
        if steps == 0:
            insights.append(
                Insight(
                    category="LEARNING PROGRESS",
                    title="Replay Buffer Warmup",
                    explanation=(
                        f"Replay memory holds {replay}/48 transitions required before gradient updates begin."
                    ),
                    metric_label=f"{replay}/48 transitions",
                    kind="Measured",
                    confidence="High",
                    sample_size=replay,
                    priority=78,
                )
            )
        else:
            insights.append(
                Insight(
                    category="LEARNING PROGRESS",
                    title="Online DQN Optimization",
                    explanation=(
                        f"The network has completed {steps:,} gradient updates (epsilon={eps*100:.1f}%, "
                        f"replay memory={replay:,}). Update count measures training steps, not guaranteed capture skill."
                    ),
                    metric_label=f"{steps:,} updates",
                    kind="Measured",
                    confidence="High" if steps >= 50 else "Medium",
                    sample_size=steps,
                    priority=79,
                )
            )

        if len(matches) >= 4:
            half_m = len(matches) // 2
            early_rew = sum(m["mean_reward"] for m in matches[:half_m]) / half_m
            late_rew = sum(m["mean_reward"] for m in matches[half_m:]) / (len(matches) - half_m)
            delta_r = late_rew - early_rew
            insights.append(
                Insight(
                    category="LEARNING PROGRESS",
                    title="Cross-Match Reward Shift",
                    explanation=(
                        f"Mean predator step reward shifted from {early_rew:+.2f} in earlier matches "
                        f"to {late_rew:+.2f} in recent matches ({delta_r:+.2f})."
                    ),
                    metric_label=f"{delta_r:+.2f} reward",
                    kind="Measured",
                    confidence=_confidence_from_n(len(matches), med=6, high=12),
                    sample_size=len(matches),
                    priority=83,
                )
            )

        # 5. MATCH PERFORMANCE
        n_matches = int(snapshot.get("matches_played", 0))
        if n_matches >= 1:
            wins = int(snapshot.get("wins", 0))
            losses = int(snapshot.get("losses", 0))
            surv_rate = float(snapshot.get("survival_rate", 0.0)) * 100.0
            avg_turns = float(snapshot.get("avg_turns", 0.0))
            avg_fruits = float(snapshot.get("avg_fruits", 0.0))
            insights.append(
                Insight(
                    category="MATCH PERFORMANCE",
                    title="Historical Survival Record",
                    explanation=(
                        f"Across {n_matches} completed match(es): {wins} survival(s) and {losses} capture(s) "
                        f"({surv_rate:.0f}% survival rate), averaging {avg_turns:.1f} turns and {avg_fruits:.1f} fruits."
                    ),
                    metric_label=f"{surv_rate:.0f}% win ({n_matches})",
                    kind="Measured",
                    confidence=_confidence_from_n(n_matches, med=5, high=15),
                    sample_size=n_matches,
                    priority=87,
                )
            )

        if not insights:
            insights.append(
                Insight(
                    category="MOVEMENT PATTERNS",
                    title="Awaiting Behavioral Sample",
                    explanation=(
                        "Insufficient turns recorded yet. Complete at least 8 moves to generate statistically grounded insights."
                    ),
                    metric_label="0/8 moves",
                    kind="Measured",
                    confidence="Low",
                    sample_size=total_player,
                    priority=40,
                )
            )

        insights.sort(key=lambda item: (-item.priority, -item.sample_size))
        return insights
