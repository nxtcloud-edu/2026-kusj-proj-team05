import { Injectable } from "@nestjs/common";
import { ConfigService } from "@nestjs/config";
import { readFileSync, statSync } from "node:fs";
import { join } from "node:path";
import { DEFAULT_DATA_DIR } from "src/constants";
import { Politician } from "./politicians.interface";

@Injectable()
export class PoliticiansService {
  private readonly file: string;
  private items: Politician[] = [];
  private byId = new Map<string, Politician>();
  private loadedAt = 0;

  constructor(private readonly config: ConfigService) {
    this.file = join(
      this.config.get<string>("DATA_DIR", DEFAULT_DATA_DIR),
      "politicians.json",
    );
  }

  private refresh(): void {
    let modified: number;
    try {
      modified = statSync(this.file).mtimeMs;
    } catch {
      return;
    }
    if (modified === this.loadedAt) return;
    this.items = JSON.parse(readFileSync(this.file, "utf-8")) as Politician[];
    this.byId = new Map(this.items.map((p) => [p.id, p]));
    this.loadedAt = modified;
  }

  findById(id: string): Politician | undefined {
    this.refresh();
    return this.byId.get(id);
  }

  search(query = ""): Politician[] {
    this.refresh();
    const q = query.trim();
    return this.items
      .filter(
        (p) =>
          !q ||
          p.name.includes(q) ||
          p.party.includes(q) ||
          p.district.includes(q),
      )
      .slice(0, 50);
  }
}
