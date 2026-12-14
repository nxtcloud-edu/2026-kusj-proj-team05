import { Controller, Get, UseGuards } from "@nestjs/common";
import { ApiOperation, ApiSecurity, ApiTags } from "@nestjs/swagger";
import { AdminGuard } from "src/auth/admin.guard";
import { OkResponse } from "src/types";

@ApiTags("admin")
@ApiSecurity("admin-password")
@Controller("api/admin")
@UseGuards(AdminGuard)
export class AdminController {
  @Get("check")
  @ApiOperation({ summary: "관리자 비밀번호 확인" })
  check(): OkResponse {
    return { ok: true };
  }
}
