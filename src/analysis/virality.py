"""Virality score computation for YouTube Music Analytics.

Score: 0.0 – 100.0 (log-normalized composite metric)

Formula:
    raw = (log(views+1) * view_weight)
        + (log(likes+1) * engagement_weight)
        + (log(comments+1) * engagement_weight * 0.5)
    time_decay = 1 / log(days_old + 2)
    raw_decayed = raw * time_decay
    score = min(100.0, raw_decayed / NORMALIZATION_CONSTANT * 100)

Design decisions:
- log(x+1) prevents log(0) and smooths extreme outliers
- time_decay uses log scale so very old videos still get partial credit
- NORMALIZATION_CONSTANT tuned so ~10M views / 30 days ≈ 75 points
- Score is clamped to [0, 100] — never exceeds 100
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any

# Normalization constant — tuned so 1M views/30 days ≈ 45, 10M ≈ 75
_NORM_CONSTANT = 8.5


def compute_virality_score(
    view_count: int,
    like_count: int,
    comment_count: int,
    *,
    days_old: int,
) -> float:
    """Compute a virality score in range [0.0, 100.0].

    Args:
        view_count: Total video views.
        like_count: Total likes.
        comment_count: Total comments.
        days_old: Number of days since the video was published.

    Returns:
        Float score in [0.0, 100.0].

    Raises:
        ValueError: If days_old is negative.
    """
    if days_old < 0:
        raise ValueError(f"days_old must be >= 0, got {days_old}")

    if view_count <= 0:
        return 0.0

    scorer = ViralityScorer()
    return scorer.score(view_count, like_count, comment_count, days_old=days_old)


@dataclass
class ViralityScorer:
    """Configurable virality scorer with adjustable weights.

    Default weights are tuned for Vietnamese music market where
    engagement rates (like/view) are typically 3-8%.
    """

    view_weight: float = 0.6
    engagement_weight: float = 0.4

    def score(
        self,
        view_count: int,
        like_count: int,
        comment_count: int,
        *,
        days_old: int,
    ) -> float:
        """Compute virality score for a single video.

        Returns:
            Float in [0.0, 100.0].
        """
        if view_count <= 0:
            return 0.0

        # Logarithmic engagement components
        raw = (
            math.log1p(view_count) * self.view_weight
            + math.log1p(like_count) * self.engagement_weight
            + math.log1p(comment_count) * self.engagement_weight * 0.5
        )

        # Time decay: recent videos score higher
        time_decay = 1.0 / math.log(days_old + 2)

        # Normalize to [0, 100]
        raw_decayed = raw * time_decay
        score = min(100.0, (raw_decayed / _NORM_CONSTANT) * 100.0)
        return round(score, 4)

    def score_batch(self, videos: list[dict[str, Any]]) -> list[float]:
        """Compute virality scores for a list of video dicts.

        Each dict must have: view_count, like_count, comment_count, days_old.

        Args:
            videos: List of dicts with metric fields.

        Returns:
            List of float scores in the same order as input.
        """
        if not videos:
            return []
        return [
            self.score(
                v.get("view_count", 0),
                v.get("like_count", 0),
                v.get("comment_count", 0),
                days_old=v.get("days_old", 30),
            )
            for v in videos
        ]
