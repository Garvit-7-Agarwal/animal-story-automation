"""Multi-provider free Voice/TTS Generator + Original Royalty-Free Music & SFX Synthesizer."""

from __future__ import annotations

import asyncio
import logging
import math
import shutil
import subprocess
import wave
from pathlib import Path
from typing import Any, Dict, Optional

import imageio_ffmpeg
import numpy as np
from sqlalchemy.orm import Session

from backend.config import settings
from backend.cost_manager import CostManager

logger = logging.getLogger(__name__)


def get_ffmpeg_exe() -> str:
    return imageio_ffmpeg.get_ffmpeg_exe()


def ensure_audio_assets() -> Dict[str, Dict[str, str]]:
    """Generate original, 100% copyright-free background music loops and SFX WAVs."""
    sr = 22050
    music_dir = settings.assets_dir / "music"
    sfx_dir = settings.assets_dir / "sound_effects"

    music_specs = {
        "upbeat": ([261.63, 329.63, 392.00, 523.25], 0.14, 8.0),
        "emotional": ([220.00, 261.63, 329.63, 440.00], 0.11, 8.0),
        "suspense": ([146.83, 155.56, 220.00, 233.08], 0.12, 8.0),
        "adventure": ([293.66, 369.99, 440.00, 587.33], 0.13, 8.0),
    }
    music_paths: Dict[str, str] = {}
    for mood, (notes, amp, dur) in music_specs.items():
        path = music_dir / f"{mood}_loop.wav"
        music_paths[mood] = str(path)
        if path.exists():
            continue
        t = np.linspace(0, dur, int(sr * dur), endpoint=False)
        audio = np.zeros_like(t)
        beat_len = 0.5
        for idx, start in enumerate(np.arange(0, dur, beat_len)):
            freq = notes[idx % len(notes)]
            mask = (t >= start) & (t < start + beat_len)
            local_t = t[mask] - start
            env = np.exp(-3.5 * local_t) * np.sin(np.pi * np.minimum(local_t / 0.04, 1.0) / 2.0)
            audio[mask] += amp * env * (
                0.7 * np.sin(2 * np.pi * freq * local_t)
                + 0.3 * np.sin(2 * np.pi * (freq * 1.5) * local_t)
            )
        # Soft warm pad underneath
        pad_freq = notes[0] * 0.5
        audio += (amp * 0.35) * np.sin(2 * np.pi * pad_freq * t)
        _write_wav(path, audio, sr)

    sfx_paths: Dict[str, str] = {}
    sfx_defs = {
        "whoosh": 0.35,
        "boing": 0.40,
        "sparkle": 0.50,
        "pop": 0.18,
        "chime": 0.60,
    }
    for name, dur in sfx_defs.items():
        path = sfx_dir / f"{name}.wav"
        sfx_paths[name] = str(path)
        if path.exists():
            continue
        t = np.linspace(0, dur, int(sr * dur), endpoint=False)
        if name == "whoosh":
            noise = np.random.default_rng(42).normal(0, 0.25, size=t.shape)
            env = np.sin(np.pi * t / dur)
            audio = noise * env * 0.5
        elif name == "boing":
            freq = 180 + 240 * np.sin(2 * np.pi * 6 * t) * np.exp(-4 * t)
            audio = 0.4 * np.sin(2 * np.pi * freq * t) * np.exp(-5 * t)
        elif name == "sparkle":
            audio = sum(
                0.15 * np.sin(2 * np.pi * f * t) * np.exp(-6 * np.maximum(0, t - i * 0.08))
                for i, f in enumerate([880, 1174, 1396, 1760])
            )
        elif name == "pop":
            freq = 450 * np.exp(-12 * t) + 120
            audio = 0.45 * np.sin(2 * np.pi * freq * t) * np.exp(-18 * t)
        else:  # chime
            audio = 0.3 * (np.sin(2 * np.pi * 659.25 * t) + 0.6 * np.sin(2 * np.pi * 987.77 * t)) * np.exp(-4 * t)
        _write_wav(path, audio, sr)

    return {"music": music_paths, "sfx": sfx_paths}


