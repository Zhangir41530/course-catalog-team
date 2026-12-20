import "server-only";
import { apiBase } from "@/lib/config";
import type { Problem } from "@/lib/types";

export type ApiResult<T> =
  | { ok: true; status: number; data: T; headers: Headers }
  | { ok: false; status: number; problem: Problem };

type Options = {
  method?: "GET" | "POST" | "PUT" | "DELETE";
  token?: string;
  json?: unknown;
  form?: Record<string, string>;
};

/** One way to call the API from the Next.js server. Never throws for 4xx. */
export async function api<T>(path: string, { method = "GET", token, json, form }: Options = {}): Promise<ApiResult<T>> {
  const headers: Record<string, string> = { Accept: "application/json" };
  if (token) headers.Authorization = `Bearer ${token}`;
  let body: BodyInit | undefined;
  if (json !== undefined) {
    headers["Content-Type"] = "application/json";
    body = JSON.stringify(json);
  } else if (form) {
    body = new URLSearchParams(form);
  }

  const res = await fetch(`${apiBase()}${path}`, { method, headers, body, cache: "no-store" });
  if (res.status >= 500) {
    // 500/503 is a failure of the service, not an answer: error.tsx shows it
    throw new Error(`The service is unavailable (${res.status})`);
  }
  if (!res.ok) {
    const problem: Problem = await res.json().catch(() => ({
      type: "about:blank",
      title: res.statusText,
      status: res.status,
      detail: res.statusText,
    }));
    return { ok: false, status: res.status, problem };
  }
  const data = res.status === 204 ? (undefined as T) : ((await res.json()) as T);
  return { ok: true, status: res.status, data, headers: res.headers };
}

/** Problem Details field errors as { field: message }. */
export function fieldErrors(problem: Problem): Record<string, string> {
  const out: Record<string, string> = {};
  for (const e of problem.errors ?? []) {
    if (!(e.field in out)) out[e.field] = e.message;
  }
  return out;
}
