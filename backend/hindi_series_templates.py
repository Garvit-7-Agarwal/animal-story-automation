"""Rich 10-Part Connected Hindi Kids Animal Story Series Templates (Narrator + Silent Expressive Animals)."""

from __future__ import annotations

import random
from typing import Any, Dict, List, Tuple

CHAR_HINDI_MAP: Dict[str, Tuple[str, str]] = {
    "momo": ("मोमो बंदर", "मोमो"),
    "golu": ("गोलू हाथी", "गोलू"),
    "sheru": ("शेरू शेर", "शेरू"),
    "chintu": ("चिंटू खरगोश", "चिंटू"),
    "bholu": ("भोलू भालू", "भोलू"),
    "piku": ("पीकू पांडा", "पीकू"),
    "mimi": ("मिमी बिल्ली", "मिमी"),
    "bruno": ("ब्रूनो पिल्ला", "ब्रूनो"),
    "dottie": ("डॉटी हिरन", "डॉटी"),
    "koko": ("कोको लोमड़ी", "कोको"),
}


def _hi_full(slug: str) -> str:
    return CHAR_HINDI_MAP.get(slug, (slug.title(), slug.title()))[0]


def _hi_short(slug: str) -> str:
    return CHAR_HINDI_MAP.get(slug, (slug.title(), slug.title()))[1]


