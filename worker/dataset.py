import json
import shutil
import time
import uuid
from pathlib import Path

ROOT = Path(__file__).parent
DATASET_DIR = ROOT / "dataset"
IMAGE_SUFFIXES = (".jpg", ".jpeg", ".png", ".webp")


def group_dir(gid):
    if not gid or not gid.isalnum():
        raise KeyError(gid)
    path = DATASET_DIR / gid
    if not (path / "meta.json").exists():
        raise KeyError(gid)
    return path


def read_meta(path):
    return json.loads((path / "meta.json").read_text(encoding="utf-8"))


def write_meta(path, meta):
    (path / "meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1), encoding="utf-8")


def images(path):
    return sorted(p for p in path.iterdir() if p.suffix.lower() in IMAGE_SUFFIXES)


def list_groups():
    if not DATASET_DIR.exists():
        return []
    groups = []
    for path in sorted(DATASET_DIR.iterdir()):
        if (path / "meta.json").exists():
            groups.append({"id": path.name, **read_meta(path), "images": images(path)})
    return sorted(groups, key=lambda g: g.get("created", 0))


def create_group(name, label):
    gid = uuid.uuid4().hex[:12]
    path = DATASET_DIR / gid
    path.mkdir(parents=True)
    write_meta(path, {"name": name, "label": label, "created": int(time.time())})
    return gid


def add_image(gid, data):
    path = group_dir(gid)
    name = f"{int(time.time() * 1000)}_{uuid.uuid4().hex[:6]}.jpg"
    (path / name).write_bytes(data)


def update_group(gid, **fields):
    path = group_dir(gid)
    meta = read_meta(path)
    meta.update({k: v for k, v in fields.items() if v is not None})
    write_meta(path, meta)


def delete_group(gid):
    shutil.rmtree(group_dir(gid))
