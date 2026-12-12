"""SQLAlchemy database models and session management."""

from __future__ import annotations

import datetime as dt
from contextlib import contextmanager
from typing import Generator

from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
    create_engine,
    text,
)
from sqlalchemy.orm import DeclarativeBase, Session, relationship, sessionmaker

from backend.config import settings


def utcnow() -> dt.datetime:
    return dt.datetime.now(dt.timezone.utc)


class Base(DeclarativeBase):
    pass


class Character(Base):
    __tablename__ = "characters"

    id = Column(Integer, primary_key=True, index=True)
    slug = Column(String(64), unique=True, nullable=False, index=True)
    name = Column(String(100), nullable=False)
    species = Column(String(64), nullable=False)
    is_primary = Column(Boolean, default=False, nullable=False)

    # Visual identity (never randomly altered)
    face_description = Column(Text, nullable=False)
    fur_description = Column(Text, nullable=False)
    fur_color_hex = Column(String(16), nullable=False)
    secondary_color_hex = Column(String(16), nullable=False)
    eye_color_hex = Column(String(16), nullable=False, default="#2B1B17")
    body_proportions = Column(Text, nullable=False)
    clothing = Column(Text, nullable=False)
    clothing_color_hex = Column(String(16), nullable=False, default="#E63946")

    # Personality & voice
    personality = Column(Text, nullable=False)
    catchphrase = Column(String(200), default="")
    voice_profile_json = Column(Text, nullable=False, default="{}")
    reference_artwork_path = Column(String(500), default="")
    character_history = Column(Text, nullable=False, default="")

    created_at = Column(DateTime, default=utcnow, nullable=False)


class CharacterRelationship(Base):
    __tablename__ = "character_relationships"
    __table_args__ = (
        UniqueConstraint("character_a_id", "character_b_id", name="uq_char_pair"),
    )

    id = Column(Integer, primary_key=True, index=True)
    character_a_id = Column(Integer, ForeignKey("characters.id"), nullable=False)
    character_b_id = Column(Integer, ForeignKey("characters.id"), nullable=False)
    relationship_type = Column(String(50), nullable=False)  # friendship, rivalry, family, mentor
    affinity_score = Column(Float, default=0.8, nullable=False)  # -1.0 to 1.0
    history_notes = Column(Text, default="")
    recurring_arc = Column(String(200), default="")
    updated_at = Column(DateTime, default=utcnow, onupdate=utcnow, nullable=False)

    character_a = relationship("Character", foreign_keys=[character_a_id])
    character_b = relationship("Character", foreign_keys=[character_b_id])


class StorySeries(Base):
    __tablename__ = "story_series"

    id = Column(Integer, primary_key=True, index=True)
    series_uid = Column(String(64), unique=True, nullable=False, index=True)
    title = Column(String(200), nullable=False)
    title_hi = Column(String(200), default="")
    category = Column(String(80), nullable=False, default="funny_animal", index=True)
    theme = Column(String(200), default="")
    moral_hi = Column(Text, default="")
    characters_json = Column(Text, nullable=False, default="[]")
    total_parts = Column(Integer, default=10, nullable=False)
    design_palette_idx = Column(Integer, default=0, nullable=False)
    language = Column(String(20), nullable=False, default="hi")
    status = Column(String(40), default="active", nullable=False)
    created_at = Column(DateTime, default=utcnow, nullable=False)

    episodes = relationship("Story", back_populates="series", order_by="Story.part_number.asc()")


class Story(Base):
    __tablename__ = "stories"

    id = Column(Integer, primary_key=True, index=True)
    series_id = Column(Integer, ForeignKey("story_series.id"), nullable=True, index=True)
    part_number = Column(Integer, default=1, nullable=False)
    total_parts = Column(Integer, default=1, nullable=False)
    title = Column(String(200), nullable=False)
    title_hi = Column(String(200), default="")
    category = Column(String(80), nullable=False, index=True)
    theme = Column(String(150), nullable=False)
    opening_hook = Column(Text, nullable=False)
    previous_ending_state = Column(Text, default="")
    ending_state = Column(Text, default="")
    moral_hi = Column(Text, default="")
    key_scene_index = Column(Integer, default=3)
    narration_mode = Column(String(40), default="single_narrator_silent_animals")
    emotional_tone = Column(String(80), nullable=False)
    dialogue_style = Column(String(80), nullable=False, default="witty_expressive")
    language = Column(String(20), nullable=False, default="en")
    target_duration_sec = Column(Float, nullable=False, default=58.0)

    characters_used_json = Column(Text, nullable=False, default="[]")
    script_json = Column(Text, nullable=False, default="{}")
    story_hash = Column(String(64), unique=True, nullable=False, index=True)
    llm_provider = Column(String(64), default="local_synthesizer")

    series_name = Column(String(120), default="")
    episode_number = Column(Integer, default=1)
    status = Column(String(40), default="scripted", nullable=False, index=True)
    created_at = Column(DateTime, default=utcnow, nullable=False)

    series = relationship("StorySeries", back_populates="episodes")
    scenes = relationship("Scene", back_populates="story", cascade="all, delete-orphan")
    videos = relationship("Video", back_populates="story", cascade="all, delete-orphan")


