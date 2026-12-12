"""Render a complete vertical episode using spoken beat lengths as the edit points."""
from __future__ import annotations

import asyncio
from concurrent.futures import ThreadPoolExecutor
import math
import os
from pathlib import Path
import subprocess
import tempfile
import time
import wave

import edge_tts
import numpy as np

from backend.mouse.art import W, H, frame
from backend.voice_generator import get_ffmpeg_exe

ON_RENDER = os.environ.get("RENDER", "").lower() == "true"
FPS, RATE = (15 if ON_RENDER else 24), 24000
WIDTH, HEIGHT = (720, 1280) if ON_RENDER else (1080, 1920)


def speech(text, lang, target):
    mp3=target.with_suffix(".mp3")
    voice="hi-IN-SwaraNeural" if lang=="hi" else "en-GB-SoniaNeural"
    async def speak():
        client=edge_tts.Communicate(text,voice,rate="-3%",pitch="-2Hz")
        await asyncio.wait_for(client.save(str(mp3)),timeout=28)
    for attempt in range(2):
        try:
            asyncio.run(speak())
            subprocess.run([get_ffmpeg_exe(),"-loglevel","error","-y","-i",str(mp3),"-ar",str(RATE),"-ac","1",str(target)],check=True,timeout=20)
            with wave.open(str(target),"rb") as stream:
                raw=stream.readframes(stream.getnframes())
            arr=np.frombuffer(raw,dtype="<i2").astype(np.float32)/32768
            # Remove long leading/trailing silence from the speech provider.
            audible=np.flatnonzero(np.abs(arr)>.012)
            if len(audible)<RATE*.04: raise ValueError("No audible speech")
            return arr[max(0,int(audible[0])-1000):min(len(arr),int(audible[-1])+1800)]
        except Exception:
            if attempt: raise RuntimeError("Neural narration is unavailable. Retry this episode when the voice service is back.") from None
            time.sleep(1)


def soundtrack(ep, tracks, counts):
    durations=[n/FPS for n in counts]
    starts=np.rint(np.cumsum([0]+durations)*RATE).astype(int)
    final=np.zeros(starts[-1],dtype=np.float32)
    # Original three-note music-box motif, left very soft underneath the narrator.
    tones=[220,329.63,392,293.66,261.63,329.63,440]
    for i,at in enumerate(np.arange(.03,len(final)/RATE,1.38)):
        start=int(at*RATE);length=min(len(final)-start,int(RATE*1.22))
        t=np.arange(length)/RATE;hz=tones[i%len(tones)]
        env=(1-np.exp(-t*36))*np.exp(-t*3.8)
        final[start:start+length]+=.033*env*(np.sin(2*np.pi*hz*t)+.24*np.sin(4*np.pi*hz*t))
    for idx,(track,start,end) in enumerate(zip(tracks,starts,starts[1:])):
        offset=int(start+.16*RATE); final[offset:offset+len(track)]+=.90*track
        move=ep.beats[idx].move
        if ep.place=="kitchen" and move=="startle":
            t=np.arange(end-start)/RATE
            envelope=np.minimum(1,t*6)*np.exp(-1.5*t)
            final[start:end]+=.056*envelope*(np.sin(2*np.pi*98*t)+.42*np.sin(2*np.pi*196*t))
        elif move in ("arrive","carry"):
            for at in np.arange(.20,durations[idx]-.12,.49):
                lo=start+int(at*RATE);count=min(int(.095*RATE),end-lo)
                t=np.arange(count)/RATE
                final[lo:lo+count]+=.037*np.sin(2*np.pi*(158-50*t)*t)*np.exp(-t*43)
    # Smooth away the music at the final cut.
    tail=min(len(final),int(RATE*.45))
    final[-tail:]*=np.linspace(1.,0.,tail)
    return np.rint(np.clip(final,-.98,.98)*32767).astype("<i2")


def render(ep, destination: Path, progress=lambda stage:None):
    destination.mkdir(parents=True,exist_ok=True)
    movie=destination/"episode.mp4"; poster=destination/"cover.jpg"
    with tempfile.TemporaryDirectory(prefix="pip-",dir=destination) as temp:
        work=Path(temp)
        progress("Recording the narration")
        with ThreadPoolExecutor(max_workers=2) as pool:
            tracks=list(pool.map(lambda item:speech(item[1].line,ep.language,work/f"{item[0]}.wav"),enumerate(ep.beats)))
        counts=[math.ceil((len(a)/RATE+.46+(.60 if i==len(tracks)-1 else 0))*FPS) for i,a in enumerate(tracks)]
        seconds=sum(counts)/FPS
        if not 15<=seconds<=110:raise ValueError("The spoken episode falls outside the 15–110 second edit window.")
        audio=work/"mix.wav"
        with wave.open(str(audio),"wb") as wf:
            wf.setparams((1,2,RATE,0,"NONE","not compressed"))
            wf.writeframes(soundtrack(ep,tracks,counts).tobytes())
        output=work/"episode.mp4"
        cmd=[get_ffmpeg_exe(),"-hide_banner","-loglevel","error","-y","-f","rawvideo","-pixel_format","rgb24",
             "-video_size",f"{W}x{H}","-framerate",str(FPS),"-i","pipe:0","-i",str(audio),
             "-vf",f"scale={WIDTH}:{HEIGHT}:flags=bilinear","-filter_threads","1","-c:v","libx264","-threads","1",
             "-preset","ultrafast","-tune","zerolatency","-x264-params","ref=1:bframes=0:rc-lookahead=0:sync-lookahead=0","-crf","21","-pix_fmt","yuv420p","-c:a","aac","-b:a","112k","-movflags","+faststart","-shortest",str(output)]
        proc=subprocess.Popen(cmd,stdin=subprocess.PIPE,stdout=subprocess.DEVNULL)
        try:
            elapsed=0.0
            for idx,frames in enumerate(counts):
                progress(f"Animating scene {idx+1} of {len(counts)}")
                for i in range(frames):
                    img=frame(ep,idx,i/FPS,frames/FPS,elapsed,len(tracks[idx])/RATE)
                    if idx==0 and i==int(FPS*1.4):img.save(work/"cover.jpg",quality=93)
                    proc.stdin.write(img.tobytes())
                elapsed+=frames/FPS
            proc.stdin.close()
            if proc.wait(timeout=90):raise RuntimeError("The video encoder could not finish.")
        finally:
            if proc.poll() is None:
                proc.kill();proc.wait()
        probe=subprocess.run([get_ffmpeg_exe(),"-hide_banner","-threads","1","-filter_threads","1","-i",str(output),"-t","0.2","-f","null","-"],
                             capture_output=True,text=True,timeout=25)
        if probe.returncode or not all(s in probe.stderr for s in (f"{WIDTH}x{HEIGHT}","Video: h264","Audio: aac")):
            raise RuntimeError("The finished episode failed its picture or sound check.")
        os.replace(work/"cover.jpg",poster)
        os.replace(output,movie)
    return {"seconds":round(seconds,2),"width":WIDTH,"height":HEIGHT,"fps":FPS}
