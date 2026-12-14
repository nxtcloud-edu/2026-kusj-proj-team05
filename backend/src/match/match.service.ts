import {
  BadGatewayException,
  Injectable,
  UnprocessableEntityException,
} from "@nestjs/common";
import { MAX_NAME_LENGTH, MAX_SESSION_LENGTH } from "src/constants";
import { WorkerClient } from "src/infra/worker/worker.client";
import { FrameQueued, WorkerMatch } from "src/infra/worker/worker.interface";
import { LeaderboardService } from "src/leaderboard/leaderboard.service";
import { PoliticiansService } from "src/politicians/politicians.service";
import { logEvent } from "src/utils/log-event";
import { AddFrame, MatchFace, MatchResult } from "./match.interface";

@Injectable()
export class MatchService {
  constructor(
    private readonly workerClient: WorkerClient,
    private readonly politiciansService: PoliticiansService,
    private readonly leaderboardService: LeaderboardService,
  ) {}

  async addFrame(payload: AddFrame): Promise<FrameQueued> {
    const session = payload.session.trim().slice(0, MAX_SESSION_LENGTH);
    if (!session) throw new UnprocessableEntityException("세션이 없습니다");
    return await this.workerClient.post<FrameQueued>("/frames", {
      session,
      image: payload.image,
    });
  }

  async match(payload: MatchFace): Promise<MatchResult> {
    const started = Date.now();
    const record = payload.record ?? true;
    const name = (payload.name ?? "").trim().slice(0, MAX_NAME_LENGTH);
    if (record && !name) {
      throw new UnprocessableEntityException("이름을 입력해 주세요");
    }
    const found = await this.workerClient.post<WorkerMatch>("/match", {
      image: payload.image,
      frames: payload.frames ?? [],
      session: (payload.session ?? "").trim().slice(0, MAX_SESSION_LENGTH),
      remember: record,
    });
    const politician = this.politiciansService.findById(found.politician);
    if (!politician) {
      throw new BadGatewayException("정치인 정보를 찾을 수 없습니다");
    }
    const result = {
      id: politician.id,
      name: politician.name,
      party: politician.party,
      photo: politician.photo,
      score: found.score,
    };
    logEvent({
      event: "match",
      ms: Date.now() - started,
      frames: found.frames,
      score: found.score,
      recorded: record,
    });
    if (!record) return { box: found.box, result };

    const outcome = await this.leaderboardService.record(found.entry, {
      name,
      politician: {
        id: politician.id,
        name: politician.name,
        party: politician.party,
      },
      score: found.score,
      updated: Math.floor(Date.now() / 1000),
    });
    if (!outcome.updated && found.person !== null) {
      await this.workerClient.put(`/visitors/${found.person}/entry`, {
        entry: outcome.entry.id,
      });
    }
    return { box: found.box, result, ...outcome };
  }
}
