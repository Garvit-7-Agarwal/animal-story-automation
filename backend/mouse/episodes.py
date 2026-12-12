"""Original starter episodes for Pip's Pocket. Each beat drives narration and animation."""
from __future__ import annotations

import hashlib
import json
import re
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

Place = Literal["kitchen", "classroom", "bakery", "bus_stop", "garden", "library", "workshop"]
Prop = Literal["cheese", "pencil", "bread", "ticket", "seed", "book", "button", "coin", "letter", "umbrella"]
Move = Literal["arrive", "look", "startle", "think", "carry", "share", "work", "listen", "meet", "celebrate"]


class Beat(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    move: Move
    line: str = Field(min_length=4, max_length=170)


class Episode(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    title: str = Field(min_length=2, max_length=75)
    lesson: str = Field(min_length=3, max_length=120)
    language: Literal["en", "hi"]
    place: Place
    prop: Prop
    beats: list[Beat] = Field(min_length=5, max_length=7)

    @field_validator("beats")
    @classmethod
    def distinct_beats(cls, beats):
        if len({b.line.casefold() for b in beats}) != len(beats):
            raise ValueError("Each beat needs its own line.")
        return beats

    def fingerprint(self):
        words = " ".join(b.line for b in self.beats).casefold()
        return hashlib.sha256(" ".join(words.split()).encode()).hexdigest()

    def content_id(self):
        return hashlib.sha256(self.model_dump_json().encode()).hexdigest()[:24]


# The same framing and outcome are preserved across the two voice tracks.
STORIES = [
    ("moonlit-lunch", "kitchen", "cheese", ("The Moonlight Lunchbox", "चाँदनी वाला डिब्बा"),
     ("Even a small lunch can be shared.", "छोटा सा खाना भी बाँटा जा सकता है।"), [
        ("arrive", "I am the quiet kitchen. At bedtime, a small gray nose peeks through my wall.", "मैं रात की शांत रसोई हूँ। मेरी दीवार से एक छोटी सी भूरी नाक झाँकती है।"),
        ("look", "Pip has his school bag. A piece of cheese shines under my table.", "पिप अपना बस्ता लाया है। मेरी मेज़ के नीचे पनीर का एक टुकड़ा चमक रहा है।"),
        ("startle", "My fridge gives a loud hum. Pip freezes with one foot in the moonlight.", "मेरा फ्रिज अचानक घरघराता है। चाँदनी में पिप का एक पैर हवा में रुक जाता है।"),
        ("listen", "He counts to three. The hum stops. His ears pop up again.", "वह तीन तक गिनता है। आवाज़ थमती है। उसके कान फिर खड़े हो जाते हैं।"),
        ("carry", "He packs the cheese. At his door, his sister holds an empty lunch tin.", "वह पनीर उठा लेता है। दरवाज़े पर उसकी बहन खाली डिब्बा लिए खड़ी है।"),
        ("share", "Pip breaks it in two. Tomorrow, both lunchboxes will have a little moonlight inside.", "पिप आधा पनीर उसे देता है। कल दोनों के डिब्बों में थोड़ी सी चाँदनी होगी।")]),
    ("short-pencil", "classroom", "pencil", ("The Shortest Pencil", "सबसे छोटी पेंसिल"),
     ("Asking for help gives someone a chance to help.", "मदद माँगने से किसी को मदद करने का मौका मिलता है।"), [
        ("arrive", "Pip's pencil is shorter than his whisker. Today his class must draw a map.", "पिप की पेंसिल उसकी मूँछ से भी छोटी है। आज कक्षा में नक्शा बनाना है।"),
        ("work", "He draws the school gate. Snap! His last bit of lead falls out.", "वह स्कूल का फाटक बनाता है। चटाक! पेंसिल की नोक टूट जाती है।"),
        ("think", "He hides the broken tip. The road on his map ends at the gate.", "वह टूटी नोक छुपाता है। उसके नक्शे की सड़क फाटक पर ही रुक गई।"),
        ("meet", "May I borrow yours? he asks. A friend slides a pencil across the desk.", "क्या मुझे पेंसिल दोगे? वह पूछता है। दोस्त मेज़ पर अपनी पेंसिल सरकाता है।"),
        ("work", "Pip adds two homes and a bend in the road. His friend adds a tree.", "पिप दो घर और सड़क का मोड़ बनाता है। उसका दोस्त एक पेड़ बनाता है।"),
        ("celebrate", "Their teacher sees one map with two homes. Pip writes both names underneath.", "शिक्षिका को एक नक्शे में दो घर दिखते हैं। पिप नीचे दोनों के नाम लिखता है।")]),
    ("small-loaf", "bakery", "bread", ("The Crooked Little Loaf", "टेढ़ी सी रोटी"),
     ("A mistake can still become something good.", "गलती से भी कुछ अच्छा बन सकता है।"), [
        ("arrive", "At the bakery, Pip makes his very first loaf. One end sticks straight up.", "बेकरी में पिप अपनी पहली रोटी बनाता है। उसका एक सिरा ऊपर उठ गया है।"),
        ("look", "All the other loaves look like pillows. His looks like a little shoe.", "बाकी रोटियाँ तकियों जैसी हैं। उसकी रोटी एक छोटे जूते जैसी दिखती है।"),
        ("think", "He reaches for the bin. Then a warm, sweet smell tickles his nose.", "वह डिब्बे की ओर हाथ बढ़ाता है। तभी मीठी खुशबू उसकी नाक तक आती है।"),
        ("work", "He slices the crooked end. Inside, the bread is soft as a cloud.", "वह टेढ़ा सिरा काटता है। अंदर रोटी बादल जैसी मुलायम है।"),
        ("share", "The baker tastes a slice and asks for another. Pip wraps the rest.", "बेकर एक टुकड़ा चखता है और दूसरा माँगता है। पिप बाकी रोटी लपेटता है।"),
        ("celebrate", "He carries the funny little loaf home. Nobody leaves a single crumb.", "वह अपनी अनोखी रोटी घर ले जाता है। एक भी टुकड़ा बाकी नहीं बचता।")]),
    ("last-ticket", "bus_stop", "ticket", ("A Ticket in the Rain", "बारिश में एक टिकट"),
     ("Honesty matters even when nobody is watching.", "जब कोई न देखे, तब भी ईमानदारी मायने रखती है।"), [
        ("arrive", "Pip waits for the bus in the rain. A blue ticket sticks to his shoe.", "पिप बारिश में बस का इंतज़ार करता है। एक नीला टिकट उसके जूते पर चिपकता है।"),
        ("look", "His own pocket is empty. That ticket could take him all the way home.", "उसकी जेब खाली है। इस टिकट से वह सीधे घर पहुँच सकता है।"),
        ("listen", "Behind him, a little mouse whispers, I had it a minute ago.", "पीछे एक छोटी चुहिया कहती है, अभी तो मेरे पास था।"),
        ("meet", "Pip asks which color it was. Blue, she says, with a folded corner.", "पिप पूछता है, किस रंग का था? नीला, वह कहती है, एक कोना मुड़ा हुआ था।"),
        ("share", "There is the fold. Pip puts the ticket back into her paw.", "वही मुड़ा कोना है। पिप टिकट उसकी हथेली में रखता है।"),
        ("celebrate", "She waves from the bus. Pip walks home under the awnings, feeling light.", "वह बस से हाथ हिलाती है। पिप छज्जों के नीचे हल्के मन से घर चलता है।")]),
    ("sleeping-seed", "garden", "seed", ("The Seed That Slept In", "देर तक सोया बीज"),
     ("Some good things grow quietly.", "कई अच्छी चीज़ें चुपचाप बढ़ती हैं।"), [
        ("arrive", "Pip plants a seed beside the school steps. He gives it one spoon of water.", "पिप स्कूल की सीढ़ियों के पास बीज बोता है। वह एक चम्मच पानी डालता है।"),
        ("look", "On Monday, just dirt. On Tuesday, dirt again. Did his seed fall asleep?", "सोमवार को बस मिट्टी। मंगलवार को भी मिट्टी। क्या उसका बीज सो गया?"),
        ("think", "He wants to dig it up and look. His paw stops just above the soil.", "वह खोदकर देखना चाहता है। मिट्टी के ठीक ऊपर उसका हाथ रुक जाता है।"),
        ("work", "He pulls out a weed instead. All week he brings his little spoon.", "वह एक खरपतवार निकाल देता है। पूरे हफ्ते अपना छोटा चम्मच लाता है।"),
        ("look", "On Friday, a green hook lifts one crumb of earth. Pip lies down to see.", "शुक्रवार को हरी कोंपल मिट्टी का कण उठाती है। पिप झुककर उसे देखता है।"),
        ("celebrate", "While he was waiting, his seed was working. He leaves the sprout in the sun.", "जब वह इंतज़ार कर रहा था, बीज अपना काम कर रहा था। वह कोंपल को धूप में छोड़ता है।")]),
]


def starters(language="en"):
    col = 0 if language == "en" else 1
    return {slug: Episode(title=titles[col], lesson=lessons[col], language=language,
                          place=place, prop=prop, beats=[Beat(move=b[0], line=b[col+1]) for b in beats])
            for slug, place, prop, titles, lessons, beats in STORIES}


def story_prompt(language, prior_titles, place, prop):
    language_name = "simple English" if language == "en" else "simple Hindi written in Devanagari"
    return (
        "Write an ORIGINAL quiet little picture-book story about Pip, a small gray mouse in a red scarf "
        "who does ordinary human things. Give him a concrete wish, a problem, a choice, and an earned "
        "gentle lesson in the ending. Use expressive physical actions and one sensory detail. "
        f"Use {language_name} for the title, lesson and all narration. Place is {place}. Prop is {prop}. "
        "Write six beats of 7 to 14 spoken words each. Avoid stock slogans and extra characters. "
        "For each move choose arrive, look, startle, think, carry, share, work, listen, meet or celebrate. "
        f"Avoid these recent stories: {json.dumps(prior_titles[-35:],ensure_ascii=False)}. "
        'Return only JSON: {"title":"...","lesson":"...","language":"'+language+
        '","place":"'+place+'","prop":"'+prop+'","beats":[{"move":"arrive","line":"..."}]}.'
    )


def story_words(episode):
    return set(tuple(words[i:i+4]) for words in [[w.casefold() for w in re.findall(r"[^\s.,!?।]+", " ".join(b.line for b in episode.beats))]]
               for i in range(max(0, len(words)-3)))
