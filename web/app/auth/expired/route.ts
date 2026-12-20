import type { NextRequest } from "next/server";
import { safeNext } from "@/lib/safe-next";

// The API rejected the token (expired or forged). A page cannot delete a
// cookie while it renders, so it sends the browser here: we delete the cookie
// and go to /login with "Session expired" and the way back.
export function GET(request: NextRequest) {
  const next = safeNext(request.nextUrl.searchParams.get("next"), "/");
  // a relative address: inside Docker request.url says 0.0.0.0, which is not the site's address
  return new Response(null, {
    status: 307,
    headers: {
      Location: `/login?next=${encodeURIComponent(next)}&reason=expired`,
      "Set-Cookie": "session=; Path=/; Max-Age=0; HttpOnly; Secure; SameSite=Lax",
    },
  });
}
