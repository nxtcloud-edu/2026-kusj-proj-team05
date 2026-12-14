import numpy as np

from visitors import Visitors, unit


def vec(seed, dim=16):
    return unit(np.random.default_rng(seed).normal(size=dim))


def test_same_face_is_recalled():
    v = Visitors(threshold=0.4)
    a = vec(0)
    key1, _, _ = v.recall(a)
    key2, _, _ = v.recall(unit(a + 0.1 * vec(1)))
    assert key1 == key2


def test_different_faces_get_separate_memories():
    v = Visitors(threshold=0.4)
    key1, _, _ = v.recall(vec(0))
    key2, _, _ = v.recall(vec(1))
    assert key1 != key2


def test_recall_averages_previous_shots():
    v = Visitors(threshold=0.4)
    a, b = vec(0), unit(vec(0) + 0.3 * vec(1))
    v.recall(a)
    _, feat, _ = v.recall(b)
    assert np.allclose(feat, unit(a + b))


def test_choice_sticks_unless_clearly_beaten():
    v = Visitors(threshold=0.4, sticky=0.5)
    key, _, _ = v.recall(vec(0))
    assert v.choose(key, np.array([1.0, 0.0, 0.0])) == 0
    assert v.choose(key, np.array([1.0, 1.3, 0.0])) == 0
    assert v.choose(key, np.array([1.0, 1.6, 0.0])) == 1


def test_capacity_drops_oldest():
    v = Visitors(threshold=0.99, capacity=2)
    for seed in range(3):
        v.recall(vec(seed))
    assert len(v.people) == 2


def test_clear_forgets_everyone():
    v = Visitors(threshold=0.4)
    key1, _, _ = v.recall(vec(0))
    v.clear()
    key2, _, _ = v.recall(vec(0))
    assert key1 != key2


def test_entry_link_follows_the_person():
    v = Visitors(threshold=0.4)
    a = vec(0)
    key, _, _ = v.recall(a)
    assert v.entry(key) is None
    v.link(key, "abc")
    again, _, _ = v.recall(unit(a + 0.1 * vec(1)))
    assert v.entry(again) == "abc"
    other, _, _ = v.recall(vec(2))
    assert v.entry(other) is None
