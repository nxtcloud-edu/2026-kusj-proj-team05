import {
  Inject,
  Injectable,
  NotFoundException,
  OnModuleInit,
} from "@nestjs/common";
import { ConfigService } from "@nestjs/config";
import { randomUUID } from "node:crypto";
import { DEFAULT_LEADERBOARD_SIZE, LEADERBOARD_STORE } from "src/constants";
import {
  Entry,
  EntryRecord,
  LeaderboardPage,
  LeaderboardStore,
  RecordResult,
} from "./leaderboard.interface";

@Injectable()
export class LeaderboardService implements OnModuleInit {
  private entries: Entry[] = [];
  private queue: Promise<unknown> = Promise.resolve();
  private readonly size: number;

  constructor(
    @Inject(LEADERBOARD_STORE) private readonly store: LeaderboardStore,
    private readonly config: ConfigService,
  ) {
    this.size = Number(
      this.config.get<string>(
        "LEADERBOARD_SIZE",
        `${DEFAULT_LEADERBOARD_SIZE}`,
      ),
    );
  }

  async onModuleInit(): Promise<void> {
    this.entries = await this.store.load();
  }

  private exclusive<T>(task: () => Promise<T>): Promise<T> {
    const run = this.queue.then(task, task);
    this.queue = run.catch(() => undefined);
    return run;
  }

  ranked(): Entry[] {
    return [...this.entries].sort(
      (a, b) => b.score - a.score || a.created - b.created,
    );
  }

  getLeaderboard(): LeaderboardPage {
    return {
      entries: this.ranked().slice(0, this.size),
      total: this.entries.length,
    };
  }

  record(linked: string | null, record: EntryRecord): Promise<RecordResult> {
    return this.exclusive(async () => {
      let entry = linked
        ? this.entries.find((e) => e.id === linked)
        : undefined;
      const updated = entry !== undefined;
      if (entry) {
        Object.assign(entry, record);
      } else {
        entry = {
          id: randomUUID().replace(/-/g, "").slice(0, 12),
          ...record,
          created: record.updated,
        };
        this.entries.push(entry);
      }
      await this.store.put(entry);
      const id = entry.id;
      return {
        entry: { ...entry },
        updated,
        rank: 1 + this.ranked().findIndex((e) => e.id === id),
        total: this.entries.length,
      };
    });
  }

  remove(id: string): Promise<void> {
    return this.exclusive(async () => {
      if (!this.entries.some((e) => e.id === id)) {
        throw new NotFoundException("랭킹 기록을 찾을 수 없습니다");
      }
      this.entries = this.entries.filter((e) => e.id !== id);
      await this.store.delete(id);
    });
  }

  clear(): Promise<void> {
    return this.exclusive(async () => {
      this.entries = [];
      await this.store.clear();
    });
  }
}
