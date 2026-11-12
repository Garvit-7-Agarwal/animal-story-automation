"""Self-Learning Contextual Bandit / Weighted Recommendation Engine."""

from __future__ import annotations

import json
import random
from typing import Any, Dict, List

from sqlalchemy.orm import Session

from backend.config import settings
from backend.database import Character, PreferenceWeight, Story, Video, VideoAnalytics
from backend.story_engine import STORY_CATEGORIES


class RecommendationEngine:
    """Uses Thompson Sampling (Beta bandit) to balance winning formats with exploration."""

    def __init__(self, db: Session):
        self.db = db

    def update_preferences_from_analytics(self) -> Dict[str, Any]:
        """Update bandit alpha/beta weights from recent video analytics without overfitting 1 outlier."""
        rows = (
            self.db.query(VideoAnalytics, Video, Story)
            .join(Video, VideoAnalytics.video_id == Video.id)
            .join(Story, Video.story_id == Story.id)
            .all()
        )
        if not rows:
            return {"updated": 0, "mode": "cold_start_exploration"}

        updated = 0
        for snap, video, story in rows:
            # Composite reward in [0, 1], clamped to prevent one viral video from dominating
            ret_score = min(1.0, float(snap.avg_percentage_viewed or 0.0) / 85.0)
            share_rate = (snap.shares / max(1, snap.views)) * 20.0
            reward = max(0.05, min(0.95, 0.6 * ret_score + 0.4 * min(1.0, share_rate)))

            self._update_arm("category", story.category, reward, float(snap.avg_percentage_viewed or 0.0), share_rate)
            self._update_arm("tone", story.emotional_tone, reward, float(snap.avg_percentage_viewed or 0.0), share_rate)

            chars = sorted(json.loads(story.characters_used_json or "[]"))
            if len(chars) >= 2:
                pair_key = "+".join(chars[:2])
                self._update_arm("character_pair", pair_key, reward, float(snap.avg_percentage_viewed or 0.0), share_rate)
            updated += 1

        self.db.commit()
        return {"updated": updated, "mode": "thompson_sampling"}

    def _update_arm(
        self, dimension: str, key: str, reward: float, retention: float, share_rate: float
    ) -> None:
        arm = (
            self.db.query(PreferenceWeight)
            .filter(PreferenceWeight.dimension == dimension, PreferenceWeight.key == key)
            .first()
        )
        if not arm:
            arm = PreferenceWeight(
                dimension=dimension,
                key=key,
                alpha=2.0,
                beta=2.0,
                impressions=0,
                avg_retention=0.0,
                avg_share_rate=0.0,
            )
            self.db.add(arm)
            self.db.flush()

        # Damped update (0.5 weight per observation) to smooth outliers
        arm.alpha = min(50.0, arm.alpha + reward * 0.5)
        arm.beta = min(50.0, arm.beta + (1.0 - reward) * 0.5)
        arm.impressions += 1
        prev_ret = float(arm.avg_retention or 0.0)
        prev_share = float(arm.avg_share_rate or 0.0)
        arm.avg_retention = round(
            ((prev_ret * (arm.impressions - 1)) + retention) / arm.impressions, 2
        )
        arm.avg_share_rate = round(
            ((prev_share * (arm.impressions - 1)) + share_rate) / arm.impressions, 3
        )
        arm.weight = round(arm.alpha / (arm.alpha + arm.beta), 4)

    def recommend_next_story_plan(self) -> Dict[str, Any]:
        """Select next category, characters, tone, and hook style via Thompson Sampling."""
        cat_arms = {
            a.key: a
            for a in self.db.query(PreferenceWeight).filter(PreferenceWeight.dimension == "category").all()
        }

        best_cat = STORY_CATEGORIES[0]
        best_sample = -1.0
        for cat in STORY_CATEGORIES:
            arm = cat_arms.get(cat)
            alpha = arm.alpha if arm else 2.0
            beta = arm.beta if arm else 2.0
            sample = random.betavariate(alpha, beta)
            if sample > best_sample:
                best_sample = sample
                best_cat = cat

        # Select characters (keep Momo prominent + top/explored partner)
        all_chars = [c.slug for c in self.db.query(Character).all()]
        others = [s for s in all_chars if s != "momo"]
        chosen_pair = ["momo"] + (random.sample(others, k=min(2, len(others))) if others else [])

        pair_arms = (
            self.db.query(PreferenceWeight)
            .filter(PreferenceWeight.dimension == "character_pair")
            .all()
        )
        if pair_arms and random.random() < 0.7:
            best_pair = max(pair_arms, key=lambda a: random.betavariate(a.alpha, a.beta))
            pair_slugs = best_pair.key.split("+")
            extra = [s for s in others if s not in pair_slugs]
            chosen_pair = pair_slugs + (random.sample(extra, k=1) if extra else [])

        if "momo" not in chosen_pair:
            chosen_pair = ["momo"] + [s for s in chosen_pair if s != "momo"]

        return {
            "category": best_cat,
            "character_slugs": chosen_pair[:3],
            "language": settings.DEFAULT_LANGUAGE,
            "hook_style": random.choice(["shocking_question", "funny_mishap", "urgent_mystery", "emotional_twist"]),
            "rationale": f"Selected '{best_cat}' via Thompson Sampling (score={best_sample:.3f}).",
        }

    def get_weights_summary(self) -> List[Dict[str, Any]]:
        arms = (
            self.db.query(PreferenceWeight)
            .order_by(PreferenceWeight.dimension.asc(), PreferenceWeight.weight.desc())
            .all()
        )
        return [
            {
                "dimension": a.dimension,
                "key": a.key,
                "weight": a.weight,
                "impressions": a.impressions,
                "avg_retention": a.avg_retention,
                "avg_share_rate": a.avg_share_rate,
            }
            for a in arms
        ]
