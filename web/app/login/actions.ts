"use server";

import { redirect } from "next/navigation";
import { api } from "@/lib/api";
import { safeNext } from "@/lib/safe-next";
import { saveSession } from "@/lib/session";

export type LoginState = { error?: string; email?: string } | undefined;

export async function login(_prev: LoginState, formData: FormData): Promise<LoginState> {
  const email = String(formData.get("email") ?? "").trim();
  const password = String(formData.get("password") ?? "");
  const next = safeNext(formData.get("next"));
  if (!email || !password) return { error: "Enter your e-mail and password", email };

  const res = await api<{ access_token: string }>("/auth/login", {
    method: "POST",
    form: { username: email, password },
  });
  if (!res.ok) {
    if (res.status === 429) return { error: "Too many failed attempts. Try again in a few minutes.", email };
    // one text for any refusal, like the API: it does not tell which part was wrong
    return { error: "Wrong e-mail or password", email };
  }
  await saveSession(res.data.access_token);
  redirect(next); // outside try/catch: redirect() works by throwing
}
