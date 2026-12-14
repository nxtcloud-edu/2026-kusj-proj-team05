import numpy as np

MODEL_NAME = "openai/clip-vit-large-patch14"
MEAN = np.array([0.48145466, 0.4578275, 0.40821073], np.float32)
STD = np.array([0.26862954, 0.26130258, 0.27577711], np.float32)


class AppearanceEncoder:
    def __init__(self, model_name=MODEL_NAME, size=224):
        import torch
        from transformers import CLIPVisionModelWithProjection
        from transformers.utils import logging

        logging.set_verbosity_error()

        self.torch = torch
        self.device = "cuda" if torch.cuda.is_available() else "cpu"
        self.dtype = torch.float16 if self.device == "cuda" else torch.float32
        self.model = CLIPVisionModelWithProjection.from_pretrained(model_name).to(self.device, self.dtype).eval()
        self.size = size

    def preprocess(self, rgb):
        import cv2

        h, w = rgb.shape[:2]
        k = self.size / min(h, w)
        img = cv2.resize(rgb, (max(self.size, round(w * k)), max(self.size, round(h * k))), interpolation=cv2.INTER_CUBIC)
        h, w = img.shape[:2]
        y, x = (h - self.size) // 2, (w - self.size) // 2
        img = img[y:y + self.size, x:x + self.size].astype(np.float32) / 255
        return ((img - MEAN) / STD).transpose(2, 0, 1)

    def encode(self, crops, batch=32):
        out = []
        with self.torch.no_grad():
            for i in range(0, len(crops), batch):
                x = np.stack([self.preprocess(c) for c in crops[i:i + batch]])
                x = self.torch.from_numpy(x).to(self.device, self.dtype)
                e = self.model(pixel_values=x).image_embeds.float()
                out.append(self.torch.nn.functional.normalize(e, dim=-1).cpu().numpy())
        return np.concatenate(out) if out else np.zeros((0, 768), np.float32)

    def encode_mean(self, groups):
        sizes = [len(g) for g in groups]
        feats = self.encode([crop for g in groups for crop in g])
        means = np.stack([part.mean(0) for part in np.split(feats, np.cumsum(sizes)[:-1])])
        return means / np.linalg.norm(means, axis=1, keepdims=True)
