"""Analytics tracking, SQLite persistence, and adaptive AI insight generation."""

from .insights import Insight, InsightEngine
from .storage import AnalyticsStorage
from .tracker import BehaviorTracker, MatchMetrics

__all__ = [
    "AnalyticsStorage",
    "BehaviorTracker",
    "Insight",
    "InsightEngine",
    "MatchMetrics",
]
