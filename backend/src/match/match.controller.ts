import { Body, Controller, HttpCode, Post } from "@nestjs/common";
import { ApiOperation, ApiTags } from "@nestjs/swagger";
import { FrameQueued } from "src/infra/worker/worker.interface";
import { MatchService } from "./match.service";
import { AddFrame, MatchFace } from "./match.dto";
import { MatchResult } from "./match.interface";

@ApiTags("match")
@Controller("api")
export class MatchController {
  constructor(private readonly matchService: MatchService) {}

  @Post("frames")
  @HttpCode(200)
  @ApiOperation({ summary: "카운트다운 중 프레임을 미리 분석" })
  async addFrame(@Body() request: AddFrame): Promise<FrameQueued> {
    return await this.matchService.addFrame(request);
  }

  @Post("match")
  @HttpCode(200)
  @ApiOperation({ summary: "가장 닮은 정치인을 찾고 랭킹에 기록" })
  async match(@Body() request: MatchFace): Promise<MatchResult> {
    return await this.matchService.match(request);
  }
}
