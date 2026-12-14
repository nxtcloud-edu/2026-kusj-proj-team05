import { Controller, Get, HttpCode, Post, UseGuards } from "@nestjs/common";
import { ApiOperation, ApiSecurity, ApiTags } from "@nestjs/swagger";
import { AdminGuard } from "src/auth/admin.guard";
import { WorkerClient } from "src/infra/worker/worker.client";
import { TrainStatus } from "src/infra/worker/worker.interface";

@ApiTags("admin")
@ApiSecurity("admin-password")
@Controller("api/admin/train")
@UseGuards(AdminGuard)
export class AdminTrainController {
  constructor(private readonly workerClient: WorkerClient) {}

  @Get()
  @ApiOperation({ summary: "학습 상태, 로그, 모델 지표" })
  async getTrain(): Promise<TrainStatus> {
    return await this.workerClient.get<TrainStatus>("/train");
  }

  @Post()
  @HttpCode(200)
  @ApiOperation({ summary: "학습 시작" })
  async startTrain(): Promise<TrainStatus> {
    return await this.workerClient.post<TrainStatus>("/train");
  }
}
