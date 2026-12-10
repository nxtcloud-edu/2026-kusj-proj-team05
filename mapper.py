import json
from pathlib import Path

import numpy as np


class Mapper:
    def __init__(self, model_dir):
        self.weights_path = Path(model_dir) / "mapper.npz"
        self.info_path = Path(model_dir) / "info.json"
        self.mtime = None
        self.weights = None
        self.info = {}
        self.reload()

    def reload(self):
        if not self.weights_path.exists():
            self.weights, self.mtime, self.info = None, None, {}
            return
        mtime = self.weights_path.stat().st_mtime
        if mtime == self.mtime:
            return
        with np.load(self.weights_path) as z:
            self.weights = {k: z[k].astype(np.float32) for k in z.files}
        self.info = json.loads(self.info_path.read_text(encoding="utf-8")) if self.info_path.exists() else {}
        self.mtime = mtime

    def __call__(self, x):
        if self.weights is None:
            return x
        w = self.weights
        h = np.maximum(x @ w["w1"] + w["b1"], 0)
        y = x + h @ w["w2"] + w["b2"]
        return y / (np.linalg.norm(y, axis=-1, keepdims=True) + 1e-9)
