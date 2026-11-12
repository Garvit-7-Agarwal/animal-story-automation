"""Autonomous Story Writing Engine with Ollama, Free Gemini, and Offline Grammar Synthesizer."""

from __future__ import annotations

import hashlib
import json
import logging
import random
from typing import Any, Dict, List, Optional

import httpx
from sqlalchemy.orm import Session

from backend.character_manager import CharacterManager
from backend.config import settings
from backend.cost_manager import CostManager
from backend.database import Character, Scene, Story

logger = logging.getLogger(__name__)

STORY_CATEGORIES = [
    "funny_animal",
    "emotional_friendship",
    "jungle_adventure",
    "animal_school",
    "family_story",
    "rescue_mission",
    "mystery_suspense",
    "fantasy_adventure",
    "animal_competition",
    "unexpected_comedy",
    "inspirational",
]

ENVIRONMENTS = [
    "sunny_jungle_clearing",
    "animal_school_courtyard",
    "cozy_treehouse_bakery",
    "misty_river_bridge",
    "starlit_campfire_glade",
    "rainbow_waterfall_cave",
]

CAMERA_DIRECTIONS = [
    "dynamic_zoom_in",
    "pan_left_to_right",
    "close_up_reaction",
    "wide_establishing_tilt",
    "comedy_shake_punch",
]


