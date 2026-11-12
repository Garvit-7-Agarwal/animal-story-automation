"""APScheduler Daily Automation Engine with Persistence, Retries, and Recovery."""

from __future__ import annotations

import datetime as dt
import json
import logging
import shutil
import threading
import uuid
from typing import Any, Dict, Optional

from apscheduler.jobstores.sqlalchemy import SQLAlchemyJobStore
from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.cron import CronTrigger

from backend.analytics_collector import AnalyticsCollector
from backend.audience_analyzer import AudienceAnalyzer
from backend.character_manager import CharacterManager
from backend.config import settings
from backend.database import PipelineJob, db_session
from backend.quality_checker import QualityChecker
from backend.recommendation_engine import RecommendationEngine
from backend.story_engine import StoryEngine
from backend.thumbnail_generator import ThumbnailGenerator
from backend.video_editor import VideoEditor
from backend.video_generator import VideoGenerator
from backend.youtube_uploader import YouTubeUploader

logger = logging.getLogger(__name__)

DAILY_JOB_ID = "daily_animal_story_pipeline"


class AutomationScheduler:
    """Manages persistent daily scheduling, recovery, and end-to-end pipeline execution."""

    def __init__(self) -> None:
        jobstores = {
            "default": SQLAlchemyJobStore(url=f"sqlite:///{settings.database_dir / 'scheduler_jobs.db'}")
        }
        self.scheduler = BackgroundScheduler(jobstores=jobstores, timezone=settings.TIMEZONE)
        self._lock = threading.Lock()
        self._is_paused = not settings.SCHEDULER_ENABLED

    def start(self) -> None:
        if not self.scheduler.running:
            self.scheduler.start()
        self._recover_interrupted_jobs()
        if settings.SCHEDULER_ENABLED:
            self.schedule_daily(settings.PUBLISH_TIME_IST)

    def shutdown(self) -> None:
        if self.scheduler.running:
            self.scheduler.shutdown(wait=False)

    def schedule_daily(self, time_hhmm: str = "19:00") -> None:
        hour, minute = [int(x) for x in time_hhmm.split(":")]
        trigger = CronTrigger(hour=hour, minute=minute, timezone=settings.TIMEZONE)
        self.scheduler.add_job(
            run_daily_pipeline_job,
            trigger=trigger,
            id=DAILY_JOB_ID,
            replace_existing=True,
            misfire_grace_time=3600,
            coalesce=True,
        )
        self._is_paused = False
        logger.info("Scheduled daily pipeline at %s (%s)", time_hhmm, settings.TIMEZONE)

    def pause(self) -> None:
        job = self.scheduler.get_job(DAILY_JOB_ID)
        if job:
            job.pause()
        self._is_paused = True

    def resume(self) -> None:
        job = self.scheduler.get_job(DAILY_JOB_ID)
        if job:
            job.resume()
        else:
            self.schedule_daily(settings.PUBLISH_TIME_IST)
        self._is_paused = False

    def trigger_now(self, language: Optional[str] = None, category: Optional[str] = None) -> str:
        job_uid = f"manual_{uuid.uuid4().hex[:10]}"
        thread = threading.Thread(
            target=run_daily_pipeline_job,
            kwargs={"job_uid": job_uid, "language": language, "category": category},
            daemon=True,
        )
        thread.start()
        return job_uid

    def get_status(self) -> Dict[str, Any]:
        job = self.scheduler.get_job(DAILY_JOB_ID)
        next_run = job.next_run_time.isoformat() if (job and job.next_run_time) else None
        return {
            "scheduler_running": self.scheduler.running,
            "paused": self._is_paused,
            "publish_time_ist": settings.PUBLISH_TIME_IST,
            "timezone": settings.TIMEZONE,
            "upload_mode": settings.UPLOAD_MODE,
            "default_language": settings.DEFAULT_LANGUAGE,
            "next_run_time": next_run,
        }

    @staticmethod
    def _recover_interrupted_jobs() -> None:
        with db_session() as db:
            stuck = db.query(PipelineJob).filter(PipelineJob.status == "running").all()
            for j in stuck:
                j.status = "failed"
                j.error_message = "Interrupted by server restart; ready for retry."
                j.completed_at = dt.datetime.now(dt.timezone.utc)


