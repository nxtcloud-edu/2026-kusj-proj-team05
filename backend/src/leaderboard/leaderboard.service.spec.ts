import { Test, TestingModule } from "@nestjs/testing";
import { ConfigService } from "@nestjs/config";
import { LEADERBOARD_STORE } from "src/constants";
import { Entry, EntryRecord } from "./leaderboard.interface";
import { LeaderboardService } from "./leaderboard.service";

class MemoryStore {
  items = new Map<string, Entry>();
  load = () => Promise.resolve([...this.items.values()]);
  put = (e: Entry) => Promise.resolve(void this.items.set(e.id, { ...e }));
  delete = (id: string) => Promise.resolve(void this.items.delete(id));
  clear = () => Promise.resolve(this.items.clear());
}

const record = (name: string, score: number, updated = 1): EntryRecord => ({
  name,
  politician: { id: "Q1", name: "b", party: "c" },
  score,
  updated,
});

describe("LeaderboardService", () => {
  let service: LeaderboardService;
  let store: MemoryStore;

  beforeEach(async () => {
    store = new MemoryStore();
    const module: TestingModule = await Test.createTestingModule({
      providers: [
        LeaderboardService,
        { provide: LEADERBOARD_STORE, useValue: store },
        { provide: ConfigService, useValue: { get: () => "2" } },
      ],
    }).compile();
    service = module.get<LeaderboardService>(LeaderboardService);
    await service.onModuleInit();
  });

  it("ranks by score and keeps the page size", async () => {
    await service.record(null, record("a", 80));
    const b = await service.record(null, record("b", 90));
    await service.record(null, record("c", 70));
    expect(b.rank).toBe(1);
    const page = service.getLeaderboard();
    expect(page.entries.map((e) => e.name)).toEqual(["b", "a"]);
    expect(page.total).toBe(3);
  });

  it("updates the linked entry instead of adding one", async () => {
    const first = await service.record(null, record("a", 80, 1));
    const again = await service.record(first.entry.id, record("a2", 95, 5));
    expect(again.updated).toBe(true);
    expect(again.entry).toMatchObject({
      id: first.entry.id,
      name: "a2",
      score: 95,
      created: 1,
      updated: 5,
    });
    expect(again.total).toBe(1);
    expect(store.items.get(first.entry.id)?.score).toBe(95);
  });

  it("adds a new entry when the linked one was removed", async () => {
    const first = await service.record(null, record("a", 80));
    await service.remove(first.entry.id);
    const again = await service.record(first.entry.id, record("a", 85));
    expect(again.updated).toBe(false);
    expect(again.entry.id).not.toBe(first.entry.id);
  });

  it("rejects removing an unknown entry", async () => {
    await expect(service.remove("nope")).rejects.toThrow(
      "랭킹 기록을 찾을 수 없습니다",
    );
  });
});
