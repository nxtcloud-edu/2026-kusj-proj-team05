import argparse
import json
import time
from pathlib import Path

import cv2
import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F

from dataset import list_groups
from face_engine import FaceEngine
from mapper import fingerprint

ROOT = Path(__file__).parent
DATA_DIR = ROOT / "data"
MODEL_DIR = DATA_DIR / "model"


class ResidualMapper(nn.Module):
    def __init__(self, dim=128, hidden=512):
        super().__init__()
        self.fc1 = nn.Linear(dim, hidden)
        self.fc2 = nn.Linear(hidden, dim)
        nn.init.zeros_(self.fc2.weight)
        nn.init.zeros_(self.fc2.bias)

    def forward(self, x):
        return F.normalize(x + self.fc2(F.relu(self.fc1(x))), dim=-1)


def augment(img, rng):
    h, w = img.shape[:2]
    if rng.random() < 0.5:
        img = cv2.flip(img, 1)
    angle = rng.uniform(-12, 12)
    scale = rng.uniform(0.85, 1.1)
    m = cv2.getRotationMatrix2D((w / 2 + rng.uniform(-0.05, 0.05) * w, h / 2), angle, scale)
    img = cv2.warpAffine(img, m, (w, h), borderMode=cv2.BORDER_REFLECT)
    alpha, beta = rng.uniform(0.7, 1.3), rng.uniform(-35, 35)
    img = cv2.convertScaleAbs(img, alpha=alpha, beta=beta)
    if rng.random() < 0.3:
        k = int(rng.choice([3, 5]))
        img = cv2.GaussianBlur(img, (k, k), 0)
    if rng.random() < 0.3:
        hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV).astype(np.float32)
        hsv[..., 1] *= rng.uniform(0.6, 1.3)
        img = cv2.cvtColor(np.clip(hsv, 0, 255).astype(np.uint8), cv2.COLOR_HSV2BGR)
    if rng.random() < 0.4:
        q = int(rng.integers(35, 90))
        img = cv2.imdecode(cv2.imencode(".jpg", img, [cv2.IMWRITE_JPEG_QUALITY, q])[1], cv2.IMREAD_COLOR)
    return img


def embed_groups(engine, groups, index, n_aug, rng, dim):
    feats, labels, sources = [], [], []
    for k, group in enumerate(groups):
        label = index.get(group["label"])
        if label is None:
            print(f"건너뜀: {group['name']} (DB에 없는 라벨)")
            continue
        count = 0
        for path in group["images"]:
            img = cv2.imdecode(np.fromfile(str(path), np.uint8), cv2.IMREAD_COLOR)
            if img is None:
                continue
            for i in range(n_aug + 1):
                feat, _ = engine.embed(img if i == 0 else augment(img, rng))
                if feat is not None:
                    feats.append(feat)
                    labels.append(label)
                    sources.append(k)
                    count += 1
        print(f"{group['name']}: 임베딩 {count}개")
    if not feats:
        return np.zeros((0, dim), np.float32), np.zeros(0, np.int64), np.zeros(0, np.int64)
    return np.stack(feats), np.array(labels), np.array(sources)


def jitter(x, y, sigma, copies, rng):
    if len(x) == 0 or copies == 0:
        return x, y
    xs = np.repeat(x, copies, axis=0)
    xs = xs + rng.normal(0, 1, xs.shape) * rng.uniform(0, sigma, (len(xs), 1))
    xs = (xs / np.linalg.norm(xs, axis=1, keepdims=True)).astype(np.float32)
    return np.concatenate([x, xs]), np.concatenate([y, np.repeat(y, copies)])


