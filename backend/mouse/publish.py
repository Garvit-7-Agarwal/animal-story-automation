"""Stage five native YouTube release times. Persist a reservation before every upload."""
import datetime as dt
import json
import os
from pathlib import Path
import random
import subprocess
import tempfile
import time
from zoneinfo import ZoneInfo

import httpx

from backend.mouse.episodes import Episode, starters, story_prompt, story_words

BASE="https://animal-story-automation.onrender.com"
AUD="animal-story-automation/mouse-publisher"
IST=ZoneInfo("Asia/Kolkata")
HOURS=(8,11,14,17,20)
BRANCH="pip-publication-history"
MODEL="qwen2.5:1.5b"


def git(*args,cwd=None):
    return subprocess.check_output(["git",*args],cwd=cwd,text=True).strip()


def remote(method,path,data=None):
    endpoint=os.environ["ACTIONS_ID_TOKEN_REQUEST_URL"]
    resp=httpx.get(httpx.URL(endpoint).copy_merge_params({"audience":AUD}),headers={"Authorization":"Bearer "+os.environ["ACTIONS_ID_TOKEN_REQUEST_TOKEN"]},timeout=20)
    resp.raise_for_status()
    resp=httpx.request(method,BASE+"/api/mouse/run/"+path,json=data,headers={"Authorization":"Bearer "+resp.json()["value"]},timeout=170)
    if resp.status_code>=400: raise RuntimeError(f"Studio {path}: {resp.status_code} {resp.text[:240]}")
    return resp.json()


def new_episode(lang,records,seed):
    old=[Episode.model_validate(v["episode"]) for v in records.values()]
    used={e.fingerprint() for e in old}
    for ep in starters(lang).values():
        if ep.fingerprint() not in used:return ep
    rng=random.Random(seed)
    # Start only once per runner. No hosted inference key or paid provider.
    model_url="http://127.0.0.1:11434"
    try:
        httpx.get(model_url+"/api/version",timeout=2).raise_for_status()
    except httpx.HTTPError:
        subprocess.Popen(["ollama","serve"],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        for _ in range(25):
            try:
                if httpx.get(model_url+"/api/version",timeout=2).is_success:break
            except httpx.HTTPError:pass
            time.sleep(1)
    subprocess.run(["ollama","pull",MODEL],check=True,stdout=subprocess.DEVNULL)
    for _ in range(4):
        place=rng.choice(["kitchen","classroom","bakery","garden","library","workshop","bus_stop"])
        prop=rng.choice(["book","letter","coin","button","umbrella","bread","ticket","seed","pencil"])
        prompt=story_prompt(lang,[e.title for e in old],place,prop)
        res=httpx.post(model_url+"/api/generate",json={"model":MODEL,"prompt":prompt,"format":Episode.model_json_schema(),
                       "stream":False,"options":{"temperature":.85,"seed":rng.randrange(2**30),"num_predict":750}},timeout=260)
        res.raise_for_status()
        try:ep=Episode.model_validate_json(res.json()["response"])
        except ValueError:continue
        words=story_words(ep)
        if ep.language!=lang or ep.place!=place or ep.prop!=prop or len(words)<25:continue
        text=" ".join(b.line for b in ep.beats)
        if lang=="hi" and ("पिप" not in text or sum("ऀ"<=c<="ॿ" for c in text)<30):continue
        if lang=="en" and "pip" not in text.casefold():continue
        if all(ep.title.casefold()!=e.title.casefold() and len(words&story_words(e))/max(1,len(words|story_words(e)))<.32 for e in old):
            return ep
    raise RuntimeError("Could not produce a sufficiently distinct story. No upload was attempted.")


def batch(history,day,lang):
    statefile=history/"episodes.json"
    state=json.loads(statefile.read_text()) if statefile.exists() else {}
    def persist(label):
        statefile.write_text(json.dumps(state,ensure_ascii=False,indent=2)+"\n")
        git("add","episodes.json",cwd=history)
        git("-c","user.name=Pip Studio","-c","user.email=actions@users.noreply.github.com","commit","-qm",label,cwd=history)
        git("push","origin","HEAD:refs/heads/"+BRANCH,cwd=history)
    channel=remote("GET","channel")["id"]
    records=state.setdefault("slots",{})
    if state.setdefault("channel",channel)!=channel:raise RuntimeError("Connected channel differs from the publication history.")
    unresolved=[]
    for slot,hour in enumerate(HOURS):
        key=f"{day}.{slot}"
        row=records.get(key,{})
        if row.get("status") in ("sending","needs_review"):
            unresolved.append(key);continue
        if row.get("status")=="scheduled":continue
        at=dt.datetime.combine(day,dt.time(hour,15),IST)
        if at<=dt.datetime.now(IST)+dt.timedelta(minutes=4):continue
        if not row:
            ep=new_episode(lang,records,key)
            row=records[key]={"episode":ep.model_dump(),"status":"planned"}
            persist("Plan "+key)
        ep=Episode.model_validate(row["episode"])
        job=remote("POST","render",ep.model_dump())
        for _ in range(110):
            if job["state"]!="running":break
            time.sleep(5);job=remote("GET","status/"+job["key"])
        if job["state"]!="ready":raise RuntimeError("Render did not finish "+key)
        if at<=dt.datetime.now(IST)+dt.timedelta(minutes=1):continue
        row["status"]="sending";persist("Reserve upload "+key)
        ack=remote("POST","upload",{"day":str(day),"slot":slot,"channel":channel,"key":job["key"]})
        row.update(ack)
        exact=False
        if ack.get("publishAt"):exact=dt.datetime.fromisoformat(ack["publishAt"].replace("Z","+00:00"))==at
        row["status"]="scheduled" if exact else "needs_review"
        persist("Record YouTube receipt "+key)
        if not exact:unresolved.append(key)
    if unresolved:raise RuntimeError("Check these reserved slots in YouTube Studio before retrying: "+", ".join(unresolved))


def main():
    lang=os.getenv("MOUSE_LANGUAGE","en") or "en"
    if lang not in ("en","hi"):raise ValueError("Choose en or hi for MOUSE_LANGUAGE")
    # A rerun keeps its original target date, even if someone reruns it days later.
    response=httpx.get("https://api.github.com/repos/"+os.environ["GITHUB_REPOSITORY"]+"/actions/runs/"+os.environ["GITHUB_RUN_ID"],
                       headers={"Authorization":"Bearer "+os.environ["GH_TOKEN"]},timeout=20);response.raise_for_status()
    created=dt.datetime.fromisoformat(response.json()["created_at"].replace("Z","+00:00"))
    day=created.astimezone(IST).date()
    with tempfile.TemporaryDirectory() as temp:
        history=Path(temp)/"history"
        if git("ls-remote","--heads","origin","refs/heads/"+BRANCH):
            git("fetch","origin",BRANCH);git("worktree","add","--detach",str(history),"FETCH_HEAD")
        else:
            git("worktree","add","--detach",str(history),"HEAD");git("switch","--orphan",BRANCH,cwd=history)
        batch(history,day,lang)

if __name__=="__main__":main()
