"""Authenticated mouse previews on Render and narrowly scoped publishing from GitHub Actions."""
from __future__ import annotations

import base64
import datetime as dt
import hashlib
import json
import os
import threading
from pathlib import Path
from zoneinfo import ZoneInfo

import jwt
from cryptography.fernet import Fernet
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import HTMLResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from google.oauth2.credentials import Credentials
from google.auth.transport.requests import Request
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload
from pydantic import BaseModel, Field

from backend.api.routes import require_auth
from backend.config import settings
from backend.database import db_session
from backend.mouse.episodes import Episode, starters
from backend.mouse.media import render
from backend.youtube_uploader import YouTubeUploader

router=APIRouter()
REPO="Garvit-7-Agarwal/animal-story-automation"
AUD="animal-story-automation/mouse-publisher"
ISSUER="https://token.actions.githubusercontent.com"
keys=jwt.PyJWKClient(ISSUER+"/.well-known/jwks")
bearer=HTTPBearer()
lock=threading.Lock()
jobs={}
IST=ZoneInfo("Asia/Kolkata")
HOURS=(8,11,14,17,20)


def workflow(creds:HTTPAuthorizationCredentials=Depends(bearer)):
    try:
        key=keys.get_signing_key_from_jwt(creds.credentials)
        claims=jwt.decode(creds.credentials,key.key,algorithms=["RS256"],audience=AUD,issuer=ISSUER,
                          options={"require":["exp","iat","aud","iss","repository","workflow_ref","ref"]})
        if (claims["repository"].lower()!=REPO.lower() or claims.get("repository_owner_id")!="224974962"
                or claims["workflow_ref"].lower()!=f"{REPO}/.github/workflows/mouse-shorts.yml@refs/heads/main".lower()
                or claims["ref"]!="refs/heads/main" or claims.get("event_name") not in ("schedule","workflow_dispatch")):
            raise ValueError("workflow")
    except Exception:
        raise HTTPException(403,"Only the publishing workflow on main can use this route.") from None


def vault():
    data=json.loads(settings.youtube_client_secrets_path.read_text())
    client=(data.get("web") or data.get("installed") or {})["client_secret"]
    key=hashlib.pbkdf2_hmac("sha256",client.encode(),b"pip-render-youtube-connection-v1",200000)
    return Fernet(base64.urlsafe_b64encode(key))


def youtube():
    sealed=os.getenv("MOUSE_YOUTUBE_CONNECTION","")
    if not sealed: raise HTTPException(409,"A durable YouTube connection has not been saved.")
    try:
        info=json.loads(vault().decrypt(sealed.encode()))
        credentials=Credentials.from_authorized_user_info(info["grant"])
        credentials.refresh(Request())
        yt=build("youtube","v3",credentials=credentials,cache_discovery=False)
        ch=yt.channels().list(part="snippet,contentDetails",mine=True).execute()["items"][0]
        if ch["id"]!=info["channel"]:raise ValueError("Channel changed")
        return yt,ch
    except Exception:
        raise HTTPException(409,"Reconnect the intended YouTube channel and renew the saved connection.") from None


@router.post("/api/mouse/connection",dependencies=[Depends(require_auth)])
def seal_connection():
    if not settings.DASHBOARD_AUTH_ENABLED:raise HTTPException(403,"Dashboard authentication is required.")
    with db_session() as db:
        uploader=YouTubeUploader(db)
        creds=uploader._load_credentials()
        if not creds or not creds.refresh_token:raise HTTPException(409,"Connect YouTube in Automation first.")
        yt=build("youtube","v3",credentials=creds,cache_discovery=False)
        ch=yt.channels().list(part="snippet",mine=True).execute()["items"][0]
        grant=json.loads(creds.to_json())
        grant.pop("token",None)
        sealed=vault().encrypt(json.dumps({"grant":grant,"channel":ch["id"]}).encode()).decode()
        return {"channel":ch["snippet"]["title"],"sealed":sealed}


def folder(key):
    return settings.generated_dir/"mouse"/key


