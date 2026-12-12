"""Hindi serial editor for the existing Story Studio and Video Studio."""
import hashlib
import asyncio
import re
import json
import shutil
import subprocess
import tempfile
from pathlib import Path

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from fastapi.responses import Response
from PIL import Image
from sqlalchemy.exc import IntegrityError

from backend.api.routes import require_auth
from backend.config import settings
from backend.database import Story, Video, db_session
from backend.voice_generator import get_ffmpeg_exe

series_router = APIRouter()
TITLE = "जामुन वाला दोस्त"
PARTS = [
  [
    "दाँतों वाला पत्थर",
    [
      "चीकू ने आँखें मलकर नीचे देखा। अरे, नदी का वो पत्थर अभी छींक कर हिला क्या?",
      "मैना मीठी ने चोंच से पत्ता उठाया। पत्थर की दो पीली आँखें सीधे उन्हें देख रही थीं।",
      "चीकू की पूँछ डर से डाल पर लिपट गई। नीचे उस पत्थर की नाक पर एक पत्ता गुदगुदी कर रहा था।",
      "पत्ता हटते ही मन्नू मगरमच्छ दिखा। जामुन की मीठी खुशबू उसे दूर से खींच लाई थी।",
      "चीकू ने सबसे पका जामुन तोड़ा और झुककर निशाना लगाया। मन्नू ने झट से मुँह खोल लिया।",
      "जामुन सीधा उसकी जीभ पर गिरा। मिठास ऐसी कि उसकी आँखें बंद हो गईं और पूँछ खुशी से नाचने लगी।",
      "मन्नू ने गुठली को फूँक मारकर उड़ाया। और वो जा फँसी किनारे खड़े गज्जू हाथी की सूँड़ में!",
      "गज्जू की सूँड़ फड़की। मीठी ने डाल कसकर पकड़ ली। अब आने वाली थी जंगल की सबसे बड़ी छींक!"
    ]
  ],
  [
    "गज्जू की छींक",
    [
      "गज्जू की छींक से पूरी डाल हिली। बीस जामुन गिरे और उनके साथ गिरा मीठी का घोंसला!",
      "चीकू ने छलाँग लगाई। उसकी उँगलियों से बस एक तिनका छूटा। घोंसला पानी की तरफ़ गिरने लगा।",
      "मन्नू झट से पलटा। छपाक! घोंसला उसकी चौड़ी पीठ पर आ टिका।",
      "मीठी ने झाँककर अंडे गिने। एक... दो... बस दो! तीसरे अंडे का कहीं नामोनिशान नहीं था।",
      "गज्जू ने सूँड़ पानी में डाली। मन्नू ने फौरन उसे रोका। एक लहर बाकी अंडों को भी बहा सकती थी।",
      "चीकू ने अपनी पूँछ सीधी की। तभी किसी ने उस पर बहुत हल्की सी थपकी दी।",
      "नन्ही बिंदु चींटी पूँछ पर चढ़कर इशारा कर रही थी। तीसरा अंडा दो पत्तों के बीच अटका था।",
      "चीकू ने हाथ बढ़ाया ही था कि हवा चली। पत्ता धीरे धीरे फटने लगा।"
    ]
  ],
  [
    "छोटी सी कप्तान",
    [
      "अंडा खिसकने लगा। चीकू हड़बड़ी में उसे पकड़ने ही वाला था कि बिंदु ने उसकी उँगली पर चुटकी काटी।",
      "बिंदु ने उसके केसरिया गमछे के दोनों छोर खींचे। चीकू समझ गया। कपड़े का झूला बन सकता था!",
      "चीकू ने झट से गाँठ खोली। एक कोना गज्जू ने थामा और दूसरा चीकू ने दाँतों में दबाया।",
      "पत्ता फटा। सबने साँस रोक ली। अंडा केसरिया कपड़े पर गिरा और धीरे से बीच में लुढ़क गया।",
      "मीठी ने तीनों अंडों को पंखों में समेटा। फिर सिर झुकाकर उस नन्ही सी कप्तान को सलाम किया।",
      "मन्नू किनारे आया। चीकू ने उसकी नाक थपथपाई और अगले दिन फिर मिलने का इशारा किया।",
      "मन्नू ने खुशी से सिर हिलाया। फिर अपनी पत्नी नीरा के लिए एक मोटा सा जामुन पत्ते में बाँध लिया।",
      "लेकिन घर पहुँचकर पोटली खुली तो नीरा की भौंहें उठ गईं। पत्ते में एक गोल छेद था और जामुन गायब!"
    ]
  ],
  [
    "नीरा का सवाल",
    [
      "मन्नू ने खाली पत्ता उलटा और सिर खुजलाया। तभी नीरा की नज़र उसकी पीठ पर पड़ी।",
      "जामुन उसकी पूँछ के पास अटका था। नीरा ने उसे उठाया और ज़रा सा चखा।",
      "नीरा को इतना मीठा जामुन पहले कभी नहीं मिला था। अब उसे भी चीकू के अगले तोहफ़े का इंतज़ार था।",
      "अगली सुबह से चीकू हर दिन दो पत्तों की पोटली बाँधता। एक मन्नू की और एक नीरा की।",
      "दोनों दोस्त नदी के मोड़ पर जामुन उछालकर पकड़ते रहते। कभी तो सूरज भी उनसे पहले घर चला जाता।",
      "नीरा अकेली खाना लगाती और दूसरी थाली ढक देती। एक शाम उसने वो थाली हटा ली।",
      "मन्नू ने उसका उदास चेहरा देखा। नीरा को अब लगने लगा था कि उसके दोस्त ने उसकी जगह ले ली है।",
      "गुठली घुमाते हुए नीरा के मन में एक अजीब खयाल आया। इतने मीठे फल खाने वाले का दिल कितना मीठा होगा?"
    ]
  ],
  [
    "एक बुरी ज़िद",
    [
      "नीरा की अजीब इच्छा जानकर मन्नू की हँसी गायब हो गई। चीकू तो उसका सबसे प्यारा दोस्त था।",
      "मगर नीरा ज़िद पर अड़ गई। उसे अब जामुन की जगह चीकू का दिल चाहिए था।",
      "मन्नू बाहर आ गया। पानी में अपना चेहरा देखा। उसे याद आया कैसे चीकू ने उसे पहला जामुन दिया था।",
      "सुबह चीकू ने देखा, मन्नू की नाक पर जामुन रखा था और उसे खबर तक नहीं थी।",
      "मन्नू ने नज़रें चुराते हुए चीकू को घर की दावत का न्योता दिया। उसके पंजे काँप रहे थे।",
      "चीकू तैरना नहीं जानता था। पानी की गहराई देखकर वो पीछे हटा तो मन्नू ने अपनी पीठ आगे कर दी।",
      "मीठी ने चीकू का गमछा खींचा। उसने गौर किया था कि आज मन्नू अपने दोस्त से आँखें चुरा रहा था।",
      "एक तरफ़ मीठी की चेतावनी थी और दूसरी तरफ़ मन्नू की फैली हुई पीठ। चीकू का पैर हवा में ही रुक गया।"
    ]
  ],
  [
    "किनारा दूर हुआ",
    [
      "आखिर दोस्त पर भरोसा जीत गया। चीकू ने गमछा कसकर बाँधा और मन्नू की पीठ पर बैठ गया।",
      "गज्जू ने सूँड़ उठाकर विदा दी। मीठी ऊपर उड़ती रही। नीचे नदी में दो परछाइयाँ एक हो गईं।",
      "चीकू ने पानी में उँगली घुमाई और बुलबुलों से मन्नू की नाक पर बड़ी सी मूँछ बना दी।",
      "इस खेल पर मन्नू हमेशा लोटपोट हो जाता था। आज उसकी पूँछ तक नहीं हिली।",
      "चीकू ने अपनी पोटली खोली। नीरा के लिए वो पूरे पेड़ से चुनकर सबसे मीठे जामुन लाया था।",
      "मन्नू की चाल धीमी पड़ गई। पोटली से एक फल लुढ़का। उसने उसे पकड़ने की कोशिश तक नहीं की।",
      "बीच नदी में मन्नू अचानक रुक गया। झटके से चीकू आगे खिसका और उसके गले से लिपट गया।",
      "मन्नू की आँख भर आई। अब उससे झूठ का बोझ नहीं सँभला। उसने मान लिया कि घर पर कोई दावत नहीं थी।"
    ]
  ],
  [
    "बीच नदी का सच",
    [
      "दावत के बहाने मन्नू उसे कहाँ ले जा रहा था? चीकू की पकड़ कस गई और पूँछ पानी में डूब गई।",
      "सिर झुकाकर मन्नू ने नीरा की ज़िद का राज़ खोल दिया। उसे जामुन नहीं, चीकू का दिल चाहिए था।",
      "चीकू के हाथ से पोटली छूट गई। उसे अपना पेड़ दूर एक हरे बिंदु जैसा दिख रहा था।",
      "डर के मारे चीकू का गला सूख गया। तभी उसे याद आया कि बिंदु ने कैसे अंडे को बचाया था।",
      "उसने एक लंबी साँस ली। पानी की चाल देखी। और फिर अपने खाली गमछे की गाँठ देखी।",
      "अचानक उसकी आँखों में चमक लौट आई। उसने ऐसे माथा पीटा जैसे कोई बहुत ज़रूरी चीज़ घर भूल आया हो।",
      "मन्नू ने गर्दन घुमाई। चीकू ने खाली गमछा खोलकर दिखाया और बड़ी मासूमियत से कंधे उचका दिए।",
      "फिर उसने पेड़ की ओर इशारा किया। उसकी चाल बड़ी अनोखी थी। उसने मन्नू को यकीन दिलाया कि उसका दिल पेड़ पर रह गया था!"
    ]
  ],
  [
    "दिल की रखवाली",
    [
      "मन्नू ने हैरानी से पलकें झपकाईं। चीकू ने दूर पेड़ की सबसे ऊँची खोखली डाल की तरफ़ उँगली उठाई।",
      "चीकू का बहाना था कि उछलते वक्त दिल गिर सकता था। इसलिए मीठी ही उसकी रखवाली करती थी।",
      "मन्नू को शक हुआ। सुबह वो पेड़ के नीचे ही था। उसने चीकू को कुछ रखते हुए तो देखा नहीं था।",
      "चीकू ने उसकी नाक थपथपाई। सुबह वहाँ रखा जामुन भी तो मन्नू को दिखाई नहीं दिया था!",
      "मन्नू ने अपनी नाक देखने की कोशिश की। आँखें भेंगी हुईं और फिर वो धीरे धीरे किनारे की ओर मुड़ गया।",
      "तभी मीठी ऊपर से गुज़री। चीकू ने सीने पर हाथ रखा और फिर खोखली डाल की तरफ़ इशारा किया।",
      "मीठी ने नीचे झाँका। चीकू ने उसे आँख मारी तो वो भी समझ गई कि उसका दोस्त मुश्किल में है।",
      "मन्नू फिर रुक गया। उसकी नज़र अब मीठी पर थी। ज़रा सी चूक और चीकू की सारी चाल खुल जाती!"
    ]
  ],
  [
    "आखिरी छलाँग",
    [
      "मीठी फौरन डाल पर उतरी और उसे ज़ोर से हिलाने लगी। मन्नू को लगा कि डाल बस टूटने ही वाली है!",
      "मन्नू तेज़ तैरने लगा। चीकू ने पंजे टिकाए। डाल पास आती गई। बस एक छलाँग और!",
      "पहली बार चीकू का हाथ फिसला। उसके पैर पानी को छू गए। उसने झट से पूँछ डाल पर लपेटी।",
      "गज्जू ने सूँड़ बढ़ाई। चीकू उस पर पैर रखकर ऊपर चढ़ गया। उसकी साँस फूल रही थी।",
      "नीचे मन्नू ने उम्मीद से पंजे फैला दिए। उसे अभी भी उस खोखली डाल से दिल निकलने का इंतज़ार था।",
      "चीकू ने सीने पर हाथ रखा। उसका दिल धकधक कर रहा था। भला कोई दिल पेड़ पर छोड़ सकता है?",
      "मन्नू का चेहरा उतर गया। आज अपने दोस्त को धोखा देने की वजह से उसे भी धोखा खाना पड़ा था।",
      "पानी में दो जामुन तैरते हुए आए। मन्नू ने उन्हें देखा और पहली बार खाली हाथ घर लौटा।"
    ]
  ],
  [
    "सबसे मीठी चीज़",
    [
      "उस शाम मन्नू घर पहुँचा तो नीरा ने पीछे झाँका। वहाँ कोई नहीं था। मन्नू अपने सबसे अच्छे दोस्त को खो चुका था।",
      "पूरी बात जानकर नीरा की आँखें झुक गईं। उसे मन्नू के साथ थोड़ा समय चाहिए था और उसने कैसी भयानक ज़िद कर दी थी!",
      "सुबह दोनों किनारे आए। मन्नू ने सिर झुकाकर माफ़ी माँगी। उसे पहले ही दिन गलत बात मानने से इनकार कर देना चाहिए था।",
      "नीरा ने भी माफ़ी माँगी। चीकू ने सिर हिलाया मगर नीचे नहीं उतरा। टूटे भरोसे को जुड़ने में वक्त लगता है।",
      "कुछ दिन बाद नदी किनारे एक नन्हा पौधा उगा। गज्जू ने उसे देखा और अपनी सूँड़ पकड़ ली।",
      "बिंदु ने मिट्टी कुरेदी तो वही गुठली दिखी जो गज्जू की सूँड़ में फँसी थी। गज्जू ने सूँड़ के पीछे अपनी मुस्कान छिपा ली।",
      "चीकू ने पौधे को पानी दिया। उस दिन बीच नदी में उसे भी डर लगा था। मगर उसने डर को फैसला नहीं करने दिया।",
      "तो बच्चो, मुसीबत आए तो चीकू की तरह पहले गहरी साँस लो, फिर सोचो और समझदारी से कदम उठाओ।"
    ]
  ]
]

