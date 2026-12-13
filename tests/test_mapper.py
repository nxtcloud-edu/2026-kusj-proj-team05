import json

import numpy as np

from mapper import Mapper


def unit(rng, n, dim=128):
    x = rng.normal(size=(n, dim)).astype(np.float32)
    return x / np.linalg.norm(x, axis=1, keepdims=True)


def test_identity_without_weights(tmp_path):
    x = unit(np.random.default_rng(0), 4)
    assert np.allclose(Mapper(tmp_path)(x), x)


def test_zero_output_layer_is_identity(tmp_path):
    rng = np.random.default_rng(1)
    np.savez(
        tmp_path / "mapper.npz",
        w1=rng.normal(size=(128, 16)),
        b1=rng.normal(size=16),
        w2=np.zeros((16, 128)),
        b2=np.zeros(128),
    )
    x = unit(rng, 4)
    assert np.allclose(Mapper(tmp_path)(x), x, atol=1e-6)


def test_output_is_normalized_and_matches_formula(tmp_path):
    rng = np.random.default_rng(2)
    w = {
        "w1": rng.normal(size=(128, 32)).astype(np.float32),
        "b1": rng.normal(size=32).astype(np.float32),
        "w2": rng.normal(size=(32, 128)).astype(np.float32) * 0.1,
        "b2": rng.normal(size=128).astype(np.float32) * 0.1,
    }
    np.savez(tmp_path / "mapper.npz", **w)
    x = unit(rng, 8)
    y = x + np.maximum(x @ w["w1"] + w["b1"], 0) @ w["w2"] + w["b2"]
    y /= np.linalg.norm(y, axis=1, keepdims=True)
    out = Mapper(tmp_path)(x)
    assert np.allclose(out, y, atol=1e-5)
    assert np.allclose(np.linalg.norm(out, axis=1), 1, atol=1e-5)


def test_reload_picks_up_info_and_removal(tmp_path):
    m = Mapper(tmp_path)
    assert m.weights is None
    np.savez(tmp_path / "mapper.npz", w1=np.zeros((128, 4)), b1=np.zeros(4), w2=np.zeros((4, 128)), b2=np.zeros(128))
    (tmp_path / "info.json").write_text(json.dumps({"samples": 3}), encoding="utf-8")
    m.reload()
    assert m.weights is not None and m.info["samples"] == 3
    (tmp_path / "mapper.npz").unlink()
    m.reload()
    assert m.weights is None and m.info == {}
