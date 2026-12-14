import numpy as np
import pytest

torch = pytest.importorskip("torch")
pytest.importorskip("cv2")

import train
from mapper import Mapper


def unit(x):
    return x / np.linalg.norm(x, axis=-1, keepdims=True)


def test_exported_weights_match_torch_model(tmp_path):
    torch.manual_seed(0)
    model = train.ResidualMapper(64, 32)
    torch.nn.init.normal_(model.fc2.weight, std=0.1)
    torch.nn.init.normal_(model.fc2.bias, std=0.1)
    np.savez(tmp_path / "mapper.npz", **train.export_weights(model))
    x = unit(np.random.default_rng(0).normal(size=(10, 64))).astype(np.float32)
    with torch.no_grad():
        expected = model(torch.from_numpy(x)).numpy()
    assert np.allclose(Mapper(tmp_path)(x), expected, atol=1e-5)


def test_new_mapper_starts_as_identity():
    model = train.ResidualMapper(64, 32)
    x = torch.nn.functional.normalize(torch.randn(5, 64), dim=-1)
    with torch.no_grad():
        assert torch.allclose(model(x), x, atol=1e-6)


def test_jitter_keeps_originals_and_labels():
    rng = np.random.default_rng(0)
    x = unit(rng.normal(size=(4, 16))).astype(np.float32)
    y = np.arange(4)
    xs, ys = train.jitter(x, y, 0.1, 3, rng)
    assert xs.shape == (16, 16)
    assert np.allclose(xs[:4], x)
    assert np.array_equal(ys, np.concatenate([y, np.repeat(y, 3)]))
    assert np.allclose(np.linalg.norm(xs, axis=1), 1, atol=1e-5)


def test_background_is_normalized_and_includes_database():
    rng = np.random.default_rng(1)
    P = unit(rng.normal(size=(20, 16))).astype(np.float32)
    bg = train.background(P, 600, rng)
    assert len(bg) == 20 + 600
    assert np.allclose(bg[:20], P, atol=1e-6)
    assert np.allclose(np.linalg.norm(bg, axis=1), 1, atol=1e-5)
