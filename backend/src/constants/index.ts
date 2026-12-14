import { join, resolve } from "node:path";

const ROOT = resolve(__dirname, "..", "..", "..");

export const DEFAULT_DATA_DIR = join(ROOT, "worker", "data");
export const DEFAULT_WEB_DIR = join(ROOT, "frontend", "dist");
export const DEFAULT_WORKER_URL = "http://127.0.0.1:8001";
export const DEFAULT_LEADERBOARD_SIZE = 20;
export const MAX_NAME_LENGTH = 20;
export const MAX_SESSION_LENGTH = 64;
export const MAX_FRAMES = 4;
export const LOCAL_ADDRESSES = ["127.0.0.1", "::1", "::ffff:127.0.0.1"];
export const LEADERBOARD_STORE = Symbol("LEADERBOARD_STORE");
