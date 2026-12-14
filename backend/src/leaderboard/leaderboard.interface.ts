export interface EntryPolitician {
  id: string;
  name: string;
  party: string;
}

export interface EntryRecord {
  name: string;
  politician: EntryPolitician;
  score: number;
  updated: number;
}

export interface Entry extends EntryRecord {
  id: string;
  created: number;
}

export interface LeaderboardPage {
  entries: Entry[];
  total: number;
}

export interface RecordResult {
  entry: Entry;
  updated: boolean;
  rank: number;
  total: number;
}

export interface LeaderboardStore {
  load(): Promise<Entry[]>;
  put(entry: Entry): Promise<void>;
  delete(id: string): Promise<void>;
  clear(): Promise<void>;
}
