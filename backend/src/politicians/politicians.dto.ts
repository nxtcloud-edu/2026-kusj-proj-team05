import { ApiProperty } from "@nestjs/swagger";
import { IsOptional, IsString } from "class-validator";
import { SearchPoliticians as ISearchPoliticians } from "./politicians.interface";

export class SearchPoliticians implements ISearchPoliticians {
  @ApiProperty({
    description: "이름, 정당, 지역구 검색어",
    example: "김",
    required: false,
  })
  @IsString()
  @IsOptional()
  q?: string;
}
