import base64
import io
import threading
import urllib.request
import zipfile
from pathlib import Path

import cv2
import numpy as np

MODEL_DIR = Path(__file__).parent / "models"
DETECTOR_FILE = "face_detection_yunet_2023mar.onnx"
DETECTOR_URL = f"https://media.githubusercontent.com/media/opencv/opencv_zoo/main/models/face_detection_yunet/{DETECTOR_FILE}"
RECOGNIZER_FILE = "w600k_r50.onnx"
RECOGNIZER_ARCHIVE = "https://github.com/deepinsight/insightface/releases/download/v0.7/buffalo_l.zip"
DETECT_SIZES = (1280, 640)
DETECT_MARGIN = 0.1
MIN_FACE_NORM = 14.0
DETECT_RETRIES = [(0.25, 640), (0.5, 480), (0.25, 960)]
FACE_VIEWS = [(0, 1.0), (-5, 1.0), (5, 1.0), (0, 0.94), (0, 1.06)]
HEAD_SIZES = (1.2,)
ARCFACE_TEMPLATE = np.array(
    [[38.2946, 51.6963], [73.5318, 51.5014], [56.0252, 71.7366], [41.5493, 92.3655], [70.7299, 92.2041]],
    np.float32,
)


def ensure_models():
    MODEL_DIR.mkdir(exist_ok=True)
    detector = MODEL_DIR / DETECTOR_FILE
    if not detector.exists() or detector.stat().st_size < 100_000:
        print(f"downloading {DETECTOR_FILE} ...")
        urllib.request.urlretrieve(DETECTOR_URL, detector)
    recognizer = MODEL_DIR / RECOGNIZER_FILE
    if not recognizer.exists() or recognizer.stat().st_size < 1_000_000:
        print(f"downloading {RECOGNIZER_FILE} ...")
        with urllib.request.urlopen(RECOGNIZER_ARCHIVE) as res:
            archive = zipfile.ZipFile(io.BytesIO(res.read()))
        name = next(n for n in archive.namelist() if n.endswith(RECOGNIZER_FILE))
        recognizer.write_bytes(archive.read(name))


class FaceEngine:
    def __init__(self, score_threshold=0.7):
        ensure_models()
        self.detector = cv2.FaceDetectorYN.create(
            str(MODEL_DIR / DETECTOR_FILE), "", (320, 320), score_threshold, 0.3, 5000
        )
        self.recognizer = cv2.dnn.readNetFromONNX(str(MODEL_DIR / RECOGNIZER_FILE))
        self.lock = threading.Lock()

    @staticmethod
    def decode(data):
        if isinstance(data, str):
            if "," in data[:100]:
                data = data.split(",", 1)[1]
            data = base64.b64decode(data)
        img = cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_COLOR)
        if img is None:
            raise ValueError("이미지를 읽을 수 없습니다")
        return img

    def find(self, img):
        h, w = img.shape[:2]
        with self.lock:
            self.detector.setInputSize((w, h))
            _, faces = self.detector.detect(img)
        if faces is None or len(faces) == 0:
            return None
        best = faces[:, 14].max()
        return max((f for f in faces if f[14] >= best - DETECT_MARGIN), key=lambda f: f[2] * f[3])

    def find_scaled(self, img, pad, size):
        h, w = img.shape[:2]
        p = int(max(h, w) * pad)
        padded = cv2.copyMakeBorder(img, p, p, p, p, cv2.BORDER_CONSTANT, value=0) if p else img
        k = min(1.0, size / max(padded.shape[:2]))
        scaled = padded if k == 1.0 else cv2.resize(padded, None, fx=k, fy=k, interpolation=cv2.INTER_AREA)
        face = self.find(scaled)
        if face is None:
            return None
        face = face.copy()
        face[:14] /= k
        face[[0, 1, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13]] -= p
        return face

    def detect(self, img):
        h, w = img.shape[:2]
        if max(h, w) > 1280:
            k = 1280 / max(h, w)
            img = cv2.resize(img, (int(w * k), int(h * k)))
        faces = [f for f in (self.find_scaled(img, 0, size) for size in DETECT_SIZES) if f is not None]
        if faces:
            return img, max(faces, key=lambda f: f[14])
        for pad, size in DETECT_RETRIES:
            face = self.find_scaled(img, pad, size)
            if face is not None:
                return img, face
        return img, None

    @staticmethod
    def align(img, face):
        points = face[4:14].reshape(5, 2).astype(np.float32)
        matrix, _ = cv2.estimateAffinePartial2D(points, ARCFACE_TEMPLATE, method=cv2.LMEDS)
        return cv2.warpAffine(img, matrix, (112, 112))

    @staticmethod
    def head(img, face, size=1.2):
        x, y, w, h = face[:4]
        cx, cy, side = x + w / 2, y + h * 0.42, max(w, h) * size
        height, width = img.shape[:2]
        x0, y0 = int(max(0, cx - side / 2)), int(max(0, cy - side / 2))
        x1, y1 = int(min(width, cx + side / 2)), int(min(height, cy + side / 2))
        return cv2.cvtColor(img[y0:y1, x0:x1], cv2.COLOR_BGR2RGB)

    def identity(self, img, face):
        aligned = self.align(img, face)
        views = []
        for angle, scale in FACE_VIEWS:
            matrix = cv2.getRotationMatrix2D((56, 56), angle, scale)
            view = cv2.warpAffine(aligned, matrix, (112, 112), borderMode=cv2.BORDER_REFLECT)
            views += [view, cv2.flip(view, 1)]
        blob = cv2.dnn.blobFromImages(views, 1 / 127.5, (112, 112), (127.5, 127.5, 127.5), swapRB=True)
        with self.lock:
            self.recognizer.setInput(blob)
            feats = self.recognizer.forward().astype(np.float32)
        norms = np.linalg.norm(feats, axis=1, keepdims=True)
        if norms.mean() < MIN_FACE_NORM:
            return None
        feat = (feats / (norms + 1e-9)).mean(0)
        return feat / (np.linalg.norm(feat) + 1e-9)

    def heads(self, img, face):
        crops = []
        for size in HEAD_SIZES:
            crop = self.head(img, face, size)
            crops += [crop, np.ascontiguousarray(crop[:, ::-1])]
        return crops

    @staticmethod
    def box(img, face):
        h, w = img.shape[:2]
        x, y, bw, bh = face[:4]
        return [float(x / w), float(y / h), float(bw / w), float(bh / h)]

    def analyze(self, img):
        img, face = self.detect(img)
        if face is None:
            return None
        feat = self.identity(img, face)
        if feat is None:
            return None
        return {"feat": feat, "heads": self.heads(img, face), "box": self.box(img, face)}

    def embed(self, img):
        result = self.analyze(img)
        if result is None:
            return None, None
        return result["feat"], result["box"]