def prepare(ep):
    key=ep.content_id()
    dest=folder(key)
    with lock:
        if (dest/"ready.json").exists():
            return {"key":key,"state":"ready","url":f"/media/generated/mouse/{key}/episode.mp4"}
        if jobs.get(key,{}).get("state")=="running":return {"key":key,**jobs[key]}
        if any(v["state"]=="running" for v in jobs.values()):raise HTTPException(409,"Another episode is rendering.")
        jobs[key]={"state":"running","stage":"Starting"}
    def produce():
        try:
            meta=render(ep,dest,lambda msg:jobs[key].update(stage=msg))
            tmp=dest/"ready.tmp"
            tmp.write_text(json.dumps({"episode":ep.model_dump(),**meta},ensure_ascii=False))
            tmp.replace(dest/"ready.json")
            jobs[key]={"state":"ready","url":f"/media/generated/mouse/{key}/episode.mp4"}
        except Exception:
            jobs[key]={"state":"failed","stage":"Rendering or narration failed. Try this episode again."}
    threading.Thread(target=produce,daemon=True).start()
    return {"key":key,"state":"running"}


def status(key):
    if not key.isalnum() or len(key)!=24:raise HTTPException(404)
    if (folder(key)/"ready.json").exists():
        return {"key":key,"state":"ready","url":f"/media/generated/mouse/{key}/episode.mp4"}
    if key not in jobs:raise HTTPException(404,"The service restarted. Render this episode again.")
    return {"key":key,**jobs[key]}


@router.get("/mouse", response_class=HTMLResponse)
def page():
    return Path(__file__).with_name("studio.html").read_text()


@router.get("/api/mouse/catalog",dependencies=[Depends(require_auth)])
def catalog(language:str="en"):
    return [{"id":k,"title":e.title} for k,e in starters(language).items()]


@router.post("/api/mouse/preview/{slug}",dependencies=[Depends(require_auth)])
def preview(slug:str,language:str="en"):
    ep=starters(language).get(slug)
    if not ep: raise HTTPException(404)
    return prepare(ep)


@router.get("/api/mouse/preview/status/{key}",dependencies=[Depends(require_auth)])
def preview_status(key:str):return status(key)


@router.get("/api/mouse/run/channel",dependencies=[Depends(workflow)])
def channel():
    _,ch=youtube()
    return {"id":ch["id"],"name":ch["snippet"]["title"]}


@router.post("/api/mouse/run/render",dependencies=[Depends(workflow)])
def batch_render(ep:Episode):return prepare(ep)


@router.get("/api/mouse/run/status/{key}",dependencies=[Depends(workflow)])
def batch_status(key:str):return status(key)


class Slot(BaseModel):
    day:dt.date
    slot:int=Field(ge=0,le=4)
    key:str=Field(pattern=r"^[a-f0-9]{24}$")
    channel:str=Field(min_length=1,max_length=80)


@router.post("/api/mouse/run/upload",dependencies=[Depends(workflow)])
def upload(slot:Slot):
    time=dt.datetime.combine(slot.day,dt.time(HOURS[slot.slot],15),IST)
    now=dt.datetime.now(IST)
    if not now<time<=now+dt.timedelta(days=2):raise HTTPException(409,"This release slot is outside the scheduling window.")
    dest=folder(slot.key)
    if not (dest/"ready.json").exists():raise HTTPException(409,"Render this episode first.")
    ep=Episode.model_validate(json.loads((dest/"ready.json").read_text())["episode"])
    yt,ch=youtube()
    if slot.channel!=ch["id"]:raise HTTPException(409,"Connected channel changed.")
    # A second request in the same live instance must never start another insert.
    marker=dest/f"upload-{slot.day}-{slot.slot}"
    try:marker.touch(exist_ok=False)
    except FileExistsError:raise HTTPException(409,"Upload already attempted. Check YouTube Studio.")
    instant=time.astimezone(dt.timezone.utc).isoformat().replace("+00:00","Z")
    body={"snippet":{"title":ep.title,"description":ep.lesson+"\n\nPip's Pocket · "+str(slot.day)+" · "+str(slot.slot+1)+"\n#Shorts",
                     "categoryId":"1","defaultLanguage":ep.language},"status":{"privacyStatus":"private","publishAt":instant,"selfDeclaredMadeForKids":True}}
    res=yt.videos().insert(part="snippet,status",body=body,media_body=MediaFileUpload(str(dest/"episode.mp4"),mimetype="video/mp4",resumable=True)).execute()
    return {"id":res["id"],"publishAt":res.get("status",{}).get("publishAt"),"requested":instant}
