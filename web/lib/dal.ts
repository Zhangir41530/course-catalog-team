import "server-only";
import { cache } from "react";
import { headers } from "next/headers";
import { redirect } from "next/navigation";
import { api } from "@/lib/api";
import { readSession } from "@/lib/session";
import type { CurrentUser } from "@/lib/types";

async function currentPath(): Promise<string> {
  // proxy.ts puts the requested path here
  return (await headers()).get("x-pathname") ?? "/";
}

/** The user, or null for a guest. An expired or forged token counts as a guest. */
export const getOptionalUser = cache(async (): Promise<CurrentUser | null> => {
  const token = await readSession();
  if (!token) return null;
  try {
    const res = await api<CurrentUser>("/me", { token });
    return res.ok ? res.data : null;
  } catch {
    // the API is down: the header shows "Sign in", the page itself shows the error
    return null;
  }
});

/**
 * The real check (proxy.ts only redirects early). Every protected page and
 * every Server Action calls this. No token: to /login?next=...; a token the
 * API rejects: the session is over, the cookie is cleared, "Session expired".
 */
export const verifySession = cache(async (): Promise<CurrentUser & { token: string }> => {
  const token = await readSession();
  const next = encodeURIComponent(await currentPath());
  if (!token) redirect(`/login?next=${next}`);
  const res = await api<CurrentUser>("/me", { token });
  if (!res.ok) {
    if (res.status === 401) redirect(`/auth/expired?next=${next}`);
    throw new Error(`The service answered ${res.status}`);
  }
  return { ...res.data, token };
});

/** For Server Actions: the token, or a redirect to sign-in that returns to `back`. */
export async function requireToken(back: string): Promise<string> {
  const token = await readSession();
  if (!token) redirect(`/login?next=${encodeURIComponent(back)}`);
  return token;
}

/** The page shows "Insufficient permissions" when this returns null (table 5.4). */
export async function verifyAdmin(): Promise<(CurrentUser & { token: string }) | null> {
  const user = await verifySession();
  return user.role === "admin" ? user : null;
}