def background(P, n, rng):
    parts = []
    for sigma in (0.03, 0.06, 0.1):
        idx = rng.integers(0, len(P), n // 6)
        parts.append(P[idx] + rng.normal(0, sigma, (len(idx), P.shape[1])))
    for k in (2, 3, 4):
        idx = rng.integers(0, len(P), (n // 6, k))
        w = rng.dirichlet(np.ones(k), n // 6)
        mix = np.einsum("nk,nkd->nd", w, P[idx])
        parts.append(mix + rng.normal(0, 0.03, mix.shape))
    x = np.concatenate([P] + parts).astype(np.float32)
    return x / np.linalg.norm(x, axis=1, keepdims=True)


def export_weights(model):
    state = {k: v.detach().cpu().numpy() for k, v in model.state_dict().items()}
    return {
        "w1": state["fc1.weight"].T,
        "b1": state["fc1.bias"],
        "w2": state["fc2.weight"].T,
        "b2": state["fc2.bias"],
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--epochs", type=int, default=1500)
    ap.add_argument("--aug", type=int, default=15)
    ap.add_argument("--background", type=int, default=30000)
    ap.add_argument("--hidden", type=int, default=512)
    ap.add_argument("--scale", type=float, default=30.0)
    ap.add_argument("--margin", type=float, default=0.15)
    ap.add_argument("--exclude", type=float, default=0.4)
    ap.add_argument("--jitter", type=float, default=0.08)
    ap.add_argument("--patience", type=int, default=100)
    ap.add_argument("--min-epochs", type=int, default=300)
    ap.add_argument("--min-delta", type=float, default=1e-4)
    ap.add_argument("--seed", type=int, default=0)
    args = ap.parse_args()

    rng = np.random.default_rng(args.seed)
    torch.manual_seed(args.seed)
    MODEL_DIR.mkdir(parents=True, exist_ok=True)

    politicians = json.loads((DATA_DIR / "politicians.json").read_text(encoding="utf-8"))
    P = np.load(DATA_DIR / "embeddings.npy").astype(np.float32)
    index = {p["id"]: i for i, p in enumerate(politicians)}
    groups = list_groups()

    if not groups:
        for f in ("mapper.npz", "info.json"):
            (MODEL_DIR / f).unlink(missing_ok=True)
        print("학습 데이터가 없어 기본 모델로 되돌렸습니다")
        return

    engine = FaceEngine()
    print("학습용 얼굴 임베딩 생성")
    x_lab, y_lab, source = embed_groups(engine, groups, index, args.aug, rng, P.shape[1])
    if len(x_lab) == 0:
        raise SystemExit("얼굴이 인식된 학습 사진이 없습니다")
    print("검증용 얼굴 임베딩 생성")
    x_val, y_val, _ = embed_groups(engine, groups, index, max(3, args.aug // 3), np.random.default_rng(args.seed + 1), P.shape[1])

    x_train, y_train = jitter(x_lab, y_lab, args.jitter, 4, rng)
    x_noise, y_noise = jitter(x_val, y_val, args.jitter * 1.25, 4, np.random.default_rng(args.seed + 3))
    x_noise, y_noise = x_noise[len(x_val):], y_noise[len(x_val):]

    x_bg = background(P, args.background, rng)
    overlap = (x_bg @ x_lab.T).max(axis=1) >= args.exclude
    x_bg = x_bg[~overlap]
    x_bg_val = background(P, 5000, np.random.default_rng(args.seed + 2))
    x_bg_val = x_bg_val[(x_bg_val @ x_lab.T).max(axis=1) < args.exclude]
    print(f"학습 데이터: 라벨 {len(x_lab)}개, 증류 {len(x_bg)}개 (중복 제외 {int(overlap.sum())}개)")

    device = "cuda" if torch.cuda.is_available() else "cpu"
    t = lambda a: torch.as_tensor(a, device=device)
    Pt, xl, yl, xb = t(P), t(x_train), t(y_train), t(x_bg)
    teacher = F.softmax(args.scale * xb @ Pt.T, dim=1)
    onehot = F.one_hot(yl, len(P)).float()

    model = ResidualMapper(P.shape[1], args.hidden).to(device)
    opt = torch.optim.AdamW(model.parameters(), lr=1e-3, weight_decay=1e-4)
    sched = torch.optim.lr_scheduler.CosineAnnealingLR(opt, args.epochs)
    start = time.time()
    best, waited = float("inf"), 0
    for epoch in range(1, args.epochs + 1):
        model.train()
        logits = args.scale * (model(xl) @ Pt.T - args.margin * onehot)
        loss_ce = F.cross_entropy(logits, yl)
        out_bg = model(xb)
        log_student = F.log_softmax(args.scale * out_bg @ Pt.T, dim=1)
        loss_kd = F.kl_div(log_student, teacher, reduction="batchmean")
        loss_reg = (1 - (out_bg * xb).sum(1)).mean()
        loss = loss_ce + loss_kd + 10 * loss_reg
        opt.zero_grad()
        loss.backward()
        opt.step()
        sched.step()
        if epoch % 100 == 0 or epoch == 1:
            print(f"epoch {epoch:5d}  loss {loss.item():.4f}  ce {loss_ce.item():.4f}  kd {loss_kd.item():.4f}")
        value = loss.item()
        if value < best - args.min_delta:
            best, waited = value, 0
        else:
            waited += 1
        if epoch >= args.min_epochs and waited >= args.patience:
            print(f"epoch {epoch:5d}  손실이 {args.patience} 에폭 동안 줄지 않아 조기 종료")
            break

    model.eval()
    with torch.no_grad():
        pred_val = (model(t(x_val)) @ Pt.T).argmax(1).cpu().numpy()
        val_acc = float((pred_val == y_val).mean()) if len(y_val) else 0.0
        pred_noise = (model(t(x_noise)) @ Pt.T).argmax(1).cpu().numpy()
        noise_acc = float((pred_noise == y_noise).mean()) if len(y_noise) else 0.0
        before = (t(x_bg_val) @ Pt.T).argmax(1)
        after = (model(t(x_bg_val)) @ Pt.T).argmax(1)
        consistency = float((before == after).float().mean().item())

    weights = export_weights(model)
    info = {
        "trained_at": int(time.time()),
        "database": fingerprint(P),
        "groups": len({int(s) for s in source}),
        "samples": int(len(x_lab)),
        "val_accuracy": round(val_acc, 4),
        "noise_accuracy": round(noise_acc, 4),
        "consistency": round(consistency, 4),
        "epochs": epoch,
        "seconds": round(time.time() - start, 1),
        "device": device,
    }
    tmp = MODEL_DIR / "mapper.tmp.npz"
    np.savez(tmp, **weights)
    (MODEL_DIR / "info.json").write_text(json.dumps(info, ensure_ascii=False, indent=1), encoding="utf-8")
    tmp.replace(MODEL_DIR / "mapper.npz")
    print(f"완료: 라벨 정확도 {val_acc:.1%}, 노이즈 정확도 {noise_acc:.1%}, 일관성 {consistency:.1%}")


if __name__ == "__main__":
    main()