class StoryEngine:
    """Generates original, non-repetitive, scene-by-scene animated animal stories."""

    def __init__(self, db: Session):
        self.db = db
        self.cost_manager = CostManager(db)
        self.char_manager = CharacterManager(db)

    def generate_story(
        self,
        category: Optional[str] = None,
        character_slugs: Optional[List[str]] = None,
        language: Optional[str] = None,
        tone: Optional[str] = None,
        hook_style: Optional[str] = None,
    ) -> Story:
        """Generate and persist a unique story and its scene breakdown."""
        self.char_manager.seed_universe()
        all_chars = self.db.query(Character).all()
        char_by_slug = {c.slug: c for c in all_chars}

        category = category or random.choice(STORY_CATEGORIES)
        language = language or settings.DEFAULT_LANGUAGE
        tone = tone or self._tone_for_category(category)
        hook_style = hook_style or random.choice(["shocking_question", "funny_mishap", "urgent_mystery", "emotional_twist"])

        if not character_slugs:
            # Always keep primary character Momo prominent, paired with 1-2 others
            others = [c.slug for c in all_chars if c.slug != "momo"]
            chosen_others = random.sample(others, k=min(2, len(others)))
            character_slugs = ["momo"] + chosen_others
        selected_chars = [char_by_slug[s] for s in character_slugs if s in char_by_slug]
        if not selected_chars:
            selected_chars = all_chars[:3]

        existing_hashes = {row[0] for row in self.db.query(Story.story_hash).all()}
        existing_titles = {row[0].lower() for row in self.db.query(Story.title).all()}

        story_payload: Optional[Dict[str, Any]] = None
        provider_used = "local_story_synth"

        # 1. Try local Ollama (100% free)
        if self.cost_manager.can_use_provider("ollama")[0]:
            story_payload = self._try_ollama(category, selected_chars, language, tone, hook_style)
            if story_payload:
                provider_used = "ollama"
                self.cost_manager.record_usage("ollama", "generate_story", 1, f"category={category}")

        # 2. Try Google Gemini Free Tier ONLY if key exists and within daily free quota
        if not story_payload and settings.GEMINI_API_KEY:
            allowed, _ = self.cost_manager.can_use_provider("gemini_free")
            if allowed:
                story_payload = self._try_gemini_free(category, selected_chars, language, tone, hook_style)
                if story_payload:
                    provider_used = "gemini_free"
                    self.cost_manager.record_usage("gemini_free", "generate_story", 1, f"category={category}")

        # 3. Guaranteed offline Local Story Grammar Synthesizer
        if not story_payload:
            story_payload = self._synthesize_local_story(
                category, selected_chars, language, tone, hook_style, existing_titles
            )
            provider_used = "local_story_synth"
            self.cost_manager.record_usage("local_story_synth", "generate_story", 1, f"category={category}")

        # Ensure uniqueness
        story_hash = self._compute_hash(story_payload)
        if story_hash in existing_hashes:
            story_payload["title"] = f"{story_payload['title']} #{random.randint(10, 99)}"
            story_hash = self._compute_hash(story_payload)

        total_duration = sum(float(s.get("duration_sec", 8.0)) for s in story_payload["scenes"])

        story = Story(
            title=story_payload["title"][:190],
            title_hi=story_payload.get("title_hi", "")[:190],
            category=category,
            theme=story_payload.get("theme", f"{category} with {selected_chars[0].name}"),
            opening_hook=story_payload["opening_hook"],
            emotional_tone=tone,
            dialogue_style=story_payload.get("dialogue_style", "expressive_cinematic"),
            language=language,
            target_duration_sec=round(total_duration, 1),
            characters_used_json=json.dumps([c.slug for c in selected_chars]),
            script_json=json.dumps(story_payload, ensure_ascii=False),
            story_hash=story_hash,
            llm_provider=provider_used,
            series_name=story_payload.get("series_name", "Sunbeam Grove Tales"),
            episode_number=self.db.query(Story).count() + 1,
            status="scripted",
        )
        self.db.add(story)
        self.db.flush()

        for idx, sc in enumerate(story_payload["scenes"], start=1):
            scene = Scene(
                story_id=story.id,
                scene_index=idx,
                duration_sec=float(sc.get("duration_sec", 8.0)),
                characters_json=json.dumps(sc.get("characters", [c.slug for c in selected_chars])),
                environment=sc.get("environment", "sunny_jungle_clearing"),
                camera_direction=sc.get("camera_direction", "dynamic_zoom_in"),
                actions=sc.get("actions", ""),
                dialogue_json=json.dumps(sc.get("dialogue", []), ensure_ascii=False),
                facial_expressions_json=json.dumps(sc.get("facial_expressions", {})),
                audio_requirements=sc.get("audio_requirements", "upbeat_jungle_ambience"),
                visual_prompt=sc.get("visual_prompt", ""),
                status="pending",
            )
            self.db.add(scene)

        self.db.commit()
        self.db.refresh(story)
        return story

    def _build_llm_prompt(
        self,
        category: str,
        chars: List[Character],
        language: str,
        tone: str,
        hook_style: str,
    ) -> str:
        char_desc = "\n".join(
            f"- {c.name} (slug: {c.slug}, {c.species}): {c.personality}. Visual: {c.fur_description}, wearing {c.clothing}."
            for c in chars
        )
        lang_instruction = (
            "Write dialogue in natural conversational Hindi (Devanagari or Hinglish readable) with English scene directions."
            if language == "hi"
            else "Write dialogue in natural, punchy English."
        )
        return f"""Create an original 45-52 second vertical YouTube Shorts animated animal story.
Category: {category}
Tone: {tone}
Opening hook style: {hook_style} (must grab attention in first 2-3 seconds!)
{lang_instruction}

Characters (keep visual details 100% consistent):
{char_desc}

Return ONLY valid JSON with keys:
{{
  "title": "catchy non-clickbait title",
  "title_hi": "Hindi title",
  "theme": "core moral or theme",
  "opening_hook": "exact 2-3 second hook line",
  "series_name": "Sunbeam Grove Tales",
  "scenes": [
    {{
      "duration_sec": 8.0,
      "characters": ["momo", "golu"],
      "environment": "one of {ENVIRONMENTS}",
      "camera_direction": "one of {CAMERA_DIRECTIONS}",
      "actions": "clear visual action",
      "dialogue": [{{"speaker": "momo", "text": "short punchy line", "emotion": "excited"}}],
      "facial_expressions": {{"momo": "surprised"}},
      "audio_requirements": "music_mood + sfx",
      "visual_prompt": "detailed 3D cartoon frame description"
    }}
  ]
}}
Generate 6 scenes totaling 45-52 seconds: Hook, Intro, Conflict, Escalation, Twist/Climax, Satisfying Ending."""

    def _try_ollama(
        self, category: str, chars: List[Character], language: str, tone: str, hook_style: str
    ) -> Optional[Dict[str, Any]]:
        try:
            prompt = self._build_llm_prompt(category, chars, language, tone, hook_style)
            with httpx.Client(timeout=20.0) as client:
                resp = client.post(
                    f"{settings.OLLAMA_BASE_URL}/api/generate",
                    json={"model": settings.OLLAMA_MODEL, "prompt": prompt, "stream": False, "format": "json"},
                )
                if resp.status_code == 200:
                    raw = resp.json().get("response", "")
                    parsed = json.loads(raw)
                    if isinstance(parsed, dict) and parsed.get("scenes"):
                        return parsed
        except Exception as exc:
            logger.debug("Ollama unavailable, falling back: %s", exc)
        return None

    def _try_gemini_free(
        self, category: str, chars: List[Character], language: str, tone: str, hook_style: str
    ) -> Optional[Dict[str, Any]]:
        try:
            prompt = self._build_llm_prompt(category, chars, language, tone, hook_style)
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{settings.GEMINI_MODEL}:generateContent"
            with httpx.Client(timeout=25.0) as client:
                resp = client.post(
                    url,
                    params={"key": settings.GEMINI_API_KEY},
                    json={
                        "contents": [{"parts": [{"text": prompt}]}],
                        "generationConfig": {"responseMimeType": "application/json", "temperature": 0.85},
                    },
                )
                if resp.status_code == 200:
                    text = resp.json()["candidates"][0]["content"]["parts"][0]["text"]
                    parsed = json.loads(text)
                    if isinstance(parsed, dict) and parsed.get("scenes"):
                        return parsed
        except Exception as exc:
            logger.warning("Gemini free API fallback triggered: %s", exc)
        return None

    def _synthesize_local_story(
        self,
        category: str,
        chars: List[Character],
        language: str,
        tone: str,
        hook_style: str,
        existing_titles: set[str],
    ) -> Dict[str, Any]:
        """Rich multi-beat procedural story synthesizer that never repeats."""
        lead = chars[0]
        friend = chars[1] if len(chars) > 1 else chars[0]
        wildcard = chars[2] if len(chars) > 2 else friend

        plots = {
            "funny_animal": [
                ("The Flying Banana Catapult", "उड़ता हुआ केला", "Momo builds a coconut-powered snack launcher that goes hilariously wrong", "chasing a bouncing giant mango across the treetops"),
                ("Golu's Sneezing Symphony", "गोलू की छींक का धमाल", "Every time Golu smells wild pepper flowers, his sneeze launches everyone into mud puddles", "turning an accidental sneeze into a jungle dance"),
                ("The Missing Honey Jar Mystery", "शहद के डिब्बे का रहस्य", "Bholu's prize honey vanishes and suspicious sticky footprints lead straight to a sleepwalking Piku", "discovering Piku was sleep-baking a surprise cake"),
            ],
            "emotional_friendship": [
                ("The Tiny Umbrella Promise", "छोटी सी छतरी का वादा", "When a sudden storm traps Chintu on the river rock, Momo and Golu brave the wind together", "sharing warmth under one giant banana leaf"),
                ("Sheru's Secret Fear", "शेरू का छुपा हुआ डर", "The bravest lion cub admits he is scared of thunder, and his friends build a blanket fort", "realizing true courage means trusting your friends"),
                ("A Star for Dottie", "डॉटी के लिए एक तारा", "Dottie misses her family during the lantern festival, so the squad lights up the whole meadow", "glowing fireflies forming a heart in the night sky"),
            ],
            "jungle_adventure": [
                ("Secret of the Whispering Cave", "फुसफुसाती गुफा का राज़", "A glowing map leads Momo and Bruno behind the rainbow waterfall", "discovering an ancient crystal echo chamber"),
                ("The Golden Coconut Race", "सुनहरे नारियल की दौड़", "Momo and Foxy race across swinging vines until a baby bird needs rescuing mid-race", "crossing the finish line together instead of solo"),
            ],
            "mystery_suspense": [
                ("Footprints in Midnight Meadow", "आधी रात के पैरों के निशान", "All the school bells vanish overnight and Mimi spots glowing blue dust", "catching a mischievous firefly-collecting squirrel"),
                ("The Echoing Treehouse", "गूंजता हुआ ट्रीहाउस", "Strange knocking sounds rattle the cozy bakery right before midnight", "finding a shivering lost hedgehog needing shelter"),
            ],
            "animal_school": [
                ("The Great Science Fair Boom", "साइंस मेले का धमाका", "Chintu's volcano project bubbles over with rainbow foam across the courtyard", "turning the messy foam into the best slide ever"),
                ("Momo's Midnight Homework", "मोमो का आधी रात का होमवर्क", "Momo forgets his nature project and tries to disguise a pinecone as a rare cactus", "confessing honestly and winning the creativity prize"),
            ],
        }
        generic_pool = [
            ("The Midnight Lantern Rescue", "आधी रात की लालटेन", "A sudden gust blows away the festival lanterns into Misty River", "teaming up with clever rope-bridges to save every light"),
            ("The Unexpected Talent Show", "अनोखा टैलेंट शो", "Everyone thinks Piku only naps until he accidentally juggles five watermelons", "earning a standing ovation from the entire forest"),
            ("The Rainbow Berry Quest", "इंद्रधनुषी बेरी की खोज", "To cure Bholu's hiccups, the friends climb Whispering Ridge before sunset", "discovering laughter was the real cure all along"),
        ]

        candidates = plots.get(category, generic_pool) + generic_pool
        random.shuffle(candidates)
        chosen = candidates[0]
        for cand in candidates:
            if cand[0].lower() not in existing_titles:
                chosen = cand
                break

        title, title_hi, conflict, twist = chosen
        env_primary = random.choice(ENVIRONMENTS)
        env_climax = random.choice([e for e in ENVIRONMENTS if e != env_primary])

        if language == "hi":
            hook_line = f"अरे रुको! {lead.name} ने अभी-अभी जंगल की सबसे बड़ी गड़बड़ कर दी!"
            intro_line = f"{friend.name}, जल्दी देखो! {conflict}!"
            conflict_line = f"ओह नहीं! अब हम क्या करेंगे? समय बहुत कम है!"
            escalation_line = f"{wildcard.name}, मेरी तरफ़ देखो—मेरे पास एक ज़बरदस्त आईडिया है!"
            climax_line = f"अरे वाह! यह तो {twist} जैसा कमाल हो गया!"
            ending_line = f"सच्चे दोस्त साथ हों तो हर मुश्किल आसान है! अगला पार्ट देखना मत भूलना!"
        else:
            hook_line = f"Wait—don't blink! {lead.name} just triggered the biggest surprise in Sunbeam Grove!"
            intro_line = f"{friend.name}, come quick! {conflict}!"
            conflict_line = f"Uh oh! If we don't fix this before sunset, the whole grove will know!"
            escalation_line = f"Hold on, {wildcard.name}! Look at that clue—I have a wild idea!"
            climax_line = f"Whoa! No way—it actually worked! Talk about {twist}!"
            ending_line = f"With friends like us, no problem stands a chance! Follow for tomorrow's tale!"

        scenes = [
            {
                "duration_sec": 6.0,
                "characters": [lead.slug],
                "environment": env_primary,
                "camera_direction": "dynamic_zoom_in",
                "actions": f"{lead.name} gasps wide-eyed directly at camera with dramatic motion lines",
                "dialogue": [{"speaker": lead.slug, "text": hook_line, "emotion": "shocked"}],
                "facial_expressions": {lead.slug: "surprised"},
                "audio_requirements": "punchy_whoosh + upbeat_hook_beat",
                "visual_prompt": f"3D cartoon {lead.species} {lead.name} in {lead.clothing}, shocked wide eyes, {env_primary}",
            },
            {
                "duration_sec": 8.0,
                "characters": [lead.slug, friend.slug],
                "environment": env_primary,
                "camera_direction": "pan_left_to_right",
                "actions": f"{lead.name} runs up to {friend.name} waving paws excitedly",
                "dialogue": [{"speaker": lead.slug, "text": intro_line, "emotion": "excited"}],
                "facial_expressions": {lead.slug: "excited", friend.slug: "curious"},
                "audio_requirements": "playful_marimba + footsteps",
                "visual_prompt": f"{lead.name} and {friend.name} talking animatedly in {env_primary}",
            },
            {
                "duration_sec": 8.0,
                "characters": [lead.slug, friend.slug],
                "environment": env_primary,
                "camera_direction": "close_up_reaction",
                "actions": f"{friend.name} inspects the mess and drops jaw in disbelief",
                "dialogue": [{"speaker": friend.slug, "text": conflict_line, "emotion": "worried"}],
                "facial_expressions": {lead.slug: "nervous", friend.slug: "worried"},
                "audio_requirements": "suspense_pizzicato + boing",
                "visual_prompt": f"Close up of {friend.name} looking worried next to {lead.name}",
            },
            {
                "duration_sec": 8.0,
                "characters": [lead.slug, friend.slug, wildcard.slug],
                "environment": env_climax,
                "camera_direction": "wide_establishing_tilt",
                "actions": f"{wildcard.name} arrives just in time as {lead.name} spots a clever solution",
                "dialogue": [{"speaker": lead.slug, "text": escalation_line, "emotion": "determined"}],
                "facial_expressions": {lead.slug: "happy", wildcard.slug: "surprised"},
                "audio_requirements": "rising_adventure_strings + sparkle",
                "visual_prompt": f"Trio {lead.name}, {friend.name}, {wildcard.name} in {env_climax}",
            },
            {
                "duration_sec": 9.0,
                "characters": [lead.slug, friend.slug, wildcard.slug],
                "environment": env_climax,
                "camera_direction": "comedy_shake_punch",
                "actions": f"Big dramatic leap and {twist}",
                "dialogue": [{"speaker": wildcard.slug, "text": climax_line, "emotion": "amazed"}],
                "facial_expressions": {lead.slug: "laughing", friend.slug: "amazed", wildcard.slug: "happy"},
                "audio_requirements": "triumphant_chime + pop",
                "visual_prompt": f"Climax celebration in {env_climax} with sparkles",
            },
            {
                "duration_sec": 7.0,
                "characters": [lead.slug, friend.slug],
                "environment": env_climax,
                "camera_direction": "dynamic_zoom_in",
                "actions": f"{lead.name} and {friend.name} high-five and wave warmly at the viewer",
                "dialogue": [{"speaker": friend.slug, "text": ending_line, "emotion": "warm"}],
                "facial_expressions": {lead.slug: "happy", friend.slug: "happy"},
                "audio_requirements": "warm_piano_outro + chime",
                "visual_prompt": f"Heartwarming ending with {lead.name} and {friend.name} waving",
            },
        ]

        return {
            "title": title,
            "title_hi": title_hi,
            "theme": f"{category.replace('_', ' ').title()}: teamwork and kindness",
            "opening_hook": hook_line,
            "dialogue_style": "witty_expressive",
            "series_name": "Sunbeam Grove Tales",
            "scenes": scenes,
        }

    @staticmethod
    def _tone_for_category(category: str) -> str:
        mapping = {
            "funny_animal": "comedy",
            "unexpected_comedy": "slapstick_comedy",
            "emotional_friendship": "heartwarming",
            "family_story": "warm_emotional",
            "mystery_suspense": "suspenseful",
            "rescue_mission": "heroic_thrilling",
            "inspirational": "uplifting",
        }
        return mapping.get(category, "playful_adventure")

    @staticmethod
    def _compute_hash(payload: Dict[str, Any]) -> str:
        canonical = json.dumps(
            {"title": payload.get("title", ""), "hook": payload.get("opening_hook", "")},
            sort_keys=True,
        )
        return hashlib.sha256(canonical.encode("utf-8")).hexdigest()
