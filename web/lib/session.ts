import "server-only";
import { cookies } from "next/headers";
import { COOKIE_MAX_AGE } from "@/lib/config";

export const SESSION_COOKIE = "session";

// The JWT lives only in this httpOnly cookie: browser JavaScript never sees it.
export async function saveSession(token: string) {
  (await cookies()).set(SESSION_COOKIE, token, {
    httpOnly: true,
    secure: true, // browsers allow Secure cookies on http://localhost too
    sameSite: "lax",
    path: "/",
    maxAge: COOKIE_MAX_AGE,
  });
}

export async function readSession(): Promise<string | undefined> {
  return (await cookies()).get(SESSION_COOKIE)?.value;
}

export async function clearSession() {
  (await cookies()).delete(SESSION_COOKIE);
}
