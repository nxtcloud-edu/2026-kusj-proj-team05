import { Controller, Delete, Param, UseGuards } from "@nestjs/common";
import { ApiOperation, ApiSecurity, ApiTags } from "@nestjs/swagger";
import { AdminGuard } from "src/auth/admin.guard";
import { WorkerClient } from "src/infra/worker/worker.client";
import { LeaderboardService } from "src/leaderboard/leaderboard.service";
import { OkResponse } from "src/types";

@ApiTags("admin")
@ApiSecurity("admin-password")
@Controller("api/admin/leaderboard")
@UseGuards(AdminGuard)
export class AdminLeaderboardController {
  constructor(
    private readonly leaderboardService: LeaderboardService,
    private readonly workerClient: WorkerClient,
  ) {}

  @Delete(":id")
  @ApiOperation({ summary: "랭킹 기록 삭제" })
  async deleteEntry(@Param("id") id: string): Promise<OkResponse> {
    await this.leaderboardService.remove(id);
    return { ok: true };
  }

  @Delete()
  @ApiOperation({ summary: "랭킹 초기화, 같은 사람 기억도 함께 삭제" })
  async clearLeaderboard(): Promise<OkResponse> {
    await this.leaderboardService.clear();
    await this.workerClient.delete<OkResponse>("/visitors");
    return { ok: true };
  }
}
