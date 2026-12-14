import {
  BatchWriteCommand,
  DeleteCommand,
  PutCommand,
  ScanCommand,
} from "@aws-sdk/lib-dynamodb";
import { DynamoStore } from "./dynamo.store";

class FakeTable {
  items = new Map<string, Record<string, unknown>>();
  scans = 0;

  send(command: unknown): Promise<unknown> {
    if (command instanceof PutCommand) {
      const item = command.input.Item as { id: string };
      this.items.set(item.id, item);
      return Promise.resolve({});
    }
    if (command instanceof DeleteCommand) {
      this.items.delete(command.input.Key?.id as string);
      return Promise.resolve({});
    }
    if (command instanceof ScanCommand) {
      this.scans += 1;
      const keys = [...this.items.keys()].sort();
      const after = command.input.ExclusiveStartKey?.id as string | undefined;
      const start = after ? keys.filter((k) => k <= after).length : 0;
      const page = keys.slice(start, start + 2);
      return Promise.resolve({
        Items: page.map((k) => this.items.get(k)),
        LastEvaluatedKey:
          start + 2 < keys.length ? { id: page[page.length - 1] } : undefined,
      });
    }
    if (command instanceof BatchWriteCommand) {
      const requests = Object.values(command.input.RequestItems ?? {})[0];
      requests.forEach((r) =>
        this.items.delete(r.DeleteRequest?.Key?.id as string),
      );
      return Promise.resolve({});
    }
    return Promise.reject(new Error("unexpected command"));
  }
}

describe("DynamoStore", () => {
  it("reads every page and clears the table", async () => {
    const table = new FakeTable();
    const store = new DynamoStore(table as never, "board");
    for (const id of ["a", "b", "c", "d", "e"]) {
      await store.put({
        id,
        name: id,
        politician: { id: "Q1", name: "b", party: "c" },
        score: 90.5,
        created: 1,
        updated: 1,
      });
    }
    await store.delete("c");
    const ids = (await store.load()).map((e) => e.id);
    expect(ids).toEqual(["a", "b", "d", "e"]);
    expect(table.scans).toBe(2);
    await store.clear();
    expect(table.items.size).toBe(0);
  });
});
