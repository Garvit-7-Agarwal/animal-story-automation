"""FastAPI REST API routes for Dashboard, Studio, Intelligence, Automation, and YouTube."""

from __future__ import annotations

import datetime as dt
import html
import json
import logging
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
from backend.database import PipelineJob, Scene, Story, Video, get_db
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


class AutomationConfigRequest(BaseModel):
    publish_time_ist: Optional[str] = None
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


@router.post("/stories/{story_id}/render-video", dependencies=[Depends(require_auth)])
def render_story_video(story_id: int, db: Session = Depends(get_db)) -> Dict[str, Any]:
    story = db.query(Story).filter(Story.id == story_id).first()
    if not story:
        raise HTTPException(status_code=404, detail="Story not found")
    try:
        provider = VideoGenerator(db).render_story_scenes(story)
        video = VideoEditor(db).assemble_video(story)
        video.provider_used = provider
        ThumbnailGenerator(db).generate_thumbnail_and_seo(story, video)
        qa = QualityChecker(db).check_video(video)
        db.commit()
        return {
            "status": "completed",
            "message": f"Video for '{story.title}' rendered successfully!",
            "video": _serialize_video(video, include_scenes=True),
            "qa": qa,
        }
    except Exception as exc:
        logging.getLogger(__name__).exception("Failed rendering video for story %d: %s", story_id, exc)
        raise HTTPException(status_code=500, detail=f"Rendering failed: {str(exc)}")


@router.post("/videos/generate-full", dependencies=[Depends(require_auth)])
def generate_full_short(req: GenerateStoryRequest, db: Session = Depends(get_db)) -> Dict[str, Any]:
    """Generates an original script and immediately renders the complete video for manual studio creation."""
    try:
        story = StoryEngine(db).generate_story(
            category=req.category,
            character_slugs=req.character_slugs,
            language=req.language or "en",
        )
        provider = VideoGenerator(db).render_story_scenes(story)
        video = VideoEditor(db).assemble_video(story)
        video.provider_used = provider
        ThumbnailGenerator(db).generate_thumbnail_and_seo(story, video)
        qa = QualityChecker(db).check_video(video)
        db.commit()
        return {
            "status": "completed",
            "message": f"Short '{video.title}' generated and ready for YouTube upload!",
            "story": _serialize_story(story, include_scenes=True),
            "video": _serialize_video(video, include_scenes=True),
            "qa": qa,
        }
    except Exception as exc:
        logging.getLogger(__name__).exception("Failed manual full short generation: %s", exc)
        raise HTTPException(status_code=500, detail=f"Full Short generation failed: {str(exc)}")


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
    if cfg.publish_time_ist:
        settings.PUBLISH_TIME_IST = cfg.publish_time_ist
        scheduler_service.schedule_daily(cfg.publish_time_ist)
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
    p = Path(file_path)
    try:
        rel = p.relative_to(settings.generated_dir)
        return f"/media/generated/{rel.as_posix()}"
    except ValueError:
        pass
    try:
        rel = p.relative_to(settings.assets_dir)
        return f"/media/assets/{rel.as_posix()}"
    except ValueError:
        return ""


def _serialize_story(s: Story, include_scenes: bool = False) -> Dict[str, Any]:
    data: Dict[str, Any] = {
        "id": s.id,
        "title": s.title,
        "title_hi": s.title_hi,
        "category": s.category,
        "theme": s.theme,
        "opening_hook": s.opening_hook,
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
