import base64
import json
import math
import os
import subprocess
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

import dataset
from appearance import AppearanceEncoder
from face_engine import FaceEngine
from mapper import Mapper
from visitors import Visitors, unit

ROOT = Path(__file__).parent
DATA_DIR = ROOT / "data"
MODEL_DIR = DATA_DIR / "model"
TRAIN_LOG = MODEL_DIR / "train.log"
APPEARANCE_WEIGHT = float(os.environ.get("APPEARANCE_WEIGHT", "1"))
APPEARANCE_FILE = DATA_DIR / "appearance.npy"
MAX_FRAMES = 4
SESSION_TTL = 120
SAME_PERSON_THRESHOLD = float(os.environ.get("SAME_PERSON_THRESHOLD", "0.4"))
MATCH_SPREAD = float(os.environ.get("MATCH_SPREAD", "0.4"))

engine = FaceEngine()
politicians = json.loads((DATA_DIR / "politicians.json").read_text(encoding="utf-8"))
embeddings = np.load(DATA_DIR / "embeddings.npy")
looks = np.load(APPEARANCE_FILE) if APPEARANCE_WEIGHT > 0 and APPEARANCE_FILE.exists() else None
appearance = AppearanceEncoder() if looks is not None else None
mapper = Mapper(MODEL_DIR, embeddings)
visitors = Visitors(SAME_PERSON_THRESHOLD, spread=MATCH_SPREAD, path=DATA_DIR / "visitors.npz")
lock = threading.Lock()
worker = ThreadPoolExecutor(max_workers=1)
sessions = {}
sessions_lock = threading.Lock()
training = {"proc": None}


def standardize(sims):
    return (sims - sims.mean()) / (sims.std() + 1e-9)


def appearance_of(face):
    return appearance.encode_mean([face["heads"]])[0]


def describe(faces):
    feat = unit(np.mean([f["feat"] for f in faces if f.get("feat") is not None], 0))
    if looks is None:
        return feat, None
    prepared = [f["look"] for f in faces if f.get("look") is not None]
    if not prepared:
        prepared = [appearance_of(f) for f in faces if "heads" in f]
    return feat, unit(np.mean(prepared, 0))


def analyze_frame(image, session):
    img, face = engine.detect(engine.decode(image))
    if face is None:
        return None
    with sessions_lock:
        needs_look = looks is not None and not session["look"]
        session["look"] = session["look"] or needs_look
    if needs_look:
        return {"look": appearance_of({"heads": engine.heads(img, face)})}
    return {"feat": engine.identity(img, face)}


def open_session(key):
    now = time.time()
    with sessions_lock:
        for k in [k for k, s in sessions.items() if now - s["at"] > SESSION_TTL]:
            del sessions[k]
        return sessions.setdefault(key, {"at": now, "frames": [], "look": False})


def close_session(key):
    with sessions_lock:
        session = sessions.pop(key, None)
    if session is None:
        return []
    return [job for job in session["frames"] if not job.cancel()]


def collect_frames(jobs):
    faces = []
    for job in jobs:
        try:
            face = job.result(timeout=30)
        except Exception:
            continue
        if face is not None:
            faces.append(face)
    return faces


def similarity(feat, look):
    score = standardize(embeddings @ mapper(feat))
    if look is not None:
        score = score + APPEARANCE_WEIGHT * standardize(looks @ look)
    return score


def to_percent(score):
    return round(100 / (1 + math.exp(-(score - 3.2) * 1.3)), 1)


def decode_or_400(image):
    try:
        return engine.decode(image)
    except Exception:
        raise HTTPException(400, "이미지를 읽을 수 없습니다")


def raw_bytes(image):
    if "," in image[:100]:
        image = image.split(",", 1)[1]
    return base64.b64decode(image)


def check_faces(images):
    for i, image in enumerate(images, 1):
        feat, _ = engine.embed(decode_or_400(image))
        if feat is None:
            raise HTTPException(422, f"{i}번째 사진에서 얼굴을 찾지 못했습니다")


def group_or_404(gid):
    for g in dataset.list_groups():
        if g["id"] == gid:
            return g
    raise HTTPException(404, "학습 데이터를 찾을 수 없습니다")


def public_group(g):
    return {
        "id": g["id"],
        "name": g["name"],
        "label": g["label"],
        "samples": len(g["images"]),
        "created": g.get("created", 0),
    }


class MatchIn(BaseModel):
    image: str
    frames: list[str] = []
    remember: bool = False
    session: str = ""


