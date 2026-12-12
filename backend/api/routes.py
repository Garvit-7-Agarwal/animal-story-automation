"""FastAPI REST API routes for Dashboard, Studio, Intelligence, Automation, and YouTube."""

from __future__ import annotations

import datetime as dt
import html
import json
import logging
import threading
import uuid
from pathlib import Path
from typing import Any, Dict, List, Optional

import jwt
from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response, status
from fastapi.responses import HTMLResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel
from sqlalchemy.orm import Session

from backend.analytics_collector import AnalyticsCollector
from backend.audience_analyzer import AudienceAnalyzer
from backend.character_manager import CharacterManager
from backend.config import settings
from backend.cost_manager import CostManager
from backend.database import PipelineJob, Scene, Story, StorySeries, Video, db_session, get_db
from backend.quality_checker import QualityChecker
from backend.recommendation_engine import RecommendationEngine
from backend.scheduler import scheduler_service
from backend.story_engine import STORY_CATEGORIES, StoryEngine
from backend.thumbnail_generator import ThumbnailGenerator
from backend.video_editor import VideoEditor
from backend.video_generator import VideoGenerator
from backend.youtube_uploader import YouTubeUploader

router = APIRouter(prefix="/api")
security = HTTPBearer(auto_error=False)


def require_auth(
    request: Request,
    creds: Optional[HTTPAuthorizationCredentials] = Depends(security),
) -> None:
    if not settings.DASHBOARD_AUTH_ENABLED:
        return
    token = creds.credentials if creds else request.cookies.get("access_token")
    if not token:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Missing Bearer token")
    try:
        jwt.decode(token, settings.JWT_SECRET, algorithms=["HS256"])
    except jwt.ExpiredSignatureError:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Token expired")
    except Exception:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid or expired token")


class LoginRequest(BaseModel):
    username: str
    password: str


class GenerateStoryRequest(BaseModel):
    category: Optional[str] = None
    language: Optional[str] = None
    character_slugs: Optional[List[str]] = None
    run_full_pipeline: bool = False


class GenerateSeriesRequest(BaseModel):
    category: Optional[str] = "funny_animal"
    language: Optional[str] = "hi"
    character_slugs: Optional[List[str]] = None
    total_parts: int = 10
    render_part_one: bool = False


class AutomationConfigRequest(BaseModel):
    publish_time_ist: Optional[str] = None
    shorts_per_day: Optional[int] = None
    publish_times_ist: Optional[str] = None
    upload_mode: Optional[str] = None
    default_language: Optional[str] = None


@router.get("/health")
def health() -> Dict[str, Any]:
    return {
        "status": "ok",
        "app": settings.APP_NAME,
        "zero_budget_mode": settings.ZERO_BUDGET_MODE,
        "auth_enabled": settings.DASHBOARD_AUTH_ENABLED,
    }


@router.post("/auth/login")
def login(payload: LoginRequest, response: Response) -> Dict[str, Any]:
    if payload.username != settings.DASHBOARD_USERNAME or payload.password != settings.DASHBOARD_PASSWORD:
        raise HTTPException(status_code=401, detail="Invalid username or password")
    token = jwt.encode(
        {
            "sub": payload.username,
            "exp": dt.datetime.now(dt.timezone.utc) + dt.timedelta(hours=24),
        },
        settings.JWT_SECRET,
        algorithm="HS256",
    )
    is_prod = settings.APP_ENV == "production"
    response.set_cookie(
        key="access_token",
        value=token,
        httponly=True,
        max_age=86400,
        expires=86400,
        samesite="lax",
        secure=is_prod,
    )
    return {
        "access_token": token,
        "token_type": "bearer",
        "username": payload.username,
        "auth_enabled": settings.DASHBOARD_AUTH_ENABLED,
    }


@router.post("/auth/logout")
def logout(response: Response) -> Dict[str, Any]:
    response.delete_cookie(key="access_token", httponly=True, samesite="lax")
    return {"status": "logged_out"}


