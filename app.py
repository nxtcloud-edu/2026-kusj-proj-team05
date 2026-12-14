import base64
import json
import math
import os
import subprocess
import sys
import threading
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
from fastapi import Depends, FastAPI, Header, HTTPException, Request
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

import dataset
from appearance import AppearanceEncoder
from face_engine import FaceEngine
from mapper import Mapper
from storage import open_store
from visitors import Visitors, unit

ROOT = Path(__file__).parent
DATA_DIR = ROOT / "data"
MODEL_DIR = DATA_DIR / "model"
TRAIN_LOG = MODEL_DIR / "train.log"
LEADERBOARD_FILE = DATA_DIR / "leaderboard.json"
ADMIN_PASSWORD = os.environ.get("ADMIN_PASSWORD", "")
LEADERBOARD_TABLE = os.environ.get("LEADERBOARD_TABLE", "")
LEADERBOARD_SIZE = int(os.environ.get("LEADERBOARD_SIZE", "20"))
APPEARANCE_WEIGHT = float(os.environ.get("APPEARANCE_WEIGHT", "1"))
APPEARANCE_FILE = DATA_DIR / "appearance.npy"
MAX_FRAMES = 4
SESSION_TTL = 120
SAME_PERSON_THRESHOLD = float(os.environ.get("SAME_PERSON_THRESHOLD", "0.4"))

engine = FaceEngine()
politicians = json.loads((DATA_DIR / "politicians.json").read_text(encoding="utf-8"))
embeddings = np.load(DATA_DIR / "embeddings.npy")
looks = np.load(APPEARANCE_FILE) if APPEARANCE_WEIGHT > 0 and APPEARANCE_FILE.exists() else None
appearance = AppearanceEncoder() if looks is not None else None
by_id = {p["id"]: i for i, p in enumerate(politicians)}
mapper = Mapper(MODEL_DIR, embeddings)
visitors = Visitors(SAME_PERSON_THRESHOLD)
lock = threading.Lock()
worker = ThreadPoolExecutor(max_workers=1)
sessions = {}
sessions_lock = threading.Lock()
training = {"proc": None}


def ranked():
    return sorted(leaderboard, key=lambda e: (-e["score"], e["created"]))


store = open_store(LEADERBOARD_TABLE, LEADERBOARD_FILE)
leaderboard = store.load()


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


def log_match(started, frames, score, recorded):
    print(json.dumps({"event": "match", "ms": round((time.time() - started) * 1000), "frames": frames, "score": score, "recorded": recorded}), flush=True)


def require_admin(request: Request, x_admin_password: str = Header(default="")):
    if ADMIN_PASSWORD:
        if x_admin_password != ADMIN_PASSWORD:
            raise HTTPException(401, "관리자 비밀번호가 올바르지 않습니다")
    elif request.client.host not in ("127.0.0.1", "::1", "localhost"):
        raise HTTPException(403, "ADMIN_PASSWORD 가 없으면 로컬에서만 관리할 수 있습니다")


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


def politician_or_404(pid):
    if pid not in by_id:
        raise HTTPException(404, "정치인을 찾을 수 없습니다")
    return politicians[by_id[pid]]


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
        "politician": politicians[by_id[g["label"]]] if g["label"] in by_id else None,
        "samples": len(g["images"]),
        "created": g.get("created", 0),
    }


class MatchIn(BaseModel):
    image: str
    frames: list[str] = []
    name: str = ""
    record: bool = True
    session: str = ""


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


@app.post("/api/frames")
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


