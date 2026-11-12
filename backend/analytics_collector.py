"""Official YouTube Analytics API v2 & Data API v3 Collector."""

from __future__ import annotations

import datetime as dt
import json
import logging
import random
from typing import Any, Dict, List

from googleapiclient.discovery import build
from sqlalchemy.orm import Session

from backend.cost_manager import CostManager
from backend.database import Video, VideoAnalytics
from backend.youtube_uploader import YouTubeUploader

logger = logging.getLogger(__name__)


class AnalyticsCollector:
    """Collects video performance metrics from YouTube Analytics & Data APIs."""

    def __init__(self, db: Session):
        self.db = db
        self.uploader = YouTubeUploader(db)
        self.cost_manager = CostManager(db)

    def collect_all_published(self) -> Dict[str, Any]:
        """Fetch latest metrics for all videos that have a YouTube Video ID."""
        creds = self.uploader._load_credentials()
        videos = self.db.query(Video).filter(Video.youtube_video_id.isnot(None)).all()

        if not creds or not creds.valid:
            return {
                "status": "awaiting_oauth",
                "videos_checked": len(videos),
                "updated": 0,
                "message": "YouTube OAuth not connected; skipping live API fetch.",
            }

        yt_data = build("youtube", "v3", credentials=creds)
        yt_analytics = build("youtubeAnalytics", "v2", credentials=creds)
        today = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d")
        start_date = (dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=28)).strftime("%Y-%m-%d")
        updated = 0

        for video in videos:
            try:
                # Basic stats from Data API v3
                stat_resp = yt_data.videos().list(part="statistics", id=video.youtube_video_id).execute()
                items = stat_resp.get("items", [])
                stats = items[0].get("statistics", {}) if items else {}

                views = int(stats.get("viewCount", 0))
                likes = int(stats.get("likeCount", 0))
                comments_count = int(stats.get("commentCount", 0))

                # Richer retention/watch-time from YouTube Analytics API
                avg_view_dur = 0.0
                avg_pct = 0.0
                watch_mins = 0.0
                shares = 0
                subs_gained = 0
                subs_lost = 0

                try:
                    rep = (
                        yt_analytics.reports()
                        .query(
                            ids="channel==MINE",
                            startDate=start_date,
                            endDate=today,
                            metrics="views,estimatedMinutesWatched,averageViewDuration,averageViewPercentage,shares,subscribersGained,subscribersLost",
                            filters=f"video=={video.youtube_video_id}",
                        )
                        .execute()
                    )
                    rows = rep.get("rows", [])
                    if rows:
                        row = rows[0]
                        views = max(views, int(row[0]))
                        watch_mins = float(row[1])
                        avg_view_dur = float(row[2])
                        avg_pct = float(row[3])
                        shares = int(row[4])
                        subs_gained = int(row[5])
                        subs_lost = int(row[6])
                except Exception as exc:
                    logger.debug("Analytics API partial/unavailable for %s: %s", video.youtube_video_id, exc)

                # Comments & sentiment
                top_comments: List[str] = []
                sentiment = 0.0
                try:
                    c_resp = yt_data.commentThreads().list(
                        part="snippet", videoId=video.youtube_video_id, maxResults=15, order="relevance"
                    ).execute()
                    for item in c_resp.get("items", []):
                        txt = item["snippet"]["topLevelComment"]["snippet"]["textDisplay"]
                        top_comments.append(txt)
                    sentiment = self._score_comment_sentiment(top_comments)
                except Exception:
                    pass

                self._upsert_snapshot(
                    video_id=video.id,
                    snapshot_date=today,
                    views=views,
                    engaged_views=int(views * 0.65),
                    avg_view_duration_sec=avg_view_dur,
                    avg_percentage_viewed=avg_pct,
                    watch_time_minutes=watch_mins,
                    likes=likes,
                    comments=comments_count,
                    shares=shares,
                    subscribers_gained=subs_gained,
                    subscribers_lost=subs_lost,
                    comment_sentiment_score=sentiment,
                    top_comments=top_comments,
                    is_simulated=False,
                )
                self.cost_manager.record_usage("youtube_data_v3", "collect_analytics", units=5)
                updated += 1
            except Exception as exc:
                logger.warning("Failed collecting analytics for video %s: %s", video.id, exc)

        return {"status": "ok", "videos_checked": len(videos), "updated": updated}

    def seed_sample_analytics_for_testing(self) -> int:
        """Populate realistic sample analytics (marked is_simulated=True) for local testing."""
        videos = self.db.query(Video).all()
        today = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d")
        count = 0
        rng = random.Random(42)
        for v in videos:
            existing = (
                self.db.query(VideoAnalytics)
                .filter(VideoAnalytics.video_id == v.id, VideoAnalytics.snapshot_date == today)
                .first()
            )
            if existing:
                continue
            cat = v.story.category if v.story else "funny_animal"
            base_views = rng.randint(800, 9500)
            retention = rng.uniform(62.0, 92.0) if "emotional" in cat or "funny" in cat else rng.uniform(48.0, 78.0)
            shares = int(base_views * rng.uniform(0.015, 0.055))
            self._upsert_snapshot(
                video_id=v.id,
                snapshot_date=today,
                views=base_views,
                engaged_views=int(base_views * 0.72),
                avg_view_duration_sec=round((v.duration_sec or 48.0) * (retention / 100.0), 1),
                avg_percentage_viewed=round(retention, 1),
                watch_time_minutes=round(base_views * 0.65, 1),
                likes=int(base_views * rng.uniform(0.06, 0.12)),
                comments=int(base_views * rng.uniform(0.005, 0.02)),
                shares=shares,
                subscribers_gained=int(base_views * rng.uniform(0.004, 0.015)),
                subscribers_lost=rng.randint(0, 3),
                comment_sentiment_score=round(rng.uniform(0.45, 0.92), 2),
                top_comments=["Momo and Golu are so cute!", "Loved the ending twist!"],
                is_simulated=True,
            )
            count += 1
        return count

    def _upsert_snapshot(
        self,
        video_id: int,
        snapshot_date: str,
        views: int,
        engaged_views: int,
        avg_view_duration_sec: float,
        avg_percentage_viewed: float,
        watch_time_minutes: float,
        likes: int,
        comments: int,
        shares: int,
        subscribers_gained: int,
        subscribers_lost: int,
        comment_sentiment_score: float,
        top_comments: List[str],
        is_simulated: bool,
    ) -> None:
        snap = (
            self.db.query(VideoAnalytics)
            .filter(VideoAnalytics.video_id == video_id, VideoAnalytics.snapshot_date == snapshot_date)
            .first()
        )
        if not snap:
            snap = VideoAnalytics(video_id=video_id, snapshot_date=snapshot_date)
            self.db.add(snap)

        snap.views = views
        snap.engaged_views = engaged_views
        snap.avg_view_duration_sec = avg_view_duration_sec
        snap.avg_percentage_viewed = avg_percentage_viewed
        snap.watch_time_minutes = watch_time_minutes
        snap.likes = likes
        snap.comments = comments
        snap.shares = shares
        snap.subscribers_gained = subscribers_gained
        snap.subscribers_lost = subscribers_lost
        snap.comment_sentiment_score = comment_sentiment_score
        snap.top_comments_json = json.dumps(top_comments)
        snap.is_simulated = is_simulated
        self.db.commit()

    @staticmethod
    def _score_comment_sentiment(comments: List[str]) -> float:
        if not comments:
            return 0.0
        pos_words = {"love", "cute", "funny", "best", "awesome", "amazing", "great", "adorable", "part", "more", "pyara", "mast"}
        neg_words = {"boring", "bad", "worst", "hate", "slow", "fake"}
        score = 0.0
        for c in comments:
            tokens = set(c.lower().split())
            score += len(tokens & pos_words) * 0.25 - len(tokens & neg_words) * 0.35
        return round(max(-1.0, min(1.0, score / max(1, len(comments)))), 2)
