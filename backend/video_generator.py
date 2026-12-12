"""Provider-independent Video Generation Orchestrator with Zero-Budget Fallback."""

from __future__ import annotations

import json
import logging
import shutil
import subprocess
from pathlib import Path
from typing import Any, Dict, List

from sqlalchemy.orm import Session

from backend.animation_engine import AnimationEngine
from backend.character_manager import CharacterManager
from backend.config import settings
from backend.cost_manager import CostManager
from backend.database import Character, Scene, Story
from backend.image_generator import ImageGenerator
from backend.voice_generator import VoiceGenerator, get_wav_duration

logger = logging.getLogger(__name__)


class VideoGenerator:
    """Generates scene-by-scene animated clips using strictly free providers."""

    def __init__(self, db: Session):
        self.db = db
        self.cost_manager = CostManager(db)
        self.image_gen = ImageGenerator(db)
        self.voice_gen = VoiceGenerator(db)
        self.anim_engine = AnimationEngine()

    def select_video_provider(self) -> str:
        """Select the highest-quality free video provider without ever switching to paid."""
        # 1. Paid video APIs (e.g., Veo) are strictly blocked in zero-budget mode
        if self.cost_manager.can_use_provider("gemini_veo_paid")[0]:
            return "gemini_veo_paid"

        # 2. Blender 3D if installed locally
        if shutil.which(settings.BLENDER_BIN) and self.cost_manager.can_use_provider("blender_3d")[0]:
            return "blender_3d"

        # 3. Guaranteed local 2.5D Procedural Canvas Animation Engine
        return "procedural_2d_canvas"

    def render_story_scenes(
        self,
        story: Story,
        progress_callback: Any = None,
    ) -> str:
        """Generate voiceovers and animated clips for every scene in a story."""
        provider = self.select_video_provider()
        char_map = {
            c.slug: CharacterManager.serialize(c)
            for c in self.db.query(Character).all()
        }

        scenes = (
            self.db.query(Scene)
            .filter(Scene.story_id == story.id)
            .order_by(Scene.scene_index.asc())
            .all()
        )
        story.status = "rendering"
        self.db.commit()

        total = len(scenes)
        for idx, scene in enumerate(scenes, start=1):
            if progress_callback:
                progress_callback(f"rendering_scene_{idx}_of_{total}")
            self.render_single_scene(story, scene, char_map, provider)

        story.status = "rendered"
        self.db.commit()
        return provider

    def render_single_scene(
        self,
        story: Story,
        scene: Scene,
        char_map: Dict[str, Dict[str, Any]] | None = None,
        provider: str | None = None,
    ) -> Scene:
        """Render or regenerate a single scene clip + dialogue WAV."""
        provider = provider or self.select_video_provider()
        if char_map is None:
            char_map = {
                c.slug: CharacterManager.serialize(c)
                for c in self.db.query(Character).all()
            }

        try:
            dialogue_lines = json.loads(scene.dialogue_json or "[]")
            char_slugs = json.loads(scene.characters_json or "[]")
            expressions = json.loads(scene.facial_expressions_json or "{}")
            actor_motions = json.loads(getattr(scene, "actor_motions_json", "{}") or "{}")
            scene_chars = [char_map[s] for s in char_slugs if s in char_map]
            if not scene_chars and char_map:
                scene_chars = [next(iter(char_map.values()))]

            narration_mode = getattr(story, "narration_mode", "single_narrator_silent_animals") or "single_narrator_silent_animals"

            # 1. Generate single consistent narrator (or character) voice WAV
            audio_path = settings.generated_dir / "audio" / f"story_{story.id}_scene_{scene.scene_index}.wav"
            if dialogue_lines:
                line = dialogue_lines[0]
                is_narrator = (narration_mode == "single_narrator_silent_animals") or (line.get("speaker") == "narrator")
                if is_narrator:
                    voice_profile = VoiceGenerator.NARRATOR_VOICE_PROFILE
                else:
                    speaker = char_map.get(line.get("speaker", ""), scene_chars[0])
                    voice_profile = speaker.get("voice_profile", {})
                self.voice_gen.synthesize_line(
                    text=line["text"],
                    out_wav_path=audio_path,
                    voice_profile=voice_profile,
                    language=story.language,
                )
                wav_dur = get_wav_duration(audio_path)
                # Ensure scene comfortably holds spoken narration while targeting ~55-60s episode total
                target_dur = round(wav_dur + 0.35, 2)
                scene.duration_sec = min(12.2, max(float(scene.duration_sec), target_dur))
            else:
                audio_path = Path("")

            # 2. Generate or load scene background
            bg_path = self.image_gen.get_or_create_background(scene.environment, scene.visual_prompt)

            # 3. Capture clean key-scene frame if this scene is the thumbnail hero scene
            key_idx = int(getattr(story, "key_scene_index", 3) or 3)
            capture_path: Path | None = None
            if scene.scene_index == key_idx:
                capture_path = settings.generated_dir / "thumbnails" / f"story_{story.id}_scene_frame.jpg"

            part_badge = (
                f"Part {story.part_number}/{story.total_parts}"
                if getattr(story, "total_parts", 1) > 1
                else ("कहानीकार" if story.language == "hi" else "NARRATOR")
            )

            # 4. Render animated video clip
            clip_path = settings.generated_dir / "scenes" / f"story_{story.id}_scene_{scene.scene_index}.mp4"

            rendered_with_blender = False
            if provider == "blender_3d":
                py_path = clip_path.with_suffix(".blender.py")
                self.anim_engine.generate_blender_script(
                    {"duration_sec": scene.duration_sec}, py_path, clip_path
                )
                try:
                    subprocess.run(
                        [settings.BLENDER_BIN, "-b", "-P", str(py_path)],
                        capture_output=True,
                        timeout=180,
                        check=True,
                    )
                    rendered_with_blender = clip_path.exists()
                    self.cost_manager.record_usage("blender_3d", "render_scene", 1)
                except Exception as exc:
                    logger.warning("Blender render failed, falling back to 2.5D canvas: %s", exc)

            if not rendered_with_blender:
                self.anim_engine.render_scene_video(
                    out_mp4_path=clip_path,
                    background_path=bg_path,
                    characters=scene_chars,
                    duration_sec=scene.duration_sec,
                    camera_direction=scene.camera_direction,
                    dialogue_lines=dialogue_lines,
                    facial_expressions=expressions,
                    audio_wav_path=audio_path if audio_path and audio_path.exists() else None,
                    fps=settings.VIDEO_FPS,
                    actor_motions=actor_motions,
                    narration_mode=narration_mode,
                    part_badge=part_badge,
                    capture_key_frame_path=capture_path,
                )
                self.cost_manager.record_usage("procedural_2d_canvas", "render_scene", 1)

            scene.audio_clip_path = str(audio_path) if audio_path else ""
            scene.video_clip_path = str(clip_path)
            scene.status = "rendered"
            scene.error_message = ""
            self.db.commit()
            return scene
        except Exception as exc:
            scene.status = "failed"
            scene.error_message = str(exc)
            self.db.commit()
            raise
