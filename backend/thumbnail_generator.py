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


def _load_bold_font(size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    for path in (
        "/System/Library/Fonts/Supplemental/Arial Rounded Bold.ttf",
        "/System/Library/Fonts/Helvetica.ttc",
    ):
        if Path(path).exists():
            try:
                return ImageFont.truetype(path, size=size)
            except Exception:
                continue
    return ImageFont.load_default()


class ThumbnailGenerator:
    """Creates unique expressive thumbnails and YouTube SEO metadata."""

    def __init__(self, db: Session):
        self.db = db

    def generate_thumbnail_and_seo(self, story: Story, video: Video) -> Video:
        thumb_path = settings.generated_dir / "thumbnails" / f"story_{story.id}_thumb.jpg"
        self._render_thumbnail(story, thumb_path)

        char_slugs = json.loads(story.characters_used_json or "[]")
        chars = self.db.query(Character).filter(Character.slug.in_(char_slugs)).all()
        char_names = [c.name for c in chars] or ["Momo"]

        # Catchy, honest, non-clickbait title
        base_title = story.title if story.language != "hi" or not story.title_hi else f"{story.title_hi} | {story.title}"
        seo_title = f"{base_title} 🐒✨ #Shorts"[:98]

        hashtags = ["#Shorts", "#AnimalStories", "#AnimatedStories", "#CuteAnimals", f"#{char_names[0]}"]
        if story.language == "hi":
            hashtags.append("#HindiKahaniya")

        description = (
            f"{story.opening_hook}\n\n"
            f"Join {', '.join(char_names)} in '{story.title}' — an original animated tale from {story.series_name} (Episode {story.episode_number})!\n\n"
            f"Theme: {story.theme}\n"
            f"Which character made you smile the most? Comment below!\n\n"
            f"{' '.join(hashtags)}"
        )

        tags = [
            "animated animal stories",
            "youtube shorts",
            "baby monkey cartoon",
            "animal friendship story",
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

    def _render_thumbnail(self, story: Story, out_path: Path) -> None:
        # 1280x720 high-contrast YouTube thumbnail
        w, h = 1280, 720
        palettes = [
            ((30, 58, 138), (56, 189, 248), (250, 204, 21)),
            ((124, 45, 18), (251, 146, 60), (254, 240, 138)),
            ((6, 78, 59), (52, 211, 153), (253, 224, 71)),
            ((88, 28, 135), (192, 132, 252), (251, 191, 36)),
        ]
        top, bot, accent = palettes[story.id % len(palettes)]

        img = Image.new("RGB", (w, h))
        draw = ImageDraw.Draw(img, "RGBA")
        for y in range(h):
            r_ratio = y / float(h)
            col = tuple(int(top[i] * (1 - r_ratio) + bot[i] * r_ratio) for i in range(3))
            draw.line([(0, y), (w, y)], fill=col)

        # Radial burst behind characters
        draw.ellipse([660, 40, 1240, 620], fill=(255, 255, 255, 55))
        draw.ellipse([730, 110, 1170, 550], fill=(accent[0], accent[1], accent[2], 95))

        # Paste character reference portrait(s) cleanly on the right
        char_slugs = json.loads(story.characters_used_json or "[]")
        chars = self.db.query(Character).filter(Character.slug.in_(char_slugs)).all()
        if chars:
            ref = Path(chars[0].reference_artwork_path)
            if ref.exists():
                char_img = Image.open(ref).convert("RGBA").resize((460, 460), Image.Resampling.LANCZOS)
                img.paste(char_img, (740, 130), char_img)

        # Left side bold typography card
        draw.rounded_rectangle([48, 56, 690, 128], radius=24, fill=(220, 38, 38, 245))
        badge_font = _load_bold_font(34)
        title_font = _load_bold_font(62)
        sub_font = _load_bold_font(34)

        draw.text((76, 72), f"EP #{story.episode_number} • {story.category.replace('_', ' ').upper()}", fill=(255, 255, 255, 255), font=badge_font)

        # Wrap title
        words = story.title.split()
        lines: List[str] = []
        cur = ""
        for word in words:
            if len(f"{cur} {word}".strip()) <= 16:
                cur = f"{cur} {word}".strip()
            else:
                lines.append(cur)
                cur = word
        if cur:
            lines.append(cur)

        y_pos = 185
        for line in lines[:3]:
            # Drop shadow + crisp white text
            draw.text((58, y_pos + 5), line, fill=(15, 23, 42, 230), font=title_font)
            draw.text((52, y_pos), line, fill=(255, 255, 255, 255), font=title_font)
            y_pos += 84

        draw.rounded_rectangle([52, 540, 620, 635], radius=24, fill=(15, 23, 42, 215), outline=accent, width=4)
        draw.text((80, 568), "WAIT FOR THE TWIST! 🎬", fill=accent, font=sub_font)

        out_path.parent.mkdir(parents=True, exist_ok=True)
        img.save(out_path, format="JPEG", quality=92)
