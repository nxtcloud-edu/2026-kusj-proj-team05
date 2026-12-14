import { Controller, Get, Query } from "@nestjs/common";
import { ApiOperation, ApiTags } from "@nestjs/swagger";
import { PoliticiansService } from "./politicians.service";
import { SearchPoliticians } from "./politicians.dto";
import { Politician } from "./politicians.interface";

@ApiTags("politicians")
@Controller("api/politicians")
export class PoliticiansController {
  constructor(private readonly politiciansService: PoliticiansService) {}

  @Get()
  @ApiOperation({ summary: "정치인 검색 (최대 50명)" })
  getPoliticians(@Query() query: SearchPoliticians): Politician[] {
    return this.politiciansService.search(query.q);
  }
}