@series_router.get("/hindi-studio.js")
def editor():
    payload=json.dumps(PARTS,ensure_ascii=False)
    return Response(EDITOR.replace("__STORY__",payload),media_type="text/javascript")


def narrate(source,lines,seconds):
    import edge_tts
    output=source.with_name("spoken.mp4")
    audio=source.with_suffix(".mp3")
    async def record():
        voice=edge_tts.Communicate(" ".join(lines),voice="hi-IN-SwaraNeural")
        await asyncio.wait_for(voice.save(str(audio)),timeout=55)
    try:
        asyncio.run(record())
        cmd=[get_ffmpeg_exe(),"-hide_banner","-nostdin"]
        probe=subprocess.run(cmd+["-i",str(audio),"-f","null","-"],capture_output=True,text=True,timeout=10,check=True)
        h,m,t=re.findall(r"time=(\d+):(\d+):([\d.]+)",probe.stderr)[-1]
        speed=(3600*int(h)+60*int(m)+float(t))/(seconds-.6)
        if not .5<=speed<=2:
            raise ValueError("Unexpected audio duration")
        subprocess.run(cmd+["-i",str(source),"-i",str(audio),"-map","0:v:0","-map","1:a:0",
            "-c:v","copy","-af",f"atempo={speed},apad","-c:a","aac","-t",str(seconds),
            "-movflags","+faststart",str(output)],capture_output=True,timeout=40,check=True)
        output.replace(source)
    except Exception as exc:
        raise HTTPException(503,"Hindi narration failed. No video saved. Retry later.") from exc


