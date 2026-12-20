"use server";

import { redirect } from "next/navigation";
import { api, fieldErrors } from "@/lib/api";
import { safeNext } from "@/lib/safe-next";
import { saveSession } from "@/lib/session";

export type RegisterState =
  | { values: { name: string; email: string }; fields: Record<string, string>; error?: string }
  | undefined;

const MIN = 15;
const MAX = 128;

export async function register(_prev: RegisterState, formData: FormData): Promise<RegisterState> {
  const name = String(formData.get("name") ?? "").trim();
  const email = String(formData.get("email") ?? "").trim();
  const password = String(formData.get("password") ?? "");
  const next = safeNext(formData.get("next"));
  const values = { name, email };

  // the same rules as the API, checked here first to save a round trip
  const fields: Record<string, string> = {};
  if (name.length < 2) fields.name = "The name must be at least 2 characters";
  if (!/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(email)) fields.email = "Enter a valid e-mail address";
  if (password.length < MIN || password.length > MAX)
    fields.password = `The password must be ${MIN} to ${MAX} characters long`;
  if (Object.keys(fields).length) return { values, fields };

  const res = await api("/auth/register", { method: "POST", json: { name, email, password } });
  if (!res.ok) {
    if (res.status === 409) return { values, fields: { email: "This e-mail is already registered" } };
    if (res.status === 422) return { values, fields: fieldErrors(res.problem) };
    return { values, fields: {}, error: res.problem.detail };
  }

  // signed in right away (FR-03)
  const login = await api<{ access_token: string }>("/auth/login", {
    method: "POST",
    form: { username: email, password },
  });
  if (!login.ok) redirect(`/login?next=${encodeURIComponent(next)}`);
  await saveSession(login.data.access_token);
  redirect(next);
}
