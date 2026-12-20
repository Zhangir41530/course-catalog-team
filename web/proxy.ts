import { NextResponse, type NextRequest } from "next/server";
import { tokenExpired } from "@/lib/jwt-peek";

const SESSION_COOKIE = "session";
const PROTECTED = ["/my-courses", "/favorites", "/account", "/admin", "/assistant"];
const GUEST_ONLY = ["/login", "/register"];

function matches(pathname: string, prefixes: string[]) {
  return prefixes.some((p) => pathname === p || pathname.startsWith(`${p}/`));
}

function contentSecurityPolicy(nonce: string) {
  const dev = process.env.NODE_ENV !== "production";
  const api = process.env.NEXT_PUBLIC_API_URL ?? "";
  const ws = process.env.NEXT_PUBLIC_WS_URL ?? "";
  return [
    "default-src 'self'",
    // no 'unsafe-inline' for scripts: only scripts carrying this request's nonce (SEC-06)
    `script-src 'self' 'nonce-${nonce}' 'strict-dynamic'${dev ? " 'unsafe-eval'" : ""}`,
    "style-src 'self' 'unsafe-inline'",
    "img-src 'self' data: blob:",
    "font-src 'self'",
    `connect-src 'self' ${api} ${ws}${dev ? " ws:" : ""}`.trim(),
    "media-src 'self'",
    "object-src 'none'",
    "base-uri 'self'",
    "form-action 'self'",
    "frame-ancestors 'none'",
  ].join("; ");
}

/**
 * Runs before every page. It does two things:
 * 1. a fresh CSP nonce per request (Next.js reads it from the request header);
 * 2. early, optimistic redirects by the cookie. This is NOT protection: the
 *    pages and Server Actions check the session themselves (lib/dal.ts).
 */
export function proxy(request: NextRequest) {
  const { pathname, search } = request.nextUrl;
  const token = request.cookies.get(SESSION_COOKIE)?.value;
  const here = encodeURIComponent(pathname + search);

  if (matches(pathname, PROTECTED)) {
    if (!token) {
      return NextResponse.redirect(new URL(`/login?next=${here}`, request.url));
    }
    if (tokenExpired(token)) {
      const res = NextResponse.redirect(new URL(`/login?next=${here}&reason=expired`, request.url));
      res.cookies.delete(SESSION_COOKIE);
      return res;
    }
  }
  if (matches(pathname, GUEST_ONLY) && token && !tokenExpired(token)) {
    return NextResponse.redirect(new URL("/my-courses", request.url));
  }

  const nonce = btoa(crypto.randomUUID());
  const csp = contentSecurityPolicy(nonce);
  const requestHeaders = new Headers(request.headers);
  requestHeaders.set("x-nonce", nonce);
  requestHeaders.set("x-pathname", pathname + search);
  requestHeaders.set("Content-Security-Policy", csp);

  const response = NextResponse.next({ request: { headers: requestHeaders } });
  response.headers.set("Content-Security-Policy", csp);
  if (process.env.NODE_ENV === "production" && request.nextUrl.protocol === "https:") {
    response.headers.set("Strict-Transport-Security", "max-age=31536000; includeSubDomains");
  }
  return response;
}

export const config = {
  // pages only: not static files, images, and not the API route handlers
  matcher: [
    {
      source: "/((?!api/|_next/static|_next/image|favicon.ico|icon.svg|robots.txt).*)",
      missing: [
        { type: "header", key: "next-router-prefetch" },
        { type: "header", key: "purpose", value: "prefetch" },
      ],
    },
  ],
};
