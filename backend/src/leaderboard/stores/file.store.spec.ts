import { mkdtempSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { Entry } from "../leaderboard.interface";
import { FileStore } from "./file.store";

const entry = (id: string, score = 91.5): Entry => ({
  id,
  name: "a",
  politician: { id: "Q1", name: "b", party: "c" },
  score,
  created: 1,
  updated: 1,
});

describe("FileStore", () => {
  it("keeps entries across instances", async () => {
    const path = join(mkdtempSync(join(tmpdir(), "board-")), "board.json");
    const store = new FileStore(path);
    await store.put(entry("x"));
    await store.put(entry("y"));
    await store.put(entry("x", 80));
    await store.delete("y");
    expect(await new FileStore(path).load()).toEqual([entry("x", 80)]);
    await store.clear();
    expect(await new FileStore(path).load()).toEqual([]);
  });
});