def run_daily_pipeline_job(
    job_uid: Optional[str] = None,
    language: Optional[str] = None,
    category: Optional[str] = None,
) -> Dict[str, Any]:
    """Execute the full 15-step autonomous daily workflow with retry & DB backup."""
    job_uid = job_uid or f"daily_{dt.datetime.now(dt.timezone.utc).strftime('%Y%m%d_%H%M%S')}"

    with db_session() as db:
        # Prevent duplicate concurrent runs
        active = db.query(PipelineJob).filter(PipelineJob.status == "running").first()
        if active:
            return {"status": "skipped_duplicate", "active_job": active.job_uid}

        job = PipelineJob(
            job_uid=job_uid,
            job_type="daily_pipeline",
            status="running",
            current_step="init",
        )
        db.add(job)
        db.commit()
        db.refresh(job)
        job_id = job.id

    max_retries = 2
    last_error = ""
    for attempt in range(max_retries + 1):
        try:
            return _execute_pipeline_steps(job_id, language=language, category=category)
        except Exception as exc:
            last_error = str(exc)
            logger.exception("Pipeline attempt %d failed: %s", attempt + 1, exc)
            with db_session() as db:
                j = db.query(PipelineJob).filter(PipelineJob.id == job_id).first()
                if j:
                    j.retry_count = attempt + 1
                    j.status = "retrying" if attempt < max_retries else "failed"
                    j.error_message = last_error
                    if attempt >= max_retries:
                        j.completed_at = dt.datetime.now(dt.timezone.utc)
    return {"status": "failed", "error": last_error}


def _execute_pipeline_steps(
    job_id: int, language: Optional[str] = None, category: Optional[str] = None
) -> Dict[str, Any]:
    def _set_step(step: str, story_id: Optional[int] = None, video_id: Optional[int] = None) -> None:
        with db_session() as db:
            j = db.query(PipelineJob).filter(PipelineJob.id == job_id).first()
            if j:
                j.current_step = step
                j.status = "running"
                if story_id:
                    j.story_id = story_id
                if video_id:
                    j.video_id = video_id

    with db_session() as db:
        CharacterManager(db).seed_universe()

        # 1-3. Collect analytics, analyze audience, update recommendation weights
        _set_step("collect_analytics")
        AnalyticsCollector(db).collect_all_published()

        _set_step("analyze_audience")
        AudienceAnalyzer(db).analyze()
        rec_engine = RecommendationEngine(db)
        rec_engine.update_preferences_from_analytics()

        # 4. Select story plan
        _set_step("select_topic")
        plan = rec_engine.recommend_next_story_plan()
        chosen_cat = category or plan["category"]
        chosen_lang = language or plan["language"]

        # 5-6. Generate original story & scenes
        _set_step("generate_story")
        story = StoryEngine(db).generate_story(
            category=chosen_cat,
            character_slugs=plan["character_slugs"],
            language=chosen_lang,
            hook_style=plan["hook_style"],
        )
        _set_step("render_scenes", story_id=story.id)

        # 7-8. Render visual assets, voices & scene clips
        provider = VideoGenerator(db).render_story_scenes(story)

        # 9. Assemble final vertical video with FFmpeg
        _set_step("assemble_video", story_id=story.id)
        video = VideoEditor(db).assemble_video(story)
        video.provider_used = provider
        db.commit()

        # 10-11. Thumbnail & SEO metadata
        _set_step("generate_thumbnail_seo", story_id=story.id, video_id=video.id)
        ThumbnailGenerator(db).generate_thumbnail_and_seo(story, video)

        # 12. Quality check
        _set_step("quality_check", story_id=story.id, video_id=video.id)
        qa = QualityChecker(db).check_video(video)

        # 13. Upload or queue for manual approval
        _set_step("youtube_upload", story_id=story.id, video_id=video.id)
        upload_res = YouTubeUploader(db).process_upload_by_mode(video)

        # 14. Backup SQLite database
        _set_step("backup_database", story_id=story.id, video_id=video.id)
        _backup_sqlite()

        # 15. Mark completed
        j = db.query(PipelineJob).filter(PipelineJob.id == job_id).first()
        if j:
            j.status = "completed"
            j.current_step = "done"
            j.completed_at = dt.datetime.now(dt.timezone.utc)
            j.metadata_json = json.dumps({"qa_passed": qa["passed"], "upload": upload_res})

        return {
            "status": "completed",
            "story_id": story.id,
            "video_id": video.id,
            "qa_passed": qa["passed"],
            "upload": upload_res,
        }


def _backup_sqlite() -> None:
    db_file = settings.database_dir / "animal_stories.db"
    if db_file.exists():
        backup_dir = settings.database_dir / "backups"
        backup_dir.mkdir(parents=True, exist_ok=True)
        stamp = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%d")
        shutil.copy2(db_file, backup_dir / f"animal_stories_{stamp}.db")


scheduler_service = AutomationScheduler()
