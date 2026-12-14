import { Module } from "@nestjs/common";
import { ConfigService } from "@nestjs/config";
import { DynamoDBClient } from "@aws-sdk/client-dynamodb";
import { DynamoDBDocumentClient } from "@aws-sdk/lib-dynamodb";
import { join } from "node:path";
import { DEFAULT_DATA_DIR, LEADERBOARD_STORE } from "src/constants";
import { LeaderboardController } from "./leaderboard.controller";
import { LeaderboardService } from "./leaderboard.service";
import { LeaderboardStore } from "./leaderboard.interface";
import { DynamoStore } from "./stores/dynamo.store";
import { FileStore } from "./stores/file.store";

function openStore(config: ConfigService): LeaderboardStore {
  const table = config.get<string>("LEADERBOARD_TABLE", "");
  if (table) {
    return new DynamoStore(
      DynamoDBDocumentClient.from(new DynamoDBClient({})),
      table,
    );
  }
  const dataDir = config.get<string>("DATA_DIR", DEFAULT_DATA_DIR);
  return new FileStore(join(dataDir, "leaderboard.json"));
}

@Module({
  controllers: [LeaderboardController],
  providers: [
    LeaderboardService,
    {
      provide: LEADERBOARD_STORE,
      useFactory: openStore,
      inject: [ConfigService],
    },
  ],
  exports: [LeaderboardService],
})
export class LeaderboardModule {}
