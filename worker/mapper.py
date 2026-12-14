import hashlib
import json
from pathlib import Path

import numpy as np


def fingerprint(embeddings):
    data = np.ascontiguousarray(embeddings, dtype=np.float32)
    return hashlib.sha1(data.tobytes()).hexdigest()[:16]


class Mapper:
    def __init__(self, model_dir, embeddings=None):
        self.weights_path = Path(model_dir) / "mapper.npz"
        self.info_path = Path(model_dir) / "info.json"
        self.dim = None if embeddings is None else embeddings.shape[1]
        self.database = None if embeddings is None else fingerprint(embeddings)
        self.mtime = None
        self.weights = None
        self.info = {}
        self.reload()

    def matches(self, weights, info):
        if self.dim is not None and weights["w1"].shape[0] != self.dim:
            return False
        if self.database is not None and info.get("database", self.database) != self.database:
            return False
        return True

    def reload(self):
        if not self.weights_path.exists():
            self.weights, self.mtime, self.info = None, None, {}
            return
        mtime = self.weights_path.stat().st_mtime
        if mtime == self.mtime:
            return
        with np.load(self.weights_path) as z:
            weights = {k: z[k].astype(np.float32) for k in z.files}
        info = json.loads(self.info_path.read_text(encoding="utf-8")) if self.info_path.exists() else {}
        if self.matches(weights, info):
            self.weights, self.info = weights, info
        else:
            self.weights, self.info = None, {**info, "stale": True}
        self.mtime = mtime

    def __call__(self, x):
        if self.weights is None:
            return x
        w = self.weights
        h = np.maximum(x @ w["w1"] + w["b1"], 0)
        y = x + h @ w["w2"] + w["b2"]
        return y / (np.linalg.norm(y, axis=-1, keepdims=True) + 1e-9)
