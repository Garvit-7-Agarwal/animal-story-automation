"""Provider-independent Free Background & Scene Image Generator."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Optional

import httpx
from PIL import Image, ImageDraw
from sqlalchemy.orm import Session

from backend.config import settings
from backend.cost_manager import CostManager

logger = logging.getLogger(__name__)

ENVIRONMENT_PALETTES = {
    "sunny_jungle_clearing": {
        "sky_top": (72, 187, 255),
        "sky_bottom": (214, 245, 255),
        "hill_far": (88, 168, 118),
        "hill_near": (52, 138, 84),
        "ground": (76, 175, 80),
        "accent": (255, 213, 79),
        "night": False,
    },
    "animal_school_courtyard": {
        "sky_top": (100, 181, 246),
        "sky_bottom": (227, 242, 253),
        "hill_far": (129, 199, 132),
        "hill_near": (102, 187, 106),
        "ground": (215, 184, 138),
        "accent": (239, 83, 80),
        "night": False,
    },
    "cozy_treehouse_bakery": {
        "sky_top": (255, 167, 108),
        "sky_bottom": (255, 236, 179),
        "hill_far": (109, 152, 102),
        "hill_near": (74, 124, 89),
        "ground": (141, 110, 99),
        "accent": (255, 183, 77),
        "night": False,
    },
    "misty_river_bridge": {
        "sky_top": (120, 160, 210),
        "sky_bottom": (218, 234, 246),
        "hill_far": (95, 140, 145),
        "hill_near": (65, 115, 110),
        "ground": (77, 182, 172),
        "accent": (178, 235, 242),
        "night": False,
    },
    "starlit_campfire_glade": {
        "sky_top": (15, 23, 42),
        "sky_bottom": (49, 46, 129),
        "hill_far": (30, 41, 59),
        "hill_near": (20, 52, 45),
        "ground": (34, 84, 61),
        "accent": (251, 146, 60),
        "night": True,
    },
    "rainbow_waterfall_cave": {
        "sky_top": (56, 189, 248),
        "sky_bottom": (240, 249, 255),
        "hill_far": (100, 116, 139),
        "hill_near": (51, 135, 110),
        "ground": (56, 178, 172),
        "accent": (244, 114, 182),
        "night": False,
    },
}


class ImageGenerator:
    """Generates consistent 1080x1920 cartoon backgrounds using free providers."""

    def __init__(self, db: Optional[Session] = None):
        self.db = db
        self.cost_manager = CostManager(db)

    def get_or_create_background(self, environment: str, prompt: str = "") -> Path:
        out_path = settings.assets_dir / "backgrounds" / f"{environment}.png"
        if out_path.exists():
            return out_path

        # 1. Optional HuggingFace Free Inference API
        if settings.HF_API_TOKEN and self.cost_manager.can_use_provider("huggingface_free")[0]:
            if self._try_huggingface_free(prompt or f"cute 3D Pixar style cartoon {environment}, vibrant, vertical", out_path):
                self.cost_manager.record_usage("huggingface_free", "generate_background", 1)
                return out_path

        # 2. Guaranteed local procedural 1080x1920 cartoon backdrop
        self._render_procedural_backdrop(environment, out_path)
        return out_path

    @staticmethod
    def _try_huggingface_free(prompt: str, out_path: Path) -> bool:
        try:
            url = "https://api-inference.huggingface.co/models/black-forest-labs/FLUX.1-schnell"
            headers = {"Authorization": f"Bearer {settings.HF_API_TOKEN}"}
            with httpx.Client(timeout=30.0) as client:
                resp = client.post(url, headers=headers, json={"inputs": prompt})
                if resp.status_code == 200 and resp.headers.get("content-type", "").startswith("image"):
                    out_path.write_bytes(resp.content)
                    img = Image.open(out_path).convert("RGB").resize((1080, 1920), Image.Resampling.LANCZOS)
                    img.save(out_path)
                    return True
        except Exception as exc:
            logger.debug("HuggingFace free fallback: %s", exc)
        return False

    @staticmethod
    def _render_procedural_backdrop(environment: str, out_path: Path) -> None:
        w, h = settings.VIDEO_WIDTH, settings.VIDEO_HEIGHT
        pal = ENVIRONMENT_PALETTES.get(environment, ENVIRONMENT_PALETTES["sunny_jungle_clearing"])

        img = Image.new("RGB", (w, h))
        draw = ImageDraw.Draw(img)

        # Smooth vertical sky gradient
        top = pal["sky_top"]
        bot = pal["sky_bottom"]
        for y in range(h):
            ratio = y / float(h)
            r = int(top[0] * (1 - ratio) + bot[0] * ratio)
            g = int(top[1] * (1 - ratio) + bot[1] * ratio)
            b = int(top[2] * (1 - ratio) + bot[2] * ratio)
            draw.line([(0, y), (w, y)], fill=(r, g, b))

        # Sun / Moon
        if pal["night"]:
            draw.ellipse([760, 180, 920, 340], fill=(254, 249, 195))
            # Stars
            for sx, sy in [(150, 160), (320, 260), (540, 140), (680, 320), (220, 420), (910, 460)]:
                draw.ellipse([sx, sy, sx + 10, sy + 10], fill=(255, 255, 255))
        else:
            draw.ellipse([730, 150, 950, 370], fill=(255, 245, 157))
            draw.ellipse([760, 180, 920, 340], fill=(255, 235, 59))

        # Far rolling hills
        draw.ellipse([-200, 1080, 900, 1650], fill=pal["hill_far"])
        draw.ellipse([300, 1120, 1400, 1680], fill=pal["hill_far"])

        # Near lush hills
        draw.ellipse([-150, 1240, 820, 1780], fill=pal["hill_near"])
        draw.ellipse([360, 1220, 1300, 1780], fill=pal["hill_near"])

        # Foreground ground / path
        draw.rectangle([0, 1440, w, h], fill=pal["ground"])
        draw.ellipse([-120, 1410, 1200, 1620], fill=pal["ground"])

        # Stylized cartoon trees on left and right edges (framing characters in center)
        trunk_color = (109, 76, 61)
        leaf_dark = (34, 115, 65) if not pal["night"] else (20, 65, 55)
        leaf_light = (67, 160, 71) if not pal["night"] else (30, 90, 75)

        # Left tree
        draw.rectangle([45, 900, 125, 1520], fill=trunk_color)
        draw.ellipse([-60, 720, 230, 1010], fill=leaf_dark)
        draw.ellipse([-20, 760, 200, 970], fill=leaf_light)

        # Right tree
        draw.rectangle([955, 920, 1035, 1520], fill=trunk_color)
        draw.ellipse([850, 740, 1140, 1030], fill=leaf_dark)
        draw.ellipse([880, 780, 1100, 990], fill=leaf_light)

        # Environment-specific details
        if environment == "rainbow_waterfall_cave":
            draw.rectangle([420, 1120, 660, 1520], fill=(125, 211, 252))
            draw.arc([240, 620, 840, 1220], start=180, end=360, fill=(244, 114, 182), width=18)
            draw.arc([265, 645, 815, 1195], start=180, end=360, fill=(250, 204, 21), width=16)
        elif environment == "starlit_campfire_glade":
            draw.polygon([(490, 1520), (540, 1390), (590, 1520)], fill=(251, 146, 60))
            draw.polygon([(510, 1520), (540, 1430), (570, 1520)], fill=(253, 224, 71))

        out_path.parent.mkdir(parents=True, exist_ok=True)
        img.save(out_path)
