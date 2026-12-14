import { ApiProperty } from "@nestjs/swagger";
import {
  ArrayMaxSize,
  IsArray,
  IsBoolean,
  IsNotEmpty,
  IsOptional,
  IsString,
} from "class-validator";
import { MAX_FRAMES } from "src/constants";
import {
  AddFrame as IAddFrame,
  MatchFace as IMatchFace,
} from "./match.interface";

export class AddFrame implements IAddFrame {
  @ApiProperty({
    description: "카운트다운 세션 ID",
    example: "m4x1k2abc",
  })
  @IsString()
  @IsNotEmpty()
  session: string;

  @ApiProperty({
    description: "카운트다운 중 찍은 프레임 (data URL)",
    example: "data:image/jpeg;base64,...",
  })
  @IsString()
  @IsNotEmpty()
  image: string;
}

export class MatchFace implements IMatchFace {
  @ApiProperty({
    description: "분석할 사진 (data URL)",
    example: "data:image/jpeg;base64,...",
  })
  @IsString()
  @IsNotEmpty()
  image: string;

  @ApiProperty({
    description: "함께 분석할 추가 사진",
    example: [],
    required: false,
  })
  @IsArray()
  @ArrayMaxSize(MAX_FRAMES)
  @IsString({ each: true })
  @IsOptional()
  frames?: string[];

  @ApiProperty({
    description: "랭킹에 올릴 이름",
    example: "홍길동",
    required: false,
  })
  @IsString()
  @IsOptional()
  name?: string;

  @ApiProperty({
    description: "랭킹에 기록할지 여부",
    example: true,
    required: false,
  })
  @IsBoolean()
  @IsOptional()
  record?: boolean;

  @ApiProperty({
    description: "미리 분석한 프레임의 세션 ID",
    example: "m4x1k2abc",
    required: false,
  })
  @IsString()
  @IsOptional()
  session?: string;
}
