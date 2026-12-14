import {
  CanActivate,
  ExecutionContext,
  ForbiddenException,
  Injectable,
  UnauthorizedException,
} from "@nestjs/common";
import { ConfigService } from "@nestjs/config";
import { createHash, timingSafeEqual } from "node:crypto";
import { Request } from "express";
import { LOCAL_ADDRESSES } from "src/constants";

const digest = (value: string): Buffer =>
  createHash("sha256").update(value).digest();

@Injectable()
export class AdminGuard implements CanActivate {
  constructor(private readonly config: ConfigService) {}

  canActivate(context: ExecutionContext): boolean {
    const request = context.switchToHttp().getRequest<Request>();
    const password = this.config.get<string>("ADMIN_PASSWORD", "");
    if (password) {
      const given = request.header("x-admin-password") ?? "";
      if (!timingSafeEqual(digest(given), digest(password))) {
        throw new UnauthorizedException("관리자 비밀번호가 올바르지 않습니다");
      }
      return true;
    }
    if (!LOCAL_ADDRESSES.includes(request.socket.remoteAddress ?? "")) {
      throw new ForbiddenException(
        "ADMIN_PASSWORD 가 없으면 로컬에서만 관리할 수 있습니다",
      );
    }
    return true;
  }
}
