from decimal import Decimal

from storage import DynamoStore, FileStore, from_dynamo, to_dynamo


def entry(eid, score=91.5):
    return {"id": eid, "name": "a", "politician": {"id": "Q1", "name": "b", "party": "c"}, "score": score, "created": 1, "updated": 1}


def test_file_store_round_trip(tmp_path):
    path = tmp_path / "board.json"
    store = FileStore(path)
    store.put(entry("x"))
    store.put(entry("y"))
    store.put(entry("x", 80.0))
    store.delete("y")
    assert FileStore(path).load() == [entry("x", 80.0)]
    store.clear()
    assert FileStore(path).load() == []


def test_dynamo_values_convert_both_ways():
    item = to_dynamo(entry("x"))
    assert item["score"] == Decimal("91.5") and item["created"] == 1
    assert from_dynamo(item) == entry("x")
    assert isinstance(from_dynamo(Decimal("3")), int)


class FakeTable:
    def __init__(self):
        self.items = {}

    def put_item(self, Item):
        self.items[Item["id"]] = Item

    def delete_item(self, Key):
        self.items.pop(Key["id"], None)

    def scan(self, ExclusiveStartKey=None, ProjectionExpression=None):
        keys = sorted(self.items)
        start = sum(k <= ExclusiveStartKey["id"] for k in keys) if ExclusiveStartKey else 0
        page = keys[start:start + 2]
        response = {"Items": [self.items[k] for k in page]}
        if start + 2 < len(keys):
            response["LastEvaluatedKey"] = {"id": page[-1]}
        return response

    def batch_writer(self):
        table = self

        class Batch:
            def __enter__(self):
                return table

            def __exit__(self, *exc):
                return False

        return Batch()


def test_dynamo_store_pages_and_clears():
    table = FakeTable()
    store = DynamoStore("t", table=table)
    for i in range(5):
        store.put(entry(f"e{i}"))
    assert sorted(e["id"] for e in store.load()) == [f"e{i}" for i in range(5)]
    store.delete("e0")
    assert len(store.load()) == 4
    store.clear()
    assert store.load() == []
