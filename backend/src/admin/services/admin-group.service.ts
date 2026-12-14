import { Injectable, NotFoundException } from "@nestjs/common";
import { WorkerClient } from "src/infra/worker/worker.client";
import { WorkerGroup } from "src/infra/worker/worker.interface";
import { PoliticiansService } from "src/politicians/politicians.service";
import { OkResponse } from "src/types";
import {
  AddGroupImages,
  CreateGroup,
  Group,
  UpdateGroup,
} from "../admin.interface";

@Injectable()
export class AdminGroupService {
  constructor(
    private readonly workerClient: WorkerClient,
    private readonly politiciansService: PoliticiansService,
  ) {}

  private withPolitician(group: WorkerGroup): Group {
    return {
      ...group,
      politician: this.politiciansService.findById(group.label) ?? null,
    };
  }

  private checkLabel(label: string): void {
    if (!this.politiciansService.findById(label)) {
      throw new NotFoundException("정치인을 찾을 수 없습니다");
    }
  }

  async getGroups(): Promise<Group[]> {
    const groups = await this.workerClient.get<WorkerGroup[]>("/groups");
    return groups.map((g) => this.withPolitician(g));
  }

  async createGroup(payload: CreateGroup): Promise<Group> {
    this.checkLabel(payload.label);
    const group = await this.workerClient.post<WorkerGroup>("/groups", payload);
    return this.withPolitician(group);
  }

  async addImages(id: string, payload: AddGroupImages): Promise<Group> {
    const group = await this.workerClient.post<WorkerGroup>(
      `/groups/${encodeURIComponent(id)}/images`,
      payload,
    );
    return this.withPolitician(group);
  }

  async updateGroup(id: string, payload: UpdateGroup): Promise<Group> {
    if (payload.label !== undefined) this.checkLabel(payload.label);
    const group = await this.workerClient.patch<WorkerGroup>(
      `/groups/${encodeURIComponent(id)}`,
      payload,
    );
    return this.withPolitician(group);
  }

  async deleteGroup(id: string): Promise<OkResponse> {
    return await this.workerClient.delete<OkResponse>(
      `/groups/${encodeURIComponent(id)}`,
    );
  }
}
