"""Automatic Thumbnail & YouTube SEO Metadata Generator."""

from __future__ import annotations

import json
import random
from pathlib import Path
from typing import Any, Dict, List

from PIL import Image, ImageDraw, ImageFont
from sqlalchemy.orm import Session

from backend.character_manager import CharacterManager
from backend.config import settings
from backend.database import Character, Story, Video


def _load_bold_font(size: int, weight_name: str = "Bold") -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    bundled = settings.assets_dir / "fonts" / "NotoSansDevanagari-Bold.ttf"
    for path in (
        str(bundled),
        "/System/Library/Fonts/Kohinoor.ttc",
        "/usr/share/fonts/truetype/noto/NotoSansDevanagari-Bold.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/System/Library/Fonts/Supplemental/Arial Rounded Bold.ttf",
        "/System/Library/Fonts/Helvetica.ttc",
    ):
        if Path(path).exists():
            try:
                f = ImageFont.truetype(path, size=size)
                try:
                    f.set_variation_by_name(weight_name)
                except Exception:
                    try:
                        f.set_variation_by_axes([800 if weight_name == "ExtraBold" else 700, 100])
                    except Exception:
                        pass
                return f
            except Exception:
                continue
    return ImageFont.load_default()


class ThumbnailGenerator:
    """Creates consistent series-themed thumbnails from each episode's key scene + YouTube SEO metadata."""

    def __init__(self, db: Session):
        self.db = db

    def generate_thumbnail_and_seo(self, story: Story, video: Video) -> Video:
        thumb_path = settings.generated_dir / "thumbnails" / f"story_{story.id}_thumb.jpg"
        scene_frame_path = settings.generated_dir / "thumbnails" / f"story_{story.id}_scene_frame.jpg"
        self._render_thumbnail(story, thumb_path, scene_frame_path if scene_frame_path.exists() else None)
        if scene_frame_path.exists():
            video.key_scene_frame_path = str(scene_frame_path)

        char_slugs = json.loads(story.characters_used_json or "[]")
        chars = self.db.query(Character).filter(Character.slug.in_(char_slugs)).all()
        char_names = [c.name for c in chars] or ["Momo"]

        part_num = int(getattr(story, "part_number", 1) or 1)
        total_parts = int(getattr(story, "total_parts", 1) or 1)
        ep_title_hi = story.title_hi or story.title
        series_name = story.series_name or ep_title_hi

        if total_parts > 1:
            seo_title = f"{series_name} | Part {part_num}: {ep_title_hi} 🐾 #Shorts"[:98]
            part_line = f"Part {part_num} of {total_parts} — Series: {series_name}\n"
        else:
            base_title = story.title if story.language != "hi" or not story.title_hi else f"{story.title_hi} | {story.title}"
            seo_title = f"{base_title} 🐒✨ #Shorts"[:98]
            part_line = f"{story.series_name} (Episode {story.episode_number})\n"

        hashtags = ["#Shorts", "#HindiKahaniya", "#AnimalStories", "#KidsStories", f"#{char_names[0]}"]
        if story.language == "hi" and "#MoralStories" not in hashtags:
            hashtags.append("#MoralStories")

        moral_block = f"\n{story.moral_hi}\n" if getattr(story, "moral_hi", "") else ""
        description = (
            f"{story.opening_hook}\n\n"
            f"{part_line}"
            f"{moral_block}"
            f"Characters: {', '.join(char_names)}\n"
            f"Theme: {story.theme}\n\n"
            f"Agle part ke liye subscribe karein! {' '.join(hashtags)}"
        )

        tags = [
            "hindi animal stories",
            "hindi kahaniya for kids",
            "youtube shorts",
            "moral stories in hindi",
            story.category.replace("_", " "),
            *[c.name.lower() for c in chars],
            *[f"{c.species} story" for c in chars],
        ]

        video.thumbnail_path = str(thumb_path)
        video.title = seo_title
        video.description = description
        video.hashtags_json = json.dumps(hashtags)
        video.tags_json = json.dumps(tags)
        video.category_id = "1"  # Film & Animation
        video.made_for_kids = settings.MADE_FOR_KIDS
        self.db.commit()
        self.db.refresh(video)
        return video

    def _render_thumbnail(
        self,
        story: Story,
        out_path: Path,
        scene_frame_path: Path | None = None,
    ) -> None:
        """Render 1280x720 thumbnail using the episode's key scene + consistent series frame."""
        w, h = 1280, 720
        palettes = [
            ((30, 58, 138), (37, 99, 235), (250, 204, 21), (220, 38, 38)),
            ((124, 45, 18), (234, 88, 12), (254, 240, 138), (22, 163, 74)),
            ((6, 78, 59), (16, 185, 129), (253, 224, 71), (234, 88, 12)),
            ((88, 28, 135), (147, 51, 234), (251, 191, 36), (225, 29, 72)),
            ((15, 23, 42), (30, 64, 175), (56, 189, 248), (245, 158, 11)),
            ((136, 19, 55), (225, 29, 72), (253, 224, 71), (37, 99, 235)),
        ]
        # Deterministic palette per series so design stays consistent across Parts 1..10
        if getattr(story, "series", None) is not None:
            pal_idx = int(getattr(story.series, "design_palette_idx", 0) or 0)
        elif getattr(story, "series_id", None):
            pal_idx = int(story.series_id) - 1
        else:
            pal_idx = int(story.id)
        top, bot, accent, badge_col = palettes[pal_idx % len(palettes)]

        img = Image.new("RGB", (w, h))
        draw = ImageDraw.Draw(img, "RGBA")
        for y in range(h):
            r_ratio = y / float(h)
            col = tuple(int(top[i] * (1 - r_ratio) + bot[i] * r_ratio) for i in range(3))
            draw.line([(0, y), (w, y)], fill=col)

        # Right side hero panel: Actual captured important scene from THIS episode
        hero_box = (660, 118, 1244, 682)
        hero_w = hero_box[2] - hero_box[0]
        hero_h = hero_box[3] - hero_box[1]
        if scene_frame_path and scene_frame_path.exists():
            sc_img = Image.open(scene_frame_path).convert("RGB")
            sw, sh = sc_img.size
            # Focus crop on the characters + background action band
            crop_box = (0, int(sh * 0.24), sw, int(sh * 0.86))
            sc_crop = sc_img.crop(crop_box).resize((hero_w, hero_h), Image.Resampling.LANCZOS)
            # Rounded mask for consistent framed scene card
            mask = Image.new("L", (hero_w, hero_h), 0)
            mdraw = ImageDraw.Draw(mask)
            mdraw.rounded_rectangle([0, 0, hero_w, hero_h], radius=28, fill=255)
            img.paste(sc_crop, (hero_box[0], hero_box[1]), mask)
            draw = ImageDraw.Draw(img, "RGBA")
            draw.rounded_rectangle(hero_box, radius=28, outline=accent, width=6)
        else:
            # Fallback to character portrait if standalone test without frame capture
            draw.rounded_rectangle(hero_box, radius=28, fill=(255, 255, 255, 40), outline=accent, width=6)
            char_slugs = json.loads(story.characters_used_json or "[]")
            chars = self.db.query(Character).filter(Character.slug.in_(char_slugs)).all()
            if chars:
                ref = Path(chars[0].reference_artwork_path)
                if ref.exists():
                    char_img = Image.open(ref).convert("RGBA").resize((460, 460), Image.Resampling.LANCZOS)
                    img.paste(char_img, (720, 165), char_img)
                    draw = ImageDraw.Draw(img, "RGBA")

        # Consistent outer frame border across the series
        draw.rounded_rectangle([14, 14, w - 14, h - 14], radius=30, outline=accent, width=6)

        series_font = _load_bold_font(34, "Bold")
        part_font = _load_bold_font(44, "ExtraBold")
        title_font = _load_bold_font(68, "ExtraBold")
        hook_font = _load_bold_font(30, "SemiBold")
        sub_font = _load_bold_font(30, "Bold")

        # Top consistent Series Name bar
        series_label = (story.series_name or "नन्हे दोस्तों की कहानियाँ").strip()
        draw.rounded_rectangle([38, 34, 930, 102], radius=20, fill=(15, 23, 42, 235), outline=accent, width=3)
        draw.text((64, 46), series_label[:34], fill=(255, 255, 255, 255), font=series_font)

        # Prominent top-right Part 1..Part 10 badge (consistent position in every part)
        part_num = int(getattr(story, "part_number", 1) or 1)
        total_parts = int(getattr(story, "total_parts", 1) or 1)
        part_text = f"PART {part_num}" if total_parts > 1 else f"EP #{story.episode_number}"
        draw.rounded_rectangle([950, 30, 1244, 104], radius=22, fill=badge_col, outline=(255, 255, 255, 255), width=4)
        bbox = draw.textbbox((0, 0), part_text, font=part_font)
        tw = bbox[2] - bbox[0]
        draw.text((950 + (294 - tw) // 2, 42), part_text, fill=(255, 255, 255, 255), font=part_font)

        # Episode Title on left side with bold outline
        ep_title = (story.title_hi or story.title or "").strip()
        words = ep_title.split()
        lines: List[str] = []
        cur = ""
        for word in words:
            if len(f"{cur} {word}".strip()) <= 14:
                cur = f"{cur} {word}".strip()
            else:
                lines.append(cur)
                cur = word
        if cur:
            lines.append(cur)

        y_pos = 170
        for line in lines[:3]:
            draw.text(
                (48, y_pos),
                line,
                fill=(255, 255, 255, 255),
                font=title_font,
                stroke_width=4,
                stroke_fill=(15, 23, 42, 255),
            )
            y_pos += 88

        # Short hook preview line in warm accent box so left side feels rich & balanced
        hook_words = (story.opening_hook or "").split()[:12]
        hook_lines: List[str] = []
        hcur = ""
        for hw in hook_words:
            if len(f"{hcur} {hw}".strip()) <= 26:
                hcur = f"{hcur} {hw}".strip()
            else:
                hook_lines.append(hcur)
                hcur = hw
        if hcur:
            hook_lines.append(hcur)
        hook_y = max(365, y_pos + 24)
        if hook_lines:
            draw.rounded_rectangle([46, hook_y - 14, 625, hook_y + 106], radius=20, fill=(15, 23, 42, 165), outline=(255, 255, 255, 80), width=2)
            for idx, hl in enumerate(hook_lines[:2]):
                draw.text((66, hook_y + idx * 44), hl, fill=(241, 245, 249, 245), font=hook_font)

        # Consistent bottom tag pill
        if total_parts > 1:
            footer_text = f"PART {part_num} / {total_parts} • आगे क्या हुआ?" if part_num < total_parts else f"PART {part_num} / {total_parts} • पूरी सीख!"
        else:
            footer_text = "कहानी का मज़ेदार मोड़!"
        draw.rounded_rectangle([46, 594, 625, 676], radius=22, fill=(15, 23, 42, 235), outline=accent, width=4)
        draw.text((74, 616), footer_text, fill=accent, font=sub_font)

        out_path.parent.mkdir(parents=True, exist_ok=True)
        img.save(out_path, format="JPEG", quality=92)
