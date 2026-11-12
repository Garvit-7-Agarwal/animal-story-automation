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
        if language == "hi":
            lang_instruction = (
                "STRICT LANGUAGE REQUIREMENT: Write ALL dialogue strictly in very SIMPLE, pure, and easy Hindi (सरल और आसान हिन्दी) in Devanagari script. "
                "Use everyday spoken Hindi words that children and families easily understand. "
                "DO NOT mix English sentences into the Hindi dialogue. Keep sentences short, sweet, and lively (5-10 words per line)."
            )
        else:
            lang_instruction = (
                "STRICT LANGUAGE REQUIREMENT: Write ALL dialogue strictly in very SIMPLE, easy, and child-friendly English. "
                "Use basic Grade 1-2 vocabulary that is easy to understand worldwide. "
                "Keep sentences short, punchy, and expressive (5-10 words per line)."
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
                (
                    "The Flying Banana Surprise",
                    "उड़ता हुआ केला",
                    "the banana launcher made all the sweet fruits fly high into the air",
                    "सारे मीठे फल हवा में उड़ने लगे हैं",
                    "all our animal friends caught the bananas together like a fun game",
                    "सभी दोस्तों ने मिलकर सारे फल मजे से पकड़ लिए",
                ),
                (
                    "Golu's Big Jungle Sneeze",
                    "गोलू की बड़ी छींक",
                    "Golu smelled a wild pepper and his giant sneeze shook the big tree",
                    "गोलू की तेज़ छींक से पेड़ के सारे पत्ते हिल गए",
                    "his silly sneeze turned into a happy dance party for everyone",
                    "उसकी छींक से सब मिलकर खुशी से नाचने लगे",
                ),
                (
                    "The Missing Honey Jar",
                    "मीठे शहद की खोज",
                    "the big jar of sweet golden honey is completely missing from the table",
                    "रसोई से शहद का मीठा मटका गायब हो गया है",
                    "Piku was baking a delicious surprise cake for all his friends",
                    "पीकू सभी दोस्तों के लिए मीठा केक बना रहा था",
                ),
            ],
            "emotional_friendship": [
                (
                    "The Tiny Leaf Umbrella",
                    "प्यारी सी छतरी",
                    "a sudden cool rain shower started falling all over the grove",
                    "जंगल में अचानक तेज़ बारिश शुरू हो गई है",
                    "we shared one big green leaf and stayed warm together",
                    "हमने एक बड़े पत्ते के नीचे मिलकर सबने पनाह ले ली",
                ),
                (
                    "Sheru's Little Secret",
                    "शेरू का छोटा सा राज़",
                    "a loud boom of thunder surprised little Sheru during his play",
                    "बादल की तेज़ गड़गड़ाहट से शेरू थोड़ा डर गया",
                    "his best friends built a super cozy blanket fort to keep him smiling",
                    "दोस्तों ने मिलकर उसके लिए एक प्यारा सा घर बना दिया",
                ),
                (
                    "A Bright Star for Dottie",
                    "डॉटी का चमकता तारा",
                    "Dottie was feeling lonely while looking at the quiet night sky",
                    "डॉटी रात के आसमान को देखकर उदास हो रही थी",
                    "hundreds of friendly fireflies lit up the whole meadow like daylight",
                    "सैकड़ों जुगनुओं ने मिलकर पूरे जंगल को चमका दिया",
                ),
            ],
            "jungle_adventure": [
                (
                    "The Secret Whispering Cave",
                    "फुसफुसाती गुफा का राज़",
                    "a pretty glowing crystal was shining bright behind the green vines",
                    "गुफा के अंदर एक चमकता हुआ सुंदर पत्थर दिखा",
                    "the cozy cave echoed our happy songs and sweet laughter",
                    "गुफा में हमारी प्यारी हंसी और खुशी गूंजने लगी",
                ),
                (
                    "The Golden Coconut Race",
                    "सुनहरे नारियल की दौड़",
                    "a tiny little baby bird needed help getting back to its nest",
                    "एक छोटे से प्यारे पक्षी को घोंसले में जाने के लिए मदद चाहिए",
                    "we stopped the race and helped the baby bird fly happily together",
                    "हमने दौड़ रोककर पहले उस प्यारे पक्षी की मदद की",
                ),
            ],
            "mystery_suspense": [
                (
                    "Footprints in the Meadow",
                    "हरी घास पर कदमों के निशान",
                    "strange little glowing blue dust was sprinkled along the flower path",
                    "रास्ते पर नीले रंग के चमकते हुए निशान मिले हैं",
                    "a playful little squirrel was collecting shiny nuts for winter",
                    "एक नटखट गिलहरी सर्दियों के लिए चमकते फल इकट्ठा कर रही थी",
                ),
                (
                    "The Cozy Treehouse Knock",
                    "पेड़ वाले घर की दस्तक",
                    "a tiny gentle tap tap tapping sound came from the front door",
                    "दरवाज़े पर धीरे-धीरे किसी के खटखटाने की आवाज़ आ रही है",
                    "a sweet lost hedgehog was looking for a warm sip of water",
                    "एक प्यारा सा नन्हा दोस्त पानी पीने के लिए आया था",
                ),
            ],
            "animal_school": [
                (
                    "The Great Bubble Fair",
                    "रंग-बिरंगे बुलबुलों का मेला",
                    "the science fair project started making giant floating rainbow bubbles",
                    "प्रोजेक्ट से ढेर सारे रंग-बिरंगे बुलबुले निकलने लगे हैं",
                    "the bubbles made the softest and happiest bouncy slide ever",
                    "सारे बुलबुलों से बच्चों का मज़ेदार झूला बन गया",
                ),
                (
                    "Momo's Special Project",
                    "मोमो का खास प्रोजेक्ट",
                    "Momo forgot to bring his green leaf drawing to class today",
                    "मोमो आज अपनी चित्रकारी की कॉपी लाना भूल गया था",
                    "he told the honest truth with a smile and everyone clapped for him",
                    "उसने सच-सच बता दिया और सबने उसकी ईमानदारी की तारीफ की",
                ),
            ],
        }
        generic_pool = [
            (
                "The River Lantern Rescue",
                "नदी की प्यारी लालटेन",
                "a gentle breeze carried the colorful paper lantern out towards the stream",
                "हवा से उड़कर सुंदर लालटेन नदी की तरफ चली गई है",
                "we held hands and safely caught the lantern before it touched the water",
                "हम सबने हाथ पकड़कर लालटेन को सुरक्षित बचा लिया",
            ),
            (
                "The Unexpected Talent Show",
                "जंगल का अनोखा टैलेंट शो",
                "everyone thought Piku only loved to nap under the shade tree",
                "सब सोचते थे कि पीकू सिर्फ पेड़ की छांव में सोता रहता है",
                "he showed everyone how to balance three juicy apples on his nose",
                "उसने नाक पर तीन मीठे सेब रखकर सबको हैरान कर दिया",
            ),
            (
                "The Rainbow Berry Quest",
                "इंद्रधनुषी बेरी की खोज",
                "Bholu had the funniest little hiccups that wouldn't stop jumping",
                "भोलू की नटखट हिचकी रुकने का नाम ही नहीं ले रही थी",
                "a silly funny joke made all of us burst into joyful giggles",
                "एक मज़ेदार चुटकुले से सब हंस पड़े और हिचकी तुरंत रुक गई",
            ),
        ]

        candidates = plots.get(category, generic_pool) + generic_pool
        random.shuffle(candidates)
        chosen = candidates[0]
        for cand in candidates:
            if cand[0].lower() not in existing_titles:
                chosen = cand
                break

        title, title_hi, conflict_en, conflict_hi, twist_en, twist_hi = chosen
        env_primary = random.choice(ENVIRONMENTS)
        env_climax = random.choice([e for e in ENVIRONMENTS if e != env_primary])

        if language == "hi":
            hook_line = f"अरे रुको! देखो {lead.name} को जंगल में क्या अनोखी चीज़ मिली!"
            intro_line = f"{friend.name}, जल्दी आओ! देखो, {conflict_hi}!"
            conflict_line = "अरे नहीं! अब हम क्या करेंगे? हमें कुछ सोचना होगा!"
            escalation_line = f"{wildcard.name}, ज़रा देखो! मेरे पास एक बहुत बढ़िया आईडिया है!"
            climax_line = f"अरे वाह! मज़ा आ गया! {twist_hi}!"
            ending_line = "सच्चे दोस्त हमेशा साथ निभाते हैं! और मज़ेदार कहानियों के लिए सब्सक्राइब करें!"
        else:
            hook_line = f"Wait! Look what {lead.name} just found in the jungle!"
            intro_line = f"{friend.name}, come quick! Look, {conflict_en}!"
            conflict_line = "Oh no! What do we do now? We need a quick plan!"
            escalation_line = f"Look, {wildcard.name}! I have a super fun idea!"
            climax_line = f"Yay! It worked! {twist_en}!"
            ending_line = "Best friends always help each other! Subscribe for more fun animal stories!"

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
                "actions": f"Big dramatic leap and {twist_en}",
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
