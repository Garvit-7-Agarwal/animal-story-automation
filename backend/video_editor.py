"""Automated FFmpeg Video & Audio Editing Engine."""

from __future__ import annotations

import json
import subprocess
import wave
from pathlib import Path
from typing import List, Tuple

import numpy as np
from sqlalchemy.orm import Session

from backend.config import settings
from backend.database import Scene, Story, Video
from backend.voice_generator import ensure_audio_assets, get_ffmpeg_exe


def _read_wav_float(path: Path, target_sr: int = 22050) -> np.ndarray:
    if not path.exists():
        return np.array([], dtype=np.float32)
    with wave.open(str(path), "rb") as wf:
        raw = wf.readframes(wf.getnframes())
        data = np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0
        sr = wf.getframerate()
    if sr != target_sr and len(data) > 0:
        # Simple linear resample if needed
        x_old = np.linspace(0, 1, len(data))
        x_new = np.linspace(0, 1, int(len(data) * target_sr / sr))
        data = np.interp(x_new, x_old, data).astype(np.float32)
    return data


def _write_wav_float(path: Path, samples: np.ndarray, sr: int = 22050) -> None:
    clipped = np.clip(samples, -0.95, 0.95)
    pcm = (clipped * 32767).astype(np.int16)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm.tobytes())


class VideoEditor:
    """Combines scene clips, synchronizes dialogue, mixes music & SFX, and exports MP4."""

    def __init__(self, db: Session):
        self.db = db

    def assemble_video(self, story: Story) -> Video:
        scenes = (
            self.db.query(Scene)
            .filter(Scene.story_id == story.id)
            .order_by(Scene.scene_index.asc())
            .all()
        )
        if not scenes:
            raise ValueError(f"Story {story.id} has no scenes to assemble.")

        valid_clips = [Path(s.video_clip_path) for s in scenes if s.video_clip_path and Path(s.video_clip_path).exists()]
        if len(valid_clips) != len(scenes):
            raise RuntimeError("One or more scene clips are missing. Regenerate failed scenes first.")

        assets = ensure_audio_assets()
        sr = 22050
        total_dur = sum(float(s.duration_sec) for s in scenes)
        total_samples = int(round(total_dur * sr))

        # 1. Build mixed master audio track (music + dialogue + transition SFX)
        mood = self._pick_music_mood(story.emotional_tone)
        music_path = Path(assets["music"].get(mood, assets["music"]["upbeat"]))
        music_loop = _read_wav_float(music_path, sr)
        if len(music_loop) > 0:
            reps = (total_samples // len(music_loop)) + 1
            master_audio = np.tile(music_loop, reps)[:total_samples] * 0.22
        else:
            master_audio = np.zeros(total_samples, dtype=np.float32)

        sfx_whoosh = _read_wav_float(Path(assets["sfx"]["whoosh"]), sr)
        sfx_chime = _read_wav_float(Path(assets["sfx"]["chime"]), sr)

        cursor_sample = 0
        for idx, scene in enumerate(scenes):
            scene_samples = int(round(float(scene.duration_sec) * sr))
            # Transition SFX
            if idx > 0 and len(sfx_whoosh) > 0:
                end_sfx = min(total_samples, cursor_sample + len(sfx_whoosh))
                master_audio[cursor_sample:end_sfx] += sfx_whoosh[: end_sfx - cursor_sample] * 0.35

            # Dialogue WAV
            if scene.audio_clip_path:
                dlg = _read_wav_float(Path(scene.audio_clip_path), sr)
                if len(dlg) > 0:
                    start_dlg = min(total_samples, cursor_sample + int(0.25 * sr))
                    end_dlg = min(total_samples, start_dlg + len(dlg))
                    # Duck background music during dialogue
                    master_audio[start_dlg:end_dlg] *= 0.45
                    master_audio[start_dlg:end_dlg] += dlg[: end_dlg - start_dlg] * 0.95

            cursor_sample += scene_samples

        # Ending chime
        if len(sfx_chime) > 0 and total_samples > len(sfx_chime):
            tail_start = total_samples - len(sfx_chime) - int(0.3 * sr)
            if tail_start > 0:
                master_audio[tail_start : tail_start + len(sfx_chime)] += sfx_chime * 0.35

        master_wav = settings.generated_dir / "audio" / f"story_{story.id}_master.wav"
        _write_wav_float(master_wav, master_audio, sr)

        # 2. Concatenate scene MP4s using FFmpeg concat demuxer
        concat_txt = settings.generated_dir / "scenes" / f"story_{story.id}_concat.txt"
        concat_lines = [f"file '{str(p.resolve())}'" for p in valid_clips]
        concat_txt.write_text("\n".join(concat_lines), encoding="utf-8")

        out_video = settings.generated_dir / "videos" / f"story_{story.id}.mp4"
        ffmpeg = get_ffmpeg_exe()
        cmd_copy = [
            ffmpeg,
            "-y",
            "-f", "concat",
            "-safe", "0",
            "-i", str(concat_txt),
            "-i", str(master_wav),
            "-map", "0:v:0",
            "-map", "1:a:0",
            "-c:v", "copy",
            "-c:a", "aac",
            "-b:a", "192k",
            "-shortest",
            "-movflags", "+faststart",
            str(out_video),
        ]
        proc = subprocess.run(cmd_copy, capture_output=True, text=True, timeout=60)
        if proc.returncode != 0:
            # Fallback to fast re-encode if copy demuxer is incompatible
            cmd_reencode = [
                ffmpeg,
                "-y",
                "-f", "concat",
                "-safe", "0",
                "-i", str(concat_txt),
                "-i", str(master_wav),
                "-map", "0:v:0",
                "-map", "1:a:0",
                "-c:v", "libx264",
                "-preset", "ultrafast",
                "-threads", "2",
                "-pix_fmt", "yuv420p",
                "-r", str(settings.VIDEO_FPS),
                "-c:a", "aac",
                "-b:a", "192k",
                "-shortest",
                "-movflags", "+faststart",
                str(out_video),
            ]
            proc = subprocess.run(cmd_reencode, capture_output=True, text=True, timeout=120)
            if proc.returncode != 0:
                raise RuntimeError(f"FFmpeg assembly failed: {proc.stderr[-500:]}")

        video = self.db.query(Video).filter(Video.story_id == story.id).first()
        if not video:
            video = Video(story_id=story.id)
            self.db.add(video)

        video.file_path = str(out_video)
        video.duration_sec = round(total_dur, 2)
        video.width = settings.VIDEO_WIDTH
        video.height = settings.VIDEO_HEIGHT
        video.fps = settings.VIDEO_FPS
        video.file_size_bytes = out_video.stat().st_size if out_video.exists() else 0
        video.video_codec = "h264"
        video.audio_codec = "aac"
        video.upload_mode = settings.UPLOAD_MODE
        video.made_for_kids = settings.MADE_FOR_KIDS
        self.db.commit()
        self.db.refresh(video)
        return video

    @staticmethod
    def _pick_music_mood(tone: str) -> str:
        t = (tone or "").lower()
        if "suspense" in t or "mystery" in t:
            return "suspense"
        if "heart" in t or "emotion" in t or "warm" in t:
            return "emotional"
        if "adventure" in t or "hero" in t:
            return "adventure"
        return "upbeat"