def build_10_part_series_payload(
    category: str,
    char_slugs: List[str],
    series_index: int = 1,
) -> Dict[str, Any]:
    """Build a cohesive 10-part connected Hindi story series (~58s per part) ending with a clear सीख."""
    lead = char_slugs[0]
    friend = char_slugs[1] if len(char_slugs) > 1 else char_slugs[0]
    wildcard = char_slugs[2] if len(char_slugs) > 2 else friend

    lf, ls = _hi_full(lead), _hi_short(lead)
    ff, fs = _hi_full(friend), _hi_short(friend)
    wf, ws = _hi_full(wildcard), _hi_short(wildcard)

    funny_themes = [
        {
            "series_title_hi": f"{ls} और {fs} के उड़ते लड्डू",
            "series_title_en": f"{lead.title()} & {friend.title()}'s Flying Laddoo Chaos",
            "theme": "Funny teamwork, sharing, and honest friendship",
            "moral_hi": "सीख: लालच में अकेले भागने से गड़बड़ होती है, लेकिन सच्चे दोस्तों के साथ बाँटकर खाने में असली मज़ा है!",
            "mc_item": "सुनहरे बेसन के लड्डू की थाली",
            "mc_goal": "जंगल के मेले के लिए बने खास लड्डू बचाना",
            "envs": ["cozy_treehouse_bakery", "sunny_jungle_clearing", "misty_river_bridge", "animal_school_courtyard", "starlit_campfire_glade"],
        },
        {
            "series_title_hi": f"{ls} की अजब-गजब छींक मशीन",
            "series_title_en": f"{lead.title()}'s Crazy Jungle Invention",
            "theme": "Playful curiosity, patience, and helping friends",
            "moral_hi": "सीख: बिना सोचे-समझे शॉर्टकट लेने से काम बिगड़ सकता है, समझदारी और सब्र से हर मुश्किल हल होती है!",
            "mc_item": "नटखट बांस की गुलेल गाड़ी",
            "mc_goal": "आम के बाग से पके आम बिना नुकसान के उतारना",
            "envs": ["sunny_jungle_clearing", "animal_school_courtyard", "misty_river_bridge", "cozy_treehouse_bakery", "rainbow_waterfall_cave"],
        },
        {
            "series_title_hi": f"{ls} और {ws} का अनोखा नाच मुकाबला",
            "series_title_en": f"{lead.title()} & {wildcard.title()}'s Silly Dance Show",
            "theme": "Comedy, confidence, and encouraging shy friends",
            "moral_hi": "सीख: दूसरों का मज़ाक उड़ाने की बजाय उनका हौसला बढ़ाना चाहिए, तभी सब मिलकर जीतते हैं!",
            "mc_item": "चमकीला ढोल और घूँघरू",
            "mc_goal": "चाँदनी रात के मेले में सबसे मज़ेदार शो दिखाना",
            "envs": ["animal_school_courtyard", "sunny_jungle_clearing", "cozy_treehouse_bakery", "rainbow_waterfall_cave", "starlit_campfire_glade"],
        },
    ]

    emotional_themes = [
        {
            "series_title_hi": f"बारिश में {ls} और प्यारा वादा",
            "series_title_en": f"{lead.title()}'s Rainy Day Promise",
            "theme": "Emotional friendship, kindness, and keeping promises",
            "moral_hi": "सीख: सच्चा दोस्त वही होता है जो बारिश, आँधी और मुश्किल वक़्त में भी आपका हाथ कभी न छोड़े!",
            "mc_item": "बड़ा हरा केले का पत्ता और गरम कंबल",
            "mc_goal": "तूफ़ानी बारिश में भूले हुए छोटे दोस्त को घर पहुँचाना",
            "envs": ["sunny_jungle_clearing", "misty_river_bridge", "rainbow_waterfall_cave", "cozy_treehouse_bakery", "starlit_campfire_glade"],
        },
        {
            "series_title_hi": f"{ls} का खोया हुआ चमकीला तारा",
            "series_title_en": f"{lead.title()}'s Lost Wishing Star",
            "theme": "Love, empathy, and caring for elders and friends",
            "moral_hi": "सीख: किसी को खुशी देने के लिए की गई छोटी-सी मदद भी दुनिया का सबसे बड़ा जादू बन जाती है!",
            "mc_item": "जुगनुओं से भरी काँच की लालटेन",
            "mc_goal": "अँधेरे में रास्ता भटके दोस्त को उजाला दिखाना",
            "envs": ["starlit_campfire_glade", "rainbow_waterfall_cave", "misty_river_bridge", "sunny_jungle_clearing", "cozy_treehouse_bakery"],
        },
        {
            "series_title_hi": f"नदी पार और {fs} की हिम्मत",
            "series_title_en": f"Across the River: {friend.title()}'s Courage",
            "theme": "Overcoming fear with true friends",
            "moral_hi": "सीख: डर कितना भी बड़ा हो, दोस्तों का प्यार और अपनी हिम्मत हर डर को हरा देती है!",
            "mc_item": "मज़बूत लकड़ी का पुराना पुल",
            "mc_goal": "बीमार दादी के लिए पहाड़ी से मीठी जड़ी-बूटी लाना",
            "envs": ["misty_river_bridge", "sunny_jungle_clearing", "rainbow_waterfall_cave", "starlit_campfire_glade", "cozy_treehouse_bakery"],
        },
    ]

    is_emotional = category in ("emotional_friendship", "family_story", "inspirational", "rescue_mission")
    pool = emotional_themes if is_emotional else funny_themes
    arc = pool[(series_index - 1) % len(pool)]
    envs = arc["envs"]
    item = arc["mc_item"]
    goal = arc["mc_goal"]
    moral = arc["moral_hi"]

    # 10 connected episode beats: ending_state[i] directly feeds opening_bridge[i+1]
    episode_specs: List[Dict[str, Any]] = [
        {
            "part": 1,
            "ep_title_hi": "अनोखी शुरुआत",
            "env_a": envs[0],
            "env_b": envs[1],
            "key_scene": 3,
            "bridge_from_prev": "",
            "ending_state": f"अचानक {item} हवा में उछलकर तेज़ बहती नदी की तरफ लटक गया और {ls} व {fs} की आँखें फटी की फटी रह गईं!",
            "scenes": [
                (
                    f"सुबह की मीठी धूप में {lf} और {ff} बड़े चाव से {goal} की तैयारी कर रहे थे। दोनों चुपचाप इशारों में मुस्कुराते हुए काम में लगे थे।",
                    [lead, friend],
                    {lead: "happy", friend: "happy"},
                    {lead: {"gaze": "look_partner", "movement": "hop", "cue": "sparkle"}, friend: {"gaze": "look_partner", "movement": "nod", "cue": "heart"}},
                    "dynamic_zoom_in",
                ),
                (
                    f"तभी {lf} की नज़र पास रखी {item} पर पड़ी और उसकी चमकती आँखें लालच और मस्ती से बड़ी हो गईं। {ff} ने सिर हिलाकर उसे सावधान रहने का इशारा किया।",
                    [lead, friend],
                    {lead: "excited", friend: "curious"},
                    {lead: {"gaze": "look_right", "movement": "walk_in", "cue": "sparkle"}, friend: {"gaze": "look_left", "movement": "nod", "cue": "question"}},
                    "pan_left_to_right",
                ),
                (
                    f"मगर {ls} कहाँ मानने वाला था! उसने धीरे-से पंजा बढ़ाया ही था कि उसका पैर फिसल गया और पूरी {item} हवा में उछल गई।",
                    [lead, friend],
                    {lead: "surprised", friend: "worried"},
                    {lead: {"gaze": "look_up", "movement": "celebrate_jump", "cue": "exclamation"}, friend: {"gaze": "wide", "movement": "shiver", "cue": "sweat"}},
                    "comedy_shake_punch",
                ),
                (
                    f"दोनों ने पकड़ने के लिए छलाँग लगाई, लेकिन तभी तेज़ हवा का झोंका आया और {item} उड़ती हुई जंगल की गहरी झाड़ियों के पार निकल गई।",
                    [lead, friend],
                    {lead: "worried", friend: "nervous"},
                    {lead: {"gaze": "look_right", "movement": "hop", "cue": "sweat"}, friend: {"gaze": "look_right", "movement": "walk_in", "cue": "exclamation"}},
                    "wide_establishing_tilt",
                ),
                (
                    f"अचानक {item} हवा में उछलकर तेज़ बहती नदी की तरफ लटक गया और {ls} व {fs} की आँखें फटी की फटी रह गईं! अब आगे क्या होगा, जानिए पार्ट 2 में!",
                    [lead, friend],
                    {lead: "surprised", friend: "worried"},
                    {lead: {"gaze": "wide", "movement": "shiver", "cue": "question"}, friend: {"gaze": "wide", "movement": "nod", "cue": "exclamation"}},
                    "close_up_reaction",
                ),
            ],
        },
        {
            "part": 2,
            "ep_title_hi": "नदी किनारे का झटका",
            "env_a": envs[1],
            "env_b": envs[2],
            "key_scene": 3,
            "bridge_from_prev": f"जहाँ पिछले भाग में {item} नदी की तरफ लटक गया था",
            "ending_state": f"तभी पानी के बीच से एक गोल-मटोल नाव हिलने लगी और {ws} भी उनके सामने फँस गया!",
            "scenes": [
                (
                    f"पिछले भाग में {item} नदी के किनारे लटक गया था! वहीं से {lf} और {ff} साँस रोके धीरे-धीरे किनारे की ओर बढ़े।",
                    [lead, friend],
                    {lead: "nervous", friend: "worried"},
                    {lead: {"gaze": "look_right", "movement": "walk_in", "cue": "sweat"}, friend: {"gaze": "look_right", "movement": "gentle_sway", "cue": "sweat"}},
                    "dynamic_zoom_in",
                ),
                (
                    f"{fs} ने अपनी आँखों से एक लंबी लता की तरफ इशारा किया और दोनों ने मिलकर धीरे-से उसे खींचने का प्लान बनाया।",
                    [lead, friend],
                    {lead: "determined", friend: "curious"},
                    {lead: {"gaze": "look_partner", "movement": "nod", "cue": "sparkle"}, friend: {"gaze": "look_up", "movement": "nod", "cue": "question"}},
                    "pan_left_to_right",
                ),
                (
                    f"जैसे ही {ls} ने लता पकड़ी, तभी दौड़ते हुए {wf} आ धमके और अनजाने में सीधा {ls} की पीठ से टकरा गए!",
                    [lead, friend, wildcard],
                    {lead: "surprised", friend: "worried", wildcard: "excited"},
                    {lead: {"gaze": "wide", "movement": "shiver", "cue": "exclamation"}, friend: {"gaze": "wide", "movement": "hop", "cue": "sweat"}, wildcard: {"gaze": "look_left", "movement": "walk_in", "cue": "sparkle"}},
                    "comedy_shake_punch",
                ),
                (
                    f"धड़ाम! तीनों लुढ़कते हुए नदी किनारे रखी छोटी लकड़ी की नाव में जा गिरे, और नाव की रस्सी झटके से खुल गई।",
                    [lead, friend, wildcard],
                    {lead: "nervous", friend: "surprised", wildcard: "worried"},
                    {lead: {"gaze": "look_up", "movement": "gentle_sway", "cue": "sweat"}, friend: {"gaze": "wide", "movement": "shiver", "cue": "exclamation"}, wildcard: {"gaze": "look_partner", "movement": "shiver", "cue": "sweat"}},
                    "wide_establishing_tilt",
                ),
                (
                    f"पानी की लहरों पर गोल-मटोल नाव डोलने लगी और {ws} भी उनके साथ बहने लगा! क्या ये बच पाएंगे? देखिए पार्ट 3 में!",
                    [lead, friend, wildcard],
                    {lead: "worried", friend: "nervous", wildcard: "surprised"},
                    {lead: {"gaze": "wide", "movement": "shiver", "cue": "question"}, friend: {"gaze": "look_partner", "movement": "nod", "cue": "sweat"}, wildcard: {"gaze": "wide", "movement": "hop", "cue": "exclamation"}},
                    "close_up_reaction",
                ),
            ],
        },
        {
            "part": 3,
            "ep_title_hi": "चक्करदार सफ़र",
            "env_a": envs[2],
            "env_b": envs[3],
            "key_scene": 4,
            "bridge_from_prev": "नदी की लहरों में डोलती हुई नाव",
            "ending_state": f"तीनों एक रहस्यमयी पत्थर की गुफा के मुँह पर आ रुके जहाँ अंदर से अजीब रोशनी आ रही थी!",
            "scenes": [
                (
                    f"पिछले भाग में डोलती नाव में फँसे {ls}, {fs} और {ws} अपनी आँखें गोल-गोल घुमाकर किनारे की तलाश करने लगे।",
                    [lead, friend, wildcard],
                    {lead: "worried", friend: "nervous", wildcard: "curious"},
                    {lead: {"gaze": "look_left", "movement": "gentle_sway", "cue": "sweat"}, friend: {"gaze": "look_right", "movement": "shiver", "cue": "question"}, wildcard: {"gaze": "look_left", "movement": "nod", "cue": "none"}},
                    "pan_left_to_right",
                ),
                (
                    f"{fs} ने हिम्मत दिखाकर अपने दोनों हाथों से चप्पू की तरह पानी काटना शुरू किया और {ws} को भी इशारे से बुलाया।",
                    [friend, wildcard],
                    {friend: "determined", wildcard: "happy"},
                    {friend: {"gaze": "look_partner", "movement": "hop", "cue": "sparkle"}, wildcard: {"gaze": "look_partner", "movement": "nod", "cue": "sparkle"}},
                    "dynamic_zoom_in",
                ),
                (
                    f"लेकिन नाव संभलती, इससे पहले ही एक छोटी मस्तीखोर मछली ने उछलकर {ls} की नाक पर पानी का फव्वारा मार दिया!",
                    [lead, friend, wildcard],
                    {lead: "surprised", friend: "laughing", wildcard: "laughing"},
                    {lead: {"gaze": "wide", "movement": "shiver", "cue": "exclamation"}, friend: {"gaze": "happy_squint", "movement": "bounce_joy", "cue": "sparkle"}, wildcard: {"gaze": "happy_squint", "movement": "bounce_joy", "cue": "heart"}},
                    "comedy_shake_punch",
                ),
                (
                    f"हँसी-ठिठोली के बीच अचानक नाव एक शांत किनारे से टकराई और तीनों झटके से मुलायम हरी घास पर जा लुढ़के।",
                    [lead, friend, wildcard],
                    {lead: "happy", friend: "excited", wildcard: "amazed"},
                    {lead: {"gaze": "look_up", "movement": "hop", "cue": "sparkle"}, friend: {"gaze": "look_right", "movement": "walk_in", "cue": "sparkle"}, wildcard: {"gaze": "wide", "movement": "nod", "cue": "exclamation"}},
                    "wide_establishing_tilt",
                ),
                (
                    f"जब उन्होंने आँखें खोलीं, तो वे एक रहस्यमयी पत्थर की गुफा के पास थे जहाँ अंदर से हल्की सुनहरी रोशनी चमक रही थी! आगे देखिए पार्ट 4!",
                    [lead, friend, wildcard],
                    {lead: "curious", friend: "amazed", wildcard: "surprised"},
                    {lead: {"gaze": "look_right", "movement": "gentle_sway", "cue": "question"}, friend: {"gaze": "wide", "movement": "nod", "cue": "sparkle"}, wildcard: {"gaze": "look_right", "movement": "walk_in", "cue": "question"}},
                    "close_up_reaction",
                ),
            ],
        },
        {
            "part": 4,
            "ep_title_hi": "चमकीली गुफा का राज़",
            "env_a": envs[2],
            "env_b": envs[4],
            "key_scene": 3,
            "bridge_from_prev": "चमकीली रोशनी वाली रहस्यमयी गुफा का दरवाज़ा",
            "ending_state": f"गुफा के अंदर उन्हें {item} तो दिखी, मगर उसके पास एक बड़ा साया हिलता हुआ नज़र आया!",
            "scenes": [
                (
                    f"गुफा की चमकती रोशनी देख {ls}, {fs} और {ws} दबे पाँव अंदर बढ़े। हर कदम पर उनकी उत्सुकता और डर दोनों बढ़ रहे थे।",
                    [lead, friend, wildcard],
                    {lead: "curious", friend: "nervous", wildcard: "curious"},
                    {lead: {"gaze": "look_right", "movement": "walk_in", "cue": "question"}, friend: {"gaze": "look_left", "movement": "shiver", "cue": "sweat"}, wildcard: {"gaze": "look_right", "movement": "walk_in", "cue": "none"}},
                    "dynamic_zoom_in",
                ),
                (
                    f"अंदर की दीवारों पर रंग-बिरंगे जुगनू चमक रहे थे! यह खूबसूरत नज़ारा देखकर {fs} का डर पल भर में मुस्कान में बदल गया।",
                    [friend, wildcard],
                    {friend: "amazed", wildcard: "happy"},
                    {friend: {"gaze": "look_up", "movement": "bounce_joy", "cue": "sparkle"}, wildcard: {"gaze": "look_up", "movement": "nod", "cue": "heart"}},
                    "wide_establishing_tilt",
                ),
                (
                    f"तभी {ls} ने एक कोने की ओर उंगली से इशारा किया—वहाँ एक बड़े पत्थर पर उनकी खोई हुई {item} सुरक्षित रखी थी!",
                    [lead, friend, wildcard],
                    {lead: "excited", friend: "amazed", wildcard: "happy"},
                    {lead: {"gaze": "look_right", "movement": "celebrate_jump", "cue": "sparkle"}, friend: {"gaze": "wide", "movement": "hop", "cue": "heart"}, wildcard: {"gaze": "look_left", "movement": "hop", "cue": "sparkle"}},
                    "pan_left_to_right",
                ),
                (
                    f"जैसे ही तीनों खुशी से उछलते हुए आगे बढ़े, अचानक गुफा के दूसरे कोने से खुर्र-खुर्र की तेज़ आवाज़ गूँज उठी।",
                    [lead, friend, wildcard],
                    {lead: "surprised", friend: "worried", wildcard: "nervous"},
                    {lead: {"gaze": "wide", "movement": "shiver", "cue": "exclamation"}, friend: {"gaze": "look_left", "movement": "shiver", "cue": "sweat"}, wildcard: {"gaze": "wide", "movement": "shiver", "cue": "question"}},
                    "comedy_shake_punch",
                ),
                (
                    f"पत्थर के पीछे एक बड़ा-सा साया धीरे-धीरे हिलता नज़र आया! तीनों काँपते हुए एक-दूसरे से चिपक गए। कौन है वहाँ? देखिए पार्ट 5!",
                    [lead, friend, wildcard],
                    {lead: "nervous", friend: "worried", wildcard: "surprised"},
                    {lead: {"gaze": "look_right", "movement": "shiver", "cue": "sweat"}, friend: {"gaze": "look_right", "movement": "shiver", "cue": "question"}, wildcard: {"gaze": "wide", "movement": "shiver", "cue": "exclamation"}},
                    "close_up_reaction",
                ),
            ],
        },
        {
            "part": 5,
            "ep_title_hi": "पत्थर के पीछे कौन?",
            "env_a": envs[4],
            "env_b": envs[3],
            "key_scene": 3,
            "bridge_from_prev": "गुफा में पत्थर के पीछे हिलता बड़ा साया",
            "ending_state": f"नन्ही गिलहरी रोते हुए अपने खोए परिवार की ओर इशारा करने लगी और दोस्तों के दिल पिघल गए!",
            "scenes": [
                (
                    f"गुफा में उस बड़े साए को देख {ls} ने हिम्मत जुटाई और अपने दोनों दोस्तों के आगे खड़ा होकर सावधानी से झाँका।",
                    [lead, friend, wildcard],
                    {lead: "determined", friend: "nervous", wildcard: "worried"},
                    {lead: {"gaze": "look_right", "movement": "walk_in", "cue": "exclamation"}, friend: {"gaze": "look_partner", "movement": "shiver", "cue": "sweat"}, wildcard: {"gaze": "look_partner", "movement": "nod", "cue": "none"}},
                    "dynamic_zoom_in",
                ),
                (
                    f"लेकिन यह क्या! साए के पीछे कोई राक्षस नहीं, बल्कि दीवार पर पड़ती एक नन्ही, डरी हुई गिलहरी की परछाई थी।",
                    [lead, friend],
                    {lead: "surprised", friend: "emotional"},
                    {lead: {"gaze": "wide", "movement": "nod", "cue": "question"}, friend: {"gaze": "teary", "movement": "gentle_sway", "cue": "heart"}},
                    "close_up_reaction",
                ),
                (
                    f"वह नन्ही गिलहरी भूख और डर से काँप रही थी और उसी ने गलती से {item} को खाई से बचाकर अंदर रखा था।",
                    [lead, friend, wildcard],
                    {lead: "emotional", friend: "warm", wildcard: "emotional"},
                    {lead: {"gaze": "teary", "movement": "gentle_sway", "cue": "heart"}, friend: {"gaze": "look_partner", "movement": "nod", "cue": "heart"}, wildcard: {"gaze": "teary", "movement": "nod", "cue": "none"}},
                    "pan_left_to_right",
                ),
                (
                    f"{fs} और {ws} ने तुरंत प्यार से सिर सहलाया और अपनी {item} में से एक हिस्सा नन्ही मेहमान के आगे बढ़ा दिया।",
                    [friend, wildcard],
                    {friend: "happy", wildcard: "warm"},
                    {friend: {"gaze": "happy_squint", "movement": "nod", "cue": "heart"}, wildcard: {"gaze": "look_partner", "movement": "hop", "cue": "heart"}},
                    "dynamic_zoom_in",
                ),
                (
                    f"गिलहरी ने अपनी आँखों के आँसू पोंछे और बाहर घने जंगल के ऊँचे पेड़ की तरफ इशारा किया जहाँ उसका घर था! आगे क्या होगा? पार्ट 6 देखें!",
                    [lead, friend, wildcard],
                    {lead: "determined", friend: "emotional", wildcard: "warm"},
                    {lead: {"gaze": "look_right", "movement": "nod", "cue": "sparkle"}, friend: {"gaze": "teary", "movement": "gentle_sway", "cue": "heart"}, wildcard: {"gaze": "look_right", "movement": "nod", "cue": "none"}},
                    "wide_establishing_tilt",
                ),
            ],
        },
        {
            "part": 6,
            "ep_title_hi": "ऊँचे पहाड़ की चढ़ाई",
            "env_a": envs[0],
            "env_b": envs[3],
            "key_scene": 4,
            "bridge_from_prev": "गुफा से बाहर निकलकर ऊँचे पेड़ वाले रास्ते की ओर निकलना",
            "ending_state": f"अचानक तेज़ आँधी और गड़गड़ाहट शुरू हो गई और रास्ता घने कोहरे में छिप गया!",
            "scenes": [
                (
                    f"गुफा से बाहर निकलकर {lf}, {ff} और {wf} उस नन्हे दोस्त को घर पहुँचाने के लिए पहाड़ी रास्ते पर चल पड़े।",
                    [lead, friend, wildcard],
                    {lead: "determined", friend: "happy", wildcard: "excited"},
                    {lead: {"gaze": "look_right", "movement": "walk_in", "cue": "sparkle"}, friend: {"gaze": "look_partner", "movement": "hop", "cue": "heart"}, wildcard: {"gaze": "look_right", "movement": "walk_in", "cue": "none"}},
                    "pan_left_to_right",
                ),
                (
                    f"रास्ते में {ws} बार-बार छोटे पत्थरों से ठोकर खाकर लुढ़कता, जिसे देखकर बाकी दोनों अपनी हँसी नहीं रोक पाते थे।",
                    [lead, friend, wildcard],
                    {lead: "laughing", friend: "laughing", wildcard: "surprised"},
                    {lead: {"gaze": "happy_squint", "movement": "bounce_joy", "cue": "sparkle"}, friend: {"gaze": "happy_squint", "movement": "bounce_joy", "cue": "none"}, wildcard: {"gaze": "wide", "movement": "shiver", "cue": "exclamation"}},
                    "comedy_shake_punch",
                ),
                (
                    f"जब चढ़ाई बहुत खड़ी आई, तो {ls} और {fs} ने एक-दूसरे का हाथ थामा और बारी-बारी से सबने ऊपर कदम रखा।",
                    [lead, friend],
                    {lead: "determined", friend: "warm"},
                    {lead: {"gaze": "look_partner", "movement": "nod", "cue": "heart"}, friend: {"gaze": "look_partner", "movement": "hop", "cue": "heart"}},
                    "dynamic_zoom_in",
                ),
                (
                    f"तभी आसमान में काले बादल छा गए और ठंडी हवा तेज़ झोंकों में बदल गई। पत्तों की सरसराहट से सब चौंक गए।",
                    [lead, friend, wildcard],
                    {lead: "worried", friend: "nervous", wildcard: "worried"},
                    {lead: {"gaze": "look_up", "movement": "shiver", "cue": "sweat"}, friend: {"gaze": "look_up", "movement": "shiver", "cue": "exclamation"}, wildcard: {"gaze": "wide", "movement": "shiver", "cue": "sweat"}},
                    "wide_establishing_tilt",
                ),
                (
                    f"अचानक तेज़ आँधी और गड़गड़ाहट शुरू हो गई और आगे का रास्ता घने कोहरे में छिप गया! अब ये कहाँ जाएंगे? देखिए पार्ट 7!",
                    [lead, friend, wildcard],
                    {lead: "nervous", friend: "worried", wildcard: "nervous"},
                    {lead: {"gaze": "wide", "movement": "shiver", "cue": "question"}, friend: {"gaze": "look_partner", "movement": "shiver", "cue": "sweat"}, wildcard: {"gaze": "wide", "movement": "shiver", "cue": "exclamation"}},
                    "close_up_reaction",
                ),
            ],
        },
        {
            "part": 7,
            "ep_title_hi": "अँधेरे में जुगनुओं का साथ",
            "env_a": envs[4],
            "env_b": envs[4],
            "key_scene": 3,
            "bridge_from_prev": "तेज़ आँधी और कोहरे में छिपा रास्ता",
            "ending_state": f"जुगनुओं की रोशनी के पीछे उन्हें एक टूटा हुआ लकड़ी का पुल दिखाई दिया!",
            "scenes": [
                (
                    f"कोहरे में रास्ता छिपते ही {fs} थोड़ा घबराकर रुक गया, लेकिन {ls} ने प्यार से उसके कंधे पर हाथ रखकर हौसला दिया।",
                    [lead, friend],
                    {lead: "warm", friend: "emotional"},
                    {lead: {"gaze": "look_partner", "movement": "nod", "cue": "heart"}, friend: {"gaze": "teary", "movement": "gentle_sway", "cue": "heart"}},
                    "close_up_reaction",
                ),
                (
                    f"तभी {ws} ने अपनी आँखें आसमान की तरफ उठाईं—चमकीले जुगनुओं का एक पूरा झुंड उनके चारों तरफ नाचने लगा!",
                    [lead, friend, wildcard],
                    {lead: "amazed", friend: "amazed", wildcard: "excited"},
                    {lead: {"gaze": "look_up", "movement": "gentle_sway", "cue": "sparkle"}, friend: {"gaze": "wide", "movement": "hop", "cue": "sparkle"}, wildcard: {"gaze": "look_up", "movement": "bounce_joy", "cue": "sparkle"}},
                    "wide_establishing_tilt",
                ),
                (
                    f"जुगनुओं ने मानो जंगल के नन्हें दोस्तों का हाथ थाम लिया हो, और पूरा अँधेरा रास्ता सुनहरी रोशनी से जगमगा उठा।",
                    [lead, friend, wildcard],
                    {lead: "happy", friend: "happy", wildcard: "happy"},
                    {lead: {"gaze": "look_right", "movement": "walk_in", "cue": "sparkle"}, friend: {"gaze": "happy_squint", "movement": "hop", "cue": "heart"}, wildcard: {"gaze": "look_left", "movement": "nod", "cue": "sparkle"}},
                    "pan_left_to_right",
                ),
                (
                    f"मौसम शांत होते ही तीनों मुस्कुराते हुए आगे बढ़े, लेकिन तभी उनके कदम एक खाई के किनारे आकर ठहर गए।",
                    [lead, friend, wildcard],
                    {lead: "curious", friend: "surprised", wildcard: "worried"},
                    {lead: {"gaze": "look_right", "movement": "walk_in", "cue": "question"}, friend: {"gaze": "wide", "movement": "shiver", "cue": "exclamation"}, wildcard: {"gaze": "look_right", "movement": "nod", "cue": "sweat"}},
                    "dynamic_zoom_in",
                ),
                (
                    f"जुगनुओं की रोशनी में उन्हें सामने एक टूटा हुआ लकड़ी का पुल दिखाई दिया, और उस पार गिलहरी का घर था! कैसे पार करेंगे? देखिए पार्ट 8!",
                    [lead, friend, wildcard],
                    {lead: "worried", friend: "determined", wildcard: "curious"},
                    {lead: {"gaze": "look_right", "movement": "gentle_sway", "cue": "question"}, friend: {"gaze": "look_right", "movement": "nod", "cue": "exclamation"}, wildcard: {"gaze": "wide", "movement": "nod", "cue": "sweat"}},
                    "close_up_reaction",
                ),
            ],
        },
        {
            "part": 8,
            "ep_title_hi": "जुगाड़ का अनोखा पुल",
            "env_a": envs[2],
            "env_b": envs[0],
            "key_scene": 3,
            "bridge_from_prev": "खाई के किनारे टूटा हुआ लकड़ी का पुल",
            "ending_state": f"आखिरकार पुल पार तो हो गया, मगर अचानक {ws} का पैर कीचड़ में फँसकर बड़ा गुब्बारा बन गया!",
            "scenes": [
                (
                    f"टूटे पुल को देख सब सोच में पड़ गए, तभी {fs} की आँखों में एक चमक आई—उसने पास पड़ी मज़बूत टहनियों की ओर देखा।",
                    [lead, friend, wildcard],
                    {lead: "curious", friend: "excited", wildcard: "curious"},
                    {lead: {"gaze": "look_partner", "movement": "nod", "cue": "question"}, friend: {"gaze": "look_left", "movement": "hop", "cue": "sparkle"}, wildcard: {"gaze": "look_partner", "movement": "nod", "cue": "none"}},
                    "dynamic_zoom_in",
                ),
                (
                    f"बिना एक शब्द कहे तीनों ने टीम बनाई: {ls} रस्सियाँ लाया, {fs} ने लट्ठे उठाए और {ws} ने सब कुछ कसकर बाँध दिया।",
                    [lead, friend, wildcard],
                    {lead: "determined", friend: "determined", wildcard: "happy"},
                    {lead: {"gaze": "look_right", "movement": "walk_in", "cue": "sparkle"}, friend: {"gaze": "look_left", "movement": "nod", "cue": "sparkle"}, wildcard: {"gaze": "happy_squint", "movement": "hop", "cue": "none"}},
                    "pan_left_to_right",
                ),
                (
                    f"देखते ही देखते रंग-बिरंगी बेलों से सजा नया सुरक्षित पुल तैयार हो गया और सबने खुशी से एक-दूसरे को ताली दी।",
                    [lead, friend, wildcard],
                    {lead: "happy", friend: "laughing", wildcard: "excited"},
                    {lead: {"gaze": "happy_squint", "movement": "celebrate_jump", "cue": "sparkle"}, friend: {"gaze": "look_partner", "movement": "bounce_joy", "cue": "heart"}, wildcard: {"gaze": "happy_squint", "movement": "celebrate_jump", "cue": "sparkle"}},
                    "wide_establishing_tilt",
                ),
                (
                    f"एक-एक करके सब पुल पार कर गए, लेकिन जैसे ही {ws} दूसरी तरफ उतरा, नीचे मुलायम गीली मिट्टी उसका इंतज़ार कर रही थी!",
                    [lead, friend, wildcard],
                    {lead: "surprised", friend: "surprised", wildcard: "nervous"},
                    {lead: {"gaze": "wide", "movement": "hop", "cue": "exclamation"}, friend: {"gaze": "wide", "movement": "nod", "cue": "question"}, wildcard: {"gaze": "look_up", "movement": "shiver", "cue": "sweat"}},
                    "comedy_shake_punch",
                ),
                (
                    f"छपाक! कीचड़ में {ws} का पैर फँस गया और वह ऊपर से नीचे तक चॉकलेटी लड्डू जैसा दिखने लगा! आगे की मस्ती देखिए पार्ट 9 में!",
                    [lead, friend, wildcard],
                    {lead: "laughing", friend: "laughing", wildcard: "worried"},
                    {lead: {"gaze": "happy_squint", "movement": "bounce_joy", "cue": "sparkle"}, friend: {"gaze": "happy_squint", "movement": "bounce_joy", "cue": "heart"}, wildcard: {"gaze": "wide", "movement": "shiver", "cue": "question"}},
                    "close_up_reaction",
                ),
            ],
        },
        {
            "part": 9,
            "ep_title_hi": "घर के बिल्कुल करीब",
            "env_a": envs[0],
            "env_b": envs[3],
            "key_scene": 4,
            "bridge_from_prev": f"कीचड़ से सने {ws} को दोस्तों द्वारा बाहर निकालना",
            "ending_state": f"नन्हा मेहमान अपने परिवार से मिला और तभी पूरे जंगल के जानवर एक बड़े इनाम के साथ वहाँ पहुँच गए!",
            "scenes": [
                (
                    f"कीचड़ से सने {ws} को देख पहले तो सब हँसे, फिर {ls} और {fs} ने हाथ पकड़कर उसे झटपट बाहर खींच लिया।",
                    [lead, friend, wildcard],
                    {lead: "happy", friend: "warm", wildcard: "happy"},
                    {lead: {"gaze": "look_partner", "movement": "hop", "cue": "heart"}, friend: {"gaze": "happy_squint", "movement": "nod", "cue": "sparkle"}, wildcard: {"gaze": "look_partner", "movement": "bounce_joy", "cue": "heart"}},
                    "dynamic_zoom_in",
                ),
                (
                    f"पास ही ठंडे झरने में चेहरा धोकर {ws} फिर से चमक उठा और सब तेज़ी से उस ऊँचे बरगद के पेड़ की तरफ बढ़े।",
                    [lead, friend, wildcard],
                    {lead: "excited", friend: "happy", wildcard: "excited"},
                    {lead: {"gaze": "look_right", "movement": "walk_in", "cue": "sparkle"}, friend: {"gaze": "look_right", "movement": "hop", "cue": "none"}, wildcard: {"gaze": "happy_squint", "movement": "hop", "cue": "sparkle"}},
                    "pan_left_to_right",
                ),
                (
                    f"पेड़ के नीचे माँ गिलहरी अपनी नन्ही बच्ची का इंतज़ार कर रही थी। दोनों को मिलते देख तीनों दोस्तों की आँखें खुशी से भर आईं।",
                    [lead, friend, wildcard],
                    {lead: "emotional", friend: "emotional", wildcard: "warm"},
                    {lead: {"gaze": "teary", "movement": "gentle_sway", "cue": "heart"}, friend: {"gaze": "teary", "movement": "nod", "cue": "heart"}, wildcard: {"gaze": "look_partner", "movement": "nod", "cue": "heart"}},
                    "close_up_reaction",
                ),
                (
                    f"माँ ने प्यार से तीनों का माथा चूमा और तभी उन्हें याद आया कि उनका {goal} का बड़ा कार्यक्रम तो अभी बाकी था!",
                    [lead, friend, wildcard],
                    {lead: "surprised", friend: "excited", wildcard: "surprised"},
                    {lead: {"gaze": "wide", "movement": "hop", "cue": "exclamation"}, friend: {"gaze": "look_partner", "movement": "bounce_joy", "cue": "sparkle"}, wildcard: {"gaze": "wide", "movement": "nod", "cue": "question"}},
                    "comedy_shake_punch",
                ),
                (
                    f"तभी दूर से ढोल-नगाड़ों की आवाज़ गूँजी और पूरे जंगल के जानवर हाथ में बड़ा तोहफ़ा लिए उनकी तरफ आते दिखे! आखिरी पार्ट 10 ज़रूर देखें!",
                    [lead, friend, wildcard],
                    {lead: "amazed", friend: "amazed", wildcard: "amazed"},
                    {lead: {"gaze": "wide", "movement": "celebrate_jump", "cue": "sparkle"}, friend: {"gaze": "wide", "movement": "hop", "cue": "sparkle"}, wildcard: {"gaze": "look_left", "movement": "bounce_joy", "cue": "exclamation"}},
                    "wide_establishing_tilt",
                ),
            ],
        },
        {
            "part": 10,
            "ep_title_hi": "सबसे प्यारा जश्न और सीख",
            "env_a": envs[3],
            "env_b": envs[4],
            "key_scene": 3,
            "bridge_from_prev": "पूरे जंगल के जानवरों का तोहफ़ा लेकर आना",
            "ending_state": moral,
            "scenes": [
                (
                    f"जंगल के सारे दोस्त उन्हें ढूँढते हुए यहाँ आ पहुँचे थे! सबने देखा कि कैसे {ls}, {fs} और {ws} ने नेक काम करते हुए अपनी चीज़ संभाली।",
                    [lead, friend, wildcard],
                    {lead: "happy", friend: "warm", wildcard: "excited"},
                    {lead: {"gaze": "look_partner", "movement": "nod", "cue": "sparkle"}, friend: {"gaze": "happy_squint", "movement": "hop", "cue": "heart"}, wildcard: {"gaze": "look_left", "movement": "nod", "cue": "sparkle"}},
                    "wide_establishing_tilt",
                ),
                (
                    f"सबने मिलकर {item} को बीच में सजाया और तारों की छांव में जंगल का सबसे बड़ा दोस्ती वाला जश्न शुरू हो गया!",
                    [lead, friend, wildcard],
                    {lead: "laughing", friend: "happy", wildcard: "laughing"},
                    {lead: {"gaze": "happy_squint", "movement": "celebrate_jump", "cue": "music"}, friend: {"gaze": "happy_squint", "movement": "bounce_joy", "cue": "sparkle"}, wildcard: {"gaze": "happy_squint", "movement": "celebrate_jump", "cue": "music"}},
                    "pan_left_to_right",
                ),
                (
                    f"{ls}, {fs} और {ws} ने एक-दूसरे को गले लगाया और खुशी के आँसुओं से भरी मुस्कान के साथ नाचने लगे।",
                    [lead, friend, wildcard],
                    {lead: "emotional", friend: "happy", wildcard: "warm"},
                    {lead: {"gaze": "happy_squint", "movement": "hop", "cue": "heart"}, friend: {"gaze": "happy_squint", "movement": "bounce_joy", "cue": "heart"}, wildcard: {"gaze": "happy_squint", "movement": "nod", "cue": "heart"}},
                    "dynamic_zoom_in",
                ),
                (
                    f"बच्चो, इस पूरी कहानी से हमें एक बहुत प्यारी बात सीखने को मिलती है—{moral}",
                    [lead, friend, wildcard],
                    {lead: "warm", friend: "warm", wildcard: "warm"},
                    {lead: {"gaze": "look_partner", "movement": "nod", "cue": "sparkle"}, friend: {"gaze": "look_partner", "movement": "nod", "cue": "heart"}, wildcard: {"gaze": "look_partner", "movement": "nod", "cue": "sparkle"}},
                    "close_up_reaction",
                ),
                (
                    f"अगर आपको {ls} और {fs} की यह दस भागों की कहानी पसंद आई, तो वीडियो को लाइक और सब्सक्राइब ज़रूर करें! फिर मिलेंगे नई कहानी के साथ!",
                    [lead, friend, wildcard],
                    {lead: "happy", friend: "happy", wildcard: "happy"},
                    {lead: {"gaze": "happy_squint", "movement": "celebrate_jump", "cue": "heart"}, friend: {"gaze": "happy_squint", "movement": "hop", "cue": "sparkle"}, wildcard: {"gaze": "happy_squint", "movement": "celebrate_jump", "cue": "heart"}},
                    "dynamic_zoom_in",
                ),
            ],
        },
    ]

    episodes: List[Dict[str, Any]] = []
    for spec in episode_specs:
        part_num = spec["part"]
        part_scenes: List[Dict[str, Any]] = []
        for idx, (text_hi, chars_in_scene, exprs, motions, cam) in enumerate(spec["scenes"], start=1):
            env = spec["env_a"] if idx <= 2 else spec["env_b"]
            part_scenes.append(
                {
                    "duration_sec": 11.6,
                    "characters": chars_in_scene,
                    "environment": env,
                    "camera_direction": cam,
                    "actions": f"Silent expressive animal acting for part {part_num} scene {idx}",
                    "dialogue": [{"speaker": "narrator", "text": text_hi, "emotion": "narrator"}],
                    "facial_expressions": exprs,
                    "actor_motions": motions,
                    "audio_requirements": "warm_indian_story_ambience",
                    "visual_prompt": f"3D Pixar-style Indian jungle animal story frame, {env}",
                }
            )

        episodes.append(
            {
                "part_number": part_num,
                "total_parts": 10,
                "title": f"{arc['series_title_en']} - Part {part_num}",
                "title_hi": spec["ep_title_hi"],
                "series_name": arc["series_title_hi"],
                "theme": arc["theme"],
                "opening_hook": spec["scenes"][0][0],
                "previous_ending_state": spec["bridge_from_prev"],
                "ending_state": spec["ending_state"],
                "moral_hi": moral if part_num == 10 else "",
                "key_scene_index": spec["key_scene"],
                "narration_mode": "single_narrator_silent_animals",
                "dialogue_style": "single_hindi_narrator",
                "scenes": part_scenes,
            }
        )

    return {
        "title": arc["series_title_en"],
        "title_hi": arc["series_title_hi"],
        "category": category,
        "theme": arc["theme"],
        "moral_hi": moral,
        "characters": [lead, friend, wildcard],
        "episodes": episodes,
    }