class Scene(Base):
    __tablename__ = "scenes"

    id = Column(Integer, primary_key=True, index=True)
    story_id = Column(Integer, ForeignKey("stories.id"), nullable=False, index=True)
    scene_index = Column(Integer, nullable=False)
    duration_sec = Column(Float, nullable=False, default=11.6)
    characters_json = Column(Text, nullable=False, default="[]")
    environment = Column(String(120), nullable=False, default="sunny_jungle_clearing")
    camera_direction = Column(String(120), nullable=False, default="slow_zoom_in")
    actions = Column(Text, nullable=False, default="")
    dialogue_json = Column(Text, nullable=False, default="[]")
    facial_expressions_json = Column(Text, nullable=False, default="{}")
    actor_motions_json = Column(Text, nullable=False, default="{}")
    audio_requirements = Column(String(200), default="upbeat_jungle_ambience")
    visual_prompt = Column(Text, nullable=False, default="")

    status = Column(String(40), default="pending", nullable=False)
    video_clip_path = Column(String(500), default="")
    audio_clip_path = Column(String(500), default="")
    error_message = Column(Text, default="")

    story = relationship("Story", back_populates="scenes")


class Video(Base):
    __tablename__ = "videos"

    id = Column(Integer, primary_key=True, index=True)
    story_id = Column(Integer, ForeignKey("stories.id"), nullable=False, index=True)
    file_path = Column(String(500), nullable=False, default="")
    thumbnail_path = Column(String(500), nullable=False, default="")
    key_scene_frame_path = Column(String(500), default="")
    duration_sec = Column(Float, default=0.0)
    width = Column(Integer, default=1080)
    height = Column(Integer, default=1920)
    fps = Column(Integer, default=24)
    file_size_bytes = Column(Integer, default=0)
    video_codec = Column(String(32), default="h264")
    audio_codec = Column(String(32), default="aac")
    provider_used = Column(String(64), default="procedural_2d_canvas")

    qa_passed = Column(Boolean, default=False, nullable=False)
    qa_report_json = Column(Text, default="{}")

    # SEO & YouTube metadata
    title = Column(String(150), nullable=False, default="")
    description = Column(Text, nullable=False, default="")
    hashtags_json = Column(Text, nullable=False, default="[]")
    tags_json = Column(Text, nullable=False, default="[]")
    category_id = Column(String(16), default="24")  # 24 = Entertainment, 1 = Film & Animation
    made_for_kids = Column(Boolean, default=False, nullable=False)

    youtube_video_id = Column(String(64), unique=True, nullable=True, index=True)
    youtube_url = Column(String(255), default="")
    upload_mode = Column(String(32), default="manual_approval")
    upload_status = Column(String(40), default="pending_approval", index=True)
    scheduled_publish_at = Column(DateTime, nullable=True)
    published_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=utcnow, nullable=False)

    story = relationship("Story", back_populates="videos")
    analytics = relationship("VideoAnalytics", back_populates="video", cascade="all, delete-orphan")


class VideoAnalytics(Base):
    __tablename__ = "video_analytics"

    id = Column(Integer, primary_key=True, index=True)
    video_id = Column(Integer, ForeignKey("videos.id"), nullable=False, index=True)
    snapshot_date = Column(String(16), nullable=False, index=True)  # YYYY-MM-DD

    views = Column(Integer, default=0)
    engaged_views = Column(Integer, default=0)
    avg_view_duration_sec = Column(Float, default=0.0)
    avg_percentage_viewed = Column(Float, default=0.0)
    watch_time_minutes = Column(Float, default=0.0)
    likes = Column(Integer, default=0)
    comments = Column(Integer, default=0)
    shares = Column(Integer, default=0)
    subscribers_gained = Column(Integer, default=0)
    subscribers_lost = Column(Integer, default=0)

    audience_retention_json = Column(Text, default="[]")
    geography_json = Column(Text, default="{}")
    demographics_json = Column(Text, default="{}")
    new_vs_returning_json = Column(Text, default="{}")
    comment_sentiment_score = Column(Float, default=0.0)
    top_comments_json = Column(Text, default="[]")
    is_simulated = Column(Boolean, default=False)
    collected_at = Column(DateTime, default=utcnow, nullable=False)

    video = relationship("Video", back_populates="analytics")


