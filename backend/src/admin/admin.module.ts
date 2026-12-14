import { Module } from "@nestjs/common";
import { WorkerModule } from "src/infra/worker/worker.module";
import { LeaderboardModule } from "src/leaderboard/leaderboard.module";
import { PoliticiansModule } from "src/politicians/politicians.module";
import { AdminController } from "./controllers/admin.controller";
import { AdminGroupController } from "./controllers/admin-group.controller";
import { AdminLeaderboardController } from "./controllers/admin-leaderboard.controller";
import { AdminTrainController } from "./controllers/admin-train.controller";
import { AdminGroupService } from "./services/admin-group.service";

@Module({
  imports: [WorkerModule, PoliticiansModule, LeaderboardModule],
  controllers: [
    AdminController,
    AdminGroupController,
    AdminTrainController,
    AdminLeaderboardController,
  ],
  providers: [AdminGroupService],
})
export class AdminModule {}
