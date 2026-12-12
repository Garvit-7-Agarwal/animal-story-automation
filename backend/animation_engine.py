"""Procedural 2.5D Vector/Canvas Animation Engine & Blender 3D Script Generator."""

from __future__ import annotations

import math
import subprocess
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

from backend.config import settings
from backend.voice_generator import get_ffmpeg_exe, get_wav_amplitude_envelope


def _load_font(size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    bundled = settings.assets_dir / "fonts" / "NotoSansDevanagari-Bold.ttf"
    candidates = [
        str(bundled),
        "/System/Library/Fonts/Kohinoor.ttc",
        "/usr/share/fonts/truetype/noto/NotoSansDevanagari-Bold.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/System/Library/Fonts/Supplemental/Arial Rounded Bold.ttf",
        "/System/Library/Fonts/Helvetica.ttc",
        "/System/Library/Fonts/Supplemental/Arial.ttf",
    ]
    for path in candidates:
        if Path(path).exists():
            try:
                f = ImageFont.truetype(path, size=size)
                try:
                    f.set_variation_by_name("Bold")
                except Exception:
                    try:
                        f.set_variation_by_axes([700, 100])
                    except Exception:
                        pass
                return f
            except Exception:
                continue
    return ImageFont.load_default()


class AnimationEngine:
    """Renders silent expressive animals, eyes/movements, narrator captions, and key scene frames."""

    def render_scene_video(
        self,
        out_mp4_path: Path,
        background_path: Path,
        characters: List[Dict[str, Any]],
        duration_sec: float,
        camera_direction: str,
        dialogue_lines: List[Dict[str, Any]],
        facial_expressions: Dict[str, str],
        audio_wav_path: Optional[Path] = None,
        fps: int = 12,
        actor_motions: Optional[Dict[str, Dict[str, Any]]] = None,
        narration_mode: str = "single_narrator_silent_animals",
        part_badge: str = "",
        capture_key_frame_path: Optional[Path] = None,
    ) -> Path:
        """Render a 1080x1920 scene clip by streaming RGB frames directly to FFmpeg."""
        w, h = settings.VIDEO_WIDTH, settings.VIDEO_HEIGHT
        total_frames = max(24, int(round(duration_sec * fps)))
        out_mp4_path.parent.mkdir(parents=True, exist_ok=True)
        actor_motions = actor_motions or {}

        bg_img = Image.open(background_path).convert("RGB").resize((w, h), Image.Resampling.BILINEAR)
        speaker_slug = dialogue_lines[0]["speaker"] if dialogue_lines else "narrator"
        silent_animals = (narration_mode == "single_narrator_silent_animals") or (speaker_slug == "narrator")

        amp_env = (
            np.zeros(total_frames, dtype=np.float32)
            if silent_animals
            else (
                get_wav_amplitude_envelope(audio_wav_path, fps=fps, total_frames=total_frames)
                if audio_wav_path and audio_wav_path.exists()
                else np.zeros(total_frames, dtype=np.float32)
            )
        )

        subtitle_text = dialogue_lines[0]["text"] if dialogue_lines else ""
        font = _load_font(40)
        name_font = _load_font(26)

        if silent_animals:
            badge_label = part_badge or "कहानीकार"
        else:
            badge_label = next((c["name"] for c in characters if c["slug"] == speaker_slug), speaker_slug.title()).upper()

        subtitle_chunks = self._split_subtitle_chunks(subtitle_text)
        sub_patches = [
            self._build_subtitle_patch(w, badge_label, chunk, font, name_font)
            for chunk in subtitle_chunks
        ] if subtitle_chunks else []
        sub_y = h - 375
        key_frame_idx = max(1, int(total_frames * 0.58))

        ffmpeg = get_ffmpeg_exe()
        cmd = [
            ffmpeg,
            "-y",
            "-f", "rawvideo",
            "-vcodec", "rawvideo",
            "-s", f"{w}x{h}",
            "-pix_fmt", "rgb24",
            "-r", str(fps),
            "-i", "-",
            "-an",
            "-c:v", "libx264",
            "-preset", "ultrafast",
            "-threads", "2",
            "-pix_fmt", "yuv420p",
            str(out_mp4_path),
        ]
        proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
        assert proc.stdin is not None

        try:
            for frame_idx in range(total_frames):
                t = frame_idx / float(fps)
                progress = frame_idx / float(max(1, total_frames - 1))
                frame = bg_img.copy()
                draw = ImageDraw.Draw(frame, "RGBA")

                # 1. Animated drifting clouds & floating sparkles
                self._draw_ambient_particles(draw, w, h, t)

                # 2. Draw silent expressive characters (eyes, emotions, natural movements)
                n_chars = max(1, len(characters))
                spacing = w // (n_chars + 1)
                for idx, char in enumerate(characters):
                    slug = char["slug"]
                    base_cx = spacing * (idx + 1)
                    base_cy = 1320
                    motion = actor_motions.get(slug, {})
                    cx, cy, head_tilt = self._compute_natural_motion(
                        base_cx=base_cx,
                        base_cy=base_cy,
                        t=t,
                        progress=progress,
                        phase_offset=idx * 1.3,
                        movement=motion.get("movement", "gentle_sway"),
                    )
                    is_speaking = (not silent_animals) and (slug == speaker_slug)
                    mouth_open = float(amp_env[frame_idx]) if is_speaking else 0.0
                    expr = facial_expressions.get(slug, "happy")
                    gaze = motion.get("gaze", "look_partner" if n_chars > 1 else "wide")
                    if gaze == "look_partner":
                        gaze = "look_right" if idx == 0 else "look_left"

                    self._draw_character(
                        draw=draw,
                        char=char,
                        cx=cx,
                        cy=cy,
                        t=t,
                        phase_offset=idx * 1.3,
                        is_speaking=is_speaking,
                        mouth_open=mouth_open,
                        expression=expr,
                        gaze=gaze,
                        cue=motion.get("cue", "none"),
                        head_tilt=head_tilt,
                        movement=motion.get("movement", "gentle_sway"),
                    )

                # Capture clean episode key scene frame (before subtitle overlay) for thumbnail
                if capture_key_frame_path and frame_idx == key_frame_idx:
                    capture_key_frame_path.parent.mkdir(parents=True, exist_ok=True)
                    frame.save(capture_key_frame_path, format="JPEG", quality=92)

                # 3. Paste pre-rendered narrator subtitle card (timed chunk for full readability)
                if sub_patches:
                    chunk_idx = min(len(sub_patches) - 1, int(progress * len(sub_patches)))
                    patch = sub_patches[chunk_idx]
                    frame.paste(patch, (0, sub_y), patch)

                # 4. Single conversion to numpy and optional smooth camera motion
                np_frame = np.array(frame)
                if camera_direction and camera_direction != "none":
                    np_frame = self._apply_camera_motion(np_frame, camera_direction, progress, t)

                proc.stdin.write(np_frame.tobytes())

            proc.stdin.close()
            ret = proc.wait(timeout=180)
            if ret != 0:
                err = proc.stderr.read().decode("utf-8", errors="ignore") if proc.stderr else ""
                raise RuntimeError(f"FFmpeg scene render failed: {err[-400:]}")
        finally:
            if proc.poll() is None:
                proc.kill()

        return out_mp4_path

    @staticmethod
    def _compute_natural_motion(
        base_cx: int,
        base_cy: int,
        t: float,
        progress: float,
        phase_offset: float,
        movement: str,
    ) -> Tuple[int, int, int]:
        """Compute smooth natural x, y body offset and head bob without audio lip-sync."""
        cx = base_cx
        cy = base_cy
        head_dy = 0
        if movement == "walk_in":
            enter = min(1.0, progress / 0.45)
            ease = 1.0 - (1.0 - enter) ** 2
            offset_x = int((1.0 - ease) * (-130 if base_cx < 540 else 130))
            step_bob = int(abs(math.sin(t * 7.5 + phase_offset)) * 18 * (1.0 if enter < 1.0 else 0.3))
            cx += offset_x
            cy -= step_bob
        elif movement == "hop":
            cy -= int(abs(math.sin(t * 4.5 + phase_offset)) * 42)
        elif movement == "celebrate_jump":
            cy -= int(abs(math.sin(t * 6.0 + phase_offset)) * 55)
        elif movement == "bounce_joy":
            cy -= int(abs(math.sin(t * 5.2 + phase_offset)) * 30)
        elif movement == "shiver":
            cx += int(6 * math.sin(t * 24.0 + phase_offset))
            cy -= 4
        elif movement == "nod":
            cy -= int(abs(math.sin(t * 2.8 + phase_offset)) * 8)
            head_dy = int(10 * math.sin(t * 5.5 + phase_offset))
        else:
            cy -= int(abs(math.sin(t * 2.6 + phase_offset)) * 10)
            cx += int(8 * math.sin(t * 1.6 + phase_offset))
        return cx, cy, head_dy

    @staticmethod
    def _draw_ambient_particles(draw: ImageDraw.ImageDraw, w: int, h: int, t: float) -> None:
        # Drifting clouds
        for i in range(3):
            cx = int(((t * (28 + i * 10) + i * 380) % (w + 300)) - 150)
            cy = 240 + i * 110
            draw.ellipse([cx - 110, cy - 35, cx + 110, cy + 45], fill=(255, 255, 255, 190))
            draw.ellipse([cx - 65, cy - 65, cx + 65, cy + 25], fill=(255, 255, 255, 210))

        # Floating golden fireflies / sparkles
        for i in range(8):
            fx = int(120 + (i * 130) + 35 * math.sin(t * 1.4 + i))
            fy = int(850 + (i % 4) * 140 + 40 * math.cos(t * 1.8 + i * 0.7))
            alpha = int(120 + 110 * math.sin(t * 3.5 + i))
            r = 6 + (i % 3) * 3
            draw.ellipse([fx - r, fy - r, fx + r, fy + r], fill=(254, 240, 138, max(30, min(255, alpha))))

    @staticmethod
    def _draw_character(
        draw: ImageDraw.ImageDraw,
        char: Dict[str, Any],
        cx: int,
        cy: int,
        t: float,
        phase_offset: float,
        is_speaking: bool,
        mouth_open: float,
        expression: str,
        gaze: str = "wide",
        cue: str = "none",
        head_tilt: int = 0,
        movement: str = "gentle_sway",
    ) -> None:
        species = char.get("species", "monkey")
        fur = char.get("fur_color_hex", "#8B5A2B")
        sec = char.get("secondary_color_hex", "#F5DEB3")
        cloth = char.get("clothing_color_hex", "#E63946")
        eye = char.get("eye_color_hex", "#2B1B17")

        # Natural expressive movement without audio lip-sync
        excited_arm = expression in ("happy", "excited", "laughing", "amazed") or movement in ("celebrate_jump", "hop", "bounce_joy")
        arm_swing = int(28 * math.sin(t * 5.2 + phase_offset)) if excited_arm else int(10 * math.sin(t * 2.5 + phase_offset))
        arm_raise = -42 if movement in ("celebrate_jump", "bounce_joy") else 0
        tail_wag = int(32 * math.sin(t * 5.0 + phase_offset))
        by = cy

        # Ground shadow
        draw.ellipse([cx - 115, 1320 + 165, cx + 115, 1320 + 205], fill=(0, 0, 0, 70))

        # Tail (species-specific)
        if species in ("monkey", "cat", "fox", "dog"):
            tail_pts = [
                (cx + 70, by + 60),
                (cx + 145, by + 10 + tail_wag),
                (cx + 165, by - 55 + tail_wag),
            ]
            draw.line(tail_pts, fill=fur, width=22)
            if species == "fox":
                draw.ellipse([cx + 145, by - 75 + tail_wag, cx + 185, by - 35 + tail_wag], fill=sec)

        # Legs
        draw.rounded_rectangle([cx - 68, by + 95, cx - 22, by + 175], radius=18, fill=fur)
        draw.rounded_rectangle([cx + 22, by + 95, cx + 68, by + 175], radius=18, fill=fur)

        # Arms (natural expressive wave)
        draw.line([(cx - 75, by - 10), (cx - 130, by + 40 - arm_swing + arm_raise)], fill=fur, width=28)
        draw.line([(cx + 75, by - 10), (cx + 130, by + 40 + arm_swing + arm_raise)], fill=fur, width=28)

        # Torso & Clothing
        draw.rounded_rectangle([cx - 88, by - 45, cx + 88, by + 115], radius=50, fill=cloth)
        draw.ellipse([cx - 52, by - 20, cx + 52, by + 90], fill=sec)

        # Head position (includes natural nod)
        hx, hy = cx, by - 135 + head_tilt

        # Species-specific ears & mane (with expressive ear animation)
        ear_droop = 22 if expression in ("worried", "nervous", "emotional") else 0
        if species == "lion":
            for ang in range(0, 360, 30):
                rad = math.radians(ang + math.sin(t * 2) * 3)
                mx = hx + int(115 * math.cos(rad))
                my = hy + int(115 * math.sin(rad))
                draw.ellipse([mx - 38, my - 38, mx + 38, my + 38], fill=sec)
        if species == "rabbit":
            draw.ellipse([hx - 75, hy - 220 + ear_droop, hx - 25, hy - 70], fill=fur)
            draw.ellipse([hx + 25, hy - 220 + ear_droop, hx + 75, hy - 70], fill=fur)
            draw.ellipse([hx - 63, hy - 200 + ear_droop, hx - 37, hy - 85], fill=sec)
            draw.ellipse([hx + 37, hy - 200 + ear_droop, hx + 63, hy - 85], fill=sec)
        elif species == "elephant":
            ear_flap = int(8 * math.sin(t * 3.5 + phase_offset))
            draw.ellipse([hx - 175 - ear_flap, hy - 85, hx - 65, hy + 85], fill=fur)
            draw.ellipse([hx + 65, hy - 85, hx + 175 + ear_flap, hy + 85], fill=fur)
            draw.ellipse([hx - 155 - ear_flap, hy - 60, hx - 85, hy + 60], fill=sec)
            draw.ellipse([hx + 85, hy - 60, hx + 155 + ear_flap, hy + 60], fill=sec)
        elif species in ("cat", "fox"):
            draw.polygon([(hx - 95, hy - 45), (hx - 60, hy - 145 + ear_droop // 2), (hx - 15, hy - 75)], fill=fur)
            draw.polygon([(hx + 95, hy - 45), (hx + 60, hy - 145 + ear_droop // 2), (hx + 15, hy - 75)], fill=fur)
        else:
            ear_y = hy - 55 if species != "dog" else hy - 15 + ear_droop // 2
            draw.ellipse([hx - 125, ear_y - 40, hx - 55, ear_y + 40], fill=fur)
            draw.ellipse([hx + 55, ear_y - 40, hx + 125, ear_y + 40], fill=fur)
            draw.ellipse([hx - 110, ear_y - 25, hx - 70, ear_y + 25], fill=sec)
            draw.ellipse([hx + 70, ear_y - 25, hx + 110, ear_y + 25], fill=sec)

        # Head base & face mask
        draw.ellipse([hx - 102, hy - 98, hx + 102, hy + 98], fill=fur)
        draw.ellipse([hx - 78, hy - 35, hx + 78, hy + 85], fill=sec)

        # Panda eye patches
        if species == "panda":
            draw.ellipse([hx - 68, hy - 52, hx - 14, hy + 8], fill=sec)
            draw.ellipse([hx + 14, hy - 52, hx + 68, hy + 8], fill=sec)

        # Cute rosy cheeks on happy/warm/laughing emotions
        if expression in ("happy", "warm", "laughing", "emotional", "excited"):
            draw.ellipse([hx - 74, hy + 6, hx - 46, hy + 24], fill=(244, 114, 182, 130))
            draw.ellipse([hx + 46, hy + 6, hx + 74, hy + 24], fill=(244, 114, 182, 130))

        # Expressive animated eyes (blinking, pupil gaze direction, happy squint, teary sheen)
        blink = (t + phase_offset) % 3.1 > 2.96
        if blink:
            draw.line([(hx - 58, hy - 22), (hx - 18, hy - 22)], fill=eye, width=6)
            draw.line([(hx + 18, hy - 22), (hx + 58, hy - 22)], fill=eye, width=6)
        elif gaze == "happy_squint" or expression == "laughing":
            draw.arc([hx - 58, hy - 38, hx - 18, hy - 4], start=195, end=345, fill=eye, width=6)
            draw.arc([hx + 18, hy - 38, hx + 58, hy - 4], start=195, end=345, fill=eye, width=6)
        else:
            eye_r = 25 if (expression in ("surprised", "amazed") or gaze == "wide") else 21
            draw.ellipse([hx - 58, hy - 22 - eye_r, hx - 16, hy - 22 + eye_r], fill="#FFFFFF")
            draw.ellipse([hx + 16, hy - 22 - eye_r, hx + 58, hy - 22 + eye_r], fill="#FFFFFF")

            px_off = -7 if gaze == "look_left" else (7 if gaze == "look_right" else 0)
            py_off = -5 if gaze == "look_up" else 0
            draw.ellipse([hx - 47 + px_off, hy - 34 + py_off, hx - 25 + px_off, hy - 10 + py_off], fill=eye)
            draw.ellipse([hx + 25 + px_off, hy - 34 + py_off, hx + 47 + px_off, hy - 10 + py_off], fill=eye)
            # Crisp catchlights
            draw.ellipse([hx - 42 + px_off, hy - 31 + py_off, hx - 33 + px_off, hy - 22 + py_off], fill="#FFFFFF")
            draw.ellipse([hx + 30 + px_off, hy - 31 + py_off, hx + 39 + px_off, hy - 22 + py_off], fill="#FFFFFF")

            if gaze == "teary" or expression == "emotional":
                # Glistening watery lower eye tear glint
                draw.ellipse([hx - 54, hy - 6, hx - 40, hy + 6], fill=(125, 211, 252, 220))
                draw.ellipse([hx + 40, hy - 6, hx + 54, hy + 6], fill=(125, 211, 252, 220))

        # Expressive eyebrows
        if expression in ("surprised", "amazed"):
            brow_dy = -10
        elif expression in ("worried", "nervous", "emotional"):
            brow_dy = 8
        elif expression == "determined":
            brow_dy = -4
        else:
            brow_dy = 0
        draw.line([(hx - 60, hy - 54 + brow_dy), (hx - 18, hy - 58 - brow_dy // 2)], fill="#1E293B", width=6)
        draw.line([(hx + 18, hy - 58 - brow_dy // 2), (hx + 60, hy - 54 + brow_dy)], fill="#1E293B", width=6)

        # Elephant trunk or cute nose
        if species == "elephant":
            trunk_sway = int(20 * math.sin(t * 3.8 + phase_offset))
            draw.line([(hx, hy + 10), (hx + trunk_sway, hy + 68), (hx + 25 + trunk_sway, hy + 88)], fill=fur, width=26)
        else:
            draw.ellipse([hx - 14, hy + 4, hx + 14, hy + 22], fill="#2B1B17")

        # Silent expressive mouth (or legacy lip-sync only if explicitly requested)
        if is_speaking and mouth_open > 0.12:
            mouth_h = int(6 + mouth_open * 28)
            draw.ellipse([hx - 24, hy + 30, hx + 24, hy + 30 + mouth_h], fill="#7F1D1D", outline="#2B1B17", width=3)
        elif expression in ("surprised", "amazed"):
            draw.ellipse([hx - 14, hy + 30, hx + 14, hy + 56], fill="#7F1D1D", outline="#2B1B17", width=4)
        elif expression in ("worried", "nervous", "emotional"):
            draw.arc([hx - 26, hy + 36, hx + 26, hy + 60], start=195, end=345, fill="#2B1B17", width=5)
        elif expression == "laughing":
            draw.chord([hx - 28, hy + 24, hx + 28, hy + 58], start=0, end=180, fill="#991B1B", outline="#2B1B17", width=4)
        else:
            draw.arc([hx - 28, hy + 22, hx + 28, hy + 56], start=15, end=165, fill="#2B1B17", width=5)

        # Expressive comic/emotional visual cues above character
        cue_y = hy - 145 + int(8 * math.sin(t * 4.0 + phase_offset))
        if cue == "heart":
            draw.ellipse([hx - 18, cue_y, hx, cue_y + 18], fill=(244, 63, 94, 230))
            draw.ellipse([hx, cue_y, hx + 18, cue_y + 18], fill=(244, 63, 94, 230))
            draw.polygon([(hx - 18, cue_y + 11), (hx + 18, cue_y + 11), (hx, cue_y + 30)], fill=(244, 63, 94, 230))
        elif cue == "sweat":
            draw.polygon([(hx + 84, cue_y + 18), (hx + 74, cue_y + 42), (hx + 94, cue_y + 42)], fill=(56, 189, 248, 230))
            draw.ellipse([hx + 74, cue_y + 34, hx + 94, cue_y + 52], fill=(56, 189, 248, 230))
        elif cue == "sparkle":
            draw.polygon([(hx, cue_y - 10), (hx + 6, cue_y + 8), (hx + 24, cue_y + 14), (hx + 6, cue_y + 20), (hx, cue_y + 38), (hx - 6, cue_y + 20), (hx - 24, cue_y + 14), (hx - 6, cue_y + 8)], fill=(250, 204, 21, 240))
        elif cue in ("exclamation", "question"):
            draw.rounded_rectangle([hx - 18, cue_y - 4, hx + 18, cue_y + 34], radius=10, fill=(250, 204, 21, 240), outline=(15, 23, 42, 230), width=3)
            if cue == "exclamation":
                draw.rectangle([hx - 3, cue_y + 3, hx + 3, cue_y + 20], fill=(185, 28, 28, 255))
                draw.ellipse([hx - 4, cue_y + 23, hx + 4, cue_y + 30], fill=(185, 28, 28, 255))
            else:
                draw.arc([hx - 8, cue_y + 2, hx + 8, cue_y + 16], start=180, end=45, fill=(30, 64, 175, 255), width=4)
                draw.ellipse([hx - 4, cue_y + 23, hx + 4, cue_y + 30], fill=(30, 64, 175, 255))
        elif cue == "music":
            draw.ellipse([hx - 12, cue_y + 16, hx + 4, cue_y + 30], fill=(168, 85, 247, 235))
            draw.line([(hx + 2, cue_y + 20), (hx + 2, cue_y - 4), (hx + 18, cue_y + 2)], fill=(168, 85, 247, 235), width=5)

    @staticmethod
    def _apply_camera_motion(
        frame: np.ndarray, camera_direction: str, progress: float, t: float
    ) -> np.ndarray:
        h, w, _ = frame.shape
        zoom = 1.0
        dx, dy = 0.0, 0.0

        if camera_direction == "dynamic_zoom_in":
            zoom = 1.0 + 0.12 * progress
        elif camera_direction == "close_up_reaction":
            zoom = 1.15 + 0.05 * math.sin(progress * math.pi)
            dy = 40.0
        elif camera_direction == "pan_left_to_right":
            zoom = 1.08
            dx = (progress - 0.5) * 70.0
        elif camera_direction == "wide_establishing_tilt":
            zoom = 1.06
            dy = (0.5 - progress) * 55.0
        elif camera_direction == "comedy_shake_punch":
            zoom = 1.10
            dx = 14.0 * math.sin(t * 28.0) * max(0.0, 1.0 - progress * 1.4)
            dy = 10.0 * math.cos(t * 24.0) * max(0.0, 1.0 - progress * 1.4)

        if abs(zoom - 1.0) < 0.001 and abs(dx) < 0.5 and abs(dy) < 0.5:
            return frame

        crop_w = int(w / zoom)
        crop_h = int(h / zoom)
        x1 = int(np.clip((w - crop_w) / 2 + dx, 0, w - crop_w))
        y1 = int(np.clip((h - crop_h) / 2 + dy, 0, h - crop_h))
        cropped = frame[y1 : y1 + crop_h, x1 : x1 + crop_w]
        return cv2.resize(cropped, (w, h), interpolation=cv2.INTER_LINEAR)

    @staticmethod
    def _split_subtitle_chunks(text: str) -> List[str]:
        """Split long Hindi/English narration into balanced 2-chunk subtitle overlays."""
        clean = (text or "").strip()
        if not clean:
            return []
        words = clean.split()
        if len(words) <= 13:
            return [clean]
        mid = len(words) // 2
        # Prefer splitting near punctuation if close to midpoint
        for idx in range(max(4, mid - 4), min(len(words) - 3, mid + 5)):
            if words[idx].endswith(("।", "!", "?", ".", ",")):
                mid = idx + 1
                break
        return [" ".join(words[:mid]).strip(), " ".join(words[mid:]).strip()]

    @staticmethod
    def _build_subtitle_patch(
        w: int,
        badge_label: str,
        text: str,
        font: ImageFont.FreeTypeFont | ImageFont.ImageFont,
        name_font: ImageFont.FreeTypeFont | ImageFont.ImageFont,
    ) -> Image.Image:
        """Pre-render crisp subtitle card patch once per chunk for 10x faster frame compositing."""
        patch_h = 310
        patch = Image.new("RGBA", (w, patch_h), (0, 0, 0, 0))
        draw = ImageDraw.Draw(patch, "RGBA")

        words = text.split()
        lines: List[str] = []
        cur = ""
        for word in words:
            test = f"{cur} {word}".strip()
            if len(test) <= 34:
                cur = test
            else:
                lines.append(cur)
                cur = word
        if cur:
            lines.append(cur)
        lines = lines[:3]

        box_h = 84 + len(lines) * 52
        box_y1 = 36
        box_y2 = box_y1 + box_h
        draw.rounded_rectangle([56, box_y1, w - 56, box_y2], radius=28, fill=(15, 23, 42, 210), outline=(250, 204, 21, 235), width=4)
        draw.rounded_rectangle([84, box_y1 - 24, 340, box_y1 + 22], radius=16, fill=(234, 88, 12, 255))
        draw.text((108, box_y1 - 16), badge_label, fill=(255, 255, 255, 255), font=name_font)

        for i, line in enumerate(lines):
            draw.text((90, box_y1 + 36 + i * 52), line, fill=(248, 250, 252, 255), font=font)
        return patch

    @staticmethod
    def _draw_subtitle_card(
        draw: ImageDraw.ImageDraw,
        w: int,
        h: int,
        speaker_name: str,
        text: str,
        font: ImageFont.FreeTypeFont | ImageFont.ImageFont,
        name_font: ImageFont.FreeTypeFont | ImageFont.ImageFont,
    ) -> None:
        words = text.split()
        lines: List[str] = []
        cur = ""
        for word in words:
            test = f"{cur} {word}".strip()
            if len(test) <= 34:
                cur = test
            else:
                lines.append(cur)
                cur = word
        if cur:
            lines.append(cur)
        lines = lines[:3]

        box_h = 90 + len(lines) * 48
        box_y1 = h - 380
        box_y2 = box_y1 + box_h
        draw.rounded_rectangle([64, box_y1, w - 64, box_y2], radius=28, fill=(15, 23, 42, 205), outline=(250, 204, 21, 230), width=4)
        draw.rounded_rectangle([90, box_y1 - 24, 320, box_y1 + 22], radius=16, fill=(234, 88, 12, 255))
        draw.text((112, box_y1 - 16), speaker_name.upper(), fill=(255, 255, 255, 255), font=name_font)

        for i, line in enumerate(lines):
            draw.text((96, box_y1 + 42 + i * 48), line, fill=(248, 250, 252, 255), font=font)

    @staticmethod
    def generate_blender_script(scene_data: Dict[str, Any], out_py_path: Path, out_mp4_path: Path) -> Path:
        """Generate a valid Blender 3D Python script when Blender CLI is installed."""
        script = f'''import bpy
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.render.resolution_x = {settings.VIDEO_WIDTH}
scene.render.resolution_y = {settings.VIDEO_HEIGHT}
scene.render.fps = {settings.VIDEO_FPS}
scene.frame_end = {int(scene_data.get("duration_sec", 8.0) * settings.VIDEO_FPS)}
bpy.ops.object.light_add(type='SUN', location=(4, -4, 8))
bpy.ops.object.camera_add(location=(0, -8, 2.2), rotation=(1.45, 0, 0))
scene.camera = bpy.context.object
bpy.ops.mesh.primitive_uv_sphere_add(radius=1.0, location=(0, 0, 1.5))
head = bpy.context.object
head.keyframe_insert(data_path="location", frame=1)
head.location.z = 2.0
head.keyframe_insert(data_path="location", frame=scene.frame_end // 2)
scene.render.filepath = "{str(out_mp4_path)}"
scene.render.image_settings.file_format = 'FFMPEG'
scene.render.ffmpeg.format = 'MPEG4'
bpy.ops.render.render(animation=True)
'''
        out_py_path.write_text(script, encoding="utf-8")
        return out_py_path
