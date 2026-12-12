"""Centralized configuration and strict zero-budget settings."""

from __future__ import annotations

import os
from pathlib import Path
from typing import List

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


BASE_DIR = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    """Application settings loaded from environment variables and .env."""

    model_config = SettingsConfigDict(
        env_file=str(BASE_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # Strict Cost Control
    ZERO_BUDGET_MODE: bool = Field(default=True)
    PAID_APIS_ENABLED: bool = Field(default=False)

    # Application & Security
    APP_NAME: str = Field(default="Animal Story AI Studio")
    APP_ENV: str = Field(default="development")
    HOST: str = Field(default="127.0.0.1")
    PORT: int = Field(default=8000)
    DASHBOARD_AUTH_ENABLED: bool = Field(default=False)
    DASHBOARD_USERNAME: str = Field(default="admin")
    DASHBOARD_PASSWORD: str = Field(default="changeme-local-only")
    JWT_SECRET: str = Field(default="local-dev-secret-change-in-prod")
    ALLOWED_ORIGINS: str = Field(
        default="http://localhost:5173,http://127.0.0.1:5173,http://localhost:8000"
    )

    # Content & Scheduling
    DEFAULT_LANGUAGE: str = Field(default="hi")  # hi | en | bilingual
    TIMEZONE: str = Field(default="Asia/Kolkata")
    PUBLISH_TIME_IST: str = Field(default="19:00")
    SHORTS_PER_DAY: int = Field(default=5)
    PUBLISH_TIMES_IST: str = Field(default="08:00,11:30,15:00,18:30,21:30")
    SCHEDULER_ENABLED: bool = Field(default=True)
    UPLOAD_MODE: str = Field(default="manual_approval")  # manual_approval | private_test | auto_public
    MADE_FOR_KIDS: bool = Field(default=False)
    NARRATOR_VOICE_HI: str = Field(default="hi-IN-MadhurNeural")
    NARRATOR_VOICE_EN: str = Field(default="en-IN-PrabhatNeural")

    # Video Specifications (9:16 YouTube Shorts — ~60s episode format)
    VIDEO_WIDTH: int = Field(default=1080)
    VIDEO_HEIGHT: int = Field(default=1920)
    VIDEO_FPS: int = Field(default=12)
    VIDEO_MIN_DURATION: float = Field(default=48.0)
    VIDEO_MAX_DURATION: float = Field(default=62.0)

    # Free Local AI Providers
    OLLAMA_BASE_URL: str = Field(default="http://localhost:11434")
    OLLAMA_MODEL: str = Field(default="llama3.2")
    COMFYUI_URL: str = Field(default="http://localhost:8188")
    PIPER_BIN: str = Field(default="piper")
    BLENDER_BIN: str = Field(default="blender")

    # Optional Free-Tier External APIs
    GEMINI_API_KEY: str = Field(default="")
    GEMINI_MODEL: str = Field(default="gemini-2.5-flash")
    GEMINI_DAILY_FREE_LIMIT: int = Field(default=20)
    HF_API_TOKEN: str = Field(default="")

    # YouTube Data & Analytics API
    YOUTUBE_CLIENT_SECRETS_FILE: str = Field(default="database/client_secrets.json")
    YOUTUBE_TOKEN_FILE: str = Field(default="database/youtube_token.json")
    YOUTUBE_OAUTH_REDIRECT_URI: str = Field(
        default="http://127.0.0.1:8000/api/youtube/oauth/callback"
    )

    # Paths
    @property
    def base_dir(self) -> Path:
        return BASE_DIR

    @property
    def database_dir(self) -> Path:
        path = BASE_DIR / "database"
        path.mkdir(parents=True, exist_ok=True)
        return path

    @property
    def database_url(self) -> str:
        return f"sqlite:///{self.database_dir / 'animal_stories.db'}"

    @property
    def logs_dir(self) -> Path:
        path = BASE_DIR / "logs"
        path.mkdir(parents=True, exist_ok=True)
        return path

    @property
    def assets_dir(self) -> Path:
        path = BASE_DIR / "assets"
        for sub in ("characters", "backgrounds", "music", "sound_effects", "fonts"):
            (path / sub).mkdir(parents=True, exist_ok=True)
        return path

    @property
    def publish_times_list(self) -> List[str]:
        times = [t.strip() for t in self.PUBLISH_TIMES_IST.split(",") if t.strip()]
        if not times:
            times = [self.PUBLISH_TIME_IST]
        return times[: max(1, self.SHORTS_PER_DAY)]

    @property
    def generated_dir(self) -> Path:
        path = BASE_DIR / "generated"
        for sub in ("scripts", "scenes", "audio", "videos", "thumbnails"):
            (path / sub).mkdir(parents=True, exist_ok=True)
        return path

    @property
    def allowed_origins_list(self) -> List[str]:
        return [o.strip() for o in self.ALLOWED_ORIGINS.split(",") if o.strip()]

    @property
    def youtube_client_secrets_path(self) -> Path:
        """Resolve client_secrets.json location:

        1. Render Secret Files: /etc/secrets/client_secrets.json
        2. Configured custom path via YOUTUBE_CLIENT_SECRETS_FILE (if exists)
        3. Local development fallback: database/client_secrets.json
        """
        # 1. Render Secret Files mount path
        render_secret = Path("/etc/secrets/client_secrets.json")
        if render_secret.is_file():
            return render_secret

        # 2. Configured path from environment (if set and exists)
        if self.YOUTUBE_CLIENT_SECRETS_FILE:
            custom_path = Path(self.YOUTUBE_CLIENT_SECRETS_FILE)
            resolved_custom = custom_path if custom_path.is_absolute() else BASE_DIR / custom_path
            if resolved_custom.is_file():
                return resolved_custom

        # 3. Local development fallback
        default_local = BASE_DIR / "database" / "client_secrets.json"
        return default_local

    @property
    def youtube_token_path(self) -> Path:
        p = Path(self.YOUTUBE_TOKEN_FILE)
        return p if p.is_absolute() else BASE_DIR / p


settings = Settings()
