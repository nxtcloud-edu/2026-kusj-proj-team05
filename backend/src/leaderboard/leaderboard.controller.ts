import { Controller, Get } from "@nestjs/common";
import { ApiOperation, ApiTags } from "@nestjs/swagger";
import { LeaderboardService } from "./leaderboard.service";
import { LeaderboardPage } from "./leaderboard.interface";

@ApiTags("leaderboard")
@Controller("api/leaderboard")
export class LeaderboardController {
  constructor(private readonly leaderboardService: LeaderboardService) {}

  @Get()
  @ApiOperation({ summary: "유사도 순 랭킹과 전체 참여 수" })
  getLeaderboard(): LeaderboardPage {
    return this.leaderboardService.getLeaderboard();
  }
}
