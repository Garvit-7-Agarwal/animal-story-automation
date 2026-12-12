"""Hindi serial editor for the existing Story Studio and Video Studio."""
import hashlib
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
("दाँतों वाला पत्थर", [
"चीकू ने आँखें मलकर नीचे देखा। अरे, नदी का वो पत्थर अभी छींक कर हिला क्या?",
"मैना मीठी ने चोंच से पत्ता उठाया। पत्थर की दो पीली आँखें सीधे उन्हें देख रही थीं।",
"चीकू की पूँछ डर से डाल पर लिपट गई। तभी नीचे से आवाज़ आई, मुझे गुदगुदी हो रही है!",
"एक मगरमच्छ ने नाक से पत्ता झाड़ा। मैं मन्नू हूँ। सुबह से बस एक मीठी खुशबू का पीछा कर रहा हूँ।",
"चीकू ने एक पका जामुन तोड़ा और नीचे झुका। अरे दोस्त, मुँह खोलो!",
"जामुन सीधा मन्नू की जीभ पर गिरा। उसने आँखें मींचीं। अरे वाह! एक और मिलेगा?",
"चीकू हँसा। पहले गुठली निकालो महाराज! मन्नू ने फूँक मारी। गुठली जा गिरी हाथी की सूँड़ में।",
"गज्जू ने गहरी साँस खींची। मीठी चिल्लाई, सब अपनी अपनी डाल पकड़ लो!"]),
("गज्जू की छींक",[
"गज्जू की छींक से पूरी डाल हिली। बीस जामुन गिरे और उनके साथ गिरा मीठी का घोंसला!",
"चीकू ने छलाँग लगाई। उसकी उँगलियों से बस एक तिनका छूटा। घोंसला पानी की तरफ़ गिरने लगा।",
"मन्नू झट से पलटा। छपाक! घोंसला उसकी चौड़ी पीठ पर आ टिका।",
"मीठी ने झाँककर गिना। एक, दो… तीसरा अंडा कहाँ है? उसकी आवाज़ काँप गई।",
"गज्जू ने सूँड़ पानी में डाली। मन्नू बोला, धीरे भाई! लहर उठी तो बाकी दोनों भी जाएँगे।",
"चीकू ने अपनी पूँछ सीधी की। तभी किसी ने उस पर बहुत हल्की सी थपकी दी।",
"नन्ही चींटी बिंदु चिल्ला रही थी, इधर देखो! तीसरा अंडा दो पत्तों के बीच अटका है।",
"चीकू ने हाथ बढ़ाया ही था कि हवा चली। पत्ता धीरे धीरे फटने लगा।"]),
("छोटी सी कप्तान",[
"अंडा खिसक रहा था। बिंदु ने चीकू की उँगली काटी। अरे! मुझे काट क्यों रही हो?",
"नीचे देखो जनाब! अपने लाल गमछे का झूला बना लो। बिंदु ने दोनों छोर दिखाए।",
"चीकू ने झट से गाँठ खोली। एक कोना गज्जू ने थामा और दूसरा चीकू ने दाँतों में दबाया।",
"पत्ता फटा। सबने साँस रोक ली। अंडा लाल कपड़े पर गिरा और धीरे से बीच में लुढ़क गया।",
"मीठी ने तीनों अंडों को पंखों में समेटा। फिर उसने बिंदु को सलाम किया। कप्तान जी, शुक्रिया!",
"मन्नू किनारे आया। चीकू ने उसकी नाक थपथपाई। कल इसी वक्त यहीं मिलोगे?",
"मन्नू ने हामी भरी। फिर एक जामुन पत्ते में बाँधकर बोला, ये मेरी घरवाली नीरा के लिए।",
"घर पहुँचा तो पत्ते में एक छेद था। नीरा ने पूछा, मेरे लिए खाली पत्ता लाए हो?"]),
("नीरा का सवाल",[
"मन्नू ने खाली पत्ता उलटा। फिर सिर खुजलाया। पीछे से हँसी आई। ज़रा अपनी पीठ तो देखो!",
"जामुन उसकी पूँछ के पास अटका था। नीरा ने उसे उठाया और ज़रा सा चखा।",
"इतना मीठा! ये तुमने कहाँ से खरीदा? मन्नू बोला, दोस्ती की दुकान से। वहाँ पैसे नहीं लगते।",
"अगली सुबह से चीकू हर दिन दो पत्तों की पोटली बाँधता। एक मन्नू की और एक नीरा की।",
"दोनों दोस्त नदी के मोड़ पर बैठकर देर तक बातें करते। कभी सूरज भी उनसे पहले घर चला जाता।",
"नीरा अकेली खाना लगाती और दूसरी थाली ढक देती। एक शाम उसने वो थाली हटा ली।",
"मन्नू ने पूछा, नाराज़ हो? नीरा बोली, तुम्हारी हर बात में अब बस वही बंदर होता है।",
"फिर उसने जामुन की गुठली घुमाते हुए पूछा, रोज़ इतने मीठे फल खाने वाले का दिल कितना मीठा होगा?"]),
("एक बुरी ज़िद",[
"मन्नू की हँसी थम गई। नीरा, ये कैसी बात हुई? चीकू मेरा सबसे अच्छा दोस्त है।",
"नीरा ने मुँह फेर लिया। तो फिर जाओ उसी के पास। मेरे लिए उसका दिल ला सकते हो?",
"मन्नू बाहर आ गया। पानी में अपना चेहरा देखा। उसे याद आया कैसे चीकू ने उसे पहला जामुन दिया था।",
"सुबह चीकू ने देखा, मन्नू की नाक पर जामुन रखा था और उसे खबर तक नहीं थी।",
"क्या हुआ दोस्त? मन्नू ने नज़रें चुराईं। नीरा ने तुम्हें खाने पर बुलाया है। आज हमारे घर चलोगे?",
"चीकू ने नीचे पानी देखा। मुझे तैरना नहीं आता। मन्नू ने पीठ आगे कर दी। मैं हूँ ना।",
"मीठी ने चीकू का गमछा खींचा। जब तुम्हारा दोस्त बोल रहा था, उसने तुम्हारी तरफ़ देखा तक नहीं।",
"चीकू एक पल रुका। तभी मन्नू ने कहा, भरोसा नहीं है क्या?"]),
("किनारा दूर हुआ",[
"चीकू ने मन्नू की आँखों में देखा। भरोसा है, तभी तो आ रहा हूँ। और वो उसकी पीठ पर बैठ गया।",
"गज्जू ने सूँड़ उठाकर विदा दी। मीठी ऊपर उड़ती रही। नीचे नदी में दो परछाइयाँ एक हो गईं।",
"चीकू ने पानी में उँगली घुमाई। अरे, तुम्हारे घर में दरवाज़े की घंटी कैसे बजती है?",
"हर बार मन्नू इस बात पर हँसता। आज उसकी पूँछ भी चुप थी।",
"चीकू ने पोटली खोली। नीरा के लिए सबसे बड़े जामुन लाया हूँ। देखो, एक भी खट्टा नहीं है।",
"मन्नू की चाल धीमी पड़ गई। पोटली से एक फल लुढ़का। उसने उसे पकड़ने की कोशिश तक नहीं की।",
"बीच नदी में मन्नू अचानक रुक गया। चीकू उसके गले से लिपट गया। अरे भाई, क्या हुआ?",
"मन्नू की आँख भर आई। चीकू, मेरे घर पर तुम्हारे लिए कोई दावत नहीं है।"]),
("बीच नदी का सच",[
"दावत नहीं है? तो हम कहाँ जा रहे हैं? चीकू ने धीरे से अपनी पकड़ कस ली।",
"मन्नू ने सिर झुका लिया। नीरा तुम्हारा दिल खाना चाहती है। मैंने तुमसे झूठ बोला है।",
"चीकू के हाथ से पोटली छूट गई। उसे अपना पेड़ दूर एक हरे बिंदु जैसा दिख रहा था।",
"वो चिल्लाना चाहता था। मगर उसे बिंदु की बात याद आई। पहले देखो, फिर सोचो, फिर हाथ बढ़ाओ।",
"उसने एक लंबी साँस ली। पानी की चाल देखी। और फिर अपने खाली गमछे की गाँठ देखी।",
"अचानक उसने माथा पीट लिया। अरे मन्नू! इतनी ज़रूरी बात तुमने पहले क्यों नहीं बताई?",
"मन्नू ने गर्दन घुमाई। तुम्हें डर नहीं लग रहा? चीकू बोला, डर तो इस बात का है कि नीरा क्या कहेगी!",
"मैं तो अपना दिल… चीकू ने पेड़ की तरफ़ इशारा किया। उसे वहीं छोड़ आया हूँ!"]),
("दिल की रखवाली",[
"मन्नू ने आँखें झपकाईं। दिल पेड़ पर? चीकू बोला, हाँ भाई, ऊपर वाली खोखली डाल में।",
"दिन भर उछलता हूँ। कहीं गिर जाए तो? इसलिए उसे मीठी की रखवाली में छोड़ देता हूँ।",
"मन्नू ने पेड़ को देखा। मगर आज सुबह तो तुमने कुछ रखा ही नहीं। मैं वहीं था।",
"चीकू ने गला साफ़ किया। तुम तो अपनी नाक पर रखे जामुन को भी नहीं देख पाए थे!",
"मन्नू ने अपनी नाक देखी। हाँ, ये बात तो सही है। वो धीरे धीरे वापस मुड़ने लगा।",
"तभी मीठी ऊपर से आ गई। चीकू चिल्लाया, मीठी! मेरी सबसे प्यारी चीज़ सुरक्षित है ना?",
"मीठी ने नीचे देखा। चीकू आँख मार रहा था। उसने चोंच खोली और फिर तुरंत बंद कर ली।",
"मन्नू ने पानी में पैर रोक दिए। मीठी, बताओ तो सही, डाल में क्या रखा है?"]),
("आखिरी छलाँग",[
"मीठी ने कहा, जो रखा है वो सिर्फ़ चीकू निकाल सकता है। जल्दी आओ, डाल टूट रही है!",
"मन्नू तेज़ तैरने लगा। चीकू ने पंजे टिकाए। डाल पास आती गई। बस एक छलाँग और!",
"पहली बार चीकू का हाथ फिसला। उसके पैर पानी को छू गए। उसने झट से पूँछ डाल पर लपेटी।",
"गज्जू ने सूँड़ बढ़ाई। चीकू उस पर पैर रखकर ऊपर चढ़ गया। उसकी साँस फूल रही थी।",
"मन्नू ने नीचे से आवाज़ लगाई, दोस्त, अब दिल ले आओ। नीरा इंतज़ार कर रही होगी।",
"चीकू ने अपना हाथ सीने पर रखा। धक धक सुन रहे हो? दिल तो पूरे रास्ते यहीं था।",
"मन्नू का चेहरा उतर गया। तुमने मुझसे झूठ बोला? चीकू बोला, तुमने मुझे क्या कहकर बुलाया था?",
"पानी में दो जामुन तैरते हुए आए। मन्नू ने उन्हें देखा और पहली बार खाली हाथ घर लौटा।"]),
("सबसे मीठी चीज़",[
"नीरा ने पूछा, तुम्हारा दोस्त कहाँ है? मन्नू बोला, अपने पेड़ पर है। और आज मैंने एक दोस्त खो दिया।",
"उसने पूरी बात बताई। नीरा की आँखें झुक गईं। मुझे तुम्हारे साथ वक्त चाहिए था। मैंने कैसी ज़िद कर दी।",
"सुबह दोनों किनारे आए। मन्नू ने दूर से कहा, चीकू, मुझे उसी वक्त मना कर देना चाहिए था।",
"नीरा बोली, गलती मेरी भी थी। चीकू नीचे नहीं उतरा। बोला, माफ़ी सुन ली। भरोसे को वक्त लगेगा।",
"कुछ दिन बाद नदी किनारे एक नन्हा पौधा उगा। गज्जू ने उसे देखा और अपनी सूँड़ पकड़ ली।",
"बिंदु हँसी। अरे, ये उसी जामुन की गुठली है! सबकी हँसी से पूरा किनारा गूँज उठा।",
"चीकू ने पौधे पर पानी डाला। उस दिन डर तो मुझे भी लगा था। बस मैंने डर को फैसला नहीं करने दिया।",
"मीठी ने बच्चों से पूछा, तो पहले क्या करोगे? सब बोले, गहरी साँस लेंगे, सोचेंगे, फिर कदम बढ़ाएँगे!"])
]


