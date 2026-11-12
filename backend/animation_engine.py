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
    candidates = [
        "/System/Library/Fonts/Supplemental/Arial Rounded Bold.ttf",
        "/System/Library/Fonts/Helvetica.ttc",
        "/System/Library/Fonts/Supplemental/Arial.ttf",
    ]
    for path in candidates:
        if Path(path).exists():
            try:
                return ImageFont.truetype(path, size=size)
            except Exception:
                continue
    return ImageFont.load_default()


class AnimationEngine:
    """Renders articulated cartoon animal characters, parallax props, camera motion, and lip-sync."""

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
        fps: int = 24,
    ) -> Path:
        """Render a 1080x1920 scene clip by streaming RGB frames directly to FFmpeg."""
        w, h = settings.VIDEO_WIDTH, settings.VIDEO_HEIGHT
        total_frames = max(24, int(round(duration_sec * fps)))
        out_mp4_path.parent.mkdir(parents=True, exist_ok=True)

        bg_img = Image.open(background_path).convert("RGB").resize((w, h), Image.Resampling.BILINEAR)
        amp_env = (
            get_wav_amplitude_envelope(audio_wav_path, fps=fps, total_frames=total_frames)
            if audio_wav_path and audio_wav_path.exists()
            else np.zeros(total_frames, dtype=np.float32)
        )

        speaker_slug = dialogue_lines[0]["speaker"] if dialogue_lines else (characters[0]["slug"] if characters else "")
        subtitle_text = dialogue_lines[0]["text"] if dialogue_lines else ""
        font = _load_font(40)
        name_font = _load_font(28)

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

                # 2. Draw articulated characters
                n_chars = max(1, len(characters))
                spacing = w // (n_chars + 1)
                for idx, char in enumerate(characters):
                    cx = spacing * (idx + 1)
                    cy = 1320
                    is_speaking = char["slug"] == speaker_slug
                    mouth_open = float(amp_env[frame_idx]) if is_speaking else 0.0
                    expr = facial_expressions.get(char["slug"], "happy")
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
                    )

                # 3. Apply smooth camera movement (zoom / pan / comedy shake)
                np_frame = np.array(frame)
                np_frame = self._apply_camera_motion(np_frame, camera_direction, progress, t)

                # 4. Overlay crisp readable subtitle card (drawn after camera so text stays sharp)
                if subtitle_text:
                    pil_out = Image.fromarray(np_frame)
                    d2 = ImageDraw.Draw(pil_out, "RGBA")
                    speaker_name = next((c["name"] for c in characters if c["slug"] == speaker_slug), speaker_slug.title())
                    self._draw_subtitle_card(d2, w, h, speaker_name, subtitle_text, font, name_font)
                    np_frame = np.array(pil_out)

                proc.stdin.write(np_frame.tobytes())

            proc.stdin.close()
            ret = proc.wait(timeout=120)
            if ret != 0:
                err = proc.stderr.read().decode("utf-8", errors="ignore") if proc.stderr else ""
                raise RuntimeError(f"FFmpeg scene render failed: {err[-400:]}")
        finally:
            if proc.poll() is None:
                proc.kill()

        return out_mp4_path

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
    ) -> None:
        species = char.get("species", "monkey")
        fur = char.get("fur_color_hex", "#8B5A2B")
        sec = char.get("secondary_color_hex", "#F5DEB3")
        cloth = char.get("clothing_color_hex", "#E63946")
        eye = char.get("eye_color_hex", "#2B1B17")

        # Bounce & squash-stretch
        bounce_speed = 6.5 if is_speaking else 3.2
        bounce_amp = 18 if is_speaking else 8
        by = int(cy - abs(math.sin(t * bounce_speed + phase_offset)) * bounce_amp)
        arm_swing = int(22 * math.sin(t * 6.0 + phase_offset)) if is_speaking else int(8 * math.sin(t * 2.5 + phase_offset))
        tail_wag = int(28 * math.sin(t * 5.0 + phase_offset))

        # Ground shadow
        draw.ellipse([cx - 115, cy + 165, cx + 115, cy + 205], fill=(0, 0, 0, 75))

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

        # Arms (animated wave)
        draw.line([(cx - 75, by - 10), (cx - 125, by + 45 - arm_swing)], fill=fur, width=28)
        draw.line([(cx + 75, by - 10), (cx + 125, by + 45 + arm_swing)], fill=fur, width=28)

        # Torso & Clothing
        draw.rounded_rectangle([cx - 88, by - 45, cx + 88, by + 115], radius=50, fill=cloth)
        draw.ellipse([cx - 52, by - 20, cx + 52, by + 90], fill=sec)

        # Head position
        hx, hy = cx, by - 135

        # Species-specific ears & mane
        if species == "lion":
            # Fluffy spiky mane
            for ang in range(0, 360, 30):
                rad = math.radians(ang + math.sin(t * 2) * 3)
                mx = hx + int(115 * math.cos(rad))
                my = hy + int(115 * math.sin(rad))
                draw.ellipse([mx - 38, my - 38, mx + 38, my + 38], fill=sec)
        if species == "rabbit":
            draw.ellipse([hx - 75, hy - 220, hx - 25, hy - 70], fill=fur)
            draw.ellipse([hx + 25, hy - 220, hx + 75, hy - 70], fill=fur)
            draw.ellipse([hx - 63, hy - 200, hx - 37, hy - 85], fill=sec)
            draw.ellipse([hx + 37, hy - 200, hx + 63, hy - 85], fill=sec)
        elif species == "elephant":
            draw.ellipse([hx - 175, hy - 85, hx - 65, hy + 85], fill=fur)
            draw.ellipse([hx + 65, hy - 85, hx + 175, hy + 85], fill=fur)
            draw.ellipse([hx - 155, hy - 60, hx - 85, hy + 60], fill=sec)
            draw.ellipse([hx + 85, hy - 60, hx + 155, hy + 60], fill=sec)
        elif species in ("cat", "fox"):
            draw.polygon([(hx - 95, hy - 45), (hx - 60, hy - 145), (hx - 15, hy - 75)], fill=fur)
            draw.polygon([(hx + 95, hy - 45), (hx + 60, hy - 145), (hx + 15, hy - 75)], fill=fur)
        else:
            # Round ears (monkey, bear, panda, dog, deer, lion)
            ear_y = hy - 55 if species != "dog" else hy - 15
            draw.ellipse([hx - 125, ear_y - 40, hx - 55, ear_y + 40], fill=fur)
            draw.ellipse([hx + 55, ear_y - 40, hx + 125, ear_y + 40], fill=fur)
            draw.ellipse([hx - 110, ear_y - 25, hx - 70, ear_y + 25], fill=sec)
            draw.ellipse([hx + 70, ear_y - 25, hx + 110, ear_y + 25], fill=sec)

        # Head base
        draw.ellipse([hx - 102, hy - 98, hx + 102, hy + 98], fill=fur)
        # Face mask
        draw.ellipse([hx - 78, hy - 35, hx + 78, hy + 85], fill=sec)

        # Panda eye patches
        if species == "panda":
            draw.ellipse([hx - 68, hy - 52, hx - 14, hy + 8], fill=sec)
            draw.ellipse([hx + 14, hy - 52, hx + 68, hy + 8], fill=sec)

        # Blinking eyes every ~3.2s
        blink = (t + phase_offset) % 3.2 > 3.06
        if blink:
            draw.line([(hx - 58, hy - 22), (hx - 18, hy - 22)], fill=eye, width=6)
            draw.line([(hx + 18, hy - 22), (hx + 58, hy - 22)], fill=eye, width=6)
        else:
            eye_r = 24 if expression in ("surprised", "amazed") else 20
            draw.ellipse([hx - 58, hy - 22 - eye_r, hx - 16, hy - 22 + eye_r], fill="#FFFFFF")
            draw.ellipse([hx + 16, hy - 22 - eye_r, hx + 58, hy - 22 + eye_r], fill="#FFFFFF")
            draw.ellipse([hx - 47, hy - 34, hx - 25, hy - 10], fill=eye)
            draw.ellipse([hx + 25, hy - 34, hx + 47, hy - 10], fill=eye)
            draw.ellipse([hx - 41, hy - 30, hx - 33, hy - 22], fill="#FFFFFF")
            draw.ellipse([hx + 31, hy - 30, hx + 39, hy - 22], fill="#FFFFFF")

        # Expressive eyebrows
        brow_dy = -10 if expression in ("surprised", "amazed") else (8 if expression == "worried" else 0)
        draw.line([(hx - 60, hy - 54 + brow_dy), (hx - 18, hy - 58 - brow_dy // 2)], fill="#1E293B", width=6)
        draw.line([(hx + 18, hy - 58 - brow_dy // 2), (hx + 60, hy - 54 + brow_dy)], fill="#1E293B", width=6)

        # Elephant trunk or standard cute nose
        if species == "elephant":
            trunk_sway = int(18 * math.sin(t * 4.0 + phase_offset))
            draw.line([(hx, hy + 10), (hx + trunk_sway, hy + 68), (hx + 25 + trunk_sway, hy + 88)], fill=fur, width=26)
        else:
            draw.ellipse([hx - 14, hy + 4, hx + 14, hy + 22], fill="#2B1B17")

        # Lip-synced mouth
        mouth_h = int(6 + mouth_open * 28)
        if mouth_open > 0.12:
            draw.ellipse([hx - 24, hy + 30, hx + 24, hy + 30 + mouth_h], fill="#7F1D1D", outline="#2B1B17", width=3)
        elif expression in ("worried", "nervous"):
            draw.arc([hx - 26, hy + 35, hx + 26, hy + 58], start=195, end=345, fill="#2B1B17", width=5)
        else:
            draw.arc([hx - 28, hy + 22, hx + 28, hy + 56], start=15, end=165, fill="#2B1B17", width=5)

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
    def _draw_subtitle_card(
        draw: ImageDraw.ImageDraw,
        w: int,
        h: int,
        speaker_name: str,
        text: str,
        font: ImageFont.FreeTypeFont | ImageFont.ImageFont,
        name_font: ImageFont.FreeTypeFont | ImageFont.ImageFont,
    ) -> None:
        # Word-wrap cleanly for 1080px width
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
