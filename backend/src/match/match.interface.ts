import { Entry } from "src/leaderboard/leaderboard.interface";

export interface AddFrame {
  session: string;
  image: string;
}

export interface MatchFace {
  image: string;
  frames?: string[];
  name?: string;
  record?: boolean;
  session?: string;
}

export interface MatchedPolitician {
  id: string;
  name: string;
  party: string;
  photo: string;
  score: number;
}

export interface MatchResult {
  box: number[];
  result: MatchedPolitician;
  entry?: Entry;
  updated?: boolean;
  rank?: number;
  total?: number;
}