class EntryIn(BaseModel):
    entry: str


class FrameIn(BaseModel):
    session: str
    image: str


class GroupIn(BaseModel):
    name: str
    label: str
    images: list[str]


class ImagesIn(BaseModel):
    images: list[str]


class GroupPatch(BaseModel):
    name: str | None = None
    label: str | None = None


app = FastAPI()


@app.get("/health")
def health():
    return {"ok": True, "politicians": len(politicians)}


@app.post("/frames")
def add_frame(body: FrameIn):
    key = body.session.strip()[:64]
    if not key:
        raise HTTPException(422, "세션이 없습니다")
    session = open_session(key)
    with sessions_lock:
        if len(session["frames"]) >= MAX_FRAMES:
            return {"queued": False}
        session["frames"].append(worker.submit(analyze_frame, body.image, session))
    return {"queued": True}


@app.post("/match")
def match(body: MatchIn):
    jobs = close_session(body.session.strip()[:64]) if body.session else []
    face = engine.analyze(decode_or_400(body.image))
    if face is None:
        raise HTTPException(422, "얼굴을 찾지 못했습니다")
    faces = [face] + [f for f in (engine.analyze(decode_or_400(x)) for x in body.frames[:MAX_FRAMES]) if f is not None]
    faces += collect_frames(jobs)
    mapper.reload()
    feat, look = describe(faces)
    person = None
    if body.remember:
        visitors.refresh()
        person, feat, look = visitors.recall(feat, look)
        sims = similarity(feat, look)
        best = visitors.choose(person, sims)
        visitors.save()
    else:
        sims = similarity(feat, look)
        best = int(np.argmax(sims))
    return {
        "box": face["box"],
        "politician": politicians[best]["id"],
        "score": to_percent(float(sims[best])),
        "frames": len(faces),
        "person": person,
        "entry": visitors.entry(person) if person is not None else None,
    }


@app.put("/visitors/{person}/entry")
def link_visitor(person: int, body: EntryIn):
    visitors.refresh()
    visitors.link(person, body.entry)
    visitors.save()
    return {"ok": True}


@app.delete("/visitors")
def clear_visitors():
    visitors.clear()
    visitors.save()
    return {"ok": True}


@app.get("/groups")
def get_groups():
    return [public_group(g) for g in dataset.list_groups()]


@app.post("/groups")
def create_group(body: GroupIn):
    if not body.images:
        raise HTTPException(400, "사진이 필요합니다")
    check_faces(body.images)
    with lock:
        gid = dataset.create_group(body.name.strip() or "이름 없음", body.label)
        for image in body.images:
            dataset.add_image(gid, raw_bytes(image))
    return public_group(group_or_404(gid))


@app.post("/groups/{gid}/images")
def add_images(gid: str, body: ImagesIn):
    group_or_404(gid)
    check_faces(body.images)
    with lock:
        for image in body.images:
            dataset.add_image(gid, raw_bytes(image))
    return public_group(group_or_404(gid))


@app.patch("/groups/{gid}")
def patch_group(gid: str, body: GroupPatch):
    group_or_404(gid)
    name = body.name.strip() if body.name is not None else None
    with lock:
        dataset.update_group(gid, name=name or None, label=body.label)
    return public_group(group_or_404(gid))


@app.delete("/groups/{gid}")
def delete_group(gid: str):
    group_or_404(gid)
    with lock:
        dataset.delete_group(gid)
    return {"ok": True}


def train_status():
    proc = training["proc"]
    running = proc is not None and proc.poll() is None
    log = TRAIN_LOG.read_text(encoding="utf-8", errors="replace") if TRAIN_LOG.exists() else ""
    mapper.reload()
    return {
        "running": running,
        "exit_code": None if proc is None or running else proc.returncode,
        "log": log[-4000:],
        "model": mapper.info,
    }


@app.get("/train")
def get_train():
    return train_status()


@app.post("/train")
def start_train():
    with lock:
        proc = training["proc"]
        if proc is not None and proc.poll() is None:
            raise HTTPException(409, "이미 학습 중입니다")
        MODEL_DIR.mkdir(parents=True, exist_ok=True)
        log = open(TRAIN_LOG, "w", encoding="utf-8")
        training["proc"] = subprocess.Popen(
            [sys.executable, "-u", str(ROOT / "train.py")],
            cwd=ROOT,
            stdout=log,
            stderr=subprocess.STDOUT,
            env={**os.environ, "PYTHONIOENCODING": "utf-8"},
        )
        log.close()
    return train_status()
