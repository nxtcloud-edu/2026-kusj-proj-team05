import base64
import json
import math
import os
import subprocess
import sys
import threading
from pathlib import Path

import numpy as np
from fastapi import Depends, FastAPI, Header, HTTPException, Request
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

import dataset
from face_engine import FaceEngine
from mapper import Mapper

ROOT = Path(__file__).parent
DATA_DIR = ROOT / "data"
MODEL_DIR = DATA_DIR / "model"
TRAIN_LOG = MODEL_DIR / "train.log"
ADMIN_PASSWORD = os.environ.get("ADMIN_PASSWORD", "")
TOP_K = int(os.environ.get("TOP_K", "3"))

engine = FaceEngine()
politicians = json.loads((DATA_DIR / "politicians.json").read_text(encoding="utf-8"))
embeddings = np.load(DATA_DIR / "embeddings.npy")
by_id = {p["id"]: i for i, p in enumerate(politicians)}
mapper = Mapper(MODEL_DIR)
lock = threading.Lock()
training = {"proc": None}



def to_percent(sim):
    return round(100 / (1 + math.exp(-(sim - 0.18) * 12)), 1)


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


class ImageIn(BaseModel):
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


@app.post("/api/match")
def match(body: ImageIn):
    feat, box = engine.embed(decode_or_400(body.image))
    if feat is None:
        raise HTTPException(422, "얼굴을 찾지 못했습니다")
    mapper.reload()
    sims = embeddings @ mapper(feat)
    order = np.argsort(-sims)[:TOP_K]
    return {
        "box": box,
        "results": [{**politicians[int(i)], "score": to_percent(float(sims[i]))} for i in order],
    }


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
