import { existsSync, readFileSync, renameSync, writeFileSync } from "node:fs";
import { Entry, LeaderboardStore } from "../leaderboard.interface";

export class FileStore implements LeaderboardStore {
  private readonly items = new Map<string, Entry>();

  constructor(private readonly path: string) {
    if (existsSync(path)) {
      const entries = JSON.parse(readFileSync(path, "utf-8")) as Entry[];
      entries.forEach((e) => this.items.set(e.id, e));
    }
  }

  load(): Promise<Entry[]> {
    return Promise.resolve([...this.items.values()].map((e) => ({ ...e })));
  }

  put(entry: Entry): Promise<void> {
    this.items.set(entry.id, { ...entry });
    return this.write();
  }

  delete(id: string): Promise<void> {
    this.items.delete(id);
    return this.write();
  }

  clear(): Promise<void> {
    this.items.clear();
    return this.write();
  }

  private write(): Promise<void> {
    const tmp = `${this.path}.tmp`;
    writeFileSync(tmp, JSON.stringify([...this.items.values()]), "utf-8");
    renameSync(tmp, this.path);
    return Promise.resolve();
  }
}
