import { WorkerGroup } from "src/infra/worker/worker.interface";
import { Politician } from "src/politicians/politicians.interface";

export interface CreateGroup {
  name: string;
  label: string;
  images: string[];
}

export interface AddGroupImages {
  images: string[];
}

export interface UpdateGroup {
  name?: string;
  label?: string;
}

export interface Group extends WorkerGroup {
  politician: Politician | null;
}
