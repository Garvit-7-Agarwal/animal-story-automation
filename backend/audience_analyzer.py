"""AI Audience Intelligence & Segmentation Engine (7-day & 28-day Rolling Analysis)."""

from __future__ import annotations

import datetime as dt
import json
from collections import defaultdict
from typing import Any, Dict, List

from sqlalchemy.orm import Session

from backend.database import Story, Video, VideoAnalytics


class AudienceAnalyzer:
    """Analyzes aggregated YouTube performance to discover audience preferences."""

    def __init__(self, db: Session):
        self.db = db

    def analyze(self) -> Dict[str, Any]:
        now = dt.datetime.now(dt.timezone.utc)
        cutoff_7d = (now - dt.timedelta(days=7)).strftime("%Y-%m-%d")
        cutoff_28d = (now - dt.timedelta(days=28)).strftime("%Y-%m-%d")

        rows = (
            self.db.query(VideoAnalytics, Video, Story)
            .join(Video, VideoAnalytics.video_id == Video.id)
            .join(Story, Video.story_id == Story.id)
            .filter(VideoAnalytics.snapshot_date >= cutoff_28d)
            .all()
        )

        if not rows:
            return {
                "has_data": False,
                "total_views_28d": 0,
                "avg_retention_28d": 0.0,
                "avg_retention_7d": 0.0,
                "top_categories": [],
                "least_categories": [],
                "character_performance": [],
                "audience_segments": [],
                "insights": [
                    "Channel is in cold-start exploration mode. Generating diverse story categories to learn audience preferences."
                ],
            }

        cat_stats = defaultdict(lambda: {"views": 0, "retention_sum": 0.0, "shares": 0, "subs": 0, "count": 0})
        char_stats = defaultdict(lambda: {"views": 0, "retention_sum": 0.0, "shares": 0, "count": 0})

        ret_7d: List[float] = []
        ret_28d: List[float] = []
        total_views = 0
        total_shares = 0
        total_subs = 0

        for snap, video, story in rows:
            views = max(1, snap.views)
            ret = float(snap.avg_percentage_viewed or 0.0)
            ret_28d.append(ret)
            if snap.snapshot_date >= cutoff_7d:
                ret_7d.append(ret)

            total_views += snap.views
            total_shares += snap.shares
            total_subs += max(0, snap.subscribers_gained - snap.subscribers_lost)

            c = cat_stats[story.category]
            c["views"] += snap.views
            c["retention_sum"] += ret
            c["shares"] += snap.shares
            c["subs"] += snap.subscribers_gained
            c["count"] += 1

            for slug in json.loads(story.characters_used_json or "[]"):
                ch = char_stats[slug]
                ch["views"] += snap.views
                ch["retention_sum"] += ret
                ch["shares"] += snap.shares
                ch["count"] += 1

        cat_ranked = []
        for cat, d in cat_stats.items():
            avg_ret = d["retention_sum"] / max(1, d["count"])
            share_rate = (d["shares"] / max(1, d["views"])) * 100.0
            score = (avg_ret * 0.55) + (share_rate * 8.0) + min(25.0, d["subs"] * 0.5)
            cat_ranked.append(
                {
                    "category": cat,
                    "views": d["views"],
                    "avg_retention": round(avg_ret, 1),
                    "share_rate_pct": round(share_rate, 2),
                    "subscribers_gained": d["subs"],
                    "score": round(score, 2),
                }
            )
        cat_ranked.sort(key=lambda x: x["score"], reverse=True)

        char_ranked = []
        for slug, d in char_stats.items():
            avg_ret = d["retention_sum"] / max(1, d["count"])
            char_ranked.append(
                {
                    "character": slug,
                    "appearances": d["count"],
                    "views": d["views"],
                    "avg_retention": round(avg_ret, 1),
                    "shares": d["shares"],
                }
            )
        char_ranked.sort(key=lambda x: x["avg_retention"], reverse=True)

        avg_ret_28 = round(sum(ret_28d) / max(1, len(ret_28d)), 1)
        avg_ret_7 = round(sum(ret_7d) / max(1, len(ret_7d)), 1) if ret_7d else avg_ret_28

        insights: List[str] = []
        if cat_ranked:
            best = cat_ranked[0]
            insights.append(
                f"Top performing category: '{best['category'].replace('_', ' ')}' ({best['avg_retention']}% avg retention, {best['share_rate_pct']}% share rate)."
            )
        if avg_ret_7 < 60.0:
            insights.append("7-day retention is below 60% — recommendation engine will prioritize punchier 2-second opening hooks.")
        elif avg_ret_7 > avg_ret_28:
            insights.append(f"7-day retention ({avg_ret_7}%) is outperforming 28-day baseline ({avg_ret_28}%). Strategy is improving!")
        if char_ranked:
            insights.append(f"Audience favorite character: {char_ranked[0]['character'].title()} ({char_ranked[0]['avg_retention']}% retention).")

        segments = self._build_segments(cat_ranked)

        return {
            "has_data": True,
            "total_views_28d": total_views,
            "total_shares_28d": total_shares,
            "net_subscribers_28d": total_subs,
            "avg_retention_28d": avg_ret_28,
            "avg_retention_7d": avg_ret_7,
            "top_categories": cat_ranked[:5],
            "least_categories": list(reversed(cat_ranked[-3:])) if len(cat_ranked) > 3 else [],
            "character_performance": char_ranked,
            "audience_segments": segments,
            "insights": insights,
        }

    @staticmethod
    def _build_segments(cat_ranked: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        segment_map = {
            "funny_animal": "Comedy Lovers",
            "unexpected_comedy": "Slapstick & Twist Fans",
            "emotional_friendship": "Emotional Story Viewers",
            "jungle_adventure": "Adventure Lovers",
            "mystery_suspense": "Mystery & Suspense Viewers",
            "rescue_mission": "Rescue & Heroism Fans",
        }
        segments = []
        for item in cat_ranked[:4]:
            label = segment_map.get(item["category"], item["category"].replace("_", " ").title() + " Fans")
            segments.append(
                {
                    "segment": label,
                    "affinity_score": item["score"],
                    "avg_retention": item["avg_retention"],
                }
            )
        return segments
