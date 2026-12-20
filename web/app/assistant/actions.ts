"use server";

import { redirect } from "next/navigation";
import { api, fieldErrors } from "@/lib/api";
import { requireToken } from "@/lib/dal";

// The AI calls need sign-in, so they go through the Next.js server with the
// Bearer token from the cookie (section 4). Errors come back as text for the page.

export type Hit = { courseId: string; title: string; score: number };
export type Recommendation = { courseId: string; title: string; reason: string };
export type Result<T> = { ok: true; data: T } | { ok: false; error: string };

async function call<T>(path: string, init: { method: "GET" | "POST"; json?: unknown }): Promise<Result<T>> {
  const token = await requireToken("/assistant");
  let res;
  try {
    res = await api<T>(path, { ...init, token });
  } catch {
    // 5xx from the API (502 ai-bad-response, 503 ai-unavailable or the database)
    return { ok: false, error: "The assistant is not answering right now. Try again in a minute." };
  }
  if (res.ok) return { ok: true, data: res.data };
  if (res.status === 401) redirect("/auth/expired?next=%2Fassistant");
  const field = Object.values(fieldErrors(res.problem))[0];
  return { ok: false, error: field ?? res.problem.detail };
}

export async function recommend(interests: string) {
  return call<{ recommendations: Recommendation[]; mode: string }>("/ai/recommend", {
    method: "POST",
    json: { interests },
  });
}

export async function search(q: string) {
  return call<Hit[]>(`/search?${new URLSearchParams({ q, limit: "5" })}`, { method: "GET" });
}

export async function ask(question: string) {
  return call<{ answer: string; sources: Hit[] }>("/ai/ask", { method: "POST", json: { question } });
}