@series_router.get("/hindi-studio.js")
def editor():
    payload=json.dumps(PARTS,ensure_ascii=False)
    return Response(EDITOR.replace("__STORY__",payload),media_type="text/javascript")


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
        if check.returncode or "Video: h264" not in check.stderr or "Audio: aac" not in check.stderr:
            raise HTTPException(422,"Export H.264 MP4 with AAC narration.")
        with source.open('rb') as stream:
            digest=hashlib.file_digest(stream,'sha256').hexdigest()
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
 card.innerHTML='<h3>जामुन वाला दोस्त · Hindi series</h3><p>10 parts · 8 shots per part · 56–64 seconds</p><select aria-label="Story part"></select><ol style="line-height:1.75"></ol><button class="btn btn-primary" id="shot-copy">Copy shot prompts</button> <a href="https://flow.google.com/project/28d423fa-1cf8-4bc7-b81c-405238025bbf" target="_blank" rel="noopener">Open Flow</a><p>Choose the finished vertical MP4 with Hindi audio. Pause on a frame to create its cover.</p><input type="file" accept="video/mp4"><div><video controls playsinline style="max-height:330px;max-width:46%"></video> <canvas width="720" height="1280" style="max-height:330px;max-width:46%"></canvas></div><button id="cover" disabled>Use this frame</button> <button id="save" disabled>Save to Video Studio</button> <a id="download" hidden>Download cover</a><p role="status"></p>';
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
 const design='Vertical 9:16, 8 seconds. Original cinematic Indian 3D animal folktale. Keep the same designs across shots: Chiku chestnut macaque cream muzzle and saffron scarf, Mannu olive mugger crocodile with yellow jaw, Neera deep teal crocodile, Meethi black myna with yellow eye patch, Gajju grey Indian elephant, Bindu tiny red ant. Only show the animals involved in this beat. Animate physical contact with props, direction of gaze, changes in expression and weight shifts. Natural Hindi narration for description, precise lip sync for direct speech, silent listeners react, no written text.';
 await navigator.clipboard.writeText(parts[choose.value][1].map((s,i)=>design+' Shot '+(i+1)+'. '+s).join('\n\n'));status.textContent='Eight prompts copied. Use one per shot in Flow.'};
 upload.onchange=()=>{const file=upload.files[0];if(!file)return;if(url)URL.revokeObjectURL(url);poster=null;get('#download').hidden=true;get('#save').disabled=true;url=URL.createObjectURL(file);movie.src=url};
 movie.onloadeddata=()=>{get('#cover').disabled=false};
 get('#cover').onclick=()=>{
 movie.pause();const c=canvas.getContext('2d');c.drawImage(movie,0,0,720,1280);
 const g=c.createLinearGradient(0,760,0,1280);g.addColorStop(0,'transparent');g.addColorStop(1,'#081529');c.fillStyle=g;c.fillRect(0,760,720,520);
 c.fillStyle='#ffd46a';c.font='bold 45px sans-serif';c.fillText('जामुन वाला दोस्त   •   भाग '+(+choose.value+1),38,1000,640);
 c.fillStyle='white';c.font='bold 70px sans-serif';c.fillText(parts[choose.value][0],38,1110,640);
 const link=get('#download');link.href=canvas.toDataURL('image/jpeg',.93);link.download='Jamun-'+(+choose.value+1)+'.jpg';link.hidden=false;
 canvas.toBlob(blob=>{poster=blob;get('#save').disabled=false},'image/jpeg',.93)};
 get('#save').onclick=async()=>{
 const f=new FormData();f.append('part',+choose.value+1);f.append('movie',upload.files[0]);f.append('cover',poster,'cover.jpg');
 get('#save').disabled=true;status.textContent='Checking video…';
 try{const r=await fetch('/api/hindi/import',{method:'POST',body:f});const data=await r.json();status.textContent=r.ok?'Saved. Open Video Studio and refresh to review before uploading.':data.detail}
 catch{status.textContent='Check Video Studio before retrying.'}finally{get('#save').disabled=false}};
}
new MutationObserver(mount).observe(document.body,{subtree:true,childList:true});mount();
})();
"""
