import { Module } from "@nestjs/common";
import { WorkerModule } from "src/infra/worker/worker.module";
import { LeaderboardModule } from "src/leaderboard/leaderboard.module";
import { PoliticiansModule } from "src/politicians/politicians.module";
import { MatchController } from "./match.controller";
import { MatchService } from "./match.service";

@Module({
  imports: [WorkerModule, PoliticiansModule, LeaderboardModule],
  controllers: [MatchController],
  providers: [MatchService],
})
export class MatchModule {}
