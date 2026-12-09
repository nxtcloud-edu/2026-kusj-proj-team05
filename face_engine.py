import base64
import urllib.request
from pathlib import Path

import cv2
import numpy as np

MODEL_DIR = Path(__file__).parent / "models"
MODEL_BASE = "https://media.githubusercontent.com/media/opencv/opencv_zoo/main/models"
DETECTOR_FILE = "face_detection_yunet_2023mar.onnx"
RECOGNIZER_FILE = "face_recognition_sface_2021dec.onnx"
MODEL_URLS = {
    DETECTOR_FILE: f"{MODEL_BASE}/face_detection_yunet/{DETECTOR_FILE}",
    RECOGNIZER_FILE: f"{MODEL_BASE}/face_recognition_sface/{RECOGNIZER_FILE}",
}


def ensure_models():
    MODEL_DIR.mkdir(exist_ok=True)
    for name, url in MODEL_URLS.items():
        path = MODEL_DIR / name
        if not path.exists() or path.stat().st_size < 100_000:
            print(f"downloading {name} ...")
            urllib.request.urlretrieve(url, path)


class FaceEngine:
    def __init__(self, score_threshold=0.7):
        ensure_models()
        self.detector = cv2.FaceDetectorYN.create(
            str(MODEL_DIR / DETECTOR_FILE), "", (320, 320), score_threshold, 0.3, 5000
        )
        self.recognizer = cv2.FaceRecognizerSF.create(str(MODEL_DIR / RECOGNIZER_FILE), "")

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

    def detect(self, img):
        h, w = img.shape[:2]
        scale = 1.0
        if max(h, w) > 1280:
            scale = 1280 / max(h, w)
            img = cv2.resize(img, (int(w * scale), int(h * scale)))
            h, w = img.shape[:2]
        self.detector.setInputSize((w, h))
        _, faces = self.detector.detect(img)
        if faces is None or len(faces) == 0:
            return img, None
        face = max(faces, key=lambda f: f[2] * f[3])
        return img, face

    def embed(self, img):
        img, face = self.detect(img)
        if face is None:
            return None, None
        aligned = self.recognizer.alignCrop(img, face)
        feat = self.recognizer.feature(aligned).flatten().astype(np.float32)
        feat /= np.linalg.norm(feat) + 1e-9
        h, w = img.shape[:2]
        x, y, bw, bh = face[:4]
        box = [float(x / w), float(y / h), float(bw / w), float(bh / h)]
        return feat, box
