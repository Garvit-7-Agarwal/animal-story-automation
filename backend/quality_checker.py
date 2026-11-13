"""Automated Video & Metadata Quality Checker before Publishing."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path
from typing import Any, Dict

import cv2
from PIL import Image
from sqlalchemy.orm import Session

from backend.config import settings
from backend.database import Video
from backend.voice_generator import get_ffmpeg_exe


class QualityChecker:
    """Validates video resolution, aspect ratio, FPS, duration, audio stream, and thumbnail."""

    def __init__(self, db: Session):
        self.db = db

    def check_video(self, video: Video) -> Dict[str, Any]:
        video_path = Path(video.file_path)
        thumb_path = Path(video.thumbnail_path)

        checks: Dict[str, Any] = {
            "file_exists": video_path.exists(),
            "file_size_bytes": video_path.stat().st_size if video_path.exists() else 0,
            "thumbnail_exists": thumb_path.exists(),
            "width": 0,
            "height": 0,
            "fps": 0.0,
            "duration_sec": 0.0,
            "has_audio": False,
            "is_vertical_9_16": False,
            "duration_in_range": False,
            "errors": [],
        }

        if not video_path.exists() or checks["file_size_bytes"] < 10_000:
            checks["errors"].append("Video file missing or too small.")
        else:
            cap = cv2.VideoCapture(str(video_path))
            if cap.isOpened():
                w = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
                h = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
                fps = float(cap.get(cv2.CAP_PROP_FPS))
                frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
                dur = frames / fps if fps > 0 else 0.0
                cap.release()

                checks["width"] = w
                checks["height"] = h
                checks["fps"] = round(fps, 2)
                checks["duration_sec"] = round(dur, 2)
                checks["is_vertical_9_16"] = (w == 1080 and h == 1920)
                checks["duration_in_range"] = (settings.VIDEO_MIN_DURATION <= dur <= settings.VIDEO_MAX_DURATION)

                if not checks["is_vertical_9_16"]:
                    checks["errors"].append(f"Expected 1080x1920, got {w}x{h}.")
                if fps < (settings.VIDEO_FPS - 1.0):
                    checks["errors"].append(f"FPS too low: {fps} (minimum {settings.VIDEO_FPS}).")
                if dur < settings.VIDEO_MIN_DURATION * 0.5:
                    checks["errors"].append(f"Video too short: {dur:.1f}s.")
            else:
                checks["errors"].append("OpenCV failed to open video file.")

            # Verify audio stream presence via ffmpeg -i
            ffmpeg = get_ffmpeg_exe()
            probe = subprocess.run([ffmpeg, "-i", str(video_path)], capture_output=True, text=True)
            has_audio = "Audio:" in probe.stderr and "aac" in probe.stderr.lower()
            checks["has_audio"] = has_audio
            if not has_audio:
                checks["errors"].append("AAC audio stream not detected.")

        if not thumb_path.exists():
            checks["errors"].append("Thumbnail image missing.")
        else:
            try:
                with Image.open(thumb_path) as timg:
                    timg.verify()
            except Exception as exc:
                checks["errors"].append(f"Invalid thumbnail image: {exc}")

        passed = len(checks["errors"]) == 0
        checks["passed"] = passed

        video.qa_passed = passed
        video.qa_report_json = json.dumps(checks)
        if video.story:
            video.story.status = "qa_passed" if passed else "qa_failed"
        self.db.commit()
        self.db.refresh(video)
        return checks
