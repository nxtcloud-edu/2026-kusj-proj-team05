import pytest

import dataset


@pytest.fixture(autouse=True)
def isolated(tmp_path, monkeypatch):
    monkeypatch.setattr(dataset, "DATASET_DIR", tmp_path / "dataset")


def test_empty_dataset():
    assert dataset.list_groups() == []


def test_group_lifecycle():
    gid = dataset.create_group("샘플", "Q1")
    dataset.add_image(gid, b"a")
    dataset.add_image(gid, b"b")
    [g] = dataset.list_groups()
    assert g["id"] == gid and g["name"] == "샘플" and g["label"] == "Q1"
    assert len(g["images"]) == 2

    dataset.update_group(gid, name=None, label="Q2")
    [g] = dataset.list_groups()
    assert g["name"] == "샘플" and g["label"] == "Q2"

    dataset.delete_group(gid)
    assert dataset.list_groups() == []


def test_groups_are_sorted_by_creation(monkeypatch):
    times = iter([100, 50])
    monkeypatch.setattr(dataset.time, "time", lambda: next(times))
    late = dataset.create_group("late", "Q1")
    early = dataset.create_group("early", "Q2")
    assert [g["id"] for g in dataset.list_groups()] == [early, late]


@pytest.mark.parametrize("gid", ["", "../etc", "missing", "a/b"])
def test_invalid_group_ids_are_rejected(gid):
    with pytest.raises(KeyError):
        dataset.group_dir(gid)