def _write_wav(path: Path, samples: np.ndarray, sample_rate: int = 22050) -> None:
    clipped = np.clip(samples, -0.95, 0.95)
    pcm = (clipped * 32767).astype(np.int16)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(pcm.tobytes())


class VoiceGenerator:
    """Generates character-consistent Hindi & English speech using free TTS providers."""

    NARRATOR_VOICE_PROFILE: Dict[str, Any] = {
        "hi_edge": settings.NARRATOR_VOICE_HI,
        "en_edge": settings.NARRATOR_VOICE_EN,
        "macos_en": "Aman",
        "pitch_hz": "+0Hz",
        "rate": "+15%",
        "synth_base_hz": 195,
    }

    def __init__(self, db: Optional[Session] = None):
        self.db = db
        self.cost_manager = CostManager(db)

    def synthesize_line(
        self,
        text: str,
        out_wav_path: Path,
        voice_profile: Dict[str, Any],
        language: str = "en",
    ) -> str:
        """Synthesize dialogue to WAV using best available free TTS provider."""
        out_wav_path.parent.mkdir(parents=True, exist_ok=True)

        # 1. Piper local neural TTS (if installed)
        if shutil.which(settings.PIPER_BIN) and self._try_piper(text, out_wav_path):
            self.cost_manager.record_usage("piper_tts", "synthesize", 1)
            return "piper_tts"

        # 2. Edge TTS (free neural voices for Hindi & English)
        if self.cost_manager.can_use_provider("edge_tts")[0]:
            if self._try_edge_tts(text, out_wav_path, voice_profile, language):
                self.cost_manager.record_usage("edge_tts", "synthesize", 1)
                return "edge_tts"

        # 3. macOS built-in offline `say`
        if shutil.which("say") and language != "hi":
            if self._try_macos_say(text, out_wav_path, voice_profile):
                self.cost_manager.record_usage("macos_say", "synthesize", 1)
                return "macos_say"

        # 4. Guaranteed offline procedural voice synthesizer
        self._procedural_synth(text, out_wav_path, voice_profile)
        self.cost_manager.record_usage("procedural_voice_synth", "synthesize", 1)
        return "procedural_voice_synth"

    @staticmethod
    def _try_piper(text: str, out_wav_path: Path) -> bool:
        try:
            proc = subprocess.run(
                [settings.PIPER_BIN, "--output_file", str(out_wav_path)],
                input=text.encode("utf-8"),
                capture_output=True,
                timeout=15,
            )
            return proc.returncode == 0 and out_wav_path.exists() and out_wav_path.stat().st_size > 1000
        except Exception:
            return False

    @staticmethod
    def _try_edge_tts(
        text: str, out_wav_path: Path, voice_profile: Dict[str, Any], language: str
    ) -> bool:
        import time

        for attempt in range(2):
            try:
                import edge_tts

                voice = (
                    voice_profile.get("hi_edge", settings.NARRATOR_VOICE_HI)
                    if language == "hi"
                    else voice_profile.get("en_edge", settings.NARRATOR_VOICE_EN)
                )
                rate = voice_profile.get("rate", "+0%")
                pitch = voice_profile.get("pitch_hz", "+0Hz")
                mp3_tmp = out_wav_path.with_suffix(".mp3")

                async def _run() -> None:
                    comm = edge_tts.Communicate(text, voice=voice, rate=rate, pitch=pitch)
                    await comm.save(str(mp3_tmp))

                try:
                    loop = asyncio.get_running_loop()
                except RuntimeError:
                    loop = None

                if loop and loop.is_running():
                    import concurrent.futures

                    with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
                        pool.submit(lambda: asyncio.run(_run())).result(timeout=25)
                else:
                    asyncio.run(_run())

                if mp3_tmp.exists() and mp3_tmp.stat().st_size > 500:
                    ffmpeg = get_ffmpeg_exe()
                    subprocess.run(
                        [ffmpeg, "-y", "-i", str(mp3_tmp), "-ar", "22050", "-ac", "1", str(out_wav_path)],
                        capture_output=True,
                        timeout=20,
                        check=True,
                    )
                    mp3_tmp.unlink(missing_ok=True)
                    return out_wav_path.exists()
            except Exception as exc:
                logger.debug("edge-tts attempt %d failed: %s", attempt + 1, exc)
                if attempt == 0:
                    time.sleep(0.4)
        return False

    @staticmethod
    def _try_macos_say(text: str, out_wav_path: Path, voice_profile: Dict[str, Any]) -> bool:
        try:
            voice = voice_profile.get("macos_en", "Flo")
            aiff_tmp = out_wav_path.with_suffix(".aiff")
            subprocess.run(
                ["say", "-v", voice, "-o", str(aiff_tmp), text],
                capture_output=True,
                timeout=15,
                check=True,
            )
            ffmpeg = get_ffmpeg_exe()
            subprocess.run(
                [ffmpeg, "-y", "-i", str(aiff_tmp), "-ar", "22050", "-ac", "1", str(out_wav_path)],
                capture_output=True,
                timeout=15,
                check=True,
            )
            aiff_tmp.unlink(missing_ok=True)
            return out_wav_path.exists()
        except Exception as exc:
            logger.debug("macOS say fallback failed: %s", exc)
            return False

    @staticmethod
    def _procedural_synth(text: str, out_wav_path: Path, voice_profile: Dict[str, Any]) -> None:
        """Offline expressive syllable-cadence synthesizer."""
        sr = 22050
        words = max(1, len(text.split()))
        dur = min(6.5, max(2.0, words * 0.36))
        t = np.linspace(0, dur, int(sr * dur), endpoint=False)
        base_hz = float(voice_profile.get("synth_base_hz", 250))

        # Modulate pitch & syllables naturally
        syllable_rate = 4.2
        amp_env = 0.5 + 0.5 * np.maximum(0, np.sin(2 * np.pi * syllable_rate * t))
        pitch_mod = base_hz * (1.0 + 0.12 * np.sin(2 * np.pi * 1.8 * t))
        phase = 2 * np.pi * np.cumsum(pitch_mod) / sr
        audio = 0.25 * amp_env * (np.sin(phase) + 0.4 * np.sin(2 * phase) + 0.15 * np.sin(3 * phase))
        # Fade in/out
        fade = int(sr * 0.05)
        audio[:fade] *= np.linspace(0, 1, fade)
        audio[-fade:] *= np.linspace(1, 0, fade)
        _write_wav(out_wav_path, audio, sr)


def get_wav_duration(wav_path: Path) -> float:
    if not wav_path.exists():
        return 0.0
    with wave.open(str(wav_path), "rb") as wf:
        frames = wf.getnframes()
        rate = wf.getframerate()
        return frames / float(rate or 22050)


def get_wav_amplitude_envelope(wav_path: Path, fps: int = 24, total_frames: int = 120) -> np.ndarray:
    """Return normalized [0..1] amplitude per video frame for accurate lip-sync."""
    if not wav_path.exists():
        return np.zeros(total_frames, dtype=np.float32)
    try:
        with wave.open(str(wav_path), "rb") as wf:
            raw = wf.readframes(wf.getnframes())
            samples = np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0
            sr = wf.getframerate()
        samples_per_frame = max(1, int(sr / fps))
        env = np.zeros(total_frames, dtype=np.float32)
        for i in range(total_frames):
            start = i * samples_per_frame
            end = start + samples_per_frame
            if start < len(samples):
                chunk = samples[start:end]
                env[i] = float(np.sqrt(np.mean(chunk**2))) * 3.2
        return np.clip(env, 0.0, 1.0)
    except Exception:
        return np.zeros(total_frames, dtype=np.float32)
