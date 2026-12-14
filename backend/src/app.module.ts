import { Module } from "@nestjs/common";
import { ConfigModule, ConfigService } from "@nestjs/config";
import { ServeStaticModule } from "@nestjs/serve-static";
import { join, sep } from "node:path";
import { Response } from "express";
import { DEFAULT_DATA_DIR, DEFAULT_WEB_DIR } from "./constants";
import { AdminModule } from "./admin/admin.module";
import { LeaderboardModule } from "./leaderboard/leaderboard.module";
import { MatchModule } from "./match/match.module";
import { PoliticiansModule } from "./politicians/politicians.module";

function setCacheHeaders(response: Response, path: string): void {
  if (path.endsWith(".html")) {
    response.setHeader("Cache-Control", "no-cache");
  } else if (path.includes(`${sep}_nuxt${sep}`)) {
    response.setHeader("Cache-Control", "public, max-age=31536000, immutable");
  }
}

@Module({
  imports: [
    ConfigModule.forRoot({
      isGlobal: true,
      envFilePath: ".env",
    }),
    ServeStaticModule.forRootAsync({
      inject: [ConfigService],
      useFactory: (config: ConfigService) => [
        {
          rootPath: join(
            config.get<string>("DATA_DIR", DEFAULT_DATA_DIR),
            "photos",
          ),
          serveRoot: "/photos",
          serveStaticOptions: { fallthrough: false, maxAge: "1d" },
        },
        {
          rootPath: config.get<string>("WEB_DIR", DEFAULT_WEB_DIR),
          exclude: ["/api/{*path}", "/photos/{*path}", "/docs/{*path}"],
          serveStaticOptions: { setHeaders: setCacheHeaders, redirect: false },
        },
      ],
    }),
    PoliticiansModule,
    LeaderboardModule,
    MatchModule,
    AdminModule,
  ],
})
export class AppModule {}
