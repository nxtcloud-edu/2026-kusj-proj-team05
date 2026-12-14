import { Test, TestingModule } from "@nestjs/testing";
import { WorkerClient } from "src/infra/worker/worker.client";
import { LeaderboardService } from "src/leaderboard/leaderboard.service";
import { PoliticiansService } from "src/politicians/politicians.service";
import { MatchService } from "./match.service";

describe("MatchService", () => {
  let service: MatchService;
  const worker = { post: jest.fn(), put: jest.fn() };
  const leaderboard = { record: jest.fn() };
  const politicians = {
    findById: (id: string) =>
      id === "Q1"
        ? {
            id: "Q1",
            name: "홍길동",
            party: "무소속",
            district: "",
            photo: "/photos/Q1.jpg",
          }
        : undefined,
  };

  beforeEach(async () => {
    jest.resetAllMocks();
    jest.spyOn(process.stdout, "write").mockReturnValue(true);
    const module: TestingModule = await Test.createTestingModule({
      providers: [
        MatchService,
        { provide: WorkerClient, useValue: worker },
        { provide: LeaderboardService, useValue: leaderboard },
        { provide: PoliticiansService, useValue: politicians },
      ],
    }).compile();
    service = module.get<MatchService>(MatchService);
  });

  const found = (entry: string | null) => ({
    box: [0.1, 0.1, 0.2, 0.2],
    politician: "Q1",
    score: 91.2,
    frames: 3,
    person: 7,
    entry,
  });

  it("requires a name when recording", async () => {
    await expect(service.match({ image: "x", name: " " })).rejects.toThrow(
      "이름을 입력해 주세요",
    );
    expect(worker.post).not.toHaveBeenCalled();
  });

  it("returns only the result without recording", async () => {
    worker.post.mockResolvedValue(found(null));
    const result = await service.match({ image: "x", record: false });
    expect(worker.post).toHaveBeenCalledWith(
      "/match",
      expect.objectContaining({ remember: false }),
    );
    expect(result).toEqual({
      box: [0.1, 0.1, 0.2, 0.2],
      result: {
        id: "Q1",
        name: "홍길동",
        party: "무소속",
        photo: "/photos/Q1.jpg",
        score: 91.2,
      },
    });
    expect(leaderboard.record).not.toHaveBeenCalled();
  });

  it("links a new entry to the remembered person", async () => {
    worker.post.mockResolvedValue(found(null));
    leaderboard.record.mockResolvedValue({
      entry: { id: "e1" },
      updated: false,
      rank: 1,
      total: 1,
    });
    const result = await service.match({
      image: "x",
      name: " 철수 ",
      session: "s",
    });
    expect(leaderboard.record).toHaveBeenCalledWith(
      null,
      expect.objectContaining({ name: "철수", score: 91.2 }),
    );
    expect(worker.put).toHaveBeenCalledWith("/visitors/7/entry", {
      entry: "e1",
    });
    expect(result.rank).toBe(1);
  });

  it("updates the remembered entry without relinking", async () => {
    worker.post.mockResolvedValue(found("e1"));
    leaderboard.record.mockResolvedValue({
      entry: { id: "e1" },
      updated: true,
      rank: 2,
      total: 4,
    });
    await service.match({ image: "x", name: "철수" });
    expect(leaderboard.record).toHaveBeenCalledWith("e1", expect.anything());
    expect(worker.put).not.toHaveBeenCalled();
  });
});
