import { NestFactory } from "@nestjs/core";
import { ConfigService } from "@nestjs/config";
import { INestApplication, Logger, ValidationPipe } from "@nestjs/common";
import { NestExpressApplication } from "@nestjs/platform-express";
import { DocumentBuilder, SwaggerModule } from "@nestjs/swagger";
import { AppModule } from "./app.module";
import { ErrorFilter } from "./filters/error.filter";

function swagger(app: INestApplication) {
  const config = new DocumentBuilder()
    .setTitle("議員相 API")
    .setDescription("닮은 정치인 찾기와 랭킹, 학습 관리 API")
    .setVersion("1.0")
    .addApiKey(
      { type: "apiKey", name: "X-Admin-Password", in: "header" },
      "admin-password",
    )
    .build();
  const document = SwaggerModule.createDocument(app, config);
  SwaggerModule.setup("docs", app, document);
}

async function bootstrap() {
  const app = await NestFactory.create<NestExpressApplication>(AppModule, {
    bodyParser: false,
  });

  const config = app.get(ConfigService);

  app.useBodyParser("json", { limit: "50mb" });
  app.useGlobalFilters(new ErrorFilter());
  app.useGlobalPipes(
    new ValidationPipe({
      whitelist: true,
      transform: true,
      transformOptions: { enableImplicitConversion: true },
    }),
  );
  app.enableShutdownHooks();

  if (config.get<string>("NODE_ENV") === "development") {
    swagger(app);
  }

  const port = config.get<number>("PORT") || 8000;
  await app.listen(port);
  Logger.log(
    `Server running on ${config.get<string>("NODE_ENV")} mode`,
    "Bootstrap",
  );
  Logger.log(`Server running on http://localhost:${port}`, "Bootstrap");
}
bootstrap().catch((error) => {
  Logger.error(error, "Bootstrap");
  process.exit(1);
});
