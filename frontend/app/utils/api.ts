type Options = { method?: string; body?: unknown; password?: string };

export async function api<T = any>(path: string, { method = "GET", body, password }: Options = {}): Promise<T> {
  const headers: Record<string, string> = {};
  if (body !== undefined) headers["Content-Type"] = "application/json";
  if (password) headers["X-Admin-Password"] = password;
  const res = await fetch(path, { method, headers, body: body === undefined ? undefined : JSON.stringify(body) });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw Object.assign(new Error(data.detail || `요청 실패 (${res.status})`), { status: res.status });
  return data;
}
