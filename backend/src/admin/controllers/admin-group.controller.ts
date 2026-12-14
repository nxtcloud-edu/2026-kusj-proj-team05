import {
  Body,
  Controller,
  Delete,
  Get,
  Param,
  Patch,
  Post,
  UseGuards,
} from "@nestjs/common";
import { ApiOperation, ApiSecurity, ApiTags } from "@nestjs/swagger";
import { AdminGuard } from "src/auth/admin.guard";
import { OkResponse } from "src/types";
import { AdminGroupService } from "../services/admin-group.service";
import {
  AddGroupImages,
  CreateGroup,
  UpdateGroup,
} from "../dtos/admin-group.dto";
import { Group } from "../admin.interface";

@ApiTags("admin")
@ApiSecurity("admin-password")
@Controller("api/admin/groups")
@UseGuards(AdminGuard)
export class AdminGroupController {
  constructor(private readonly adminGroupService: AdminGroupService) {}

  @Get()
  @ApiOperation({ summary: "학습 데이터 목록" })
  async getGroups(): Promise<Group[]> {
    return await this.adminGroupService.getGroups();
  }

  @Post()
  @ApiOperation({ summary: "학습 데이터 추가" })
  async createGroup(@Body() request: CreateGroup): Promise<Group> {
    return await this.adminGroupService.createGroup(request);
  }

  @Post(":id/images")
  @ApiOperation({ summary: "학습 데이터에 사진 추가" })
  async addImages(
    @Param("id") id: string,
    @Body() request: AddGroupImages,
  ): Promise<Group> {
    return await this.adminGroupService.addImages(id, request);
  }

  @Patch(":id")
  @ApiOperation({ summary: "학습 데이터 이름, 라벨 수정" })
  async updateGroup(
    @Param("id") id: string,
    @Body() request: UpdateGroup,
  ): Promise<Group> {
    return await this.adminGroupService.updateGroup(id, request);
  }

  @Delete(":id")
  @ApiOperation({ summary: "학습 데이터 삭제" })
  async deleteGroup(@Param("id") id: string): Promise<OkResponse> {
    return await this.adminGroupService.deleteGroup(id);
  }
}
