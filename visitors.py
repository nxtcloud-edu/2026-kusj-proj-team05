import threading
from collections import OrderedDict

import numpy as np


def unit(v):
    return v / (np.linalg.norm(v) + 1e-9)


class Visitors:
    def __init__(self, threshold=0.4, capacity=1000, sticky=0.5):
        self.threshold = threshold
        self.capacity = capacity
        self.sticky = sticky
        self.people = OrderedDict()
        self.lock = threading.Lock()
        self.next_id = 0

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
            best = int(np.argmax(scores))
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