@series_router.post("/api/hindi/import",dependencies=[Depends(require_auth)])
def import_part(part:int=Form(...),movie:UploadFile=File(...),cover:UploadFile=File(...)):
    if not 1<=part<=len(PARTS):
        raise HTTPException(422,"Unknown part")
    title,lines=PARTS[part-1]
    with tempfile.TemporaryDirectory(dir=settings.generated_dir) as tmp:
        source=Path(tmp)/"input.mp4"
        with source.open("wb") as out:
            shutil.copyfileobj(movie.file,out)
        if source.stat().st_size>150_000_000:
            raise HTTPException(413,"Use a video under 150 MB.")
        import cv2
        cap=cv2.VideoCapture(str(source))
        try:
            fps=cap.get(cv2.CAP_PROP_FPS)
            seconds=cap.get(cv2.CAP_PROP_FRAME_COUNT)/fps if fps else 0
            w,h=[int(cap.get(k)) for k in (cv2.CAP_PROP_FRAME_WIDTH,cv2.CAP_PROP_FRAME_HEIGHT)]
        finally:
            cap.release()
        if not (50<=seconds<=70 and w>=720 and abs(w/h-9/16)<.01):
            raise HTTPException(422,"Choose a 50–70 second vertical MP4, at least 720 × 1280.")
        check=subprocess.run([get_ffmpeg_exe(),"-hide_banner","-threads","1","-i",str(source),"-t","1","-f","null","-"],capture_output=True,text=True,timeout=30)
        if check.returncode or "Video: h264" not in check.stderr:
            raise HTTPException(422,"Export H.264 MP4.")
        narrate(source,lines,seconds)
        with source.open('rb') as stream:
            hasher=hashlib.sha256()
            for chunk in iter(lambda:stream.read(1048576),b''):
                hasher.update(chunk)
            digest=hasher.hexdigest()
        folder=settings.generated_dir/"videos"/digest
        folder.mkdir(exist_ok=True)
        thumb=folder/"cover.jpg"
        path=folder/"part.mp4"
        try:
            with db_session() as db:
                story=Story(title=title,title_hi=title,category="hindi_series",theme="मुसीबत में सूझबूझ",opening_hook=lines[0],emotional_tone="adventure",language="hi",target_duration_sec=seconds,series_name=TITLE,episode_number=part,script_json=json.dumps({"lines":lines},ensure_ascii=False),story_hash=digest,status="qa_passed",llm_provider="authored")
                db.add(story)
                db.flush()
                with Image.open(cover.file) as image:
                    image.convert("RGB").save(thumb,quality=92)
                source.replace(path)
                video=Video(story_id=story.id,file_path=str(path),thumbnail_path=str(thumb),title=f"{TITLE} | भाग {part} • {title} #Shorts",description=lines[0]+"\n"+TITLE+" | भाग "+str(part)+"/10",duration_sec=seconds,width=w,height=h,fps=round(fps),file_size_bytes=path.stat().st_size,provider_used="imported_hindi_animation",made_for_kids=True,qa_passed=True,qa_report_json=json.dumps({"passed":True,"duration_sec":seconds,"has_audio":True}),upload_mode="manual_approval")
                db.add(video)
                db.commit()
        except IntegrityError:
            raise HTTPException(409,"This episode is already in Video Studio.")
    return {"saved":True}