class PreferenceWeight(Base):
    __tablename__ = "preference_weights"
    __table_args__ = (
        UniqueConstraint("dimension", "key", name="uq_pref_dim_key"),
    )

    id = Column(Integer, primary_key=True, index=True)
    dimension = Column(String(50), nullable=False, index=True)  # category, character_pair, tone, hook_style
    key = Column(String(120), nullable=False)
    weight = Column(Float, default=1.0, nullable=False)
    alpha = Column(Float, default=2.0, nullable=False)  # Thompson sampling / bandit success
    beta = Column(Float, default=2.0, nullable=False)   # Thompson sampling / bandit failure
    impressions = Column(Integer, default=0, nullable=False)
    avg_retention = Column(Float, default=0.0, nullable=False)
    avg_share_rate = Column(Float, default=0.0, nullable=False)
    updated_at = Column(DateTime, default=utcnow, onupdate=utcnow, nullable=False)


class ApiUsageLog(Base):
    __tablename__ = "api_usage_logs"

    id = Column(Integer, primary_key=True, index=True)
    provider_name = Column(String(64), nullable=False, index=True)
    operation = Column(String(64), nullable=False)
    date_str = Column(String(16), nullable=False, index=True)
    month_str = Column(String(10), nullable=False, index=True)
    units_used = Column(Integer, default=1, nullable=False)
    estimated_cost_inr = Column(Float, default=0.0, nullable=False)
    is_free_tier = Column(Boolean, default=True, nullable=False)
    blocked_by_cost_guard = Column(Boolean, default=False, nullable=False)
    details = Column(Text, default="")
    created_at = Column(DateTime, default=utcnow, nullable=False)


class PipelineJob(Base):
    __tablename__ = "pipeline_jobs"

    id = Column(Integer, primary_key=True, index=True)
    job_uid = Column(String(64), unique=True, nullable=False, index=True)
    job_type = Column(String(40), nullable=False, default="daily_pipeline")
    status = Column(String(32), nullable=False, default="pending", index=True)
    current_step = Column(String(64), default="init")
    story_id = Column(Integer, nullable=True)
    video_id = Column(Integer, nullable=True)
    retry_count = Column(Integer, default=0, nullable=False)
    error_message = Column(Text, default="")
    metadata_json = Column(Text, default="{}")
    started_at = Column(DateTime, default=utcnow, nullable=False)
    completed_at = Column(DateTime, nullable=True)


class SystemSetting(Base):
    __tablename__ = "system_settings"

    key = Column(String(80), primary_key=True)
    value = Column(Text, nullable=False)
    updated_at = Column(DateTime, default=utcnow, onupdate=utcnow, nullable=False)


engine = create_engine(
    settings.database_url,
    connect_args={"check_same_thread": False},
    echo=False,
)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def init_db() -> None:
    """Create all tables and safely add new columns to existing SQLite tables."""
    Base.metadata.create_all(bind=engine)
    migrations = {
        "stories": [
            ("series_id", "INTEGER"),
            ("part_number", "INTEGER NOT NULL DEFAULT 1"),
            ("total_parts", "INTEGER NOT NULL DEFAULT 1"),
            ("previous_ending_state", "TEXT DEFAULT ''"),
            ("ending_state", "TEXT DEFAULT ''"),
            ("moral_hi", "TEXT DEFAULT ''"),
            ("key_scene_index", "INTEGER DEFAULT 3"),
            ("narration_mode", "VARCHAR(40) DEFAULT 'single_narrator_silent_animals'"),
        ],
        "scenes": [
            ("actor_motions_json", "TEXT NOT NULL DEFAULT '{}'"),
        ],
        "videos": [
            ("key_scene_frame_path", "VARCHAR(500) DEFAULT ''"),
        ],
    }
    with engine.begin() as conn:
        for table, cols in migrations.items():
            existing = {
                row[1]
                for row in conn.execute(text(f"PRAGMA table_info({table})")).fetchall()
            }
            for col_name, col_def in cols:
                if col_name not in existing:
                    conn.execute(text(f"ALTER TABLE {table} ADD COLUMN {col_name} {col_def}"))


def get_db() -> Generator[Session, None, None]:
    """FastAPI dependency for database sessions."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


@contextmanager
def db_session() -> Generator[Session, None, None]:
    """Context manager for background jobs and scripts."""
    db = SessionLocal()
    try:
        yield db
        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()
