import { ExecutionContext } from "@nestjs/common";
import { ConfigService } from "@nestjs/config";
import { AdminGuard } from "./admin.guard";

const context = (password: string, address: string): ExecutionContext =>
  ({
    switchToHttp: () => ({
      getRequest: () => ({
        header: () => password,
        socket: { remoteAddress: address },
      }),
    }),
  }) as unknown as ExecutionContext;

const guard = (password: string) =>
  new AdminGuard({ get: () => password } as unknown as ConfigService);

describe("AdminGuard", () => {
  it("checks the password when one is set", () => {
    expect(guard("secret").canActivate(context("secret", "10.0.0.1"))).toBe(
      true,
    );
    expect(() =>
      guard("secret").canActivate(context("wrong", "127.0.0.1")),
    ).toThrow("관리자 비밀번호가 올바르지 않습니다");
  });

  it("allows only local requests without a password", () => {
    expect(guard("").canActivate(context("", "::1"))).toBe(true);
    expect(() => guard("").canActivate(context("", "10.0.0.1"))).toThrow(
      "로컬에서만",
    );
  });
});
