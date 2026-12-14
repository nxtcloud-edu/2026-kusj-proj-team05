import { ApiProperty } from "@nestjs/swagger";
import {
  ArrayMinSize,
  IsArray,
  IsNotEmpty,
  IsOptional,
  IsString,
} from "class-validator";
import {
  AddGroupImages as IAddGroupImages,
  CreateGroup as ICreateGroup,
  UpdateGroup as IUpdateGroup,
} from "../admin.interface";

export class CreateGroup implements ICreateGroup {
  @ApiProperty({ description: "데이터 이름", example: "홍길동" })
  @IsString()
  name: string;

  @ApiProperty({ description: "라벨 정치인 ID", example: "Q12609987" })
  @IsString()
  @IsNotEmpty()
  label: string;

  @ApiProperty({
    description: "얼굴 사진 (data URL)",
    example: ["data:image/jpeg;base64,..."],
  })
  @IsArray()
  @ArrayMinSize(1, { message: "사진이 필요합니다" })
  @IsString({ each: true })
  images: string[];
}

export class AddGroupImages implements IAddGroupImages {
  @ApiProperty({
    description: "추가할 얼굴 사진 (data URL)",
    example: ["data:image/jpeg;base64,..."],
  })
  @IsArray()
  @ArrayMinSize(1, { message: "사진이 필요합니다" })
  @IsString({ each: true })
  images: string[];
}

export class UpdateGroup implements IUpdateGroup {
  @ApiProperty({
    description: "데이터 이름",
    example: "홍길동",
    required: false,
  })
  @IsString()
  @IsOptional()
  name?: string;

  @ApiProperty({
    description: "라벨 정치인 ID",
    example: "Q12609987",
    required: false,
  })
  @IsString()
  @IsOptional()
  label?: string;
}