EDITOR=r"""
(()=>{
const parts=__STORY__;
function mount(){
 const header=[...document.querySelectorAll('main h3')].find(h=>h.textContent.includes('Generate New Story'));
 if(!header||document.getElementById('hindi-series'))return;
 const card=document.createElement('section');
 card.className='card';card.id='hindi-series';card.style.marginBottom='20px';
 card.innerHTML='<h3>जामुन वाला दोस्त · Hindi series</h3><p>10 parts · 8 shots per part · 56–64 seconds</p><select aria-label="Story part"></select><ol style="line-height:1.75"></ol><button class="btn btn-primary" id="shot-copy">Copy shot prompts</button> <a href="https://flow.google.com/project/28d423fa-1cf8-4bc7-b81c-405238025bbf" target="_blank" rel="noopener">Open Flow</a><p>Choose a 50–70 s vertical H.264 MP4. Saving replaces ALL sound with one Hindi narrator (Swara). Review the suggested cover or pause to choose another.</p><input type="file" accept="video/mp4"><div><video controls playsinline style="max-height:330px;max-width:46%"></video> <canvas width="720" height="1280" style="max-height:330px;max-width:46%"></canvas></div><button id="cover" disabled>Use this frame</button> <button id="save" disabled>Save to Video Studio</button> <a id="download" hidden>Download cover</a><p role="status"></p>';
 header.closest('.card').before(card);
 const get=q=>card.querySelector(q),choose=get('select'),movie=get('video'),canvas=get('canvas'),status=get('[role=status]'),upload=get('input');
 let url,poster;
 parts.forEach(([name],i)=>choose.add(new Option('भाग '+(i+1)+' · '+name,i)));
 function reset(){
   if(url)URL.revokeObjectURL(url);
   movie.removeAttribute('src');movie.load();poster=null;upload.value='';canvas.width=720;
   get('#download').hidden=true;get('#cover').disabled=get('#save').disabled=true;
   status.textContent='';
   get('ol').replaceChildren(...parts[choose.value][1].map(line=>{let li=document.createElement('li');li.textContent=line;return li}));
 }
 choose.onchange=reset;reset();
 get('#shot-copy').onclick=async()=>{
 const design='Vertical 9:16, 8 seconds. Original cinematic Indian 3D animal folktale. Keep the same designs across shots: Chiku chestnut macaque cream muzzle and saffron scarf, Mannu olive mugger crocodile with yellow jaw, Neera deep teal crocodile, Meethi black myna with yellow eye patch, Gajju grey Indian elephant, Bindu tiny red ant. Only show the animals involved in this beat. Animate physical contact with props, direction of gaze, changes in expression and weight shifts. Silent visual acting only. No talking, no lip sync, no voice, no written text. Convey intent with gestures and eye contact. Hindi text is action context only.';
 await navigator.clipboard.writeText(parts[choose.value][1].map((s,i)=>design+' Shot '+(i+1)+'. '+s).join('\n\n'));status.textContent='Eight prompts copied. Use one per shot in Flow.'};
 upload.onchange=()=>{const file=upload.files[0];if(!file)return;if(url)URL.revokeObjectURL(url);poster=null;get('#download').hidden=true;get('#save').disabled=true;url=URL.createObjectURL(file);movie.src=url};
 movie.onloadeddata=()=>{
   const file=upload.files[0];
   movie.onseeked=()=>{movie.onseeked=null;if(file===upload.files[0]){get('#cover').disabled=false;get('#cover').click()}};
   movie.currentTime=movie.duration*([5,2,3,1,4,2,7,4,3,5][+choose.value]+.5)/8;
 };
 get('#cover').onclick=()=>{
 movie.pause();const c=canvas.getContext('2d');c.drawImage(movie,0,0,720,1280);
 const g=c.createLinearGradient(0,760,0,1280);g.addColorStop(0,'transparent');g.addColorStop(1,'#081529');c.fillStyle=g;c.fillRect(0,760,720,520);
 c.fillStyle='#ffd46a';c.font='bold 45px sans-serif';c.fillText('जामुन वाला दोस्त   •   Part '+(+choose.value+1),38,1000,640);
 c.fillStyle='white';c.font='bold 70px sans-serif';c.fillText(parts[choose.value][0],38,1110,640);
 const link=get('#download');link.href=canvas.toDataURL('image/jpeg',.93);link.download='Jamun-'+(+choose.value+1)+'.jpg';link.hidden=false;
 canvas.toBlob(blob=>{poster=blob;get('#save').disabled=false},'image/jpeg',.93)};
 get('#save').onclick=async()=>{
 const f=new FormData();f.append('part',+choose.value+1);f.append('movie',upload.files[0]);f.append('cover',poster,'cover.jpg');
 choose.disabled=upload.disabled=get('#save').disabled=true;status.textContent='Adding Hindi narration…';
 try{const r=await fetch('/api/hindi/import',{method:'POST',body:f});const data=await r.json();status.textContent=r.ok?'Saved. Open Video Studio and refresh to review before uploading.':data.detail}
 catch{status.textContent='Check Video Studio before retrying.'}finally{choose.disabled=upload.disabled=get('#save').disabled=false}};
}
new MutationObserver(mount).observe(document.body,{subtree:true,childList:true});mount();
})();
"""
