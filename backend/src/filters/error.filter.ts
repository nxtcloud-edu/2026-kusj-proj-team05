import {
  ArgumentsHost,
  Catch,
  ExceptionFilter,
  HttpException,
} from "@nestjs/common";
import { Request, Response } from "express";
import { logEvent } from "src/utils/log-event";

function messageOf(error: unknown): string {
  if (!(error instanceof HttpException)) return "서버 오류가 발생했습니다";
  const body = error.getResponse();
  if (typeof body === "string") return body;
  const message = (body as { message?: unknown }).message;
  if (Array.isArray(message)) return String(message[0]);
  return typeof message === "string" ? message : error.message;
}

@Catch()
export class ErrorFilter implements ExceptionFilter {
  catch(error: unknown, host: ArgumentsHost): void {
    const http = host.switchToHttp();
    const request = http.getRequest<Request>();
    const response = http.getResponse<Response>();
    const status = error instanceof HttpException ? error.getStatus() : 500;
    const detail = messageOf(error);
    if (status >= 500) {
      logEvent({
        event: "error",
        status,
        method: request.method,
        path: request.path,
        detail,
        cause: error instanceof HttpException ? undefined : String(error),
      });
    }
    response.status(status).json({ detail });
  }
}
