import json
from decimal import Decimal
from pathlib import Path


def to_dynamo(value):
    if isinstance(value, float):
        return Decimal(str(value))
    if isinstance(value, dict):
        return {k: to_dynamo(v) for k, v in value.items()}
    if isinstance(value, list):
        return [to_dynamo(v) for v in value]
    return value


def from_dynamo(value):
    if isinstance(value, Decimal):
        return int(value) if value == value.to_integral_value() else float(value)
    if isinstance(value, dict):
        return {k: from_dynamo(v) for k, v in value.items()}
    if isinstance(value, list):
        return [from_dynamo(v) for v in value]
    return value


class FileStore:
    def __init__(self, path):
        self.path = Path(path)
        entries = json.loads(self.path.read_text(encoding="utf-8")) if self.path.exists() else []
        self.items = {e["id"]: e for e in entries}

    def load(self):
        return [dict(e) for e in self.items.values()]

    def put(self, entry):
        self.items[entry["id"]] = dict(entry)
        self.write()

    def delete(self, eid):
        self.items.pop(eid, None)
        self.write()

    def clear(self):
        self.items.clear()
        self.write()

    def write(self):
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps(list(self.items.values()), ensure_ascii=False), encoding="utf-8")
        tmp.replace(self.path)


class DynamoStore:
    def __init__(self, table_name, table=None):
        if table is None:
            import boto3

            table = boto3.resource("dynamodb").Table(table_name)
        self.table = table

    def scan(self, **kwargs):
        response = self.table.scan(**kwargs)
        yield from response["Items"]
        while "LastEvaluatedKey" in response:
            response = self.table.scan(ExclusiveStartKey=response["LastEvaluatedKey"], **kwargs)
            yield from response["Items"]

    def load(self):
        return [from_dynamo(item) for item in self.scan()]

    def put(self, entry):
        self.table.put_item(Item=to_dynamo(entry))

    def delete(self, eid):
        self.table.delete_item(Key={"id": eid})

    def clear(self):
        with self.table.batch_writer() as batch:
            for item in self.scan(ProjectionExpression="id"):
                batch.delete_item(Key={"id": item["id"]})


def open_store(table_name, path):
    return DynamoStore(table_name) if table_name else FileStore(path)
