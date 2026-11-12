"""Official YouTube Data API v3 Integration with OAuth 2.0 & 3 Upload Modes."""

from __future__ import annotations

import datetime as dt
import json
import logging
import os
from pathlib import Path
from typing import Any, Dict, Optional

# Allow Google OAuth to return previously granted scopes alongside requested ones
os.environ.setdefault("OAUTHLIB_RELAX_TOKEN_SCOPE", "1")

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import Flow
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError
from googleapiclient.http import MediaFileUpload
from sqlalchemy.orm import Session

from backend.config import settings
from backend.cost_manager import CostManager
from backend.database import Video

logger = logging.getLogger(__name__)

YOUTUBE_SCOPES = [
    "https://www.googleapis.com/auth/youtube.upload",
    "https://www.googleapis.com/auth/youtube.readonly",
    "https://www.googleapis.com/auth/yt-analytics.readonly",
]


class YouTubeUploader:
    """Handles OAuth 2.0 connection, quota-safe uploads, and thumbnail updates."""

    def __init__(self, db: Session):
        self.db = db
        self.cost_manager = CostManager(db)

    def get_connection_status(self) -> Dict[str, Any]:
        secrets_path = settings.youtube_client_secrets_path
        secrets_exists = secrets_path.is_file()
        token_exists = settings.youtube_token_path.exists()
        source_label = "none"
        if secrets_exists:
            source_label = "render_secret_files" if "/etc/secrets" in str(secrets_path) else "local_database"
        creds = self._load_credentials()
        connected = bool(creds and creds.valid)
        channel_info = None
        if connected:
            try:
                yt = build("youtube", "v3", credentials=creds)
                resp = yt.channels().list(part="snippet,statistics", mine=True).execute()
                items = resp.get("items", [])
                if items:
                    ch = items[0]
                    channel_info = {
                        "id": ch["id"],
                        "title": ch["snippet"]["title"],
                        "subscribers": ch.get("statistics", {}).get("subscriberCount", "0"),
                        "video_count": ch.get("statistics", {}).get("videoCount", "0"),
                    }
            except Exception as exc:
                logger.warning("Failed to fetch YouTube channel info: %s", exc)

        return {
            "client_secrets_configured": secrets_exists,
            "client_secrets_source": source_label,
            "token_present": token_exists,
            "connected": connected,
            "channel": channel_info,
            "upload_mode": settings.UPLOAD_MODE,
        }

    def _pkce_state_path(self) -> Path:
        return settings.database_dir / "oauth_pkce_state.json"

    def _save_pkce_verifier(self, state: str, code_verifier: Optional[str]) -> None:
        if not state or not code_verifier:
            return
        path = self._pkce_state_path()
        path.parent.mkdir(parents=True, exist_ok=True)
        data: Dict[str, Any] = {}
        if path.exists():
            try:
                data = json.loads(path.read_text(encoding="utf-8"))
            except Exception:
                data = {}
        data[state] = {
            "code_verifier": code_verifier,
            "created_at": dt.datetime.now(dt.timezone.utc).isoformat(),
        }
        # Keep only the 10 most recent pending OAuth states
        if len(data) > 10:
            oldest_keys = list(data.keys())[:-10]
            for k in oldest_keys:
                data.pop(k, None)
        path.write_text(json.dumps(data), encoding="utf-8")

    def _pop_pkce_verifier(self, state: Optional[str]) -> Optional[str]:
        path = self._pkce_state_path()
        if not path.exists():
            return None
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            return None
        if not isinstance(data, dict) or not data:
            return None

        entry = data.pop(state, None) if state else None
        if entry is None and state is None:
            # Fallback to most recent pending verifier if state was omitted
            last_key = list(data.keys())[-1]
            entry = data.pop(last_key, None)

        path.write_text(json.dumps(data), encoding="utf-8")
        return entry.get("code_verifier") if isinstance(entry, dict) else None

    def get_oauth_authorization_url(self) -> str:
        secrets_path = settings.youtube_client_secrets_path
        if not secrets_path.is_file():
            raise FileNotFoundError(
                "Missing YouTube OAuth client secrets file. "
                "For Render deployment: Add a Secret File in Render Dashboard -> Environment -> Secret Files "
                "named 'client_secrets.json' (mounted at /etc/secrets/client_secrets.json). "
                "For local development: Place your downloaded OAuth client secrets file in 'database/client_secrets.json'."
            )
        flow = Flow.from_client_secrets_file(
            str(secrets_path),
            scopes=YOUTUBE_SCOPES,
            redirect_uri=settings.YOUTUBE_OAUTH_REDIRECT_URI,
        )
        auth_url, state = flow.authorization_url(
            access_type="offline",
            include_granted_scopes="true",
            prompt="consent",
        )
        # Persist PKCE code_verifier keyed by OAuth state for the callback request
        self._save_pkce_verifier(state, getattr(flow, "code_verifier", None))
        logger.info("Generated YouTube OAuth authorization URL (state=%s)", state)
        return auth_url

    def exchange_oauth_code(self, code: str, state: Optional[str] = None) -> Dict[str, Any]:
        secrets_path = settings.youtube_client_secrets_path
        if not secrets_path.is_file():
            raise FileNotFoundError(
                "Missing YouTube OAuth client secrets file. "
                "Please configure 'client_secrets.json' in Render Secret Files (/etc/secrets/client_secrets.json) "
                "or locally in 'database/client_secrets.json'."
            )

        flow = Flow.from_client_secrets_file(
            str(secrets_path),
            scopes=YOUTUBE_SCOPES,
            redirect_uri=settings.YOUTUBE_OAUTH_REDIRECT_URI,
            state=state,
        )
        code_verifier = self._pop_pkce_verifier(state)
        if code_verifier:
            flow.code_verifier = code_verifier

        try:
            flow.fetch_token(code=code)
        except Exception as exc:
            logger.exception("YouTube OAuth token exchange failed (state=%s): %s", state, exc)
            raise RuntimeError(f"OAuth token exchange failed: {exc}") from exc

        creds = flow.credentials
        self._save_credentials(creds)

        # Verify the connected YouTube account immediately
        channel_info = None
        try:
            yt = build("youtube", "v3", credentials=creds)
            resp = yt.channels().list(part="snippet,statistics", mine=True).execute()
            items = resp.get("items", [])
            if items:
                ch = items[0]
                channel_info = {
                    "id": ch["id"],
                    "title": ch["snippet"]["title"],
                    "subscribers": ch.get("statistics", {}).get("subscriberCount", "0"),
                }
                logger.info("Connected YouTube channel: %s (%s)", channel_info["title"], channel_info["id"])
        except Exception as exc:
            logger.warning("Token saved, but failed to fetch YouTube channel profile: %s", exc)

        return {"status": "connected", "channel": channel_info}

    def _load_credentials(self) -> Optional[Credentials]:
        token_path = settings.youtube_token_path
        if not token_path.exists():
            return None
        try:
            creds = Credentials.from_authorized_user_file(str(token_path), YOUTUBE_SCOPES)
            if creds and creds.expired and creds.refresh_token:
                creds.refresh(Request())
                self._save_credentials(creds)
            return creds
        except Exception as exc:
            logger.warning("Could not load YouTube OAuth credentials: %s", exc)
            return None

    @staticmethod
    def _save_credentials(creds: Credentials) -> None:
        path = settings.youtube_token_path
        path.parent.mkdir(parents=True, exist_ok=True)
        # Preserve existing refresh_token if Google omitted it on re-consent
        new_data = json.loads(creds.to_json())
        if not new_data.get("refresh_token") and path.exists():
            try:
                old_data = json.loads(path.read_text(encoding="utf-8"))
                if old_data.get("refresh_token"):
                    new_data["refresh_token"] = old_data["refresh_token"]
            except Exception:
                pass
        path.write_text(json.dumps(new_data, indent=2), encoding="utf-8")

    def process_upload_by_mode(self, video: Video, force_approve: bool = False) -> Dict[str, Any]:
        """Respects manual_approval, private_test, and auto_public modes."""
        if video.youtube_video_id:
            return {
                "status": "already_uploaded",
                "youtube_video_id": video.youtube_video_id,
                "youtube_url": video.youtube_url,
            }

        if not video.qa_passed:
            return {"status": "blocked_qa_failed", "message": "Video failed quality checks."}

        mode = settings.UPLOAD_MODE
        if mode == "manual_approval" and not force_approve:
            video.upload_status = "pending_approval"
            self.db.commit()
            return {"status": "pending_approval", "message": "Awaiting manual approval in dashboard."}

        privacy = "private" if mode == "private_test" else "public"
        if mode == "manual_approval" and force_approve:
            privacy = "private"  # Safe default on manual trigger unless auto_public

        return self.upload_video(video, privacy_status=privacy)

    def upload_video(self, video: Video, privacy_status: str = "private") -> Dict[str, Any]:
        """Upload video & thumbnail to YouTube Data API v3."""
        if video.youtube_video_id:
            return {"status": "already_uploaded", "youtube_video_id": video.youtube_video_id}

        # Check daily YouTube quota (~1600 units for video insert + 50 for thumbnail)
        self.cost_manager.require_provider("youtube_data_v3", units=1650)

        creds = self._load_credentials()
        if not creds or not creds.valid:
            video.upload_status = "awaiting_oauth"
            self.db.commit()
            return {
                "status": "awaiting_oauth",
                "message": "YouTube channel not connected. Complete OAuth 2.0 in Settings.",
            }

        video_path = Path(video.file_path)
        if not video_path.exists():
            raise FileNotFoundError(f"Video file not found: {video_path}")

        try:
            yt = build("youtube", "v3", credentials=creds)
            body = {
                "snippet": {
                    "title": video.title[:100],
                    "description": video.description[:5000],
                    "tags": json.loads(video.tags_json or "[]")[:30],
                    "categoryId": video.category_id or "1",
                },
                "status": {
                    "privacyStatus": privacy_status,
                    "selfDeclaredMadeForKids": bool(video.made_for_kids),
                },
            }

            media = MediaFileUpload(str(video_path), mimetype="video/mp4", resumable=True)
            request = yt.videos().insert(part="snippet,status", body=body, media_body=media)
            response = None
            while response is None:
                _, response = request.next_chunk()

            yt_id = response["id"]
            yt_url = f"https://youtube.com/shorts/{yt_id}"

            # Upload thumbnail if available
            thumb_path = Path(video.thumbnail_path)
            if thumb_path.exists():
                try:
                    yt.thumbnails().set(
                        videoId=yt_id,
                        media_body=MediaFileUpload(str(thumb_path), mimetype="image/jpeg"),
                    ).execute()
                except HttpError as thumb_err:
                    logger.warning("Thumbnail upload skipped (channel verification may be required): %s", thumb_err)

            self.cost_manager.record_usage("youtube_data_v3", "video_upload", units=1650, details=f"yt_id={yt_id}")

            video.youtube_video_id = yt_id
            video.youtube_url = yt_url
            video.upload_status = f"uploaded_{privacy_status}"
            video.published_at = dt.datetime.now(dt.timezone.utc)
            if video.story:
                video.story.status = "uploaded"
            self.db.commit()
            return {"status": video.upload_status, "youtube_video_id": yt_id, "youtube_url": yt_url}
        except HttpError as err:
            video.upload_status = "failed"
            self.db.commit()
            logger.error("YouTube API upload error: %s", err)
            return {"status": "failed", "error": str(err)}