@router.get("/auth/me")
def get_auth_me(
    request: Request,
    creds: Optional[HTTPAuthorizationCredentials] = Depends(security),
) -> Dict[str, Any]:
    if not settings.DASHBOARD_AUTH_ENABLED:
        return {"auth_enabled": False, "authenticated": True, "username": "admin"}
    token = creds.credentials if creds else request.cookies.get("access_token")
    if not token:
        return {"auth_enabled": True, "authenticated": False, "username": None}
    try:
        payload = jwt.decode(token, settings.JWT_SECRET, algorithms=["HS256"])
        return {
            "auth_enabled": True,
            "authenticated": True,
            "username": payload.get("sub", "admin"),
        }
    except Exception:
        return {"auth_enabled": True, "authenticated": False, "username": None}


@router.get("/overview", dependencies=[Depends(require_auth)])
def get_overview(db: Session = Depends(get_db)) -> Dict[str, Any]:
    latest_story = db.query(Story).order_by(Story.id.desc()).first()
    latest_video = db.query(Video).order_by(Video.id.desc()).first()
    recent_videos = db.query(Video).order_by(Video.id.desc()).limit(6).all()
    latest_job = db.query(PipelineJob).order_by(PipelineJob.id.desc()).first()

    return {
        "today_story": _serialize_story(latest_story) if latest_story else None,
        "latest_video": _serialize_video(latest_video) if latest_video else None,
        "recent_videos": [_serialize_video(v) for v in recent_videos],
        "latest_job": _serialize_job(latest_job) if latest_job else None,
        "scheduler": scheduler_service.get_status(),
        "youtube": YouTubeUploader(db).get_connection_status(),
        "cost_summary": {
            "zero_budget_mode": settings.ZERO_BUDGET_MODE,
            "paid_apis_enabled": settings.PAID_APIS_ENABLED,
            "estimated_cost_inr": 0.0,
        },
    }


@router.get("/characters", dependencies=[Depends(require_auth)])
def list_characters(db: Session = Depends(get_db)) -> Dict[str, Any]:
    mgr = CharacterManager(db)
    mgr.seed_universe()
    return {
        "characters": mgr.list_characters(),
        "relationships": mgr.get_relationships(),
    }


@router.get("/stories", dependencies=[Depends(require_auth)])
def list_stories(db: Session = Depends(get_db)) -> Dict[str, Any]:
    stories = db.query(Story).order_by(Story.id.desc()).limit(50).all()
    return {
        "categories": STORY_CATEGORIES,
        "stories": [_serialize_story(s, include_scenes=True) for s in stories],
    }


@router.get("/series", dependencies=[Depends(require_auth)])
def list_series(db: Session = Depends(get_db)) -> Dict[str, Any]:
    series_list = db.query(StorySeries).order_by(StorySeries.id.desc()).limit(20).all()
    return {"series": [_serialize_series(sr) for sr in series_list]}


@router.post("/series/generate", dependencies=[Depends(require_auth)])
def generate_series(req: GenerateSeriesRequest, db: Session = Depends(get_db)) -> Dict[str, Any]:
    """Create a 10-part connected Hindi animal story series (~60s each, silent expressive animals)."""
    try:
        series = StoryEngine(db).generate_series(
            category=req.category or "funny_animal",
            character_slugs=req.character_slugs,
            language=req.language or "hi",
            total_parts=max(1, min(10, req.total_parts)),
        )
        res: Dict[str, Any] = {
            "status": "series_created",
            "series": _serialize_series(series),
        }
        if req.render_part_one and series.episodes:
            first_ep = sorted(series.episodes, key=lambda x: x.part_number)[0]
            active = (
                db.query(PipelineJob)
                .filter(
                    PipelineJob.status == "running",
                    PipelineJob.job_type.in_(["studio_video_generation", "daily_pipeline", "story_render"]),
                )
                .first()
            )
            if active:
                res["job_uid"] = active.job_uid
            else:
                job_uid = f"render_{uuid.uuid4().hex[:10]}"
                job = PipelineJob(
                    job_uid=job_uid,
                    job_type="story_render",
                    status="running",
                    current_step="rendering_scenes",
                    story_id=first_ep.id,
                )
                db.add(job)
                db.commit()
                db.refresh(job)
                thread = threading.Thread(
                    target=_run_story_render_job,
                    kwargs={"job_id": job.id, "story_id": first_ep.id},
                    daemon=True,
                )
                thread.start()
                res["job_uid"] = job_uid
        return res
    except Exception as exc:
        logging.getLogger(__name__).exception("Series generation failed: %s", exc)
        raise HTTPException(status_code=500, detail=f"Series generation failed: {str(exc)}")


