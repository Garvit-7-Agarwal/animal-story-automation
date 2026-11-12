"""Permanent Animal Character Universe & Relationship Manager."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List, Optional

from PIL import Image, ImageDraw
from sqlalchemy.orm import Session

from backend.config import settings
from backend.database import Character, CharacterRelationship


DEFAULT_CHARACTERS: List[Dict[str, Any]] = [
    {
        "slug": "momo",
        "name": "Momo",
        "species": "monkey",
        "is_primary": True,
        "face_description": "Big expressive amber eyes, rosy cheeks, cream heart-shaped face mask, wide cheerful grin, round ears",
        "fur_description": "Soft chestnut-brown fluffy fur with a warm cream belly and curled expressive tail",
        "fur_color_hex": "#8B5A2B",
        "secondary_color_hex": "#F5DEB3",
        "eye_color_hex": "#3B2314",
        "body_proportions": "Cute chibi baby monkey proportions: large expressive head (40% of height), nimble arms, bouncy short legs",
        "clothing": "Bright red explorer vest with a golden yellow neckerchief",
        "clothing_color_hex": "#E63946",
        "personality": "Curious, mischievous, fiercely loyal, quick-witted, and deeply empathetic",
        "catchphrase": "Banana-boost! Let's figure this out!",
        "voice_profile": {
            "en_edge": "en-US-AnaNeural",
            "hi_edge": "hi-IN-SwaraNeural",
            "macos_en": "Flo",
            "pitch_hz": "+12Hz",
            "rate": "+8%",
            "synth_base_hz": 310,
        },
        "character_history": "Born in Sunbeam Grove, Momo is the heart of the animal squad—always getting into funny trouble and rescuing friends with creative ideas.",
    },
    {
        "slug": "golu",
        "name": "Golu",
        "species": "elephant",
        "is_primary": False,
        "face_description": "Gentle round eyes, cute curved trunk, big floppy ears with soft pink inner lining, sweet smile",
        "fur_description": "Smooth slate-blue-grey skin with a soft sky-blue tint",
        "fur_color_hex": "#7D9EC0",
        "secondary_color_hex": "#F4C2C2",
        "eye_color_hex": "#1E293B",
        "body_proportions": "Chubby adorable baby elephant: sturdy round body, short thick legs, expressive waving trunk",
        "clothing": "Tiny yellow polka-dot bow tie",
        "clothing_color_hex": "#F4A261",
        "personality": "Kind-hearted, calm, surprisingly strong, loves painting and sharing snacks",
        "catchphrase": "Don't worry, my trunk's got your back!",
        "voice_profile": {
            "en_edge": "en-IN-PrabhatNeural",
            "hi_edge": "hi-IN-MadhurNeural",
            "macos_en": "Aman",
            "pitch_hz": "-18Hz",
            "rate": "-6%",
            "synth_base_hz": 175,
        },
        "character_history": "Momo's best friend since they shared a giant mango during a monsoon storm.",
    },
    {
        "slug": "sheru",
        "name": "Sheru",
        "species": "lion",
        "is_primary": False,
        "face_description": "Bright golden eyes, cute button nose, confident grin, round ears peeking through fluffy mane",
        "fur_description": "Golden-amber coat with a spiky, fluffy burnt-orange baby mane",
        "fur_color_hex": "#E9A825",
        "secondary_color_hex": "#D95D39",
        "eye_color_hex": "#4A2511",
        "body_proportions": "Compact athletic cub build with oversized fluffy mane framing the face",
        "clothing": "Emerald green adventure scarf",
        "clothing_color_hex": "#2A9D8F",
        "personality": "Dramatic, brave on the outside, secretly afraid of thunder, fiercely protective",
        "catchphrase": "Behold the mighty... uh, tiny roar!",
        "voice_profile": {
            "en_edge": "en-US-GuyNeural",
            "hi_edge": "hi-IN-MadhurNeural",
            "macos_en": "Daniel",
            "pitch_hz": "-8Hz",
            "rate": "+0%",
            "synth_base_hz": 210,
        },
        "character_history": "Self-proclaimed guardian of Whispering Woods who always learns humility from his smaller friends.",
    },
    {
        "slug": "chintu",
        "name": "Chintu",
        "species": "rabbit",
        "is_primary": False,
        "face_description": "Sparkling ruby-brown eyes, twitching pink nose, buck-tooth grin, tall expressive ears",
        "fur_description": "Snow-white fluffy fur with pastel-pink inner ears and cotton-ball tail",
        "fur_color_hex": "#F8FAFC",
        "secondary_color_hex": "#F9A8D4",
        "eye_color_hex": "#4C1D95",
        "body_proportions": "Slim bouncy bunny with extra-tall ears (35% of height) that droop when sad",
        "clothing": "Sky-blue denim overalls with a carrot pocket",
        "clothing_color_hex": "#3B82F6",
        "personality": "Hyper-energetic, clever inventor, fast talker, impatient yet caring",
        "catchphrase": "Hop-hop-hurry! I already built a gadget for that!",
        "voice_profile": {
            "en_edge": "en-US-AriaNeural",
            "hi_edge": "hi-IN-SwaraNeural",
            "macos_en": "Flo",
            "pitch_hz": "+16Hz",
            "rate": "+12%",
            "synth_base_hz": 340,
        },
        "character_history": "Builds quirky jungle contraptions out of bamboo and coconuts.",
    },
    {
        "slug": "bholu",
        "name": "Bholu",
        "species": "bear",
        "is_primary": False,
        "face_description": "Warm round eyes, broad caramel muzzle, friendly sleepy smile, round bear ears",
        "fur_description": "Rich cocoa-brown plush fur with a tan snout and belly patch",
        "fur_color_hex": "#6F4E37",
        "secondary_color_hex": "#D2B48C",
        "eye_color_hex": "#1F1209",
        "body_proportions": "Big huggable round torso, sturdy paws, gentle lumbering walk",
        "clothing": "Cozy red-and-cream striped knitted sweater",
        "clothing_color_hex": "#DC2626",
        "personality": "Sweet-toothed, philosophical, gentle giant, always brings honey-biscuits",
        "catchphrase": "A warm hug and honey fix everything!",
        "voice_profile": {
            "en_edge": "en-US-ChristopherNeural",
            "hi_edge": "hi-IN-MadhurNeural",
            "macos_en": "Eddy",
            "pitch_hz": "-22Hz",
            "rate": "-10%",
            "synth_base_hz": 155,
        },
        "character_history": "Runs the Cozy Hollow Bakery and gives the best advice in the forest.",
    },
    {
        "slug": "piku",
        "name": "Piku",
        "species": "panda",
        "is_primary": False,
        "face_description": "Classic dark eye patches with shiny round eyes, chubby white cheeks, tiny smile",
        "fur_description": "Cream-white and charcoal-black plush panda coat",
        "fur_color_hex": "#F1F5F9",
        "secondary_color_hex": "#1E293B",
        "eye_color_hex": "#0F172A",
        "body_proportions": "Roly-poly round body that rolls like a ball during comedy moments",
        "clothing": "Little woven bamboo sun-hat",
        "clothing_color_hex": "#CA8A04",
        "personality": "Sleepy comedian, accidentally heroic, loves bamboo smoothies",
        "catchphrase": "Wait... is it snack time or adventure time?",
        "voice_profile": {
            "en_edge": "en-IN-NeerjaNeural",
            "hi_edge": "hi-IN-SwaraNeural",
            "macos_en": "Albert",
            "pitch_hz": "+4Hz",
            "rate": "-4%",
            "synth_base_hz": 250,
        },
        "character_history": "Master of accidental slapstick comedy who somehow saves the day while napping.",
    },
    {
        "slug": "mimi",
        "name": "Mimi",
        "species": "cat",
        "is_primary": False,
        "face_description": "Almond emerald eyes, tiny pink triangle nose, long whiskers, pointed ears",
        "fur_description": "Warm ginger-orange tabby fur with cream paws and striped tail",
        "fur_color_hex": "#F97316",
        "secondary_color_hex": "#FEF3C7",
        "eye_color_hex": "#059669",
        "body_proportions": "Graceful slender kitten proportions with an expressive swishing tail",
        "clothing": "Purple velvet collar with a shiny gold bell",
        "clothing_color_hex": "#7C3AED",
        "personality": "Sassy, observant, mystery solver, secretly soft-hearted",
        "catchphrase": "Purr-lease, I noticed that clue ten minutes ago!",
        "voice_profile": {
            "en_edge": "en-US-JennyNeural",
            "hi_edge": "hi-IN-SwaraNeural",
            "macos_en": "Flo",
            "pitch_hz": "+10Hz",
            "rate": "+4%",
            "synth_base_hz": 295,
        },
        "character_history": "Animal School's top detective who teams up with Bruno on mysteries.",
    },
    {
        "slug": "bruno",
        "name": "Bruno",
        "species": "dog",
        "is_primary": False,
        "face_description": "Big shiny puppy eyes, floppy caramel ears, wet black nose, happy tongue-out smile",
        "fur_description": "Golden-honey retriever fur with a wagging plumed tail",
        "fur_color_hex": "#D97706",
        "secondary_color_hex": "#FDE68A",
        "eye_color_hex": "#29180D",
        "body_proportions": "Bouncy puppy build with oversized paws and nonstop wagging tail",
        "clothing": "Bright cyan explorer bandana",
        "clothing_color_hex": "#06B6D4",
        "personality": "Enthusiastic, loyal, easily distracted by butterflies, brave",
        "catchphrase": "Woof! Adventure smells like peanut butter!",
        "voice_profile": {
            "en_edge": "en-US-EricNeural",
            "hi_edge": "hi-IN-MadhurNeural",
            "macos_en": "Aman",
            "pitch_hz": "-4Hz",
            "rate": "+6%",
            "synth_base_hz": 225,
        },
        "character_history": "Momo and Mimi's most loyal partner whenever someone goes missing.",
    },
    {
        "slug": "foxy",
        "name": "Foxy",
        "species": "fox",
        "is_primary": False,
        "face_description": "Cleveramber eyes, pointed snout, tall black-tipped ears, mischievous smirk",
        "fur_description": "Vibrant rust-orange fur with a fluffy white-tipped tail and white chest",
        "fur_color_hex": "#EA580C",
        "secondary_color_hex": "#FFFBEB",
        "eye_color_hex": "#B45309",
        "body_proportions": "Sleek agile fox with an extra-large fluffy tail",
        "clothing": "Teal waistcoat with a pocket watch",
        "clothing_color_hex": "#0D9488",
        "personality": "Trickster with a heart of gold, competitive, loves riddles",
        "catchphrase": "Outsmarting me? Good luck with that!",
        "voice_profile": {
            "en_edge": "en-GB-RyanNeural",
            "hi_edge": "hi-IN-MadhurNeural",
            "macos_en": "Daniel",
            "pitch_hz": "+2Hz",
            "rate": "+5%",
            "synth_base_hz": 240,
        },
        "character_history": "Momo's friendly rival in jungle races and treasure hunts.",
    },
    {
        "slug": "dottie",
        "name": "Dottie",
        "species": "deer",
        "is_primary": False,
        "face_description": "Doe-eyed warm brown eyes, delicate nose, long eyelashes, gentle smile",
        "fur_description": "Warm fawn-brown coat with neat cream spots on back and cheeks",
        "fur_color_hex": "#B47B48",
        "secondary_color_hex": "#FEF3C7",
        "eye_color_hex": "#3E2723",
        "body_proportions": "Slender graceful fawn with long agile legs",
        "clothing": "Daisy and marigold flower crown",
        "clothing_color_hex": "#EC4899",
        "personality": "Graceful, empathetic, nature-lover, fastest runner in the valley",
        "catchphrase": "Listen to the wind—it knows the way!",
        "voice_profile": {
            "en_edge": "en-IN-NeerjaNeural",
            "hi_edge": "hi-IN-SwaraNeural",
            "macos_en": "Flo",
            "pitch_hz": "+14Hz",
            "rate": "-2%",
            "synth_base_hz": 325,
        },
        "character_history": "Guides lost travelers through Misty Meadow and calms stormy arguments.",
    },
]

DEFAULT_RELATIONSHIPS = [
    ("momo", "golu", "friendship", 0.95, "Best friends since childhood; unstoppable comedy & rescue duo.", "Momo & Golu Adventures"),
    ("momo", "foxy", "rivalry", 0.35, "Playful rivals in races and treasure hunts who secretly help each other.", "The Great Jungle Challenge"),
    ("momo", "sheru", "friendship", 0.80, "Momo helps dramatic Sheru stay grounded.", "Woodland Guardians"),
    ("mimi", "bruno", "friendship", 0.90, "Smart cat and enthusiastic dog detective team.", "Pawprint Mysteries"),
    ("chintu", "piku", "friendship", 0.85, "Hyper inventor rabbit and sleepy panda comedy pair.", "Bamboo Lab Bloopers"),
    ("bholu", "momo", "mentor", 0.92, "Bholu gives Momo warm advice and honey snacks.", "Cozy Hollow Tales"),
    ("dottie", "golu", "friendship", 0.88, "Gentle friends who care for injured forest creatures.", "Misty Meadow Rescues"),
]


class CharacterManager:
    """Manages persistent animal characters, relationships, and reference artwork."""

    def __init__(self, db: Session):
        self.db = db

    def seed_universe(self) -> List[Character]:
        """Ensure all default characters, relationships, and reference portraits exist."""
        slug_map: Dict[str, Character] = {}
        for item in DEFAULT_CHARACTERS:
            existing = self.db.query(Character).filter(Character.slug == item["slug"]).first()
            if not existing:
                ref_path = self._generate_reference_portrait(item)
                existing = Character(
                    slug=item["slug"],
                    name=item["name"],
                    species=item["species"],
                    is_primary=item["is_primary"],
                    face_description=item["face_description"],
                    fur_description=item["fur_description"],
                    fur_color_hex=item["fur_color_hex"],
                    secondary_color_hex=item["secondary_color_hex"],
                    eye_color_hex=item["eye_color_hex"],
                    body_proportions=item["body_proportions"],
                    clothing=item["clothing"],
                    clothing_color_hex=item["clothing_color_hex"],
                    personality=item["personality"],
                    catchphrase=item["catchphrase"],
                    voice_profile_json=json.dumps(item["voice_profile"]),
                    reference_artwork_path=ref_path,
                    character_history=item["character_history"],
                )
                self.db.add(existing)
                self.db.flush()
            elif not existing.reference_artwork_path or not Path(existing.reference_artwork_path).exists():
                existing.reference_artwork_path = self._generate_reference_portrait(item)
            slug_map[item["slug"]] = existing

        for slug_a, slug_b, rel_type, score, notes, arc in DEFAULT_RELATIONSHIPS:
            ca = slug_map.get(slug_a)
            cb = slug_map.get(slug_b)
            if not ca or not cb:
                continue
            exists = (
                self.db.query(CharacterRelationship)
                .filter(
                    CharacterRelationship.character_a_id == ca.id,
                    CharacterRelationship.character_b_id == cb.id,
                )
                .first()
            )
            if not exists:
                self.db.add(
                    CharacterRelationship(
                        character_a_id=ca.id,
                        character_b_id=cb.id,
                        relationship_type=rel_type,
                        affinity_score=score,
                        history_notes=notes,
                        recurring_arc=arc,
                    )
                )
        self.db.commit()
        return list(slug_map.values())

    @staticmethod
    def _generate_reference_portrait(char: Dict[str, Any]) -> str:
        """Create a consistent 512x512 character reference sheet PNG."""
        out_path = settings.assets_dir / "characters" / f"{char['slug']}_ref.png"
        img = Image.new("RGBA", (512, 512), (245, 248, 255, 255))
        draw = ImageDraw.Draw(img)

        fur = char["fur_color_hex"]
        sec = char["secondary_color_hex"]
        cloth = char["clothing_color_hex"]
        eye = char["eye_color_hex"]

        # Soft backdrop badge
        draw.ellipse([36, 36, 476, 476], fill="#E0F2FE", outline=cloth, width=8)
        # Body / clothing
        draw.rounded_rectangle([165, 295, 347, 445], radius=55, fill=cloth)
        draw.ellipse([205, 315, 307, 425], fill=sec)
        # Ears
        draw.ellipse([115, 130, 195, 210], fill=fur)
        draw.ellipse([317, 130, 397, 210], fill=fur)
        draw.ellipse([132, 147, 178, 193], fill=sec)
        draw.ellipse([334, 147, 380, 193], fill=sec)
        # Head
        draw.ellipse([146, 110, 366, 325], fill=fur)
        # Face mask
        draw.ellipse([172, 168, 340, 310], fill=sec)
        # Eyes
        draw.ellipse([196, 185, 238, 232], fill="#FFFFFF")
        draw.ellipse([274, 185, 316, 232], fill="#FFFFFF")
        draw.ellipse([208, 196, 232, 224], fill=eye)
        draw.ellipse([280, 196, 304, 224], fill=eye)
        draw.ellipse([214, 200, 222, 208], fill="#FFFFFF")
        draw.ellipse([286, 200, 294, 208], fill="#FFFFFF")
        # Nose & smile
        draw.ellipse([244, 236, 268, 254], fill="#2B1B17")
        draw.arc([226, 245, 286, 282], start=15, end=165, fill="#2B1B17", width=5)

        img.save(out_path)
        return str(out_path)

    def list_characters(self) -> List[Dict[str, Any]]:
        chars = self.db.query(Character).order_by(Character.is_primary.desc(), Character.id.asc()).all()
        return [self.serialize(c) for c in chars]

    def get_by_slug(self, slug: str) -> Optional[Character]:
        return self.db.query(Character).filter(Character.slug == slug).first()

    def get_relationships(self) -> List[Dict[str, Any]]:
        rels = self.db.query(CharacterRelationship).all()
        out = []
        for r in rels:
            out.append(
                {
                    "id": r.id,
                    "character_a": r.character_a.name if r.character_a else "",
                    "character_a_slug": r.character_a.slug if r.character_a else "",
                    "character_b": r.character_b.name if r.character_b else "",
                    "character_b_slug": r.character_b.slug if r.character_b else "",
                    "relationship_type": r.relationship_type,
                    "affinity_score": r.affinity_score,
                    "history_notes": r.history_notes,
                    "recurring_arc": r.recurring_arc,
                }
            )
        return out

    @staticmethod
    def serialize(c: Character) -> Dict[str, Any]:
        return {
            "id": c.id,
            "slug": c.slug,
            "name": c.name,
            "species": c.species,
            "is_primary": c.is_primary,
            "face_description": c.face_description,
            "fur_description": c.fur_description,
            "fur_color_hex": c.fur_color_hex,
            "secondary_color_hex": c.secondary_color_hex,
            "eye_color_hex": c.eye_color_hex,
            "body_proportions": c.body_proportions,
            "clothing": c.clothing,
            "clothing_color_hex": c.clothing_color_hex,
            "personality": c.personality,
            "catchphrase": c.catchphrase,
            "voice_profile": json.loads(c.voice_profile_json or "{}"),
            "reference_artwork_path": c.reference_artwork_path,
            "character_history": c.character_history,
        }