@app.post("/api/match")
def match(body: MatchIn):
    started = time.time()
    name = body.name.strip()[:20]
    if body.record and not name:
        raise HTTPException(422, "이름을 입력해 주세요")
    jobs = close_session(body.session.strip()[:64]) if body.session else []
    face = engine.analyze(decode_or_400(body.image))
    if face is None:
        raise HTTPException(422, "얼굴을 찾지 못했습니다")
    faces = [face] + [f for f in (engine.analyze(decode_or_400(x)) for x in body.frames[:MAX_FRAMES]) if f is not None]
    faces += collect_frames(jobs)
    mapper.reload()
    feat, look = describe(faces)
    if body.record:
        person, feat, look = visitors.recall(feat, look)
        sims = similarity(feat, look)
        best = visitors.choose(person, sims)
    else:
        sims = similarity(feat, look)
        best = int(np.argmax(sims))
    box = face["box"]
    p = politicians[best]
    result = {"id": p["id"], "name": p["name"], "party": p["party"], "photo": p["photo"], "score": to_percent(float(sims[best]))}
    log_match(started, len(faces), result["score"], body.record)
    if not body.record:
        return {"box": box, "result": result}
    now = int(time.time())
    record = {
        "name": name,
        "politician": {"id": p["id"], "name": p["name"], "party": p["party"]},
        "score": result["score"],
        "updated": now,
    }
    with lock:
        linked = visitors.entry(person)
        entry = next((e for e in leaderboard if e["id"] == linked), None) if linked else None
        updated = entry is not None
        if updated:
            entry.update(record)
        else:
            entry = {"id": uuid.uuid4().hex[:12], **record, "created": now}
            leaderboard.append(entry)
            visitors.link(person, entry["id"])
        store.put(entry)
        rank = 1 + [e["id"] for e in ranked()].index(entry["id"])
        total = len(leaderboard)
    return {"box": box, "result": result, "entry": entry, "updated": updated, "rank": rank, "total": total}


@app.get("/api/leaderboard")
def get_leaderboard():
    with lock:
        return {"entries": ranked()[:LEADERBOARD_SIZE], "total": len(leaderboard)}


@app.delete("/api/admin/leaderboard/{eid}", dependencies=[Depends(require_admin)])
def delete_entry(eid: str):
    with lock:
        before = len(leaderboard)
        leaderboard[:] = [e for e in leaderboard if e["id"] != eid]
        if len(leaderboard) == before:
            raise HTTPException(404, "랭킹 기록을 찾을 수 없습니다")
        store.delete(eid)
    return {"ok": True}


@app.delete("/api/admin/leaderboard", dependencies=[Depends(require_admin)])
def clear_leaderboard():
    with lock:
        leaderboard.clear()
        store.clear()
    visitors.clear()
    return {"ok": True}


@app.get("/api/politicians")
def list_politicians(q: str = ""):
    q = q.strip()
    items = [p for p in politicians if not q or q in p["name"] or q in p["party"] or q in p["district"]]
    return items[:50]


@app.get("/api/admin/check", dependencies=[Depends(require_admin)])
def admin_check():
    return {"ok": True}


@app.get("/api/admin/groups", dependencies=[Depends(require_admin)])
def get_groups():
    return [public_group(g) for g in dataset.list_groups()]


@app.post("/api/admin/groups", dependencies=[Depends(require_admin)])
def create_group(body: GroupIn):
    politician_or_404(body.label)
    if not body.images:
        raise HTTPException(400, "사진이 필요합니다")
    check_faces(body.images)
    with lock:
        gid = dataset.create_group(body.name.strip() or "이름 없음", body.label)
        for image in body.images:
            dataset.add_image(gid, raw_bytes(image))
    return public_group(group_or_404(gid))


@app.post("/api/admin/groups/{gid}/images", dependencies=[Depends(require_admin)])
def add_images(gid: str, body: ImagesIn):
    group_or_404(gid)
    check_faces(body.images)
    with lock:
        for image in body.images:
            dataset.add_image(gid, raw_bytes(image))
    return public_group(group_or_404(gid))


@app.patch("/api/admin/groups/{gid}", dependencies=[Depends(require_admin)])
def patch_group(gid: str, body: GroupPatch):
    group_or_404(gid)
    if body.label is not None:
        politician_or_404(body.label)
    name = body.name.strip() if body.name is not None else None
    with lock:
        dataset.update_group(gid, name=name or None, label=body.label)
    return public_group(group_or_404(gid))


@app.delete("/api/admin/groups/{gid}", dependencies=[Depends(require_admin)])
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


@app.get("/api/admin/train", dependencies=[Depends(require_admin)])
def get_train():
    return train_status()


@app.post("/api/admin/train", dependencies=[Depends(require_admin)])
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


app.mount("/photos", StaticFiles(directory=DATA_DIR / "photos"), name="photos")
app.mount("/static", StaticFiles(directory=ROOT / "static"), name="static")


NO_CACHE = {"Cache-Control": "no-cache"}


@app.get("/")
def index():
    return FileResponse(ROOT / "static" / "index.html", headers=NO_CACHE)


@app.get("/admin")
def admin():
    return FileResponse(ROOT / "static" / "admin.html", headers=NO_CACHE)