@router.post("/series/render-next", dependencies=[Depends(require_auth)])
def render_next_series_part(
    category: Optional[str] = None,
    language: Optional[str] = "hi",
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    """Find the next unrendered Part (1..10) in the active series and render it in background."""
    active = (
        db.query(PipelineJob)
        .filter(
            PipelineJob.status == "running",
            PipelineJob.job_type.in_(["studio_video_generation", "daily_pipeline", "story_render"]),
        )
        .first()
    )
    if active:
        return {
            "status": "processing",
            "job_uid": active.job_uid,
            "story_id": active.story_id,
            "message": "A video production job is already in progress.",
        }

    story = StoryEngine(db).get_next_episode_to_produce(
        category=category,
        language=language or "hi",
    )
    job_uid = f"part_{uuid.uuid4().hex[:10]}"
    job = PipelineJob(
        job_uid=job_uid,
        job_type="story_render",
        status="running",
        current_step="rendering_scenes",
        story_id=story.id,
    )
    db.add(job)
    db.commit()
    db.refresh(job)

    thread = threading.Thread(
        target=_run_story_render_job,
        kwargs={"job_id": job.id, "story_id": story.id},
        daemon=True,
    )
    thread.start()
    return {
        "status": "processing",
        "job_uid": job_uid,
        "story_id": story.id,
        "part_number": story.part_number,
        "total_parts": story.total_parts,
        "series_name": story.series_name,
        "message": f"Rendering Part {story.part_number}/{story.total_parts} ({story.series_name})...",
    }


@router.post("/stories/generate", dependencies=[Depends(require_auth)])
def generate_story(req: GenerateStoryRequest, db: Session = Depends(get_db)) -> Dict[str, Any]:
    try:
        if req.run_full_pipeline:
            job_uid = scheduler_service.trigger_now(language=req.language, category=req.category)
            return {"status": "started", "job_uid": job_uid, "message": "Video production pipeline started in background."}

        story = StoryEngine(db).generate_story(
            category=req.category,
            character_slugs=req.character_slugs,
            language=req.language,
        )
        return {"status": "scripted", "story": _serialize_story(story, include_scenes=True)}
    except Exception as exc:
        logging.getLogger(__name__).exception("Failed to generate story: %s", exc)
        raise HTTPException(status_code=500, detail=f"Story generation failed: {str(exc)}")


def _run_full_short_job(job_id: int, category: Optional[str], language: Optional[str]) -> None:
    def _update_step(step: str, story_id: Optional[int] = None, video_id: Optional[int] = None) -> None:
        with db_session() as db:
            j = db.query(PipelineJob).filter(PipelineJob.id == job_id).first()
            if j:
                j.current_step = step
                if story_id:
                    j.story_id = story_id
                if video_id:
                    j.video_id = video_id
                db.commit()

    try:
        _update_step("generating_script")
        with db_session() as db:
            story = StoryEngine(db).generate_story(category=category, language=language or "en")
            story_id = story.id

        _update_step("rendering_scenes", story_id=story_id)
        with db_session() as db:
            st = db.query(Story).filter(Story.id == story_id).first()
            provider = VideoGenerator(db).render_story_scenes(
                st,
                progress_callback=lambda step: _update_step(step, story_id=story_id),
            )

        _update_step("assembling_video", story_id=story_id)
        with db_session() as db:
            st = db.query(Story).filter(Story.id == story_id).first()
            video = VideoEditor(db).assemble_video(st)
            video.provider_used = provider
            video_id = video.id

        _update_step("thumbnail_and_seo", story_id=story_id, video_id=video_id)
        with db_session() as db:
            st = db.query(Story).filter(Story.id == story_id).first()
            vid = db.query(Video).filter(Video.id == video_id).first()
            ThumbnailGenerator(db).generate_thumbnail_and_seo(st, vid)
            QualityChecker(db).check_video(vid)

        with db_session() as db:
            j = db.query(PipelineJob).filter(PipelineJob.id == job_id).first()
            if j:
                j.status = "completed"
                j.current_step = "done"
                j.completed_at = dt.datetime.now(dt.timezone.utc)
                db.commit()
    except Exception as exc:
        logging.getLogger(__name__).exception("Full short background job %d failed: %s", job_id, exc)
        with db_session() as db:
            j = db.query(PipelineJob).filter(PipelineJob.id == job_id).first()
            if j:
                j.status = "failed"
                j.error_message = str(exc)
                j.completed_at = dt.datetime.now(dt.timezone.utc)
                db.commit()


def _run_story_render_job(job_id: int, story_id: int) -> None:
    def _update_step(step: str, video_id: Optional[int] = None) -> None:
        with db_session() as db:
            j = db.query(PipelineJob).filter(PipelineJob.id == job_id).first()
            if j:
                j.current_step = step
                if video_id:
                    j.video_id = video_id
                db.commit()

    try:
        _update_step("rendering_scenes")
        with db_session() as db:
            st = db.query(Story).filter(Story.id == story_id).first()
            provider = VideoGenerator(db).render_story_scenes(
                st,
                progress_callback=lambda step: _update_step(step),
            )

        _update_step("assembling_video")
        with db_session() as db:
            st = db.query(Story).filter(Story.id == story_id).first()
            video = VideoEditor(db).assemble_video(st)
            video.provider_used = provider
            video_id = video.id

        _update_step("thumbnail_and_seo", video_id=video_id)
        with db_session() as db:
            st = db.query(Story).filter(Story.id == story_id).first()
            vid = db.query(Video).filter(Video.id == video_id).first()
            ThumbnailGenerator(db).generate_thumbnail_and_seo(st, vid)
            QualityChecker(db).check_video(vid)

        with db_session() as db:
            j = db.query(PipelineJob).filter(PipelineJob.id == job_id).first()
            if j:
                j.status = "completed"
                j.current_step = "done"
                j.completed_at = dt.datetime.now(dt.timezone.utc)
                db.commit()
    except Exception as exc:
        logging.getLogger(__name__).exception("Story render background job %d failed: %s", job_id, exc)
        with db_session() as db:
            j = db.query(PipelineJob).filter(PipelineJob.id == job_id).first()
            if j:
                j.status = "failed"
                j.error_message = str(exc)
                j.completed_at = dt.datetime.now(dt.timezone.utc)
                db.commit()


@router.post("/stories/{story_id}/render-video", dependencies=[Depends(require_auth)])
def render_story_video(story_id: int, db: Session = Depends(get_db)) -> Dict[str, Any]:
    story = db.query(Story).filter(Story.id == story_id).first()
    if not story:
        raise HTTPException(status_code=404, detail="Story not found")

    job_uid = f"render_{uuid.uuid4().hex[:10]}"
    job = PipelineJob(
        job_uid=job_uid,
        job_type="story_render",
        status="running",
        current_step="rendering_scenes",
        story_id=story.id,
    )
    db.add(job)
    db.commit()
    db.refresh(job)

    thread = threading.Thread(
        target=_run_story_render_job,
        kwargs={"job_id": job.id, "story_id": story.id},
        daemon=True,
    )
    thread.start()

    return {
        "status": "processing",
        "job_uid": job_uid,
        "story_id": story.id,
        "message": f"Rendering video for '{story.title}' started in background.",
    }


@router.post("/videos/generate-full", dependencies=[Depends(require_auth)])
def generate_full_short(req: GenerateStoryRequest, db: Session = Depends(get_db)) -> Dict[str, Any]:
    """Asynchronously generates an original script and renders the complete video in background."""
    active = (
        db.query(PipelineJob)
        .filter(
            PipelineJob.status == "running",
            PipelineJob.job_type.in_(["studio_video_generation", "daily_pipeline", "story_render"]),
        )
        .first()
    )
    if active:
        return {
            "status": "processing",
            "job_uid": active.job_uid,
            "message": "A video production job is already in progress.",
        }

    job_uid = f"studio_{uuid.uuid4().hex[:10]}"
    job = PipelineJob(
        job_uid=job_uid,
        job_type="studio_video_generation",
        status="running",
        current_step="generating_script",
    )
    db.add(job)
    db.commit()
    db.refresh(job)

    thread = threading.Thread(
        target=_run_full_short_job,
        kwargs={"job_id": job.id, "category": req.category, "language": req.language or "en"},
        daemon=True,
    )
    thread.start()

    return {
        "status": "processing",
        "job_uid": job_uid,
        "message": "Studio video production started in background.",
    }


@router.get("/jobs/{job_uid}/status", dependencies=[Depends(require_auth)])
def get_job_status(job_uid: str, db: Session = Depends(get_db)) -> Dict[str, Any]:
    job = db.query(PipelineJob).filter(PipelineJob.job_uid == job_uid).first()
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    data = _serialize_job(job)
    if job.video_id:
        video = db.query(Video).filter(Video.id == job.video_id).first()
        if video:
            data["video"] = _serialize_video(video, include_scenes=True)
    return data


@router.get("/videos", dependencies=[Depends(require_auth)])
def list_videos(db: Session = Depends(get_db)) -> Dict[str, Any]:
    videos = db.query(Video).order_by(Video.id.desc()).limit(30).all()
    return {"videos": [_serialize_video(v, include_scenes=True) for v in videos]}


@router.post("/videos/{video_id}/approve-upload", dependencies=[Depends(require_auth)])
def approve_and_upload(
    video_id: int,
    privacy: str = Query(default="private", pattern="^(private|public|unlisted)$"),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    video = db.query(Video).filter(Video.id == video_id).first()
    if not video:
        raise HTTPException(status_code=404, detail="Video not found")
    return YouTubeUploader(db).upload_video(video, privacy_status=privacy)


@router.post("/scenes/{scene_id}/regenerate", dependencies=[Depends(require_auth)])
def regenerate_scene(scene_id: int, db: Session = Depends(get_db)) -> Dict[str, Any]:
    scene = db.query(Scene).filter(Scene.id == scene_id).first()
    if not scene:
        raise HTTPException(status_code=404, detail="Scene not found")
    story = scene.story
    VideoGenerator(db).render_single_scene(story, scene)
    video = VideoEditor(db).assemble_video(story)
    qa = QualityChecker(db).check_video(video)
    return {"status": "regenerated", "scene_id": scene.id, "qa": qa}


@router.get("/audience/intelligence", dependencies=[Depends(require_auth)])
def audience_intelligence(db: Session = Depends(get_db)) -> Dict[str, Any]:
    analysis = AudienceAnalyzer(db).analyze()
    rec = RecommendationEngine(db)
    return {
        "analysis": analysis,
        "weights": rec.get_weights_summary(),
        "next_recommendation": rec.recommend_next_story_plan(),
    }


@router.post("/audience/collect", dependencies=[Depends(require_auth)])
def collect_analytics(db: Session = Depends(get_db)) -> Dict[str, Any]:
    res = AnalyticsCollector(db).collect_all_published()
    RecommendationEngine(db).update_preferences_from_analytics()
    return res


@router.post("/audience/seed-sample", dependencies=[Depends(require_auth)])
def seed_sample_analytics(db: Session = Depends(get_db)) -> Dict[str, Any]:
    seeded = AnalyticsCollector(db).seed_sample_analytics_for_testing()
    RecommendationEngine(db).update_preferences_from_analytics()
    return {"seeded_snapshots": seeded}


@router.get("/automation/status", dependencies=[Depends(require_auth)])
def automation_status(db: Session = Depends(get_db)) -> Dict[str, Any]:
    jobs = db.query(PipelineJob).order_by(PipelineJob.id.desc()).limit(15).all()
    return {
        "scheduler": scheduler_service.get_status(),
        "recent_jobs": [_serialize_job(j) for j in jobs],
    }


@router.post("/automation/run-now", dependencies=[Depends(require_auth)])
def automation_run_now(
    category: Optional[str] = None,
    language: Optional[str] = None,
) -> Dict[str, Any]:
    job_uid = scheduler_service.trigger_now(language=language, category=category)
    return {"status": "triggered", "job_uid": job_uid}


@router.post("/automation/pause", dependencies=[Depends(require_auth)])
def automation_pause() -> Dict[str, Any]:
    scheduler_service.pause()
    return scheduler_service.get_status()


@router.post("/automation/resume", dependencies=[Depends(require_auth)])
def automation_resume() -> Dict[str, Any]:
    scheduler_service.resume()
    return scheduler_service.get_status()


@router.post("/automation/config", dependencies=[Depends(require_auth)])
def automation_config(cfg: AutomationConfigRequest) -> Dict[str, Any]:
    if cfg.shorts_per_day is not None:
        settings.SHORTS_PER_DAY = max(1, min(5, int(cfg.shorts_per_day)))
    if cfg.publish_times_ist is not None:
        cleaned = ",".join([t.strip() for t in cfg.publish_times_ist.split(",") if t.strip()])
        if cleaned:
            settings.PUBLISH_TIMES_IST = cleaned
            settings.PUBLISH_TIME_IST = cleaned.split(",")[0]
    elif cfg.publish_time_ist:
        settings.PUBLISH_TIME_IST = cfg.publish_time_ist
        settings.PUBLISH_TIMES_IST = cfg.publish_time_ist
    scheduler_service.schedule_multi_daily(settings.publish_times_list)
    if cfg.upload_mode in ("manual_approval", "private_test", "auto_public"):
        settings.UPLOAD_MODE = cfg.upload_mode
    if cfg.default_language in ("en", "hi", "bilingual"):
        settings.DEFAULT_LANGUAGE = cfg.default_language
    return scheduler_service.get_status()


@router.get("/costs/summary", dependencies=[Depends(require_auth)])
def costs_summary(db: Session = Depends(get_db)) -> Dict[str, Any]:
    return CostManager(db).get_summary()


@router.get("/history", dependencies=[Depends(require_auth)])
def get_history(db: Session = Depends(get_db)) -> Dict[str, Any]:
    stories = db.query(Story).order_by(Story.id.desc()).limit(50).all()
    videos = db.query(Video).order_by(Video.id.desc()).limit(50).all()
    jobs = db.query(PipelineJob).order_by(PipelineJob.id.desc()).limit(50).all()
    return {
        "stories": [_serialize_story(s) for s in stories],
        "videos": [_serialize_video(v) for v in videos],
        "jobs": [_serialize_job(j) for j in jobs],
    }


@router.get("/youtube/status", dependencies=[Depends(require_auth)])
def youtube_status(db: Session = Depends(get_db)) -> Dict[str, Any]:
    return YouTubeUploader(db).get_connection_status()


@router.get("/youtube/oauth/url", dependencies=[Depends(require_auth)])
def youtube_oauth_url(db: Session = Depends(get_db)) -> Dict[str, Any]:
    try:
        url = YouTubeUploader(db).get_oauth_authorization_url()
        return {"auth_url": url}
    except FileNotFoundError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.get("/youtube/oauth/callback", response_class=HTMLResponse)
def youtube_oauth_callback(
    code: Optional[str] = None,
    state: Optional[str] = None,
    error: Optional[str] = None,
    db: Session = Depends(get_db),
) -> HTMLResponse:
    if error:
        logging.getLogger(__name__).warning("YouTube OAuth denied/error: %s", error)
        return HTMLResponse(
            content=(
                "<html><body style='font-family:sans-serif;background:#0b1120;color:#f1f5f9;padding:40px;'>"
                "<h2>YouTube OAuth Cancelled or Failed</h2>"
                f"<p>Google returned: <code>{html.escape(error)}</code></p>"
                "<p>You can close this window and try connecting again from the dashboard.</p>"
                "</body></html>"
            ),
            status_code=400,
        )
    if not code:
        return HTMLResponse(
            content=(
                "<html><body style='font-family:sans-serif;background:#0b1120;color:#f1f5f9;padding:40px;'>"
                "<h2>Missing Authorization Code</h2>"
                "<p>No OAuth authorization code was received from Google.</p>"
                "</body></html>"
            ),
            status_code=400,
        )

    try:
        result = YouTubeUploader(db).exchange_oauth_code(code=code, state=state)
        ch = result.get("channel") or {}
        ch_label = html.escape(ch.get("title") or "Connected YouTube Account")
        ch_id = html.escape(ch.get("id") or "")
        return HTMLResponse(
            content=(
                "<html><body style='font-family:sans-serif;background:#0b1120;color:#f1f5f9;padding:40px;'>"
                "<h2 style='color:#10b981;'>YouTube Connected Successfully!</h2>"
                f"<p>Channel: <strong>{ch_label}</strong> {f'({ch_id})' if ch_id else ''}</p>"
                "<p>You can close this tab and click <strong>Refresh</strong> in Animal Story AI Studio.</p>"
                "</body></html>"
            ),
            status_code=200,
        )
    except Exception as exc:
        logging.getLogger(__name__).exception("YouTube OAuth callback failed: %s", exc)
        return HTMLResponse(
            content=(
                "<html><body style='font-family:sans-serif;background:#0b1120;color:#f1f5f9;padding:40px;'>"
                "<h2 style='color:#ef4444;'>YouTube Connection Failed</h2>"
                f"<p>{html.escape(str(exc))}</p>"
                "<p>Check <code>logs/app.log</code> for details and try connecting again.</p>"
                "</body></html>"
            ),
            status_code=400,
        )


def _to_media_url(file_path: str) -> str:
    if not file_path:
        return ""
    if file_path.startswith("/media/"):
        return file_path
    p = Path(file_path)
    try:
        rel = p.resolve().relative_to(settings.generated_dir.resolve())
        return f"/media/generated/{rel.as_posix()}"
    except (ValueError, Exception):
        pass
    try:
        rel = p.resolve().relative_to(settings.assets_dir.resolve())
        return f"/media/assets/{rel.as_posix()}"
    except (ValueError, Exception):
        pass
    posix = p.as_posix()
    if "videos" in posix or p.name.endswith(".mp4"):
        return f"/media/generated/videos/{p.name}"
    if "thumbnails" in posix or p.name.endswith(".jpg") or p.name.endswith(".png"):
        return f"/media/generated/thumbnails/{p.name}"
    if "audio" in posix or p.name.endswith(".wav") or p.name.endswith(".mp3"):
        return f"/media/generated/audio/{p.name}"
    return f"/media/generated/{p.name}"


def _serialize_series(sr: StorySeries) -> Dict[str, Any]:
    episodes = sorted(sr.episodes, key=lambda x: x.part_number)
    rendered_count = sum(1 for ep in episodes if ep.status in ("rendered", "qa_passed", "uploaded"))
    return {
        "id": sr.id,
        "series_uid": sr.series_uid,
        "title": sr.title,
        "title_hi": sr.title_hi,
        "category": sr.category,
        "theme": sr.theme,
        "moral_hi": sr.moral_hi,
        "characters": json.loads(sr.characters_json or "[]"),
        "total_parts": sr.total_parts,
        "rendered_parts": rendered_count,
        "design_palette_idx": sr.design_palette_idx,
        "language": sr.language,
        "status": sr.status,
        "created_at": sr.created_at.isoformat() if sr.created_at else None,
        "episodes": [_serialize_story(ep) for ep in episodes],
    }


def _serialize_story(s: Story, include_scenes: bool = False) -> Dict[str, Any]:
    data: Dict[str, Any] = {
        "id": s.id,
        "series_id": s.series_id,
        "part_number": getattr(s, "part_number", 1) or 1,
        "total_parts": getattr(s, "total_parts", 1) or 1,
        "title": s.title,
        "title_hi": s.title_hi,
        "category": s.category,
        "theme": s.theme,
        "opening_hook": s.opening_hook,
        "previous_ending_state": getattr(s, "previous_ending_state", "") or "",
        "ending_state": getattr(s, "ending_state", "") or "",
        "moral_hi": getattr(s, "moral_hi", "") or "",
        "key_scene_index": getattr(s, "key_scene_index", 3) or 3,
        "narration_mode": getattr(s, "narration_mode", "single_narrator_silent_animals") or "single_narrator_silent_animals",
        "emotional_tone": s.emotional_tone,
        "language": s.language,
        "target_duration_sec": s.target_duration_sec,
        "characters": json.loads(s.characters_used_json or "[]"),
        "llm_provider": s.llm_provider,
        "series_name": s.series_name,
        "episode_number": s.episode_number,
        "status": s.status,
        "created_at": s.created_at.isoformat() if s.created_at else None,
    }
    if include_scenes:
        data["scenes"] = [
            {
                "id": sc.id,
                "scene_index": sc.scene_index,
                "duration_sec": sc.duration_sec,
                "environment": sc.environment,
                "camera_direction": sc.camera_direction,
                "actions": sc.actions,
                "dialogue": json.loads(sc.dialogue_json or "[]"),
                "status": sc.status,
                "video_url": _to_media_url(sc.video_clip_path),
                "audio_url": _to_media_url(sc.audio_clip_path),
                "error_message": sc.error_message,
            }
            for sc in sorted(s.scenes, key=lambda x: x.scene_index)
        ]
    return data


def _serialize_video(v: Video, include_scenes: bool = False) -> Dict[str, Any]:
    data: Dict[str, Any] = {
        "id": v.id,
        "story_id": v.story_id,
        "title": v.title,
        "description": v.description,
        "hashtags": json.loads(v.hashtags_json or "[]"),
        "tags": json.loads(v.tags_json or "[]"),
        "duration_sec": v.duration_sec,
        "width": v.width,
        "height": v.height,
        "fps": v.fps,
        "file_size_mb": round((v.file_size_bytes or 0) / (1024 * 1024), 2),
        "provider_used": v.provider_used,
        "qa_passed": v.qa_passed,
        "qa_report": json.loads(v.qa_report_json or "{}"),
        "video_url": _to_media_url(v.file_path),
        "thumbnail_url": _to_media_url(v.thumbnail_path),
        "key_scene_frame_url": _to_media_url(getattr(v, "key_scene_frame_path", "") or ""),
        "part_number": getattr(v.story, "part_number", 1) if v.story else 1,
        "total_parts": getattr(v.story, "total_parts", 1) if v.story else 1,
        "series_name": v.story.series_name if v.story else "",
        "youtube_video_id": v.youtube_video_id,
        "youtube_url": v.youtube_url,
        "upload_mode": v.upload_mode,
        "upload_status": v.upload_status,
        "made_for_kids": v.made_for_kids,
        "created_at": v.created_at.isoformat() if v.created_at else None,
    }
    if include_scenes and v.story:
        data["scenes"] = _serialize_story(v.story, include_scenes=True)["scenes"]
    return data


def _serialize_job(j: PipelineJob) -> Dict[str, Any]:
    return {
        "id": j.id,
        "job_uid": j.job_uid,
        "job_type": j.job_type,
        "status": j.status,
        "current_step": j.current_step,
        "story_id": j.story_id,
        "video_id": j.video_id,
        "retry_count": j.retry_count,
        "error_message": j.error_message,
        "started_at": j.started_at.isoformat() if j.started_at else None,
        "completed_at": j.completed_at.isoformat() if j.completed_at else None,
    }
