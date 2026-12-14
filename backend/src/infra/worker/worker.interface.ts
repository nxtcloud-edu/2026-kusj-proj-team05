export interface WorkerMatch {
  box: number[];
  politician: string;
  score: number;
  frames: number;
  person: number | null;
  entry: string | null;
}

export interface WorkerGroup {
  id: string;
  name: string;
  label: string;
  samples: number;
  created: number;
}

export interface TrainModel {
  trained_at?: number;
  stale?: boolean;
  [key: string]: unknown;
}

export interface TrainStatus {
  running: boolean;
  exit_code: number | null;
  log: string;
  model: TrainModel | null;
}

export interface FrameQueued {
  queued: boolean;
}
