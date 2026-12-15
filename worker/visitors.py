import os
import threading
from collections import OrderedDict
from pathlib import Path

import numpy as np


def unit(v):
    return v / (np.linalg.norm(v) + 1e-9)


class Visitors:
    def __init__(self, threshold=0.4, capacity=1000, sticky=0.5, spread=0.0, path=None):
        self.threshold = threshold
        self.capacity = capacity
        self.sticky = sticky
        self.spread = spread
        self.people = OrderedDict()
        self.lock = threading.Lock()
        self.next_id = 0
        self.path = Path(path) if path else None
        self.stamp = None
        self.refresh()

    def refresh(self):
        if self.path is None:
            return
        with self.lock:
            try:
                stamp = self.path.stat().st_mtime_ns
            except FileNotFoundError:
                return
            if stamp == self.stamp:
                return
            with np.load(self.path, allow_pickle=False) as data:
                self.people = OrderedDict(
                    (
                        int(key),
                        {
                            "feat": data["feats"][i],
                            "look": data["looks"][i] if data["has_look"][i] else None,
                            "count": int(data["counts"][i]),
                            "choice": None if data["choices"][i] < 0 else int(data["choices"][i]),
                            "entry": str(data["entries"][i]) or None,
                        },
                    )
                    for i, key in enumerate(data["keys"])
                )
                self.next_id = int(data["next_id"])
            self.stamp = stamp

    def save(self):
        if self.path is None:
            return
        with self.lock:
            people = list(self.people.values())
            feat_dim = max((len(p["feat"]) for p in people), default=0)
            look_dim = max((len(p["look"]) for p in people if p["look"] is not None), default=0)
            looks = np.zeros((len(people), look_dim), np.float32)
            for i, p in enumerate(people):
                if p["look"] is not None:
                    looks[i] = p["look"]
            self.path.parent.mkdir(parents=True, exist_ok=True)
            tmp = self.path.with_name(self.path.name + ".tmp")
            with open(tmp, "wb") as f:
                np.savez(
                    f,
                    keys=np.array(list(self.people), np.int64),
                    feats=np.array([p["feat"] for p in people], np.float32).reshape(len(people), feat_dim),
                    looks=looks,
                    has_look=np.array([p["look"] is not None for p in people], bool),
                    counts=np.array([p["count"] for p in people], np.int64),
                    choices=np.array([-1 if p["choice"] is None else p["choice"] for p in people], np.int64),
                    entries=np.array([p["entry"] or "" for p in people], str),
                    next_id=np.array(self.next_id),
                )
            os.replace(tmp, self.path)
            self.stamp = self.path.stat().st_mtime_ns

    def recall(self, feat, look=None):
        with self.lock:
            key, best = None, self.threshold
            for k, p in self.people.items():
                sim = float(unit(p["feat"]) @ feat)
                if sim >= best:
                    key, best = k, sim
            if key is None:
                key = self.next_id
                self.next_id += 1
                self.people[key] = {"feat": np.zeros_like(feat), "look": None, "count": 0, "choice": None, "entry": None}
                while len(self.people) > self.capacity:
                    self.people.popitem(last=False)
            person = self.people[key]
            person["feat"] = person["feat"] + feat
            if look is not None:
                person["look"] = look if person["look"] is None else person["look"] + look
            person["count"] += 1
            self.people.move_to_end(key)
            return key, unit(person["feat"]), None if person["look"] is None else unit(person["look"])

    def choose(self, key, scores):
        with self.lock:
            counts = np.zeros(len(scores))
            for other, p in self.people.items():
                if other != key and p["choice"] is not None and p["choice"] < len(scores):
                    counts[p["choice"]] += 1
            best = int(np.argmax(scores - self.spread * np.log1p(counts)))
            person = self.people.get(key)
            if person is None:
                return best
            prev = person["choice"]
            if prev is not None and prev < len(scores) and scores[prev] >= scores[best] - self.sticky:
                best = prev
            person["choice"] = best
            return best

    def entry(self, key):
        with self.lock:
            person = self.people.get(key)
            return None if person is None else person["entry"]

    def link(self, key, entry_id):
        with self.lock:
            if key in self.people:
                self.people[key]["entry"] = entry_id

    def clear(self):
        with self.lock:
            self.people.clear()
